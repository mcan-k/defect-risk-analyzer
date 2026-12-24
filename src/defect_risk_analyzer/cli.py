"""Console entry point for the Defect Risk Analyzer.

`dra` launches the Streamlit dashboard, which is the whole application: the
analysis engine runs inside that process and needs no server.

The FastAPI service is optional and only needed for the Jira webhook and
external integrations. It ships as a separate extra and is started on its own:

    pip install -e ".[webhook]" -c .github/constraints/ci-linux-py311.txt
    uvicorn defect_risk_analyzer.api:app --port 8000
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

from defect_risk_analyzer import __version__, config


def _parse_arguments() -> None:
    """Handle the command line. `--version`, `--help` and a mistake all end here.

    `dra` takes no other argument: the port and the rest are settings.
    """
    parser = argparse.ArgumentParser(
        prog="dra",
        description="Defect Risk Analyzer: opens the dashboard in your browser.",
        epilog="Settings are on the dashboard's Settings page and in the .env file; "
        "STREAMLIT_PORT there changes the port. Stop the program with Ctrl+C.",
        allow_abbrev=False,
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.parse_args()


def _address_flag() -> list[str]:
    """`--server.address=127.0.0.1`, unless the user has already chosen an address.

    Streamlit listens on every network interface by default. The dashboard has
    no login and its Settings page hands the stored keys to the browser, so the
    default here is this machine only.

    The flag cannot be passed unconditionally: a flag beats both the
    environment variable and config.toml, so it would undo a deliberate choice.
    Streamlit's own reader answers for the config files; it does not look at
    the environment variable, which only `streamlit run` reads. An empty value
    is not a choice, and Streamlit ignores an empty variable too.
    """
    # Imported here: it costs over a second, and `main` is the only caller.
    from streamlit import config as streamlit_config

    if os.environ.get("STREAMLIT_SERVER_ADDRESS") or streamlit_config.get_option(
        "server.address"
    ):
        return []
    return ["--server.address=127.0.0.1"]


def main() -> int:
    """Launch the Streamlit dashboard and return its exit code."""
    # Before init(): asking for the version must not create the data folder.
    _parse_arguments()

    # Needed for STREAMLIT_PORT, and for a STREAMLIT_SERVER_ADDRESS written in
    # .env; the dashboard process runs init() again itself, and gives the warning.
    config.init(warn_about_cwd=False)

    dashboard = Path(__file__).resolve().parent / "ui" / "app.py"

    return subprocess.call(
        [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            str(dashboard),
            "--server.port",
            str(config.STREAMLIT_PORT),
            # Streamlit looks for .streamlit/config.toml under the process
            # working directory, not next to the script. `dra` is installable
            # with pipx and runs from wherever the user happens to be, so the
            # repo's config.toml is usually not found — and a missed config
            # file is silent. Without this flag the built-in pages/ navigation
            # appears above the one render_nav() draws, and the user gets two.
            "--client.showSidebarNavigation=false",
            # On a machine that never ran Streamlit, `streamlit run` first asks
            # for an e-mail address and waits: `dra` looked frozen until Enter
            # was pressed. This only drops the question; the browser still opens.
            "--server.showEmailPrompt=false",
            *_address_flag(),
        ]
    )


if __name__ == "__main__":
    raise SystemExit(main())
