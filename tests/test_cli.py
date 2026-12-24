"""`cli.main()` — the `dra` command, as it is today.

PINS TODAY'S BEHAVIOUR. `dra` is the [project.scripts] entry point and the
way a pipx install starts the dashboard, yet until 6E-2 PR16 `main()` was
never called under test: tests/test_entry_points.py reads cli.py only
statically, to see that it reaches `config.init()` (KNOWN-DEBT, "6E keşfinde
bulunan küçük test boşlukları"). This file pins what `main()` does when it
runs: it initialises config first, launches Streamlit on the packaged
dashboard with one exact command line, and hands back Streamlit's exit code.
`--version` and `--help` (Faz 7a) end before any of that. Until then `dra` never
looked at its arguments, and `dra --version` opened the dashboard.

NOTHING IS LAUNCHED. `subprocess.call` is replaced for every test, and
`subprocess.Popen` — what the real `call` would use — is replaced by one that
fails the test, so a launch that slipped past the stub would be red rather
than a Streamlit server on the developer's machine. `config.init` is replaced
too: the real one reads `.env` and writes globals, and what it does is pinned
in tests/test_config_init.py. The fake moves STREAMLIT_PORT the way a `.env`
would, which is how these tests see that the port is read after `init()`.
No network, no `.env` write; the conftest sandbox is the base directory.

THE ADDRESS (Faz 7a, user decision 2026-12-24). The dashboard has no login, so
every documented launch listens on 127.0.0.1 unless the user chose otherwise:
`dra` through a flag, the launches from the repo root through
.streamlit/config.toml, Docker through the published port. For `dra` the choice
is read with Streamlit's own config reader, so these tests give it real files:
an empty home folder and an empty working directory, filled per test. That a
flag beats the variable and the files, and which address the operating system
then reports, was measured by hand; no server starts here.
"""

import importlib.util
import os
import re
import runpy
import subprocess
import sys
from pathlib import Path

import pytest
from streamlit import config as streamlit_config

from defect_risk_analyzer import __version__, cli, config

# Deliberately not the 8501 default, so "read after init()" and "the default
# happened to match" cannot be confused.
PORT_FROM_ENV = 8765

ADDRESS_VARIABLE = "STREAMLIT_SERVER_ADDRESS"
THIS_MACHINE = "--server.address=127.0.0.1"

# The repo, not the config sandbox — same reason as tests/test_entry_points.py.
REPO_ROOT = Path(__file__).resolve().parents[1]


class _Launch:
    """Stands in for config.init and subprocess.call, and records both."""

    def __init__(self):
        self.inits = 0
        self.init_options: dict = {}
        self.calls: list[tuple[tuple, dict]] = []
        self.exit_code = 0
        self.init_error: BaseException | None = None

    def init(self, *args, **kwargs):
        self.inits += 1
        self.init_options = kwargs
        if self.init_error is not None:
            raise self.init_error
        config.STREAMLIT_PORT = PORT_FROM_ENV

    def call(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        return self.exit_code


def _no_process(*args, **kwargs):
    raise AssertionError(f"a real process was about to start: {args!r}")


@pytest.fixture
def streamlit_files(monkeypatch, tmp_path):
    """An empty home and an empty working directory, as Streamlit sees them.

    Streamlit keeps the config it parsed; clearing it makes the next read parse
    again, and teardown puts the suite's own copy back.
    """
    home, cwd = tmp_path / "home", tmp_path / "cwd"
    home.mkdir()
    cwd.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.delenv(ADDRESS_VARIABLE, raising=False)
    monkeypatch.chdir(cwd)
    monkeypatch.setattr(streamlit_config, "_config_options", None)
    return {"home": home, "cwd": cwd}


def _write_streamlit_config(folder: Path, text: str) -> None:
    (folder / ".streamlit").mkdir()
    (folder / ".streamlit" / "config.toml").write_text(text, encoding="utf-8")


@pytest.fixture
def launch(monkeypatch, streamlit_files):
    fake = _Launch()
    # Recorded first, so teardown restores the port the fake init writes.
    monkeypatch.setattr(config, "STREAMLIT_PORT", 8501)
    monkeypatch.setattr(config, "init", fake.init)
    monkeypatch.setattr(subprocess, "call", fake.call)
    monkeypatch.setattr(subprocess, "Popen", _no_process)
    # The suite's own command line is pytest's.
    monkeypatch.setattr(sys, "argv", ["dra"])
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
                    "--server.showEmailPrompt=false",
                    THIS_MACHINE,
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


def test_the_email_flag_names_an_option_streamlit_has():
    """Streamlit stops on a flag it does not know, and `dra` with it. True is the
    default the flag is there to change."""
    option = streamlit_config._config_options_template["server.showEmailPrompt"]

    assert option.default_val is True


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


# ---------------------------------------------------------------------------
# Arguments
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "arguments,code,printed",
    [
        (["--version"], 0, f"dra {__version__}\n"),
        (["--help"], 0, "usage: dra "),
        (["--no-such-option"], 2, "usage: dra "),
        (["analyze"], 2, "usage: dra "),
        (["--vers"], 2, "usage: dra "),
    ],
)
def test_an_argument_is_answered_without_starting_anything(
    launch, monkeypatch, capsys, arguments, code, printed
):
    monkeypatch.setattr(sys, "argv", ["dra", *arguments])

    with pytest.raises(SystemExit) as exited:
        cli.main()

    assert exited.value.code == code
    output = capsys.readouterr()
    assert (output.out if code == 0 else output.err).startswith(printed)
    assert launch.inits == 0
    assert launch.calls == []


