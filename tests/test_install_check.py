"""The install check: its workflow, and the parts of its script that need no install."""

import importlib.util
import io
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ".github/scripts/install_check.py"
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "install-check.yml"

_spec = importlib.util.spec_from_file_location("install_check", REPO_ROOT / SCRIPT)
install_check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(install_check)


# ---------------------------------------------------------------------------
# The workflow
# ---------------------------------------------------------------------------


def _block(key: str) -> str:
    """A top-level key of the workflow with its indented lines, comments dropped."""
    text = WORKFLOW.read_text(encoding="utf-8")
    match = re.search(rf"^{key}:\n((?:[ \t]+.*\n|\n)+)", text, re.MULTILINE)
    assert match, f"{key}: not found"
    lines = [x.rstrip() for x in match.group(1).splitlines()]
    return "\n".join(x for x in lines if x.strip() and not x.strip().startswith("#"))


def test_triggers():
    block = _block("on")
    assert re.findall(r"^  (\w+):", block, re.MULTILINE) == [
        "schedule",
        "workflow_dispatch",
        "pull_request",
    ]
    assert re.findall(r"cron: (.+)", block) == ['"0 6 * * 4"']
    assert set(re.findall(r"^      - (.+)$", block, re.MULTILINE)) == {
        ".github/workflows/install-check.yml",
        SCRIPT,
        "pyproject.toml",
        "requirements*.txt",
        "src/defect_risk_analyzer/cli.py",
        "src/defect_risk_analyzer/config.py",
        "src/defect_risk_analyzer/sample_data/**",
    }


def test_every_filtered_path_exists():
    """A renamed file would drop out of the filter without a word."""
    paths = re.findall(r"^      - ([^\s-].+)$", _block("on"), re.MULTILINE)
    assert [p for p in paths if not list(REPO_ROOT.glob(p))] == []


def test_it_reads_the_repository_and_nothing_else():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert _block("permissions") == "  contents: read"
    assert text.count("permissions:") == 1
    assert "secrets" not in text
    assert "github.token" not in text


def test_actions_are_pinned_to_a_commit():
    uses = re.findall(r"uses: (.+)", WORKFLOW.read_text(encoding="utf-8"))
    assert len(uses) == 2
    for value in uses:
        assert re.fullmatch(r"actions/[\w-]+@[0-9a-f]{40} # v\d+\.\d+\.\d+", value)


def test_the_install_is_unconstrained_and_runs_the_script():
    runs = re.findall(r"run: (.+)", WORKFLOW.read_text(encoding="utf-8"))
    assert runs == ["python -m pip install pipx", f"python {SCRIPT}"]
    source = (REPO_ROOT / SCRIPT).read_text(encoding="utf-8")
    assert "--pip-args" not in source
    assert "ci-linux" not in source


# ---------------------------------------------------------------------------
# The script
# ---------------------------------------------------------------------------

WINDOWS = """
  Proto  Local Address          Foreign Address        State
  TCP    {host}:8501         0.0.0.0:0              LISTENING
  TCP    127.0.0.1:8501         127.0.0.1:50100        ESTABLISHED
  TCP    10.0.0.5:50100         10.0.0.9:8501          ESTABLISHED
  TCP    0.0.0.0:18501          0.0.0.0:0              LISTENING
  UDP    0.0.0.0:8501           *:*
"""
WINDOWS_TURKISH = WINDOWS.replace("LISTENING", "D\u0130NLEN\u0130YOR")
LINUX = """
LISTEN 0      128        {host}:8501      0.0.0.0:*
LISTEN 0      4096       0.0.0.0:18501    0.0.0.0:*
"""
MACOS = """
Proto Recv-Q Send-Q  Local Address          Foreign Address        (state)
tcp4       0      0  {host}.8501         *.*                    LISTEN
tcp4       0      0  127.0.0.1.8501         127.0.0.1.50100        ESTABLISHED
udp4       0      0  *.8501                 *.*
"""


