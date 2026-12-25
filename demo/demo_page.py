"""Runs one of the dashboard's own pages as a page of the public demo.

This folder is what Streamlit Community Cloud starts: `demo/app.py`, with the
packages in `demo/requirements.txt`. Cloud installs that file and nothing else,
so the program itself is found through its source folder, added here.

The pages in `demo/pages/` have the names of the real ones, because the
dashboard's links use them. There is no Settings page here at all.
"""

import sys
from pathlib import Path

import streamlit as st

_SOURCE = Path(__file__).resolve().parents[1] / "src"


def show(page: str) -> None:
    """Execute `page`, a path under the dashboard's `ui/` folder.

    Refuses without DRA_DEMO: the ordinary dashboard would open its setup wizard
    here and ask strangers for their keys.
    """
    if str(_SOURCE) not in sys.path:
        sys.path.insert(0, str(_SOURCE))

    from defect_risk_analyzer import config

    if not config.DEMO:
        st.error(
            "This file only runs the public demo. Set the environment variable "
            'DRA_DEMO to "1" and restart. To use the program itself, run `dra`.'
        )
        st.stop()

    script = _SOURCE / "defect_risk_analyzer" / "ui" / page
    # Not runpy: it swaps an entry of sys.modules while it runs, and Streamlit
    # runs every visitor's script as a thread of one process.
    code = compile(script.read_text(encoding="utf-8"), str(script), "exec")
    exec(code, {"__name__": "__main__", "__file__": str(script)})