@pytest.mark.parametrize("argument", ["--version", "--help"])
def test_the_real_command_leaves_no_folder_and_reads_no_settings(tmp_path, argument):
    """The whole program in its own process; importing it must be harmless too."""
    base = tmp_path / "base"
    env = {k: v for k, v in os.environ.items() if not k.startswith("DRA_")}
    env |= {"DRA_BASE_DIR": str(base), "PYTHONPATH": str(REPO_ROOT / "src")}
    script = (
        "import sys, runpy, dotenv\n"
        "def refuse(*a, **k): raise AssertionError('.env was read')\n"
        "dotenv.load_dotenv = dotenv.dotenv_values = refuse\n"
        f"sys.argv = ['dra', {argument!r}]\n"
        "try: runpy.run_module('defect_risk_analyzer.cli', run_name='__main__')\n"
        "finally: print('streamlit' in sys.modules)\n"
    )

    done = subprocess.run(
        [sys.executable, "-c", script], env=env, cwd=tmp_path, capture_output=True, text=True
    )

    assert done.returncode == 0, done.stderr
    assert done.stdout.isascii()
    assert done.stdout.splitlines()[-1] == "False", "streamlit was loaded for nothing"
    assert not base.exists()


# ---------------------------------------------------------------------------
# The address
# ---------------------------------------------------------------------------


def _address_arguments(launch) -> list[str]:
    (args, _), = launch.calls
    return [a for a in args[0] if "server.address" in a]


def test_the_warning_about_files_left_behind_is_left_to_the_dashboard(launch):
    """Both processes run `init()`; with the warning in both, the user reads it twice."""
    cli.main()

    assert launch.init_options == {"warn_about_cwd": False}


def test_an_address_in_the_environment_is_left_to_streamlit(launch, monkeypatch):
    """A flag would beat the variable, so none is passed."""
    monkeypatch.setenv(ADDRESS_VARIABLE, "0.0.0.0")

    cli.main()

    assert _address_arguments(launch) == []


def test_an_address_that_arrives_with_the_env_file_is_left_to_streamlit(launch, monkeypatch):
    """`config.init()` copies `.env` into the environment; the choice is read after it."""
    read_env = config.init

    def init_with_address(**kwargs):
        read_env(**kwargs)
        monkeypatch.setenv(ADDRESS_VARIABLE, "0.0.0.0")

    monkeypatch.setattr(config, "init", init_with_address)

    cli.main()

    assert _address_arguments(launch) == []


@pytest.mark.parametrize("folder", ["home", "cwd"])
def test_an_address_in_the_users_streamlit_config_is_left_to_streamlit(
    launch, streamlit_files, folder
):
    _write_streamlit_config(streamlit_files[folder], '[server]\naddress = "0.0.0.0"\n')

    cli.main()

    assert _address_arguments(launch) == []


def test_an_empty_variable_is_not_a_choice(launch, monkeypatch):
    monkeypatch.setenv(ADDRESS_VARIABLE, "")

    cli.main()

    assert _address_arguments(launch) == [THIS_MACHINE]


@pytest.mark.parametrize(
    "text",
    ['[server]\naddress = ""\n', '[server]\nheadless = true\n'],
    ids=["empty-address", "no-address"],
)
def test_a_streamlit_config_without_an_address_is_not_a_choice(launch, streamlit_files, text):
    _write_streamlit_config(streamlit_files["cwd"], text)

    cli.main()

    assert _address_arguments(launch) == [THIS_MACHINE]


def test_streamlit_reads_this_machine_only_from_the_repos_config(streamlit_files, monkeypatch):
    """README's `streamlit run` and BASLAT.bat start in the repo root and pass no address."""
    monkeypatch.chdir(REPO_ROOT)

    assert streamlit_config.get_option("server.address") == "127.0.0.1"


def test_docker_compose_publishes_the_dashboard_on_this_machine_only():
    """The host side is 127.0.0.1 unless STREAMLIT_BIND says otherwise.

    Inside the container the server has to keep listening on every interface: a
    published port cannot reach the container's own 127.0.0.1. Read as text;
    PyYAML is only here transitively (tests/test_dependabot_config.py).
    """
    text = (REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    dashboard = re.search(r"^  dashboard:\n(.*?)^  api:\n", text, re.MULTILINE | re.DOTALL)
    assert dashboard, "docker-compose.yml: the dashboard service was not found before api"

    published = re.findall(r'^      - "(.+:8501)"$', dashboard.group(1), re.MULTILINE)
    assert published == ["${STREAMLIT_BIND:-127.0.0.1}:${STREAMLIT_PORT:-8501}:8501"]
    assert "--server.address=0.0.0.0 " in dashboard.group(1)
