"""The public demo's switch, DRA_DEMO=1.

It lets strangers open the dashboard, so nothing of the owner's may be reached
(keys, `.env`, the credential store, the data folder) and nothing a visitor does
may be kept. The folder Streamlit Cloud starts has its own file,
test_demo_folder.py.

What the dashboard does with the switch off is the business of every other test
file here. What a real browser and a real Cloud-like install showed is in
docs/KNOWN-DEBT.md, "Faz 7b-2".
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from defect_risk_analyzer import config, jira_client, llm_provider
from defect_risk_analyzer.adapters import demo_index, secrets
from defect_risk_analyzer.adapters.results_repository import ResultsRepository
from defect_risk_analyzer.ui import i18n
from defect_risk_analyzer.ui.shell import INSTALL_URL

REPO = Path(__file__).resolve().parents[1]
EN = i18n.catalog("en")
#: Streamlit takes the leading emoji for the box's icon.
NOTE = EN["demo.note"].removeprefix("🎭 ")

#: Real-looking settings, put both in the environment and in `.env`.
CREDENTIALS = {
    "GROQ_API_KEY": "trap-groq",
    "OPENAI_API_KEY": "trap-openai",
    "JIRA_URL": "https://trap.invalid",
    "JIRA_EMAIL": "trap@example.com",
    "JIRA_API_TOKEN": "trap-token",
    "JIRA_PROJECT_KEY": "TRAP",
    "API_KEY": "trap-api-key",
}

#: Every module global a demo start assigns; monkeypatch puts them all back.
ASSIGNED = (*CREDENTIALS, "USE_MOCK_DATA", "LANGUAGE", "STREAMLIT_PORT", "_initialized")


@pytest.fixture
def demo(monkeypatch, tmp_path):
    """The demo as it starts on a machine full of the owner's things."""
    import streamlit as st

    for name in ASSIGNED:
        monkeypatch.setattr(config, name, getattr(config, name))
    for name, value in CREDENTIALS.items():
        monkeypatch.setenv(name, value)

    data = tmp_path / "data"
    data.mkdir()
    env_file = tmp_path / ".env"
    env_file.write_text(
        "".join(f"{k}={v}-file\n" for k, v in CREDENTIALS.items())
        + "USE_MOCK_DATA=False\nDRA_LANGUAGE=tr\n",
        encoding="utf-8",
    )
    (data / "anon_map.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(config, "ENV_FILE", env_file)
    monkeypatch.setattr(config, "DATA_DIR", data)
    monkeypatch.setattr(config, "ANON_MAP_FILE", data / "anon_map.json")

    def reached(*args, **kwargs):
        raise AssertionError("the demo reached for something it must not read")

    monkeypatch.setattr(config, "load_dotenv", reached)
    monkeypatch.setattr(secrets, "resolve_store", reached)
    monkeypatch.setattr(config, "_secret_store_resolved", False)
    monkeypatch.setattr(jira_client.requests, "request", reached)
    monkeypatch.setattr(jira_client.requests, "get", reached)
    monkeypatch.setattr(jira_client.requests, "post", reached)

    monkeypatch.setattr(config, "DEMO", True)
    monkeypatch.setattr(config, "_initialized", False)
    language = i18n.get_language()
    st.cache_resource.clear()
    yield tmp_path
    st.cache_resource.clear()
    i18n.set_language(language)


def _files(folder: Path) -> dict[str, bytes]:
    return {
        str(p.relative_to(folder)): p.read_bytes() for p in folder.rglob("*") if p.is_file()
    }


# ---------------------------------------------------------------------------
# The switch
# ---------------------------------------------------------------------------

PROBE = """
import json
from defect_risk_analyzer import config
from defect_risk_analyzer.ui import service
print(json.dumps([config.DEMO, str(config.BASE_DIR), service._LOADING]))
"""


def _start(value: str | None, base_dir: Path) -> list:
    """A fresh process: the switch is read once, when config is imported."""
    env = {**os.environ, "PYTHONPATH": str(REPO / "src"), "DRA_BASE_DIR": str(base_dir)}
    env.pop("DRA_DEMO", None)
    if value is not None:
        env["DRA_DEMO"] = value
    out = subprocess.run(
        [sys.executable, "-c", PROBE], env=env, capture_output=True, text=True, check=True
    )
    return json.loads(out.stdout.splitlines()[-1])


@pytest.mark.parametrize("value", ["1", " True ", "yes"])
def test_the_switch_leaves_the_real_folder_behind(value, tmp_path):
    on, base_dir, loading = _start(value, tmp_path)

    assert on is True
    assert Path(base_dir) != tmp_path and not Path(base_dir).exists()
    assert loading == EN["service.loading"]


@pytest.mark.parametrize("value", [None, "", "0", "false", "on"])
def test_anything_else_is_the_ordinary_program(value, tmp_path):
    on, base_dir, loading = _start(value, tmp_path)

    assert on is False
    assert Path(base_dir) == tmp_path.resolve()
    assert loading == "Analiz servisi hazırlanıyor..."


# ---------------------------------------------------------------------------
# Nothing of the owner's is read
# ---------------------------------------------------------------------------


def test_no_credential_is_taken_from_anywhere(demo):
    config.init()

    assert {name: getattr(config, name) for name in CREDENTIALS} == dict.fromkeys(CREDENTIALS, "")
    assert config.USE_MOCK_DATA is True
    assert config.LANGUAGE == "en"
    assert not config.is_llm_configured() and not config.is_jira_configured()
    assert not config.is_first_run()
    assert config.secret_store()[0] is None


@pytest.mark.parametrize("provider", ["groq", "openai"])
def test_no_llm_provider_can_be_made_even_with_a_key(demo, provider):
    config.init()

    with pytest.raises(llm_provider.LLMError, match="demo"):
        llm_provider.create_llm_provider(provider, api_key="trap-key")


def test_a_refresh_loads_the_sample_and_asks_no_jira(demo):
    config.init()

    bugs, truncated = jira_client.refresh_data()

    assert [b["key"] for b in bugs] == [
        b["key"] for b in json.loads(config.SAMPLE_BUGS_EN_FILE.read_text(encoding="utf-8"))
    ]
    assert truncated is False


# ---------------------------------------------------------------------------
# Nothing is written
# ---------------------------------------------------------------------------


def test_a_start_changes_no_file_and_makes_no_folder(demo, monkeypatch):
    before = _files(demo)
    config.init()
    assert _files(demo) == before

    monkeypatch.setattr(config, "DATA_DIR", demo / "not-there")
    monkeypatch.setattr(config, "_initialized", False)
    config.init()
    assert not (demo / "not-there").exists()


def test_settings_and_language_are_not_saved(demo):
    config.init()
    before = _files(demo)

    with pytest.raises(OSError):
        config.save_settings({"JIRA_URL": "https://typed.invalid", "GROQ_API_KEY": "typed"})
    assert config.persist_language("tr") is False

    assert _files(demo) == before


def test_results_are_not_saved(demo):
    config.init()
    before = _files(demo)
    repository = ResultsRepository(
        results_file=demo / "data" / "analysis_results.json",
        webhook_results_file=demo / "data" / "webhook_results.json",
        defect_density_file=demo / "data" / "defect_density.json",
    )

    assert repository.upsert_result({"bug_key": "AP-101"}) is False
    assert repository.append_webhook_result({"bug_key": "AP-101"}) is False
    assert repository.save_defect_density({"Payment": {}}) is False
    assert _files(demo) == before


# ---------------------------------------------------------------------------
# The stored distances
# ---------------------------------------------------------------------------


def test_the_stored_distances_belong_to_todays_sample_bugs():
    """Red after a change to the English sample: run the tool again."""
    sys.path.insert(0, str(REPO / "tests" / "tools"))
    try:
        import demo_neighbours
    finally:
        sys.path.pop(0)
    stored = json.loads(demo_index.NEIGHBOURS_FILE.read_text(encoding="utf-8"))

    bugs = demo_neighbours.demo_bugs()

    assert stored["bugs_sha256"] == demo_neighbours.fingerprint(bugs)
    assert set(stored["neighbours"]) == {bug["key"] for bug in bugs}


def test_a_query_answers_the_nearest_bugs_of_the_same_module():
    bugs = json.loads(config.SAMPLE_BUGS_EN_FILE.read_text(encoding="utf-8"))
    index = demo_index.DemoIndex()
    assert index.collection.count() == 0

    assert index.upsert_bugs(bugs) == index.collection.count() == len(bugs)
    bug = bugs[0]
    found = index.collection.query(
        query_texts=[f"{bug['summary']} {bug['description']}"], n_results=3,
        where={"component": bug["component"]}, include=["metadatas", "distances"],
    )

    keys = [m["key"] for m in found["metadatas"][0]]
    assert keys[0] == bug["key"] and len(keys) == 3
    assert {m["component"] for m in found["metadatas"][0]} == {bug["component"]}
    assert found["distances"][0] == sorted(found["distances"][0])


# ---------------------------------------------------------------------------
# The pages
# ---------------------------------------------------------------------------

PAGES = ["app.py", "pages/buglar.py", "pages/analiz.py"]
UI = REPO / "src" / "defect_risk_analyzer" / "ui"


def _open(script: str = "app.py", folder: Path = UI, **state) -> AppTest:
    """One visitor's first look at a page of the app in `folder`."""
    at = AppTest.from_file(str(folder / "app.py"), default_timeout=120)
    for key, value in state.items():
        at.session_state[key] = value
    if script != "app.py":
        at.switch_page(script)
    return at.run()


def _links(at: AppTest) -> list[str]:
    return [e.proto.label for e in at.sidebar if e.type == "page_link"]


def assert_a_demo_page(at: AppTest) -> None:
    """The note is there once; the settings and everything that sets are not."""
    assert not at.exception and not at.error
    assert [i.value for i in at.info].count(NOTE) == 1
    assert _links(at) == [EN["nav.overview"], EN["nav.bugs"], EN["nav.analysis"]]
    # No sync button, no language picker, no connection state.
    assert not at.sidebar.button and not at.sidebar.selectbox and not at.sidebar.metric


@pytest.mark.slow
@pytest.mark.parametrize("script", PAGES)
def test_a_page_says_it_is_a_demo_and_offers_nothing_to_set(demo, script):
    before = _files(demo)

    assert_a_demo_page(_open(script))

    assert _files(demo) == before


@pytest.mark.slow
def test_the_settings_page_does_not_open(demo):
    at = _open("pages/ayarlar.py")

    assert not at.exception
    assert [w.value for w in at.warning] == [EN["demo.no_settings"]]
    assert not (at.text_input or at.button or at.selectbox or at.toggle or at.subheader)


@pytest.mark.slow
def test_the_analysis_page_explains_and_links_to_the_install(demo):
    at = _open("pages/analiz.py")

    assert EN["demo.no_llm"].format(url=INSTALL_URL) in [i.value for i in at.info]
    assert not (at.tabs or at.button or at.text_input)


@pytest.mark.slow
def test_the_bugs_page_shows_the_patterns_without_chromadb(demo, monkeypatch):
    """Streamlit Cloud does not install it; here it is, so a use would not show."""
    from defect_risk_analyzer.services import analysis_service

    monkeypatch.setattr(analysis_service, "VectorStore", None)
    at = _open("pages/buglar.py")

    assert len(at.expander) == 6


@pytest.mark.slow
def test_what_a_visitor_types_is_neither_logged_nor_saved(demo, caplog):
    before = _files(demo)
    at = _open("pages/buglar.py")
    with caplog.at_level("DEBUG"):
        for box in at.text_input:
            box.input("visitor-text-7391")
        at.button[0].click().run()

    assert "visitor-text-7391" in "".join(e.value for e in at.error)  # it was used
    assert "visitor-text-7391" not in caplog.text
    assert _files(demo) == before


@pytest.mark.slow
def test_two_visitors_cannot_change_each_others_language(demo):
    """The active language is one global for the process (docs/KNOWN-DEBT.md)."""
    first = _open()
    second = _open(dra_lang="tr")
    first.run()

    for at in (first, second):
        assert EN["nav.overview"] in [title.value for title in at.title]
        assert _links(at)[0] == EN["nav.overview"]
    assert i18n.get_language() == "en"
