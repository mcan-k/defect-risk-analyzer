"""`cli.main()` — the `dra` command, as it is today.

PINS TODAY'S BEHAVIOUR. `dra` is the [project.scripts] entry point and the
way a pipx install starts the dashboard, yet until 6E-2 PR16 `main()` was
never called under test: tests/test_entry_points.py reads cli.py only
statically, to see that it reaches `config.init()` (KNOWN-DEBT, "6E keşfinde
bulunan küçük test boşlukları"). This file pins what `main()` does when it
runs: it initialises config first, launches Streamlit on the packaged
dashboard with one exact command line, and hands back Streamlit's exit code.
`dra --version` does not exist yet (Faz 7, user decision 2026-11-10); when it
lands it changes this file on purpose.

NOTHING IS LAUNCHED. `subprocess.call` is replaced for every test, and
`subprocess.Popen` — what the real `call` would use — is replaced by one that
fails the test, so a launch that slipped past the stub would be red rather
than a Streamlit server on the developer's machine. `config.init` is replaced
too: the real one reads `.env` and writes globals, and what it does is pinned
in tests/test_config_init.py. The fake moves STREAMLIT_PORT the way a `.env`
would, which is how these tests see that the port is read after `init()`.
No network, no `.env` write; the conftest sandbox is the base directory.
"""

import importlib.util
import runpy
import subprocess
import sys
from pathlib import Path

import pytest

from defect_risk_analyzer import cli, config

# Deliberately not the 8501 default, so "read after init()" and "the default
# happened to match" cannot be confused.
PORT_FROM_ENV = 8765


class _Launch:
    """Stands in for config.init and subprocess.call, and records both."""

    def __init__(self):
        self.inits = 0
        self.calls: list[tuple[tuple, dict]] = []
        self.exit_code = 0
        self.init_error: BaseException | None = None

    def init(self, *args, **kwargs):
        self.inits += 1
        if self.init_error is not None:
            raise self.init_error
        config.STREAMLIT_PORT = PORT_FROM_ENV

    def call(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        return self.exit_code


def _no_process(*args, **kwargs):
    raise AssertionError(f"a real process was about to start: {args!r}")


@pytest.fixture
def launch(monkeypatch):
    fake = _Launch()
    # Recorded first, so teardown restores the port the fake init writes.
    monkeypatch.setattr(config, "STREAMLIT_PORT", 8501)
    monkeypatch.setattr(config, "init", fake.init)
    monkeypatch.setattr(subprocess, "call", fake.call)
    monkeypatch.setattr(subprocess, "Popen", _no_process)
    return fake


def _packaged_dashboard() -> Path:
    """ui/app.py as the import system finds it, not as cli.py computes it."""
    return Path(importlib.util.find_spec("defect_risk_analyzer.ui.app").origin).resolve()


def test_main_initialises_config_once_and_reads_the_port_after_it(launch):
    cli.main()

    assert launch.inits == 1
    (args, _), = launch.calls
    assert args[0][5:7] == ["--server.port", str(PORT_FROM_ENV)]


def test_main_starts_streamlit_with_this_exact_command(launch):
    cli.main()

    assert launch.calls == [
        (
            (
                [
                    sys.executable,
                    "-m",
                    "streamlit",
                    "run",
                    str(_packaged_dashboard()),
                    "--server.port",
                    str(PORT_FROM_ENV),
                    "--client.showSidebarNavigation=false",
                ],
            ),
            {},
        )
    ]


def test_the_dashboard_path_is_absolute_and_does_not_depend_on_the_working_directory(
    launch, monkeypatch, tmp_path
):
    """`dra` runs from wherever the user is; pipx puts it on PATH."""
    monkeypatch.chdir(tmp_path)

    cli.main()

    (args, _), = launch.calls
    dashboard = Path(args[0][4])
    assert dashboard.is_absolute()
    assert dashboard.is_file()
    assert dashboard == _packaged_dashboard()


@pytest.mark.parametrize("code", [0, 3])
def test_main_returns_streamlits_exit_code(launch, code):
    launch.exit_code = code

    assert cli.main() == code


def test_nothing_is_launched_when_init_fails(launch):
    """An init() error reaches the caller; Streamlit is not started without config."""
    launch.init_error = RuntimeError("init failed")

    with pytest.raises(RuntimeError, match="init failed"):
        cli.main()

    assert launch.calls == []


def test_running_the_module_exits_with_streamlits_exit_code(launch, monkeypatch):
    """`python -m defect_risk_analyzer.cli` — the `__main__` block.

    The module is taken out of sys.modules first (and put back at teardown),
    so runpy executes it fresh instead of warning that it is already imported.
    """
    launch.exit_code = 3
    monkeypatch.delitem(sys.modules, "defect_risk_analyzer.cli")

    with pytest.raises(SystemExit) as exited:
        runpy.run_module("defect_risk_analyzer.cli", run_name="__main__")

    assert exited.value.code == 3
    assert launch.inits == 1
    assert len(launch.calls) == 1