@pytest.mark.parametrize("host", ["127.0.0.1", "0.0.0.0", "*"])
@pytest.mark.parametrize(
    "table",
    [WINDOWS, WINDOWS_TURKISH, LINUX, MACOS],
    ids=["windows", "windows-turkish", "linux", "macos"],
)
def test_listening_addresses_are_read_from_each_system(table, host):
    assert install_check.listeners(table.format(host=host), 8501) == {host}


def test_an_ipv6_listener_is_seen_next_to_the_ipv4_one():
    table = LINUX.format(host="127.0.0.1") + "LISTEN 0 128 [::]:8501 [::]:*\n"
    assert install_check.listeners(table, 8501) == {"127.0.0.1", "::"}


def _result(home: Path, **changes) -> dict:
    return {
        "package": str(home / "pipx" / "defect_risk_analyzer" / "__init__.py"),
        "data": str(home.resolve() / ".defect-risk-analyzer"),
        "bugs": 20,
        "indexed": 20,
        "query_ok": True,
        "patterns": 1,
    } | changes


def test_a_working_install_has_no_problem(tmp_path):
    assert install_check.probe_problems(_result(tmp_path), tmp_path) == []


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"package": str(REPO_ROOT / "src" / "x.py")}, "imported from the checkout"),
        ({"data": str(REPO_ROOT)}, "not in the home folder"),
        ({"bugs": 0}, "bugs: 0"),
        ({"indexed": 19}, "indexed: 19"),
        ({"query_ok": False}, "search"),
        ({"patterns": 0}, "no pattern"),
    ],
    ids=lambda value: next(iter(value)) if isinstance(value, dict) else "",
)
def test_each_failure_is_reported(tmp_path, changes, expected):
    problems = install_check.probe_problems(_result(tmp_path, **changes), tmp_path)
    assert len(problems) == 1
    assert expected in problems[0]


def test_the_program_runs_as_a_new_user(tmp_path):
    env = install_check.clean_env(
        {"PATH": "p", "GROQ_API_KEY": "x", "DRA_BASE_DIR": "x", "PYTHONPATH": "x", "HOME": "x"},
        tmp_path,
    )
    assert env == {
        "PATH": "p",
        "HOME": str(tmp_path),
        "USERPROFILE": str(tmp_path),
        "USE_MOCK_DATA": "True",
    }


@pytest.mark.parametrize(
    ("status", "addresses", "expected"),
    [
        (200, {"127.0.0.1"}, None),
        (None, set(), "did not open"),
        (200, {"0.0.0.0"}, "listens on ['0.0.0.0']"),
        (200, {"127.0.0.1", "::"}, "listens on ['127.0.0.1', '::']"),
        (200, set(), "listens on []"),
    ],
    ids=["this-machine-only", "not-open", "every-interface", "ipv6-too", "not-seen"],
)
def test_the_dashboard_must_answer_and_listen_on_this_machine_only(status, addresses, expected):
    problem = install_check.panel_problem(status, addresses)
    assert problem is None if expected is None else expected in problem


def test_a_dashboard_that_stops_at_once_is_reported_with_its_log(tmp_path):
    """Python with an empty stdin exits at once, as a broken `dra` does. The
    cleanup must not hide that behind an error of its own."""
    log = tmp_path / "dra.log"
    with pytest.raises(install_check.CheckFailed, match="did not open the dashboard"):
        install_check._panel(Path(sys.executable), tmp_path, tmp_path, log)


def test_a_log_the_console_cannot_encode_is_still_printed(tmp_path, monkeypatch):
    console = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", console)
    monkeypatch.setattr(install_check, "REPO_ROOT", tmp_path)

    def broken(root):
        raise install_check.CheckFailed("ba\u015far\u0131s\u0131z")

    monkeypatch.setattr(install_check, "_install", broken)
    assert install_check.main() == 1
    console.flush()
    assert b"ba?ar?s?z" in console.buffer.getvalue()


def test_an_old_build_folder_stops_the_check(tmp_path, monkeypatch, capsys):
    (tmp_path / "build").mkdir()
    monkeypatch.setattr(install_check, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(install_check, "_install", lambda root: pytest.fail("installed"))
    assert install_check.main() == 2
    assert "build/" in capsys.readouterr().out
