"""
The Windows launcher must not edit `.env` after creating it.

WHY THIS EXISTS. START.bat used to append `USE_MOCK_DATA=True` to the end of
`.env` on every fresh install, guarded by `findstr /C:"USE_MOCK_DATA=True"`.
Both halves were wrong:

  * `.env.example` ships `USE_MOCK_DATA=False`, and `findstr /C:` is a literal,
    case-sensitive match (measured), so the guard never matched on a fresh
    install and the append always fired. Every fresh Windows install ended up
    with a duplicated key — the exact shape `config.set_env_value` used to
    silently mis-write.
  * `USE_MOCK_DATA=True` also makes `config.is_first_run()` return False
    (measured), and `ui/shell.py` gates the setup wizard on it. So the launcher
    silently answered the wizard's first question on the user's behalf and then
    skipped the wizard.

The rule is therefore broader than the one bug: the launcher creates `.env`
(by copying `.env.example`) and then leaves it alone. Anything else is the
installer making configuration decisions for the user, and an append is how
duplicates get generated in the first place.

Structural, not textual: the lines are parsed for a `>>` redirection and its
target, rather than searched for a phrase. Comparing against rendered text has
produced three wrong answers in this project already.

PYTHON 3.11 ONLY (Faz 7a, user decision 2026-12-24). A second rule, for the
first install: the launcher looks for a Python 3.11, and without one it stops
before anything is installed. The machine this was written on is the case it
exists for: `python` on PATH was 3.14, and 3.11 was there only through `py`.
These tests read the file. What cmd does with it, with LF and CRLF line endings
alike, was measured by hand on Windows; CI has no cmd.
"""

import io
import os
import re
import subprocess
import tarfile
import tomllib
from pathlib import Path

import pytest

# The launcher lives in the repo, not under the config sandbox: conftest points
# every config path at a temporary directory, so the shipped file is only
# reachable from the repo root.
REPO_ROOT = Path(__file__).resolve().parents[1]
BATCH_FILES = sorted(REPO_ROOT.glob("*.bat"))


def append_target(line: str) -> str | None:
    """The file a line appends to with `>>`, or None if it does not append.

    Handles `>> .env` and `>>.env` alike. `>>` is checked before `>`: a single
    `>` truncates and is how the file is legitimately created, while `>>` is
    the operation that grows a file and so the one that can duplicate a key.
    """
    if ">>" not in line:
        return None
    tail = line.split(">>", 1)[1].strip()
    if not tail:
        return None
    return tail.split()[0].strip('"').lower()


def test_batch_files_exist():
    """A guard whose subject vanished would pass silently."""
    assert [p.name for p in BATCH_FILES] == ["START.bat", "STOP.bat"]


@pytest.mark.parametrize("batch_file", BATCH_FILES, ids=lambda p: p.name)
def test_t14_the_launcher_never_appends_to_env(batch_file):
    """T14 — EXPECTED RED before the fix, on START.bat.

    `.env` is created by copying `.env.example` and is not touched again. The
    historical violation is `echo USE_MOCK_DATA=True>> .env`.
    """
    offenders = []
    for number, line in enumerate(batch_file.read_text(encoding="utf-8").splitlines(), 1):
        if append_target(line) == ".env":
            offenders.append(f"{batch_file.name}:{number}: {line.strip()}")

    assert offenders == [], (
        "the launcher appends to .env, which is how a duplicated key is born: "
        f"{offenders}"
    )


# ---------------------------------------------------------------------------
# The first install: Python 3.11, or nothing
# ---------------------------------------------------------------------------

NO_VENV_YET = 'if not exist ".venv\\Scripts\\activate.bat" '


def _launcher_blocks() -> list[str]:
    """START.bat's top-level commands, a parenthesised block being one of them."""
    text = (REPO_ROOT / "START.bat").read_text(encoding="utf-8")
    blocks: list[str] = []
    depth = 0
    for line in text.splitlines():
        if not line.strip() or line.strip().upper().startswith("REM"):
            continue
        if depth:
            blocks[-1] += "\n" + line
        else:
            blocks.append(line)
        if line.strip().startswith(")"):
            depth -= 1
        if line.rstrip().endswith("("):
            depth += 1
    return blocks


