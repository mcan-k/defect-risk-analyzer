"""Every documented install command uses the constraints file CI tests with."""

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
CONSTRAINTS = ".github/constraints/ci-linux-py311.txt"
RAW_URL = "https://raw.githubusercontent.com/mcan-k/defect-risk-analyzer/main/"

# A pip command that resolves dependencies: `-r <file>` or an extra. The
# `--no-deps` install of the package itself has nothing to constrain.
_RESOLVES = re.compile(r"pip3? install\b[^`\n]*(?:-r |\[)")

EXPECTED_COMMANDS = {
    "README.md": 4,
    "README.tr.md": 4,
    "SECURITY.md": 1,
    "Dockerfile": 2,
    "START.bat": 2,
}


def _commands(name: str) -> list[str]:
    lines = (REPO_ROOT / name).read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if _RESOLVES.search(line)]


@pytest.mark.parametrize("name", EXPECTED_COMMANDS)
def test_every_install_command_is_constrained(name):
    commands = _commands(name)
    assert len(commands) == EXPECTED_COMMANDS[name], commands

    file_name = Path(CONSTRAINTS).name
    for command in commands:
        used = re.search(r" -c (\S+?)(?:[`;)]|\s|$)", command)
        assert used, f"{name} installs without the constraints file: {command}"
        path = used.group(1).replace("\\", "/")
        # The Dockerfile copies the file next to the requirements first.
        assert path == (file_name if name == "Dockerfile" else CONSTRAINTS)

    assert (REPO_ROOT / CONSTRAINTS).is_file()


@pytest.mark.parametrize("name", ["README.md", "README.tr.md"])
def test_the_pipx_command_names_a_file_of_this_repository(name):
    text = (REPO_ROOT / name).read_text(encoding="utf-8")
    commands = [line for line in text.splitlines() if line.startswith("pipx install")]
    assert len(commands) == 1, f"{name} gives one pipx command, the measured one"

    assert "--python 3.11 " in commands[0]
    assert f'--pip-args="-c {RAW_URL}{CONSTRAINTS}"' in commands[0]
    assert commands[0].endswith(
        " git+https://github.com/mcan-k/defect-risk-analyzer.git"
    )


def test_the_docker_build_has_the_constraints_file_before_it_installs():
    lines = (REPO_ROOT / "Dockerfile").read_text(encoding="utf-8").splitlines()
    copied = [i for i, x in enumerate(lines) if x.startswith("COPY") and CONSTRAINTS in x]
    installs = [i for i, line in enumerate(lines) if _RESOLVES.search(line)]
    assert len(copied) == 1
    assert copied[0] < min(installs)

    # In .dockerignore the last matching line wins.
    ignored = (REPO_ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
    assert ignored.index(f"!{CONSTRAINTS}") > ignored.index(".github/")


@pytest.mark.parametrize(
    "path",
    [*sorted(REPO_ROOT.glob("requirements*.txt")), REPO_ROOT / CONSTRAINTS],
    ids=lambda path: path.name,
)
def test_the_files_pip_reads_are_ascii(path):
    """pip 24.0 decodes them with the Windows code page, not as UTF-8."""
    assert path.read_bytes().isascii()


def test_the_requirements_files_are_found():
    names = {path.name for path in REPO_ROOT.glob("requirements*.txt")}
    assert names == {
        "requirements.txt",
        "requirements-dev.txt",
        "requirements-webhook.txt",
        "requirements-desktop.txt",
    }
