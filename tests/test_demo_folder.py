"""The demo/ folder: what Streamlit Community Cloud installs and starts.

It holds no page of its own, only the names of the dashboard's. Without DRA_DEMO
it refuses to open, because the ordinary dashboard would show strangers its setup
wizard and ask for their keys. The switch itself: test_demo_mode.py.
"""

import tomllib
from pathlib import Path

import pytest
import test_demo_mode as mode

REPO = Path(__file__).resolve().parents[1]
DEMO_DIR = REPO / "demo"

demo = mode.demo


@pytest.fixture(autouse=True)
def _entry_folder_on_the_path(monkeypatch):
    """`streamlit run` puts the entry script's folder there; AppTest does not."""
    monkeypatch.syspath_prepend(str(DEMO_DIR))


def test_the_folder_has_every_page_but_settings():
    real = {p.name for p in (mode.UI / "pages").glob("*.py")} - {"__init__.py"}

    assert {p.name for p in (DEMO_DIR / "pages").glob("*.py")} == real - {"ayarlar.py"}


def test_cloud_installs_no_llm_library_and_no_version_of_its_own():
    lines = [
        line.strip()
        for line in (DEMO_DIR / "requirements.txt").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    ]

    limits = [line.split(maxsplit=1)[1] for line in lines if line.startswith("-c")]
    packages = [line for line in lines if not line.startswith("-c")]
    assert [(DEMO_DIR / path).resolve() for path in limits] == [
        REPO / "requirements.txt",
        REPO / ".github" / "constraints" / "ci-linux-py311.txt",
    ]
    pinned = {
        line.split("==")[0]
        for line in (REPO / "requirements.txt").read_text(encoding="utf-8").splitlines()
        if "==" in line and not line.startswith("#")
    }
    assert set(packages) == pinned - {"groq", "openai", "chromadb", "tokenizers"}


def test_only_the_demo_listens_on_the_network():
    def address(folder: Path) -> str:
        text = (folder / ".streamlit" / "config.toml").read_text(encoding="utf-8")
        return tomllib.loads(text)["server"]["address"]

    assert address(DEMO_DIR) == "0.0.0.0"
    assert address(REPO) == "127.0.0.1"
    # Streamlit also reads a config next to the entry script, and it would win.
    assert not (mode.UI / ".streamlit").exists()


@pytest.mark.slow
@pytest.mark.parametrize("script", mode.PAGES)
def test_a_page_is_the_dashboards_own_in_demo_mode(demo, script):
    mode.assert_a_demo_page(mode._open(script, DEMO_DIR))


@pytest.mark.slow
@pytest.mark.parametrize("script", mode.PAGES)
def test_the_demo_folder_refuses_without_the_switch(script):
    at = mode._open(script, DEMO_DIR)

    assert not at.exception
    assert len(at.error) == 1 and "DRA_DEMO" in at.error[0].value
    assert not (at.title or at.button or at.text_input or at.radio)