def _index(blocks: list[str], needle: str) -> int:
    found = [i for i, block in enumerate(blocks) if needle in block]
    assert len(found) == 1, f"{needle!r} is in {len(found)} blocks of START.bat"
    return found[0]


def test_the_package_and_the_workflows_agree_on_python_3_11():
    data = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert data["project"]["requires-python"] == ">=3.11,<3.12"

    workflows = sorted((REPO_ROOT / ".github" / "workflows").glob("*.yml"))
    versions = {
        version
        for path in workflows
        for version in re.findall(r'python-version: "([^"]+)"', path.read_text(encoding="utf-8"))
    }
    assert versions == {"3.11"}


def test_the_launcher_asks_py_first_and_checks_the_version_of_python():
    blocks = _launcher_blocks()
    launcher = _index(blocks, 'set "PY311=py -3.11"')
    path_python = _index(blocks, 'set "PY311=python"')

    assert launcher < path_python
    assert "py -3.11 --version" in blocks[launcher]
    assert "if not defined PY311" in blocks[path_python]
    assert "sys.version_info[:2] != (3, 11)" in blocks[path_python]


def test_without_python_3_11_the_launcher_stops_before_it_installs():
    blocks = _launcher_blocks()
    stop = _index(blocks, "Python 3.11 bulunamadi")
    install = _index(blocks, "-m venv .venv")

    assert _index(blocks, 'set "PY311=python"') < stop < install
    assert blocks[stop].startswith(NO_VENV_YET + "if not defined PY311 (")
    assert "https://www.python.org/downloads/release/python-3119/" in blocks[stop]
    assert blocks[stop].splitlines()[-2:] == ["    exit /b 1", ")"]
    assert "%PY311% -m venv .venv" in blocks[install]


def test_an_existing_venv_is_not_checked():
    """Every step of the search is skipped, so an install that works keeps working."""
    searching = [b for b in _launcher_blocks() if "PY311" in b and b != 'set "PY311="']

    assert len(searching) == 4
    assert all(block.startswith(NO_VENV_YET) for block in searching), searching


# ---------------------------------------------------------------------------
# Line endings: CRLF in GitHub's ZIP too
# ---------------------------------------------------------------------------

def _archive_with_our_rules(tmp_path) -> dict[str, bytes]:
    """`git archive` as GitHub's Linux servers run it, over a small repository
    with our .gitattributes, our batch files and one CRLF text file."""
    files = {p.name: p.read_bytes().replace(b"\r\n", b"\n") for p in BATCH_FILES}
    files["notes.txt"] = b"one\r\ntwo\r\n"
    files[".gitattributes"] = (REPO_ROOT / ".gitattributes").read_bytes()
    for name, content in files.items():
        (tmp_path / name).write_bytes(content)

    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}

    def git(*args: str) -> bytes:
        settings = ("core.autocrlf=false", "core.eol=lf", "user.name=t", "user.email=t@t.invalid")
        flags = [part for setting in settings for part in ("-c", setting)]
        return subprocess.run(
            ["git", *flags, *args], cwd=tmp_path, env=env, capture_output=True, check=True
        ).stdout

    git("init", "-q")
    git("add", "-A")
    git("commit", "-q", "-m", "x")
    with tarfile.open(fileobj=io.BytesIO(git("archive", "--format=tar", "HEAD"))) as archive:
        return {m.name: archive.extractfile(m).read() for m in archive if m.isfile()}


def test_the_downloaded_batch_files_are_crlf_and_the_rest_is_lf(tmp_path):
    """cmd can miss a label in a batch file with LF line endings."""
    exported = _archive_with_our_rules(tmp_path)

    for batch_file in BATCH_FILES:
        content = exported[batch_file.name]
        assert content.count(b"\n") == content.count(b"\r\n") > 0, batch_file.name
    assert exported["notes.txt"] == b"one\ntwo\n"
