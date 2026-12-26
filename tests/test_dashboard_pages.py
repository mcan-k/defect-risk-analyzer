"""
Headless walk of the four dashboard pages.

Uses Streamlit's own AppTest harness: it executes the real page scripts and
collects any exception the app raised instead of rendering a traceback in a
browser. No server, no HTTP, no port, no API key.

Also fails a page if st.error() surfaced, or if any text claims the backend is
unreachable — that is how the pre-Faz-2 HTTP layer reported "API down", and
those strings must never reappear now that the dashboard calls the service
directly.

Beyond "it did not raise", CONTENT pins the sections each page renders. Faz 5B
folded seven pages into four, and a merge can drop a heading or a filter
without raising anything at all — the walk alone would stay green. Verified by
mutation: deleting one st.subheader fails only the content test.

WHY pages/ AND NOT st.navigation: streamlit 1.41.1's AppTest says so itself
(streamlit/testing/v1/app_test.py:129) — it is not compatible with st.navigation
and st.Page. The reason is structural: st.Page hashes its URL path while
AppTest.switch_page hashes an absolute file path, so under st.navigation AppTest
can only ever render the default page. With the pages/ directory,
at.switch_page("pages/x.py") runs that script and three of the four pages stay
reachable from a test.

Two things the original script depended on that a CI checkout does not have,
both fixed by the fixture below:

  * It assumed a populated .env so the setup wizard would not appear. That made
    the assertion depend on the developer's personal configuration. Here the
    sandbox .env is generated, so the check means the same thing everywhere.

  * USE_MOCK_DATA does NOT disable ChromaDB — it is read only by jira_client
    and merely selects the data source. VectorStore still writes to disk. The
    fixture replaces it outright, so chromadb is never even imported.
"""

import ast
import json
import os
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from defect_risk_analyzer import config
from defect_risk_analyzer.adapters.results_repository import ResultsRepository
from defect_risk_analyzer.adapters.secrets import _USERNAME, SecretReadError, _service
from defect_risk_analyzer.llm_provider import LLMKeyError, LLMModelError
from defect_risk_analyzer.services import analysis_service as analysis_service_module
from defect_risk_analyzer.ui import shell

pytestmark = pytest.mark.slow

# Resolved from the installed package rather than a path relative to this file,
# so the walk follows whichever copy of the package the tests import.
APP = str(Path(config.__file__).resolve().parent / "ui" / "app.py")

# Paths as AppTest.switch_page wants them: relative to the entry script.
SCRIPTS = ["app.py", "pages/buglar.py", "pages/analiz.py", "pages/ayarlar.py"]

TITLES = {
    "app.py": "📊 Genel Bakış",
    "pages/buglar.py": "🐛 Buglar",
    "pages/analiz.py": "⚡ Analiz",
    "pages/ayarlar.py": "⚙️ Ayarlar",
}

# The merge contract. Each label here was a page title before Faz 5B, so this
# list is also the record of which old page ended up where. Ayarlar absorbed
# nothing and therefore has no tabs.
TABS = {
    "app.py": ["📊 Risk Dashboard", "🎯 Kör Nokta Tespiti"],
    "pages/buglar.py": ["🐛 Bug Listesi", "🔗 Pattern Tespiti"],
    "pages/analiz.py": ["🔍 Tekli Analiz", "📦 Toplu Analiz", "🔔 Webhook Sonuçları"],
    "pages/ayarlar.py": [],
}

# What each page renders, measured against the running app rather than read off
# the source. Membership, not equality: the sidebar contributes its own metrics
# and buttons to these lists, and a page is free to grow — what must not happen
# is a section quietly disappearing.
#
# Deliberately excluded: anything carrying a day count. The blind spot findings
# render "155 gündür 'Open' durumunda", and that number grows with the wall
# clock, so pinning it would fail on a future Tuesday for no reason.
#
# The blind spot headings do depend on the sample bugs staying stale and
# unanalyzed. That only becomes more true as time passes — days_open grows, the
# 14-day threshold stays put, and the sandbox has no analysis results at all.
CONTENT: dict[str, dict[str, tuple[str, ...]]] = {
    "app.py": {
        "subheader": (
            # Risk Dashboard
            "Modül Risk Haritası",
            "Bug Dağılımı (Modül Bazında)",
            "Modül Risk Sıralaması",
            "📈 Bug Trend Analizi",
            # Kör Nokta Tespiti
            "⚠️ Analiz Edilmemiş Riskli Modüller",
            "🚨 Sahipsiz Kritik Bug'lar",
            "🕐 Bayat Bug'lar (14+ gündür açık)",
            "📋 Önerilen Aksiyonlar",
        ),
        "metric": (
            "Toplam Bug",
            "Analiz Edilen",
            "🔴 Kritik Modül",
            "🟠 Yüksek Risk Modül",
            "Toplam Kör Nokta",
            "🔴 Kritik",
            "Sahipsiz Bug",
            "Bayat Bug",
        ),
    },
    "pages/buglar.py": {
        "multiselect": ("Öncelik Filtresi", "Durum Filtresi", "Modül Filtresi"),
        "text_input": ("🔍 Ara (bug key veya özet)",),
        "caption": (
            "Benzer bug'ları otomatik gruplar ve olası ortak nedenleri tespit eder. "
            "Yalnız aynı modüldeki bug'lar karşılaştırılır.",
        ),
        # StubVectorStore.collection is None, so pattern detection renders its
        # no-data branch. That is the branch the merge must preserve.
        "info": (
            "Pattern tespit edilemedi. Yeterli bug verisi yüklendikten sonra bu sayfa "
            "otomatik dolar.",
        ),
    },
    "pages/analiz.py": {
        "subheader": ("Tekli Bug / Alan Analizi", "Toplu Bug Analizi", "Webhook Nasıl Kurulur?"),
        "radio": ("Analiz Türü",),
        "text_input": ("Bug Key",),
        "multiselect": ("Analiz edilecek bugları seçin",),
        "button": ("🚀 Analiz Et", "🚀 Toplu Analiz Başlat"),
        "info": ("Henüz webhook analiz sonucu yok.",),
    },
    "pages/ayarlar.py": {
        "subheader": (
            "🔗 Jira Bağlantısı",
            "🤖 LLM Sağlayıcı",
            "🛠️ Uygulama Ayarları",
            "🔒 Veri Anonimleştirme",
            "📋 Sistem Durumu",
            "🔑 API Key (webhook servisi için)",
        ),
        "text_input": ("Jira URL", "Jira E-posta", "Jira API Token", "Proje Key", "Groq API Key"),
        "selectbox": ("Sağlayıcı",),
        "toggle": ("Mock Data Modu (Jira olmadan demo)", "Veri Anonimleştirme"),
        "number_input": ("Günlük Maksimum LLM İstek Sayısı", "İstekler Arası Bekleme (saniye)"),
        "button": (
            "💾 Jira Ayarlarını Kaydet",
            "🧪 Jira Bağlantısını Test Et",
            "💾 LLM Ayarlarını Kaydet",
            "🧪 LLM Bağlantısını Test Et",
            "💾 Uygulama Ayarlarını Kaydet",
            "🔑 API Key Üret",
        ),
    },
}

# Elements whose visible text lives on `.label`; everything else uses `.value`.
_LABELLED = frozenset(
    {"metric", "multiselect", "text_input", "radio", "selectbox", "toggle",
     "number_input", "button", "tabs"}
)

# Substrings that mean the page still believes it needs a backend.
FORBIDDEN = (
    "API Bağlantısı Yok",
    "API sunucusuna bağlanılamıyor",
    "Backend çalışmıyor",
    "API Kapalı",
    "zaman aşımına uğradı",
)

# The credentials are dummies but deliberately COMPLETE. The Settings page
# renders st.error("Jira Eksik" / "LLM Eksik") for missing configuration, and
# this suite treats any st.error as a failure. Half-configuring here would mean
# relaxing that rule for one page; instead the fixture represents what it claims
# to — a fully configured install running in mock mode. Nothing reaches Jira:
# refresh_data() checks USE_MOCK_DATA before is_jira_configured(), so mock mode
# wins. Nothing reaches an LLM either; analysis is button-triggered and no test
# clicks it.
#
# DRA_LANGUAGE is pinned for the same reason the credentials are: every content
# assertion in this file is a Turkish string, and without this line those pins
# would quietly mean "whatever language the developer last picked".
CONFIGURED_ENV = (
    "DRA_LANGUAGE=tr\n"
    "USE_MOCK_DATA=True\n"
    "ANONYMIZE_DATA=False\n"
    "GROQ_SLEEP=0\n"
    "JIRA_URL=https://example.atlassian.net\n"
    "JIRA_EMAIL=tests@example.com\n"
    "JIRA_API_TOKEN=dummy-token-not-a-real-credential\n"
    "JIRA_PROJECT_KEY=TEST\n"
    "LLM_PROVIDER=groq\n"
    "GROQ_API_KEY=dummy-key-not-a-real-credential\n"
)

# Every key CONFIGURED_ENV sets that a first-run check looks at. load_dotenv
# only assigns what the file names, so a key left in os.environ survives an
# emptied .env and keeps is_first_run() False — which is how a wizard test can
# silently assert nothing at all.
_CONFIG_KEYS = (
    "JIRA_URL",
    "JIRA_EMAIL",
    "JIRA_API_TOKEN",
    "JIRA_PROJECT_KEY",
    "GROQ_API_KEY",
    "OPENAI_API_KEY",
    "LLM_PROVIDER",
    "USE_MOCK_DATA",
)


class StubVectorStore:
    """In-memory stand-in for the ChromaDB adapter.

    `collection` returns None deliberately: pattern_detector and
    blind_spot_detector both guard with `collection is None or
    collection.count() == 0` and degrade to an empty result, which is exactly
    the no-data path we want those pages to render.
    """

    def __init__(self, *args, **kwargs) -> None:
        self._bugs: list[dict] = []

    def upsert_bugs(self, bugs: list[dict]) -> int:
        self._bugs = list(bugs)
        return len(self._bugs)

    def query_similar(self, query: str, n_results: int = 5) -> list[dict]:
        return []

    def count(self) -> int:
        return len(self._bugs)

    def reset(self) -> None:
        self._bugs = []

    @property
    def collection(self):
        return None


@pytest.fixture(scope="module", autouse=True)
def dashboard_env(sandbox_dir):
    """Mock mode, sandboxed paths, and no ChromaDB.

    Module-scoped because it is shared by every page test; monkeypatch is
    function-scoped, so this uses a MonkeyPatch context manually.
    """
    from _pytest.monkeypatch import MonkeyPatch

    mp = MonkeyPatch()

    # Mock mode has to come from the .env file, not os.environ: config.reload()
    # calls load_dotenv(ENV_FILE, override=True), so the file wins over the
    # environment. ENV_FILE already points into the sandbox.
    config.ENV_FILE.write_text(CONFIGURED_ENV, encoding="utf-8")

    # Mock mode loads the demo bugs that ship with the package, both languages.
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)

    # Let bootstrap's config.init() actually run and read the file above.
    mp.setattr(config, "_initialized", False)

    # AnalysisService() resolves VectorStore from its own module namespace, so
    # patching the name there covers the no-argument construction in
    # ui.service.get_service().
    mp.setattr(analysis_service_module, "VectorStore", StubVectorStore)

    yield

    mp.undo()


@pytest.fixture(autouse=True)
def _clear_streamlit_caches():
    """get_service() is @st.cache_resource — cached per process, not per run.

    Without this the service built by the first test would be reused by every
    later one, holding whatever configuration was live at that moment.
    """
    import streamlit as st

    st.cache_resource.clear()
    st.cache_data.clear()


def _rewrite_env(text: str):
    """Swap .env for `text` and restore it, config globals included.

    Restoring the file is not enough on its own: config caches every setting in
    module globals, and init() is guarded by a flag that a plain restore leaves
    set. Without the reload on the way out, a wizard test would leave every
    later test looking at an unconfigured install.
    """
    saved_environ = {key: os.environ[key] for key in _CONFIG_KEYS if key in os.environ}
    saved_file = config.ENV_FILE.read_text(encoding="utf-8")

    for key in _CONFIG_KEYS:
        os.environ.pop(key, None)
    config.ENV_FILE.write_text(text, encoding="utf-8")
    config._initialized = False

    yield

    config.ENV_FILE.write_text(saved_file, encoding="utf-8")
    for key in _CONFIG_KEYS:
        os.environ.pop(key, None)
    os.environ.update(saved_environ)
    config._initialized = False
    config.reload()


@pytest.fixture
def unconfigured():
    """A fresh install: no Jira, no LLM key, no mock mode — so is_first_run()."""
    yield from _rewrite_env("")


@pytest.fixture
def restorable_env():
    """The configured install, with the .env restored afterwards.

    For tests that make the app WRITE to .env. The module fixture writes
    CONFIGURED_ENV once; without this, a test that changes a setting would
    leave every later test looking at that change.
    """
    yield from _rewrite_env(CONFIGURED_ENV)


@pytest.fixture
def without_llm():
    """Configured enough not to be a first run, but with no LLM key."""
    lines = [
        line
        for line in CONFIGURED_ENV.splitlines(keepends=True)
        if not line.startswith("GROQ_API_KEY=")
    ]
    yield from _rewrite_env("".join(lines))


def _problems(at: AppTest) -> list[str]:
    """Everything wrong with a rendered page, as human-readable strings."""
    found = [f"EXCEPTION: {exc.value}" for exc in at.exception]

    errors = [e.value for e in at.error]
    found += [f"st.error: {err}" for err in errors]

    body = " ".join(
        [e.value for e in at.markdown]
        + [e.value for e in at.info]
        + [e.value for e in at.warning]
        + errors
    )
    found += [f"backend-dependent text: {phrase!r}" for phrase in FORBIDDEN if phrase in body]

    return found


def _open(script: str = "app.py") -> AppTest:
    """A fresh app showing `script`.

    app.py is the entry point, so it needs no switch; the other three are
    reached the only way AppTest supports, by running that file as the script.
    """
    at = AppTest.from_file(APP, default_timeout=120)
    if script != "app.py":
        at.switch_page(script)
    at.run()
    return at


def _rendered(at: AppTest, kind: str) -> list[str]:
    """Visible text of every `kind` element on the page, sidebar included."""
    attribute = "label" if kind in _LABELLED else "value"
    return [getattr(element, attribute) for element in getattr(at, kind)]


# ---------------------------------------------------------------------------
# The four pages
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("script", SCRIPTS)
def test_page_renders_without_errors(script: str):
    at = _open(script)

    assert not _problems(at), f"{script}: " + "; ".join(_problems(at))


@pytest.mark.parametrize("script", SCRIPTS)
def test_page_has_its_title(script: str):
    at = _open(script)

    assert TITLES[script] in _rendered(at, "title")


@pytest.mark.parametrize("script", SCRIPTS)
def test_page_has_exactly_the_tabs_the_merge_promised(script: str):
    """Equality here, unlike CONTENT: the tab list IS the merge contract.

    Every label was a page of its own before Faz 5B. An extra tab or a missing
    one means a page moved somewhere nobody decided on.
    """
    at = _open(script)

    assert _rendered(at, "tabs") == TABS[script]


@pytest.mark.parametrize("script", SCRIPTS)
def test_page_renders_all_of_its_sections(script: str):
    at = _open(script)

    missing = [
        f"{kind}={text!r}"
        for kind, expected in CONTENT[script].items()
        for text in expected
        if text not in _rendered(at, kind)
    ]

    assert not missing, f"{script} no longer renders: " + ", ".join(missing)


@pytest.mark.parametrize("script", SCRIPTS)
def test_dataframe_headers_are_configured_for_columns_that_exist(script: str):
    """A typo in column_config is silent, and worse than unlabelled.

    MEASURED, because the plan was unsure: streamlit 1.41.1 does not validate
    column_config against the DataFrame at all. A key naming no column raises
    nothing, warns nothing, and is serialised to the frontend as written — so
    the real column keeps its raw name as the header. Since Faz 5C renamed
    every DataFrame column to a stable English key, that failure now shows the
    user "risk_score" where "Risk Skoru" belongs, in neither language, and
    every other assertion in this file stays green.

    Probed with three dataframes (all keys right / one misspelled / all wrong):
    no exception in any case, and proto.columns carried the bad key verbatim.
    That probe is also what makes this check possible — the config arrives as
    JSON on the element, next to the frame it configures.
    """
    at = _open(script)

    stray = []
    for element in at.dataframe:
        configured = json.loads(element.proto.columns)
        columns = set(element.value.columns)
        stray += [
            f"{script}: column_config key {key!r} is not a column ({sorted(columns)})"
            for key in configured
            # "_index" is streamlit's own handle for the index, not a column.
            if not key.startswith("_") and key not in columns
        ]

    assert not stray, "; ".join(stray)


def test_sync_button_is_present_and_works():
    """The sync button used to be hidden behind a reachable-backend check."""
    at = _open()

    sync = [b for b in at.sidebar.button if "Senkronize" in b.label]
    assert sync, "sidebar sync button is missing"

    sync[0].click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]


def _sync(at: AppTest) -> None:
    [b for b in at.sidebar.button if b.label == _TR["sidebar.sync"]][0].click().run()


def _failed_page():
    from defect_risk_analyzer.jira_client import JiraFetchError

    raise JiraFetchError(2)


def _unwritable_bugs_file():
    raise PermissionError(13, "Permission denied")


@pytest.mark.parametrize(
    "fetch,message",
    [(_failed_page, "error.jira_fetch"), (_unwritable_bugs_file, "error.os")],
    ids=["jira-page-failed", "bugs-json-unwritable"],
)
def test_a_sync_that_fails_says_so_and_raises_nothing(fetch, message, monkeypatch):
    """6E-2 PR5, K1/K2 and K4: the sync used to report "✅ N bugs loaded!" over a
    partial, an emptied or an unsaved bugs.json. Now the user sees the failure,
    no traceback, and no success line."""
    from defect_risk_analyzer import jira_client

    at = _open()
    monkeypatch.setattr(jira_client, "refresh_data", fetch)
    _sync(at)

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert _on_screen(message) in [e.value for e in at.error]
    done = _TR["sidebar.sync.done"].removeprefix("✅ ").split("{count}")[1]
    assert not [s.value for s in at.success if s.value.endswith(done)]


def test_a_sync_cut_by_the_page_cap_warns_after_the_rerun(monkeypatch):
    """6E-2 PR5, K3: the bugs are loaded and the sidebar says only the first N
    came. The warning has to survive the sync's st.rerun(), which discards
    everything the sync run drew — so it is checked on the final tree."""
    from defect_risk_analyzer import jira_client

    fetched = []

    def capped():
        bugs = jira_client.load_bugs_from_file(config.sample_bugs_file())
        fetched.append(len(bugs))
        return jira_client.FetchResult(bugs, True)

    at = _open()
    monkeypatch.setattr(jira_client, "refresh_data", capped)
    _sync(at)

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert fetched and fetched[0] > 0
    # The icon is the catalog's own "⚠️ ": _on_screen() alone would not miss it.
    expected = ("⚠️", _on_screen("sidebar.sync.truncated"))
    assert expected in [(w.icon, w.value) for w in at.sidebar.warning]


def test_a_successful_sync_shows_its_success_line_after_the_rerun(monkeypatch):
    """6E-2 PR6 measured this red (KNOWN-DEBT, "6E-2 PR6 keşfinde belgelenen
    kusurlar"): shell.py drew "✅ N bug yüklendi!" and called st.rerun()
    straight after, so the final sidebar held only the two connection lines.
    6E-2 PR7 (K-E3's second step) carries the count across the rerun in
    session_state, the way PR5 carries the page-cap warning; this was the
    xfail(strict) test and is now an ordinary one.

    The line is recorded as DRAWN, so a red on the last assert means it was
    drawn and then lost — not that the success branch never ran."""
    from streamlit.delta_generator import DeltaGenerator

    from defect_risk_analyzer import jira_client

    fetched, drawn = [], []

    def full():
        bugs = jira_client.load_bugs_from_file(config.sample_bugs_file())
        fetched.append(len(bugs))
        return jira_client.FetchResult(bugs, False)

    original = DeltaGenerator.success

    def recording(self, body, *args, **kwargs):
        drawn.append(body)
        return original(self, body, *args, **kwargs)

    at = _open()
    monkeypatch.setattr(jira_client, "refresh_data", full)
    monkeypatch.setattr(DeltaGenerator, "success", recording)
    _sync(at)

    assert not at.exception, [f"{e.value}" for e in at.exception]
    line = _TR["sidebar.sync.done"].format(count=fetched[0])
    assert line in drawn, "the success branch did not run"
    assert line.removeprefix("✅ ") in [s.value for s in at.sidebar.success]


def _capped_sync(monkeypatch) -> tuple[AppTest, int]:
    """A sync cut short by the page cap; returns the app and the bug count."""
    from defect_risk_analyzer import jira_client

    fetched = []

    def capped():
        bugs = jira_client.load_bugs_from_file(config.sample_bugs_file())
        fetched.append(len(bugs))
        return jira_client.FetchResult(bugs, True)

    at = _open()
    monkeypatch.setattr(jira_client, "refresh_data", capped)
    _sync(at)
    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert fetched and fetched[0] > 0
    return at, fetched[0]


def test_a_sync_cut_by_the_page_cap_shows_both_lines_after_the_rerun(monkeypatch):
    """6E-2 PR7: a capped sync still loaded bugs, so it gets the success line
    AND the page-cap warning — both on the final tree, after the rerun."""
    at, count = _capped_sync(monkeypatch)

    done = _TR["sidebar.sync.done"].format(count=count).removeprefix("✅ ")
    truncated = _on_screen("sidebar.sync.truncated")
    assert done in [s.value for s in at.sidebar.success]
    assert truncated in [w.value for w in at.sidebar.warning]


def test_the_sync_lines_are_shown_once(monkeypatch):
    """6E-2 PR7: the two lines report one sync. The run after the one that
    shows them must not show them again."""
    at, count = _capped_sync(monkeypatch)
    at.run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    done = _TR["sidebar.sync.done"].format(count=count).removeprefix("✅ ")
    truncated = _on_screen("sidebar.sync.truncated")
    assert done not in [s.value for s in at.sidebar.success]
    assert truncated not in [w.value for w in at.sidebar.warning]


# ---------------------------------------------------------------------------
# Navigation
# ---------------------------------------------------------------------------


def test_nav_declares_all_four_pages():
    """The one guard st.page_link can have.

    AppTest parses st.page_link into an UnknownElement — there is no accessor
    for it, so no rendered-page assertion can tell whether the sidebar offers
    four links, three, or none. Deleting one would make a page unreachable
    while every other test in this file stayed green. Reading the source is
    coarse, but it is the only thing that closes that hole.

    What it still does not catch: a link moved inside a conditional branch, or
    render_nav() never being called at all. Recorded in docs/KNOWN-DEBT.md
    under "Sidebar navigasyonunu yalnız kaynak okuyan bir test koruyor", along
    with the condition for deleting this test — an AppTest accessor for
    st.page_link in a later Streamlit release.
    """
    tree = ast.parse(Path(shell.__file__).read_text(encoding="utf-8"))

    targets = [
        node.args[0].value
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "page_link"
        and node.args
        and isinstance(node.args[0], ast.Constant)
    ]

    assert targets == SCRIPTS

    entry_directory = Path(APP).parent
    for target in targets:
        assert (entry_directory / target).is_file(), f"nav points at a missing page: {target}"


def test_the_analysis_page_links_to_settings_when_no_llm_is_configured(without_llm):
    """Replaces the session_state["force_page"] router bypass.

    The old page set a session key and main() popped it before rendering the
    sidebar, so the radio kept reporting the page the user had left. st.switch_page
    is the native equivalent and needs no key at all.
    """
    at = _open("pages/analiz.py")

    assert any("LLM API Key yapılandırılmamış" in w.value for w in at.warning)

    button = [b for b in at.button if "Ayarlar Sayfasına Git" in b.label]
    assert button, "no link to the settings page"

    button[0].click().run()

    # Positive assertion on purpose. st.switch_page reruns inside this same
    # run(), and AppTest does not clear its message queue between the two, so
    # widgets from the pre-switch page survive at any delta path the new page
    # does not overwrite. What is reliable is that the new page's own elements
    # are there.
    assert "⚙️ Ayarlar" in _rendered(at, "title")


def test_the_webhook_tab_reads_without_an_llm(without_llm):
    """The old page-level LLM guard would have taken this down with it.

    page_live_analysis returned early when no LLM was configured. Applying that
    to the merged page would hide the webhook history too — and that history is
    readable with no LLM at all, so the guard covers only the two analysis tabs.
    """
    at = _open("pages/analiz.py")

    assert _rendered(at, "tabs") == TABS["pages/analiz.py"]
    assert "Henüz webhook analiz sonucu yok." in _rendered(at, "info")


@pytest.mark.parametrize("language", ["tr", "en"])
def test_the_webhook_recipe_names_a_sender_that_can_set_the_key(
    restorable_env, monkeypatch, language
):
    """Until 7b-3 it described Jira's own webhook screen, which cannot send a
    header (JRACLOUD-77079), and gave the first 8 characters of the key as the
    header's value. Followed to the letter, it could only end in a 401 or a 403."""
    for name, value in {
        "API_KEY": "abcdefgh-the-rest", "API_PORT": "9123", "DRA_LANGUAGE": language
    }.items():
        monkeypatch.setenv(name, value)
    config.ENV_FILE.write_text(
        CONFIGURED_ENV.replace("DRA_LANGUAGE=tr\n", f"DRA_LANGUAGE={language}\n")
        + "API_KEY=abcdefgh-the-rest\nAPI_PORT=9123\n",
        encoding="utf-8",
    )

    at = _open("pages/analiz.py")

    recipe = next(m for m in _rendered(at, "markdown") if "/webhook/jira" in m)
    for part in ("Automation", "Send web request", "`X-API-Key`", "POST",
                 "Work item data (Jira format)", "`.env`", "9123"):
        assert part in recipe, part
    assert "abcdefgh" not in recipe
    # Where a stored key is, in the names adapters/secrets.py gives it.
    assert f"keyring get {_service('API_KEY')} {_USERNAME}`" in recipe


# ---------------------------------------------------------------------------
# Language picker
# ---------------------------------------------------------------------------


def test_the_sidebar_offers_the_language_picker():
    """Every page draws it, because render_nav() is part of bootstrap()."""
    at = _open()

    pickers = [s for s in at.sidebar.selectbox if s.label == "Dil"]
    assert pickers, f"no language picker in the sidebar: {[s.label for s in at.sidebar.selectbox]}"
    # AppTest reports options as the strings the user actually sees, i.e. after
    # format_func. Endonyms on purpose: a language picker written in the
    # language you cannot read is the one control a lost user cannot use.
    assert pickers[0].options == ["Türkçe", "English"]
    assert pickers[0].value == "tr"


def test_the_wizard_offers_the_language_picker_without_shifting_the_mode_radio(unconfigured):
    """The wizard is the only screen a fresh install has, and it has no sidebar.

    The second assertion is the reason the picker is a selectbox: the wizard's
    mode picker is reached below as at.radio[0], and a radio-shaped language
    control would take that index and make those tests drive the wrong widget
    while still passing.
    """
    at = _open()

    assert any(s.label == "Dil" for s in at.selectbox)
    assert at.radio[0].label == "Mod seçin:"


def test_choosing_a_language_persists_it_to_env(restorable_env):
    """Live for this session, and still chosen after a restart.

    session_state alone would forget on the next browser session; .env alone
    would need a restart to take effect. The picker writes both, and this pins
    the half that outlives the process.
    """
    at = _open()

    picker = [s for s in at.sidebar.selectbox if s.label == "Dil"][0]
    picker.set_value("en").run()

    assert "DRA_LANGUAGE=en" in config.ENV_FILE.read_text(encoding="utf-8")
    assert not at.exception, [f"{e.value}" for e in at.exception]


def test_a_language_env_cannot_take_applies_now_and_says_it_was_not_saved(
    restorable_env, monkeypatch
):
    """6E-2 PR6: the picker writes .env from a widget callback, outside call(),
    so an unwritable .env used to surface as a raw exception. The choice now
    applies to this session, and the sidebar says it was not saved."""
    monkeypatch.setattr(config, "LANGUAGE", config.LANGUAGE)
    at = _open()
    before = config.ENV_FILE.read_bytes()

    def unwritable(lines):
        raise PermissionError(13, "Permission denied", str(config.ENV_FILE))

    monkeypatch.setattr(config, "_atomic_write_lines", unwritable)
    [s for s in at.sidebar.selectbox if s.label == "Dil"][0].set_value("en").run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    en = json.loads(
        (Path(config.__file__).resolve().parent / "ui" / "locales" / "en.json")
        .read_text(encoding="utf-8")
    )
    assert en["sidebar.language.not_saved"].removeprefix("⚠️ ") in [
        w.value for w in at.sidebar.warning
    ]
    assert config.LANGUAGE == "en", "the choice must still apply to this session"
    assert config.ENV_FILE.read_bytes() == before


class _Recorder:
    """A stand-in for st / st.sidebar that just keeps the selectbox kwargs.

    render_selector() touches nothing else on the container, so this needs no
    script run context — which is the only way to read the help text at all:
    AppTest's Selectbox wrapper exposes value/options/format_func and no help.
    """

    def __init__(self) -> None:
        self.kwargs: dict = {}

    def selectbox(self, label, **kwargs):
        self.kwargs = dict(kwargs, label=label)


@pytest.mark.parametrize(
    ("mock_mode", "expected", "forbidden"),
    [
        (True, "Senkronize", "Jira'dan geldiği"),
        (False, "Jira'dan geldiği", "Senkronize"),
    ],
)
def test_the_language_picker_tells_the_user_what_to_do_about_the_data(
    monkeypatch, mock_mode, expected, forbidden
):
    """The other half of the gap this fix closes.

    Making the sync work is not enough if nothing tells the user a sync is
    needed: the interface flips at once and the bug text does not, and the
    picker said nothing at all about that before.

    Mode-dependent because the honest sentence differs. Under mock data the
    demo set follows the next sync; against a real Jira the text comes from
    Jira and the language never touches it, so the mock sentence would be a
    promise the code cannot keep. Inverting the branch fails here.
    """
    from defect_risk_analyzer.ui import i18n, language

    # Every other test here gets Turkish from _open() -> bootstrap() ->
    # language.apply(). This one drives render_selector directly, so it would
    # otherwise inherit whatever language ran last — test_dashboard_language.py
    # leaves English behind, and these assertions are Turkish sentences.
    monkeypatch.setattr(i18n, "_active", "tr")
    monkeypatch.setattr(config, "USE_MOCK_DATA", mock_mode)
    recorder = _Recorder()

    language.render_selector(recorder)

    help_text = recorder.kwargs["help"]
    assert expected in help_text
    assert forbidden not in help_text
    # The button name is interpolated from sidebar.sync rather than copied, so
    # renaming the button cannot leave this sentence pointing at a dead label.
    assert "{action}" not in help_text


def test_choosing_a_language_makes_the_next_sync_load_the_matching_demo_set(restorable_env):
    """The live path Faz 5C promised and did not deliver.

    Nothing else walked it. test_sample_data_parity.py pins sample_bugs_file()
    by monkeypatching config.LANGUAGE, which steps straight over the edge that
    was missing: the picker wrote .env and left the module global on whatever
    the process booted with, so a sync after a switch reloaded the boot
    language. Not an EN-to-TR bug — the picker contributed nothing to the data
    choice in either direction, and switching TO the boot language only looked
    like it worked.

    Why AppTest and not a service-level call: the defect lives in the wiring
    between the widget callback and config, so a test that calls the config
    helper itself would stay green even if _persist() never called it. Driving
    the real selectbox is the only level that can fail for the right reason.

    The LLM sentinel is the other half of the contract. Routing the picker
    through ui.service.save_multiple_env would also fix the language and would
    drop the provider on every toggle; this is what keeps that from happening.
    """
    from defect_risk_analyzer.ui.service import get_service

    at = _open()

    service = get_service()
    llm = object()
    service._llm = llm

    picker = [s for s in at.sidebar.selectbox if s.label == "Dil"][0]
    picker.set_value("en").run()

    # The fix itself, then the setting that reads it.
    assert config.LANGUAGE == "en"
    assert config.sample_bugs_file() == config.SAMPLE_BUGS_EN_FILE

    # The button's own label is translated too, so by now it reads in English.
    sync = [b for b in at.sidebar.button if "Sync from Jira" in b.label]
    assert sync, f"no sync button in the sidebar: {[b.label for b in at.sidebar.button]}"
    sync[0].click().run()

    # The payoff: the bugs actually in memory are the English set, verbatim.
    expected = json.loads(config.SAMPLE_BUGS_EN_FILE.read_text(encoding="utf-8"))
    assert [b["summary"] for b in service.get_bugs()] == [b["summary"] for b in expected]

    assert service._llm is llm, "the language picker dropped the LLM provider"
    assert not at.exception, [f"{e.value}" for e in at.exception]


# ---------------------------------------------------------------------------
# First-run setup wizard
# ---------------------------------------------------------------------------


def test_setup_wizard_does_not_appear_when_configured():
    """A configured install must land on the app, not back in the wizard.

    If config.init() were missing, every setting would fall back to its default,
    is_first_run() would return True, and a configured user would be sent to the
    setup wizard. The sandbox .env is what makes this assertion independent of
    the developer's own configuration.
    """
    at = _open()

    titles = _rendered(at, "title")
    assert not any("İlk Kurulum" in t for t in titles), (
        f"setup wizard appeared despite a configured .env: {titles}"
    )


def test_the_wizard_appears_when_nothing_is_configured(unconfigured):
    """The path the old suite never walked.

    Its only wizard test asserted the wizard was absent. Nothing checked that
    it works when it does appear, so Faz 5B could have moved it broken.
    """
    at = _open()

    assert "🚀 Defect Risk Analyzer — İlk Kurulum" in _rendered(at, "title")
    assert "Adım 1: Çalışma Modu" in _rendered(at, "subheader")
    assert not at.exception, [f"{e.value}" for e in at.exception]


def test_the_wizard_leaves_the_sidebar_empty(unconfigured):
    """bootstrap() calls st.stop() before it draws anything in the sidebar.

    That ordering is the whole reason the built-in pages/ navigation is turned
    off and render_nav draws its own: a navigation rendered by the frontend
    could not be suppressed for one run, and the wizard would appear with a
    working page switcher beside it. If this fails, the wizard is escapable.
    """
    at = _open()

    # Block.__iter__ yields the block itself first, so a length of one means the
    # sidebar holds no elements at all.
    assert len(list(at.sidebar)) == 1, f"sidebar is not empty: {list(at.sidebar)}"


def test_the_wizard_gate_is_on_every_page(unconfigured):
    """The gate lives in bootstrap(), not in the entry script.

    Reaching a page directly by URL has to hit the wizard too, otherwise a
    fresh install has three unguarded doors.
    """
    at = _open("pages/ayarlar.py")

    assert "🚀 Defect Risk Analyzer — İlk Kurulum" in _rendered(at, "title")


def test_the_wizard_live_mode_asks_for_jira_and_an_llm_key(unconfigured):
    """Demo is the default, so steps 2 and 3 only exist on the other branch."""
    at = _open()

    mode = at.radio[0]
    mode.set_value("🔗 Canlı Mod (Gerçek Jira hesabımla kullanacağım)").run()

    assert "Sağlayıcı" in _rendered(at, "selectbox")
    for label in ("Jira URL", "Jira E-posta", "Jira API Token", "Proje Key"):
        assert label in _rendered(at, "text_input")


def test_the_wizard_demo_button_writes_mock_mode(unconfigured):
    """Proves the wizard does something, not merely that it renders.

    Asserted against the .env on disk rather than the element tree: the wizard
    ends with st.rerun(), and the tree that comes back is a merge of both runs.
    The file is unambiguous.
    """
    at = _open()

    demo = [b for b in at.button if "Demo Modunu Aktifleştir" in b.label]
    assert demo, f"demo button missing: {[b.label for b in at.button]}"

    demo[0].click().run()

    assert "USE_MOCK_DATA=True" in config.ENV_FILE.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Faz 6B — the legacy anon_map.json removal notice
# ---------------------------------------------------------------------------
# config.init() deletes a pre-6B data/anon_map.json, which held the
# anonymisation mapping in plain text. That is a silent deletion of a file the
# user never asked us to touch, so it is reported where a person will see it.
# The headless half is a logger.warning from config; this is the screen half.

def _notice() -> str:
    from defect_risk_analyzer.ui.i18n import t

    return t("shell.legacy_anon_map_removed")


def _boot_with_legacy_map(monkeypatch, *, present: bool):
    """Run bootstrap() for real with, or without, a leftover mapping file.

    THE FLAG CANNOT BE FAKED, and finding that out is what this helper records.
    Setting `config.LEGACY_ANON_MAP_REMOVED` before opening the app measures
    nothing: `bootstrap()` calls `config.init()`, which WRITES that flag, so the
    pre-seeded value is gone before the notice ever reads it (measured — True
    going in, False coming out). The flag is only ever authoritative as `init()`
    left it, which means the honest test is the whole chain: a file on disk, a
    purge that removes it, a flag, a notice.

    `_initialized` has to be reset because it is process-global and an earlier
    test in this module has already tripped it, and `init()` does the purge only
    on the first call.
    """
    config.ANON_MAP_FILE.parent.mkdir(parents=True, exist_ok=True)
    if present:
        config.ANON_MAP_FILE.write_text('{"forward": {}, "reverse": {}}', encoding="utf-8")
    elif config.ANON_MAP_FILE.exists():
        config.ANON_MAP_FILE.unlink()

    monkeypatch.setattr(config, "_initialized", False)
    return _open()


def test_the_removal_notice_is_shown_when_a_file_was_removed(monkeypatch):
    """The whole chain: leftover file -> purge -> flag -> notice on screen."""
    at = _boot_with_legacy_map(monkeypatch, present=True)

    assert not config.ANON_MAP_FILE.exists(), "the purge did not run"
    assert any(_notice() in w for w in _rendered(at, "warning")), (
        "the deletion happened and nothing on screen said so"
    )


def test_no_notice_when_nothing_was_removed(monkeypatch):
    """The other half, and the one a mutation kills.

    Dropping the flag check makes the notice unconditional: every user is told
    a file was deleted, including the overwhelming majority for whom none was.
    That reads as a bug in the product and teaches people to ignore the banner.
    """
    at = _boot_with_legacy_map(monkeypatch, present=False)

    assert not any(_notice() in w for w in _rendered(at, "warning"))


def test_the_notice_is_shown_once_per_session(monkeypatch):
    """Streamlit re-runs the script on every interaction.

    Without the session_state gate the banner returns on every click for the
    life of the process. config's flag cannot carry this: it is per process, and
    one process serves every browser session.
    """
    at = _boot_with_legacy_map(monkeypatch, present=True)
    assert any(_notice() in w for w in _rendered(at, "warning"))

    at.run()

    assert not any(_notice() in w for w in _rendered(at, "warning")), (
        "the notice came back on a rerun"
    )


# ---------------------------------------------------------------------------
# Faz 6B — no page may push a credential into the process environment
# ---------------------------------------------------------------------------

def _env_writes(tree: ast.AST) -> list[str]:
    """Every statement in `tree` that writes to the process environment."""
    found = []

    def is_environ(node: ast.AST) -> bool:
        # os.environ
        if isinstance(node, ast.Attribute) and node.attr == "environ":
            return isinstance(node.value, ast.Name) and node.value.id == "os"
        # `from os import environ`
        return isinstance(node, ast.Name) and node.id == "environ"

    for node in ast.walk(tree):
        if isinstance(node, ast.Assign | ast.AugAssign):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Subscript) and is_environ(target.value):
                    found.append(f"line {node.lineno}: assignment into os.environ")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr in {"update", "setdefault", "pop"} and is_environ(node.func.value):
                found.append(f"line {node.lineno}: os.environ.{node.func.attr}()")
            if node.func.attr in {"putenv", "unsetenv"} and isinstance(node.func.value, ast.Name):
                if node.func.value.id == "os":
                    found.append(f"line {node.lineno}: os.{node.func.attr}()")

    return found


def test_no_ui_module_writes_to_the_process_environment():
    """A source-level guard, because the failure it prevents is invisible on screen.

    The Settings page used to do this, and it was wrong twice over (Ö-B). It set
    `os.environ["GROQ_API_KEY"]` to the typed key before building a provider —
    which did nothing, because providers read `config.GROQ_API_KEY`, a module
    global only `reload()` writes and that branch never called it — and which
    left the credential in the process environment for as long as the process
    lived. A test that clicked the button would have shown neither half.

    `config.set_env_value` (since 6E-2 PR6 a one-key `set_env_values`) remains
    the single writer: it goes through the atomic
    `.env` path and updates `os.environ` as one deliberate step. The rule here is
    that the UI layer asks config, and never reaches around it.
    """
    ui_root = Path(config.__file__).resolve().parent / "ui"

    offenders = {}
    for path in sorted(ui_root.rglob("*.py")):
        writes = _env_writes(ast.parse(path.read_text(encoding="utf-8")))
        if writes:
            offenders[path.relative_to(ui_root).as_posix()] = writes

    assert not offenders, f"UI modules writing to os.environ: {offenders}"


# ---------------------------------------------------------------------------
# 6E-2 PR3 (K-E4) — every settings save goes through the call() boundary
# ---------------------------------------------------------------------------
# The five places that write .env through save_multiple_env used to call it
# directly, so a .env that could not be written (read-only, locked, disk full)
# reached the user as a raw Streamlit traceback. They now go through
# ui.service.call(), whose OSError branch shows a message instead. The guard
# below keeps a sixth site from slipping back to a direct call; the AppTest
# walks prove the message on the page, and that a successful save still ends
# the way it did (success message, rerun, the wizard's connection tests).

#: How many call(save_multiple_env, …) sites each file has. Pinned, so the
#: guard cannot pass by finding nothing — moving or adding a site is a
#: deliberate edit here.
SAVE_SITES = {"ui/pages/ayarlar.py": 3, "ui/setup_wizard.py": 2}

_TR = json.loads(
    (Path(config.__file__).resolve().parent / "ui" / "locales" / "tr.json").read_text(
        encoding="utf-8"
    )
)


def _is_named(node: ast.AST, name: str) -> bool:
    if isinstance(node, ast.Name):
        return node.id == name
    return isinstance(node, ast.Attribute) and node.attr == name


def _save_calls(tree: ast.AST) -> tuple[int, list[str]]:
    """(sites wrapped in call(), every other use of save_multiple_env).

    Only names count, not strings: the def, the imports and the docstrings
    that mention it are not uses. Any other reference — a direct call, an
    attribute call, an alias that could be called later — is an offender.
    """
    wrapped = 0
    allowed: set[int] = set()
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and _is_named(node.func, "call")
            and node.args
            and _is_named(node.args[0], "save_multiple_env")
        ):
            wrapped += 1
            allowed.add(id(node.args[0]))

    offenders = sorted(
        (node.lineno, f"line {node.lineno}: save_multiple_env used outside call()")
        for node in ast.walk(tree)
        if _is_named(node, "save_multiple_env") and id(node) not in allowed
    )
    return wrapped, [message for _, message in offenders]


def test_every_save_multiple_env_call_goes_through_call():
    package_root = Path(config.__file__).resolve().parent

    wrapped_by_file = {}
    offenders = {}
    for path in sorted(package_root.rglob("*.py")):
        wrapped, direct = _save_calls(ast.parse(path.read_text(encoding="utf-8")))
        relative = path.relative_to(package_root).as_posix()
        if wrapped:
            wrapped_by_file[relative] = wrapped
        if direct:
            offenders[relative] = direct

    assert not offenders, f"save_multiple_env reached around call(): {offenders}"
    assert wrapped_by_file == SAVE_SITES


def test_the_save_guard_flags_every_unwrapped_use():
    source = (
        "call(save_multiple_env, {'A': '1'})\n"
        "save_multiple_env({'B': '2'})\n"
        "service.save_multiple_env({'C': '3'})\n"
        "fn = save_multiple_env\n"
        "ui_service.call(ui_service.save_multiple_env, {'D': '4'})\n"
    )

    wrapped, offenders = _save_calls(ast.parse(source))

    assert wrapped == 2
    assert [o.split(":")[0] for o in offenders] == ["line 2", "line 3", "line 4"]


def _unwritable_env(lines):
    """Stands in for config._atomic_write_lines: every .env write goes through
    it, the per-key writer of PR3's time and the batch writer of PR6 alike."""
    raise PermissionError(13, "Permission denied", str(config.ENV_FILE))


def _on_screen(key: str) -> str:
    """A message as AppTest reports it: Streamlit moves a leading emoji to the
    element's icon, so the body comes back without the "⚠️ " the catalog has."""
    return _TR[key].removeprefix("⚠️ ")


def _record_success(monkeypatch, name: str = "success") -> list[str]:
    """Every st.success body (or st.`name`), passed through to the real call.

    Needed because a successful save ends in st.rerun(), and the tree AppTest
    returns after a rerun holds only the final run — measured: the wizard's
    "Kurulum tamamlandı" is not in at.success afterwards. Recording the call is
    the only way to see that the success branch ran.
    """
    import streamlit

    bodies: list[str] = []
    original = getattr(streamlit, name)

    def recording(body, *args, **kwargs):
        bodies.append(body)
        return original(body, *args, **kwargs)

    monkeypatch.setattr(streamlit, name, recording)
    return bodies


def _stub_connection_tests(monkeypatch) -> list[str]:
    """Replace the wizard's two connection tests; return the calls they get."""
    from defect_risk_analyzer import jira_client, llm_provider

    calls: list[str] = []

    class _Client:
        def __init__(self, *args, **kwargs):
            pass

        def test_connection(self):
            calls.append("jira")
            return True

    class _Llm:
        def test_connection(self):
            calls.append("llm")
            return True

    monkeypatch.setattr(jira_client, "JiraClient", _Client)
    monkeypatch.setattr(llm_provider, "create_llm_provider", lambda *a, **k: _Llm())
    return calls


def _button(at: AppTest, label: str):
    found = [b for b in at.button if b.label == label]
    assert found, f"button {label!r} missing: {[b.label for b in at.button]}"
    return found[0]


def _type(at: AppTest, label: str, value: str) -> None:
    found = [box for box in at.text_input if box.label == label]
    assert found, f"text input {label!r} missing: {[b.label for b in at.text_input]}"
    found[0].set_value(value)


def _fill_live_wizard(at: AppTest) -> None:
    at.radio[0].set_value(_TR["wizard.mode.live"]).run()
    _type(at, _TR["common.groq_api_key"], "dummy-key-not-a-real-credential")
    _type(at, _TR["common.jira_url"], "https://example.atlassian.net")
    _type(at, _TR["common.jira_email"], "tests@example.com")
    _type(at, _TR["common.jira_token"], "dummy-token-not-a-real-credential")
    _type(at, _TR["common.jira_project"], "TEST")


def _nothing(at: AppTest) -> None:
    pass


# (id, env fixture, script, prepare, save button key, success message key)
_SAVES = [
    ("settings-jira", "restorable_env", "pages/ayarlar.py", _nothing,
     "settings.jira.save", "settings.jira.saved"),
    ("settings-llm", "restorable_env", "pages/ayarlar.py", _nothing,
     "settings.llm.save", "settings.llm.saved"),
    ("settings-app", "restorable_env", "pages/ayarlar.py", _nothing,
     "settings.app.save", "settings.app.saved"),
    ("wizard-demo", "unconfigured", "app.py", _nothing,
     "wizard.demo.button", "wizard.demo.saved"),
    ("wizard-live", "unconfigured", "app.py", _fill_live_wizard,
     "wizard.save", "wizard.done"),
]


@pytest.mark.parametrize(
    "env_fixture,script,prepare,button,saved",
    [case[1:] for case in _SAVES],
    ids=[case[0] for case in _SAVES],
)
def test_a_save_that_cannot_write_env_shows_the_error_and_raises_nothing(
    env_fixture, script, prepare, button, saved, request, monkeypatch
):
    request.getfixturevalue(env_fixture)
    calls = _stub_connection_tests(monkeypatch)
    at = _open(script)
    prepare(at)
    before = config.ENV_FILE.read_bytes()

    monkeypatch.setattr(config, "_atomic_write_lines", _unwritable_env)
    successes = _record_success(monkeypatch)
    _button(at, _TR[button]).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert _on_screen("error.os") in [e.value for e in at.error]
    assert _TR[saved] not in successes
    assert config.ENV_FILE.read_bytes() == before
    # The wizard stops at the failed save: no connection tests behind it.
    assert _TR["wizard.testing"] not in [e.value for e in at.info]
    assert calls == []


# (id, save button key, success message key, edit, the .env line it must write)
_SETTINGS_EDITS = [
    ("jira", "settings.jira.save", "settings.jira.saved",
     lambda at: _type(at, _TR["common.jira_project"], "YENI"), "JIRA_PROJECT_KEY=YENI"),
    ("llm", "settings.llm.save", "settings.llm.saved",
     lambda at: _type(at, _TR["common.groq_api_key"], "dummy-new-key-not-a-real-credential"),
     "GROQ_API_KEY=dummy-new-key-not-a-real-credential"),
    ("app", "settings.app.save", "settings.app.saved",
     lambda at: [n for n in at.number_input if n.label == _TR["settings.max_daily"]][0]
     .set_value(77),
     "MAX_DAILY_REQUESTS=77"),
]


@pytest.mark.parametrize(
    "button,saved,edit,line",
    [case[1:] for case in _SETTINGS_EDITS],
    ids=[case[0] for case in _SETTINGS_EDITS],
)
def test_a_settings_save_still_writes_and_confirms(
    button, saved, edit, line, restorable_env, monkeypatch
):
    at = _open("pages/ayarlar.py")
    edit(at)
    successes = _record_success(monkeypatch)

    _button(at, _TR[button]).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert line in config.ENV_FILE.read_text(encoding="utf-8")
    assert _TR[saved] in successes
    assert _on_screen("error.os") not in [e.value for e in at.error]


def _click_settings_save(at: AppTest, case: str) -> None:
    """Press one of the Settings page's four save buttons, with an edit."""
    if case == "apikey":
        _api_key_button(at).click().run()
    else:
        _, button, _, edit, _ = next(c for c in _SETTINGS_EDITS if c[0] == case)
        edit(at)
        _button(at, _TR[button]).click().run()


def _settings_success_line(case: str) -> str:
    """The line a successful save of `case` should show, as AppTest reports it."""
    if case == "apikey":
        line = _TR["settings.apikey.saved"].format(key=config.API_KEY[:8])
    else:
        line = _TR[next(c for c in _SETTINGS_EDITS if c[0] == case)[2]]
    return line.removeprefix("✅ ")


@pytest.mark.parametrize("case", ["jira", "llm", "app", "apikey"])
def test_a_settings_save_shows_its_success_line_after_the_rerun(
    case, restorable_env, monkeypatch
):
    """6E-2 PR8 measured each of the Settings page's four success lines drawn,
    then `time.sleep(1)` and `st.rerun()`, and gone from the rerun's tree —
    the API key's restart warning with it. This test was xfail(strict) there.

    Fixed in 6E-2 PR9 the way PR7 fixed the sync line: which save succeeded is
    carried across the rerun in session_state and the line is drawn on the
    run after it, popped, so it is shown exactly once. The sleep is gone."""
    if case == "apikey":
        _isolate_api_key(monkeypatch)
    at = _open("pages/ayarlar.py")
    successes = _record_success(monkeypatch)

    _click_settings_save(at, case)
    line = _settings_success_line(case)
    restart = _on_screen("settings.apikey.restart")

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert [s.value for s in at.success].count(line) == 1, [s.value for s in at.success]
    if case == "apikey":
        assert [w.value for w in at.warning].count(restart) == 1
        assert _on_screen("settings.apikey.not_saved") not in [w.value for w in at.warning]
    assert len([s for s in successes if s.removeprefix("✅ ") == line]) == 1, successes

    at.run()

    assert line not in [s.value for s in at.success], "shown again on the next run"
    assert restart not in [w.value for w in at.warning]


@pytest.mark.parametrize("case", ["jira", "llm", "app", "apikey"])
def test_a_failed_settings_save_shows_no_success_line_now_or_later(
    case, restorable_env, monkeypatch
):
    """A save that could not write `.env` reports the error and nothing else —
    on this run, and on the next one: a success line carried across a rerun
    is drawn by whichever run comes next, so a carry set on the failed path
    would surface on the user's next click."""
    if case == "apikey":
        _isolate_api_key(monkeypatch)
    at = _open("pages/ayarlar.py")
    monkeypatch.setattr(config, "_atomic_write_lines", _unwritable_env)
    successes = _record_success(monkeypatch)

    _click_settings_save(at, case)
    at.run()

    # The page draws other st.success lines (the status column); only the four
    # save lines are this test's business. The API key's is matched by its
    # prefix, since the key in it is new.
    save_lines = (
        _TR["settings.jira.saved"], _TR["settings.llm.saved"], _TR["settings.app.saved"],
    )
    key_prefix = _TR["settings.apikey.saved"].split("{key}")[0]
    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert not [s for s in successes if s in save_lines or s.startswith(key_prefix)], successes
    assert _on_screen("settings.apikey.restart") not in [w.value for w in at.warning]


def test_the_api_key_lines_follow_each_click(restorable_env, monkeypatch):
    """The API key button has two outcomes, each carried across its own rerun:
    "not saved" (6E-2 PR6, T2(a)) and the success line with the restart
    warning. A failed click followed by a successful one shows each click's
    own lines only — neither outcome leaks into the other's run."""
    _isolate_api_key(monkeypatch)
    at = _open("pages/ayarlar.py")
    not_saved = _on_screen("settings.apikey.not_saved")
    restart = _on_screen("settings.apikey.restart")
    saved_prefix = _TR["settings.apikey.saved"].split("{key}")[0].removeprefix("✅ ")

    with monkeypatch.context() as m:
        m.setattr(config, "_atomic_write_lines", _unwritable_env)
        _api_key_button(at).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert [w.value for w in at.warning].count(not_saved) == 1
    assert restart not in [w.value for w in at.warning]
    assert not [s.value for s in at.success if s.value.startswith(saved_prefix)]

    _api_key_button(at).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert not_saved not in [w.value for w in at.warning]
    assert [w.value for w in at.warning].count(restart) == 1
    assert [s.value for s in at.success].count(_settings_success_line("apikey")) == 1


def test_the_wizard_live_save_still_writes_and_tests_both_connections(unconfigured, monkeypatch):
    calls = _stub_connection_tests(monkeypatch)
    at = _open()
    _fill_live_wizard(at)
    successes = _record_success(monkeypatch)

    _button(at, _TR["wizard.save"]).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    env = config.ENV_FILE.read_text(encoding="utf-8")
    for line in ("LLM_PROVIDER=groq", "USE_MOCK_DATA=False", "JIRA_PROJECT_KEY=TEST"):
        assert line in env
    assert calls == ["jira", "llm"]
    assert _TR["wizard.done"] in successes


# ---------------------------------------------------------------------------
# 6E-2 PR6, T2(a) — the API key button, when .env will not take the key
# ---------------------------------------------------------------------------


def _api_key_button(at: AppTest):
    labels = (_TR["settings.apikey.create"], _TR["settings.apikey.rotate"])
    found = [b for b in at.button if b.label in labels]
    assert found, f"API key button missing: {[b.label for b in at.button]}"
    return found[0]


def _isolate_api_key(monkeypatch) -> None:
    """The button writes API_KEY to os.environ and config; undo both after."""
    monkeypatch.setenv("API_KEY", "")
    monkeypatch.setattr(config, "API_KEY", config.API_KEY)


def test_an_api_key_env_cannot_take_is_reported_after_the_rerun(restorable_env, monkeypatch):
    """The page used to say "✅ API key kaydedildi" for a key that lived in this
    process only. Now it says the key was not saved — on the run after the
    button's st.rerun(), the only place a message survives."""
    _isolate_api_key(monkeypatch)
    at = _open("pages/ayarlar.py")
    before = config.ENV_FILE.read_bytes()

    def unwritable(lines):
        raise PermissionError(13, "Permission denied", str(config.ENV_FILE))

    monkeypatch.setattr(config, "_atomic_write_lines", unwritable)
    successes = _record_success(monkeypatch)
    _api_key_button(at).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert _on_screen("settings.apikey.not_saved") in [w.value for w in at.warning]
    saved = _TR["settings.apikey.saved"].split("{key}")[0]
    assert not [s for s in successes if s.startswith(saved)]
    assert config.ENV_FILE.read_bytes() == before
    assert config.API_KEY, "the key must still work in this process"


def test_an_api_key_env_takes_is_still_confirmed(restorable_env, monkeypatch):
    _isolate_api_key(monkeypatch)
    at = _open("pages/ayarlar.py")
    successes = _record_success(monkeypatch)

    _api_key_button(at).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert f"API_KEY={config.API_KEY}" in config.ENV_FILE.read_text(encoding="utf-8")
    assert _TR["settings.apikey.saved"].format(key=config.API_KEY[:8]) in successes
    assert _on_screen("settings.apikey.not_saved") not in [w.value for w in at.warning]


# ---------------------------------------------------------------------------
# Faz 6B — the credential migration, and its notice sharing a boot with D4's
# ---------------------------------------------------------------------------

class _RecordingStore:
    """A credential store that accepts everything and remembers it."""

    def __init__(self):
        self.values = {}

    def get(self, name):
        return self.values.get(name)

    def set(self, name, value):
        self.values[name] = value
        return True

    def delete(self, name):
        self.values.pop(name, None)
        return True


def _boot_with_store(monkeypatch, store, *, legacy_map: bool = False):
    """bootstrap() with a credential store injected and `.env` restored after.

    The `.env` this module's fixture wrote carries two synthetic credentials, so
    a migration has something to move. It is restored afterwards because the
    file is module-scoped and every other test in here reads it.
    """
    saved_env = config.ENV_FILE.read_text(encoding="utf-8")

    config.ANON_MAP_FILE.parent.mkdir(parents=True, exist_ok=True)
    if legacy_map:
        config.ANON_MAP_FILE.write_text("{}", encoding="utf-8")
    elif config.ANON_MAP_FILE.exists():
        config.ANON_MAP_FILE.unlink()

    monkeypatch.setattr(config, "_secret_store", store)
    monkeypatch.setattr(config, "_secret_store_code", "store_active")
    monkeypatch.setattr(config, "_secret_store_params", {"backend": "fake.Backend"})
    monkeypatch.setattr(config, "_secret_store_resolved", True)
    monkeypatch.setattr(config, "_initialized", False)
    try:
        return _open()
    finally:
        config.ENV_FILE.write_text(saved_env, encoding="utf-8")
        config._initialized = False
        config.reload()


def test_the_migration_moves_credentials_and_says_so(monkeypatch):
    store = _RecordingStore()

    at = _boot_with_store(monkeypatch, store)

    assert store.get("JIRA_API_TOKEN") == "dummy-token-not-a-real-credential"
    assert store.get("GROQ_API_KEY") == "dummy-key-not-a-real-credential"
    assert any("JIRA_API_TOKEN" in m for m in _rendered(at, "success")), (
        "credentials moved and nothing on screen said so"
    )


def test_no_store_means_no_migration_and_no_notice(monkeypatch):
    """The Docker, CI and no-extra case. Silence is correct here.

    Scoped to the migration notice rather than "no success element at all": the
    sidebar status block renders its own `st.success` for a configured Jira and
    LLM, so a blanket assertion would fail for a reason that has nothing to do
    with migration.
    """
    at = _boot_with_store(monkeypatch, None)

    assert not any("JIRA_API_TOKEN" in m for m in _rendered(at, "success")), (
        "a migration notice appeared with no store to migrate into"
    )
    assert "dummy-token-not-a-real-credential" in config.ENV_FILE.read_text(
        encoding="utf-8"
    ), "the credential was removed with nowhere to put it"


def test_both_notices_survive_the_same_boot(monkeypatch):
    """The purge notice and the migration notice can fire on one startup.

    They are separate messages from separate steps, and the failure mode worth
    guarding is one silently replacing the other — `st.warning` and `st.success`
    do not queue behind each other, but the ordering in bootstrap() could easily
    put one after an `st.stop()` and nobody would notice.
    """
    store = _RecordingStore()

    at = _boot_with_store(monkeypatch, store, legacy_map=True)

    assert any(
        _notice() in w for w in _rendered(at, "warning")
    ), "the anon_map purge notice went missing when a migration ran too"
    assert any(
        "JIRA_API_TOKEN" in m for m in _rendered(at, "success")
    ), "the migration notice went missing when a purge ran too"


# ---------------------------------------------------------------------------
# The credential-layer caption is RENDERED, not passed through raw
# ---------------------------------------------------------------------------
# Faz 6B shipped an English sentence built inside adapters/secrets.py into a
# Turkish page, and every test passed: the adapter's tests pinned the sentence,
# and no test looked at what the page actually displayed. The mutation that
# feeds the raw code straight to the caption survived until this existed.

def test_the_credential_layer_caption_is_translated():
    """EXPECTED RED before the fix — the caption showed adapter English.

    Under the sandbox the keyring import is blocked, so the layer resolves to
    `no_keyring` and the page must render THAT code's Turkish sentence. Three
    assertions, because each catches a different way of getting it wrong:
    the code leaking through raw, the adapter's English leaking through, and
    the sentence simply not being there.
    """
    at = _open("pages/ayarlar.py")

    captions = _rendered(at, "caption")
    layer_line = [c for c in captions if "Kimlik bilgisi katmanı" in c]

    assert layer_line, f"no credential-layer caption rendered: {captions}"
    rendered = layer_line[0]

    assert "kurulu değil" in rendered, f"not the Turkish no_keyring sentence: {rendered!r}"
    assert "no_keyring" not in rendered, f"the raw code leaked to the page: {rendered!r}"
    assert "is not installed" not in rendered, (
        f"the adapter's English leaked to the page: {rendered!r}"
    )


# ---------------------------------------------------------------------------
# 6E-2 PR8, Y2 — the Settings page with credentials in the store
# ---------------------------------------------------------------------------
# After the migration the token and the LLM key live in the store and their
# `.env` lines are empty. Each credential field starts with the value in use
# (`value=config.JIRA_API_TOKEN`), so an empty field is one the user cleared —
# measured at 9757edf: both fields start equal to the stored values. That is
# what makes "empty means delete" safe, and the regression test below is what
# holds it: saving any section must leave the stored credentials alone.

_STORED_TOKEN = "dummy-stored-token-not-a-real-credential"
_STORED_GROQ = "dummy-stored-groq-not-a-real-credential"


class _StuckStore(_RecordingStore):
    """A store that will not delete anything."""

    def delete(self, name):
        return False


def _settings_with_store(monkeypatch, store) -> _RecordingStore:
    store.values.update({"JIRA_API_TOKEN": _STORED_TOKEN, "GROQ_API_KEY": _STORED_GROQ})
    monkeypatch.setattr(config, "_secret_store", store)
    monkeypatch.setattr(config, "_secret_store_code", "store_active")
    monkeypatch.setattr(config, "_secret_store_params", {"backend": "fake.Backend"})
    monkeypatch.setattr(config, "_secret_store_resolved", True)
    config.ENV_FILE.write_text(
        CONFIGURED_ENV.replace(
            "JIRA_API_TOKEN=dummy-token-not-a-real-credential\n", "JIRA_API_TOKEN=\n"
        ).replace("GROQ_API_KEY=dummy-key-not-a-real-credential\n", "GROQ_API_KEY=\n"),
        encoding="utf-8",
    )
    return store


def _field(at: AppTest, key: str) -> str:
    return [box for box in at.text_input if box.label == _TR[key]][0].value


@pytest.mark.parametrize(
    "button,saved,edit",
    [case[1:4] for case in _SETTINGS_EDITS if case[0] != "llm"]
    + [("settings.llm.save", "settings.llm.saved", _nothing)],
    ids=["jira", "app", "llm"],
)
def test_saving_a_section_leaves_the_stored_credentials_alone(
    button, saved, edit, restorable_env, monkeypatch
):
    """REGRESSION (6E-2 PR8, required by the brief): a cleared credential is
    now deleted from the store, so a save that sent "" for a field the user
    never touched would delete it. Green at 9757edf too — there was no delete
    path — and kept for the day a field stops starting with its value."""
    store = _settings_with_store(monkeypatch, _RecordingStore())
    at = _open("pages/ayarlar.py")
    edit(at)
    successes = _record_success(monkeypatch)

    _button(at, _TR[button]).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert _TR[saved] in successes, "the save did not run"
    assert store.values == {"JIRA_API_TOKEN": _STORED_TOKEN, "GROQ_API_KEY": _STORED_GROQ}


def test_clearing_a_stored_token_deletes_it(restorable_env, monkeypatch):
    """Measured at 9757edf: the token stayed in the store and in use, while the
    field showed empty for the rest of the session (Streamlit kept the typed
    ""), so the page looked as if it had worked."""
    store = _settings_with_store(monkeypatch, _RecordingStore())
    at = _open("pages/ayarlar.py")
    _type(at, _TR["common.jira_token"], "")
    successes = _record_success(monkeypatch)

    _button(at, _TR["settings.jira.save"]).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert _TR["settings.jira.saved"] in successes
    assert "JIRA_API_TOKEN" not in store.values, "the token is still in the store"
    assert store.values == {"GROQ_API_KEY": _STORED_GROQ}
    assert config.JIRA_API_TOKEN == ""
    assert _field(_open("pages/ayarlar.py"), "common.jira_token") == "", (
        "a fresh session shows the token again"
    )


def test_a_delete_the_store_refuses_is_reported_and_nothing_is_saved(
    restorable_env, monkeypatch
):
    store = _settings_with_store(monkeypatch, _StuckStore())
    at = _open("pages/ayarlar.py")
    before = config.ENV_FILE.read_bytes()
    _type(at, _TR["common.jira_token"], "")
    _type(at, _TR["common.jira_project"], "YENI")
    successes = _record_success(monkeypatch)

    _button(at, _TR["settings.jira.save"]).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert _on_screen("error.os") in [e.value for e in at.error]
    assert _TR["settings.jira.saved"] not in successes
    assert store.values["JIRA_API_TOKEN"] == _STORED_TOKEN
    assert config.ENV_FILE.read_bytes() == before


# ---------------------------------------------------------------------------
# 6E-2 PR9/PR10 — a store that cannot be read
# ---------------------------------------------------------------------------
# PR9 measured both faces at f639bc5 and documented them xfail(strict); PR10
# fixes them. The real adapter used to return None when the OS store raised,
# so reload() read the credential as empty and nothing on the page said why.
# Since PR10 it raises SecretReadError, reload() names the key in
# config.UNREADABLE_SECRETS, the field carries a warning that saving it empty
# deletes nothing, and the save leaves that credential out.


class _UnreadableStore(_RecordingStore):
    """get() raises SecretReadError — what KeyringStore does when the OS store
    fails — while `unreadable` is True, or for the keys in it when it is a set.
    The values stay where they are."""

    def __init__(self):
        super().__init__()
        self.unreadable: bool | set[str] = False

    def get(self, name):
        if self.unreadable is True or (self.unreadable and name in self.unreadable):
            raise SecretReadError(name)
        return super().get(name)


def _warning_under(at: AppTest, key: str) -> bool:
    """True when the element right after the `key` text field is the
    unreadable-store warning — under that field, not merely on the page."""
    # The credential fields are in forms, and a form is a container of its own:
    # every container is searched, "right after" stays within one.
    containers = [at.main]
    while containers:
        children = list(containers.pop().children.values())
        for index, element in enumerate(children):
            if getattr(element, "type", None) == "text_input" and element.label == _TR[key]:
                following = children[index + 1]
                return (
                    getattr(following, "type", None) == "warning"
                    and following.value == _on_screen("settings.secret_unreadable")
                )
        containers += [child for child in children if hasattr(child, "children")]
    raise AssertionError(f"no {key!r} field on the page")


def _unreadable_warnings(at: AppTest) -> int:
    return [w.value for w in at.warning].count(_on_screen("settings.secret_unreadable"))


def test_a_save_over_an_unreadable_token_does_what_the_page_says(
    restorable_env, monkeypatch
):
    """The store cannot be read; the user saves the Jira section with the token
    field as the page showed it — empty. Measured at f639bc5: "saved", no
    warning anywhere, and the token back in use once the store could be read
    (PR9 asserted that pair as the defect). Since PR10 the field says, before
    the save, that saving it empty deletes nothing — so "saved", the token left
    alone and back after a reload are what the page promised."""
    store = _settings_with_store(monkeypatch, _UnreadableStore())
    store.unreadable = True
    at = _open("pages/ayarlar.py")
    assert _field(at, "common.jira_token") == "", "precondition: the field starts empty"
    assert _warning_under(at, "common.jira_token"), "nothing said why the field is empty"
    successes = _record_success(monkeypatch)

    _button(at, _TR["settings.jira.save"]).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert _TR["settings.jira.saved"] in successes
    assert _on_screen("error.os") not in [e.value for e in at.error]
    assert store.values["JIRA_API_TOKEN"] == _STORED_TOKEN
    store.unreadable = False
    config.reload()
    assert config.JIRA_API_TOKEN == _STORED_TOKEN


def test_a_token_the_page_could_not_read_survives_an_unrelated_save(
    restorable_env, monkeypatch
):
    """The store cannot be read when the page loads and can be read again by the
    time the user saves — a passing failure. The token field started empty; the
    user changed only the project key. Measured at f639bc5: the save sends the
    empty field, save_settings can read the token now, and deletes it — a
    credential the user never saw and never cleared, reported as saved."""
    store = _settings_with_store(monkeypatch, _UnreadableStore())
    store.unreadable = True
    at = _open("pages/ayarlar.py")
    assert _field(at, "common.jira_token") == "", "precondition: the field starts empty"
    store.unreadable = False
    _type(at, _TR["common.jira_project"], "YENI")

    _button(at, _TR["settings.jira.save"]).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert store.values.get("JIRA_API_TOKEN") == _STORED_TOKEN, (
        "a token the user never saw was deleted by a save of another field"
    )


@pytest.mark.parametrize(
    "unreadable,token_warned,groq_warned",
    [({"JIRA_API_TOKEN"}, True, False), ({"GROQ_API_KEY"}, False, True), (set(), False, False)],
    ids=["token", "groq", "neither"],
)
def test_the_unreadable_warning_is_shown_only_under_an_unreadable_field(
    unreadable, token_warned, groq_warned, restorable_env, monkeypatch
):
    store = _settings_with_store(monkeypatch, _UnreadableStore())
    store.unreadable = unreadable
    at = _open("pages/ayarlar.py")

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert _warning_under(at, "common.jira_token") is token_warned
    assert _warning_under(at, "common.groq_api_key") is groq_warned
    assert _unreadable_warnings(at) == len(unreadable)
    if not token_warned:
        assert _field(at, "common.jira_token") == _STORED_TOKEN
    if not groq_warned:
        assert _field(at, "common.groq_api_key") == _STORED_GROQ


def test_a_new_value_typed_over_an_unreadable_field_is_saved(restorable_env, monkeypatch):
    """Empty means "leave it" only for a field the store could not fill; a value
    the user types there is a value to save."""
    store = _settings_with_store(monkeypatch, _UnreadableStore())
    store.unreadable = True
    at = _open("pages/ayarlar.py")
    _type(at, _TR["common.jira_token"], "dummy-new-token-not-a-real-credential")
    successes = _record_success(monkeypatch)

    _button(at, _TR["settings.jira.save"]).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert _TR["settings.jira.saved"] in successes
    assert config.JIRA_API_TOKEN == "dummy-new-token-not-a-real-credential"


def test_clearing_a_token_the_store_can_no_longer_read_is_reported_and_nothing_is_saved(
    restorable_env, monkeypatch
):
    """U3: the page showed the token, the user cleared it, and by the save the
    store could not be read. Measured at cdb23f2: "saved", no error, the token
    left in the store and back in use once the store could be read. The delete
    cannot be confirmed, so — as for a delete the store refuses (PR8) — nothing
    is saved and the page says so."""
    store = _settings_with_store(monkeypatch, _UnreadableStore())
    at = _open("pages/ayarlar.py")
    assert _field(at, "common.jira_token") == _STORED_TOKEN, "precondition: the field is full"
    before = config.ENV_FILE.read_bytes()
    _type(at, _TR["common.jira_token"], "")
    _type(at, _TR["common.jira_project"], "YENI")
    store.unreadable = True
    successes = _record_success(monkeypatch)

    _button(at, _TR["settings.jira.save"]).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert _on_screen("error.os") in [e.value for e in at.error]
    assert _TR["settings.jira.saved"] not in successes
    assert store.values["JIRA_API_TOKEN"] == _STORED_TOKEN
    assert config.ENV_FILE.read_bytes() == before


def test_an_unreadable_llm_key_survives_the_llm_save(restorable_env, monkeypatch):
    """The LLM section's face of U2: the key could not be read when the page
    opened and can be by the save; the user saves the section untouched."""
    store = _settings_with_store(monkeypatch, _UnreadableStore())
    store.unreadable = {"GROQ_API_KEY"}
    at = _open("pages/ayarlar.py")
    assert _field(at, "common.groq_api_key") == "", "precondition: the field starts empty"
    store.unreadable = False
    successes = _record_success(monkeypatch)

    _button(at, _TR["settings.llm.save"]).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert _TR["settings.llm.saved"] in successes
    assert store.values.get("GROQ_API_KEY") == _STORED_GROQ, (
        "an LLM key the user never saw was deleted by the LLM save"
    )


def test_a_reload_from_another_session_does_not_turn_a_hidden_token_into_a_cleared_one(
    restorable_env, monkeypatch
):
    """config's globals belong to the process, not to a browser session. This
    page shows the token field empty and warned; another session's save then
    reloads with a store that can be read again, and UNREADABLE_SECRETS is
    empty by the time this page's user saves. The empty field must still not
    reach the store as "cleared"."""
    store = _settings_with_store(monkeypatch, _UnreadableStore())
    store.unreadable = True
    at = _open("pages/ayarlar.py")
    assert _warning_under(at, "common.jira_token")
    store.unreadable = False
    config.reload()  # what another session's save does
    _type(at, _TR["common.jira_project"], "YENI")

    _button(at, _TR["settings.jira.save"]).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert store.values.get("JIRA_API_TOKEN") == _STORED_TOKEN


# ---------------------------------------------------------------------------
# 6E-2 PR11 — the API key section over a key the store cannot read
# ---------------------------------------------------------------------------
# Measured at 5b9ed4e (AppTest, fake store): the section said "no API key
# generated yet", offered "Generate", and one click overwrote the stored key,
# put the new one in `.env` in plain text and said "✅ API key saved". User
# decision 3 (a), 2026-11-18: a warning instead of "none yet", the button only
# with a tick, a ticked generation as a rotation, and no "saved" for a key that
# fell to `.env` in plain text.

_OLD_API_KEY = "dummy-stored-api-key-not-a-real-credential"


def _api_key_page(monkeypatch, *, unreadable: bool, stored: bool = True):
    """The Settings page with a fake store holding the webhook key (or not),
    readable or not. Returns (AppTest, store, .env bytes before)."""
    _isolate_api_key(monkeypatch)
    store = _settings_with_store(monkeypatch, _UnreadableStore())
    if stored:
        store.values["API_KEY"] = _OLD_API_KEY
    store.unreadable = {"API_KEY"} if unreadable else False
    before = config.ENV_FILE.read_bytes()
    return _open("pages/ayarlar.py"), store, before


def _confirm_box(at: AppTest):
    return [c for c in at.checkbox if c.label == _TR["settings.apikey.unreadable_confirm"]]


def _api_key_in_env_file() -> str:
    for line in config.ENV_FILE.read_text(encoding="utf-8").splitlines():
        if line.startswith("API_KEY="):
            return line.split("=", 1)[1]
    return ""


def test_an_unreadable_api_key_is_named_and_not_offered_freely(restorable_env, monkeypatch):
    at, _, _ = _api_key_page(monkeypatch, unreadable=True)

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert _on_screen("settings.apikey.unreadable") in [w.value for w in at.warning]
    assert _TR["settings.apikey.none"] not in [i.value for i in at.info]
    boxes = _confirm_box(at)
    assert len(boxes) == 1 and boxes[0].value is False
    assert _api_key_button(at).disabled is True


def test_the_button_does_nothing_without_the_tick(restorable_env, monkeypatch):
    """The button is disabled, and the click is checked too: a disabled button
    is the browser's promise. AppTest refuses to click a disabled button —
    measured: "Cannot update a disabled button widget" — so the click is
    forged one level down, by an st.button that answers True for it. That is
    what holds the second check."""
    import streamlit

    at, store, before = _api_key_page(monkeypatch, unreadable=True)
    assert _api_key_button(at).disabled is True
    successes = _record_success(monkeypatch)
    original = streamlit.button
    forged_once: list[bool] = []

    def forged(label, *args, **kwargs):
        clicked = original(label, *args, **kwargs)
        if label == _TR["settings.apikey.create"] and kwargs.get("disabled") and not forged_once:
            forged_once.append(True)  # once: a click that got through reruns the page
            return True
        return clicked

    monkeypatch.setattr(streamlit, "button", forged)
    at.run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert store.values["API_KEY"] == _OLD_API_KEY
    assert config.ENV_FILE.read_bytes() == before
    assert config.API_KEY == ""
    assert not any("API key" in s for s in successes), successes


def test_a_ticked_generation_over_an_unreadable_key_says_plain_text(
    restorable_env, monkeypatch
):
    """The store takes the write and cannot read it back, so the key falls to
    `.env`: the page says plain text, and the restart line, never "saved"."""
    at, store, _ = _api_key_page(monkeypatch, unreadable=True)
    successes = _record_success(monkeypatch)

    _confirm_box(at)[0].check().run()
    _api_key_button(at).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert config.API_KEY and config.API_KEY != _OLD_API_KEY, "no rotation happened"
    assert _api_key_in_env_file() == config.API_KEY, "precondition: it fell to .env"
    warnings = [w.value for w in at.warning]
    assert _on_screen("settings.apikey.plaintext") in warnings
    assert _on_screen("settings.apikey.restart") in warnings
    assert not any("API key" in s for s in successes), successes
    # The new key is this process's own: rotating it needs no tick.
    assert _confirm_box(at) == []
    assert _api_key_button(at).label == _TR["settings.apikey.rotate"]


def test_a_ticked_generation_the_store_confirms_is_reported_saved(
    restorable_env, monkeypatch
):
    """The store could not be read when the page was drawn and can be by the
    click: the new key lands in the store, `.env` stays empty, and "saved" is
    true — so it is what the page says."""
    at, store, _ = _api_key_page(monkeypatch, unreadable=True)
    successes = _record_success(monkeypatch)
    _confirm_box(at)[0].check().run()
    store.unreadable = False

    _api_key_button(at).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert store.values["API_KEY"] == config.API_KEY != _OLD_API_KEY
    assert _api_key_in_env_file() == ""
    assert any("API key" in s for s in successes), successes
    assert _on_screen("settings.apikey.plaintext") not in [w.value for w in at.warning]


def test_a_key_that_went_unreadable_after_the_page_was_drawn_is_not_saved(
    restorable_env, monkeypatch
):
    """Drawn with a readable store and no key, clicked after the store stopped
    reading one: ensure_api_key generates nothing (PR11), so the page must not
    say "saved" for a key that does not exist."""
    at, store, before = _api_key_page(monkeypatch, unreadable=False, stored=False)
    store.values["API_KEY"] = _OLD_API_KEY
    store.unreadable = {"API_KEY"}
    successes = _record_success(monkeypatch)

    _api_key_button(at).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert store.values["API_KEY"] == _OLD_API_KEY
    assert config.ENV_FILE.read_bytes() == before
    assert not any("API key" in s for s in successes), successes
    assert _on_screen("settings.apikey.unreadable") in [w.value for w in at.warning]


def test_a_readable_store_keeps_the_pr8_button(restorable_env, monkeypatch):
    """Regression: no tick, no warning, the key generated into the store and
    "saved" — what PR8 made of the button, unchanged by PR11."""
    at, store, _ = _api_key_page(monkeypatch, unreadable=False, stored=False)
    assert _TR["settings.apikey.none"] in [i.value for i in at.info]
    assert _confirm_box(at) == []
    assert _api_key_button(at).disabled is False
    successes = _record_success(monkeypatch)

    _api_key_button(at).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert store.values["API_KEY"] == config.API_KEY
    assert _api_key_in_env_file() == ""
    assert any("API key" in s for s in successes), successes
    assert _on_screen("settings.apikey.plaintext") not in [w.value for w in at.warning]


# ---------------------------------------------------------------------------
# 6E-2 PR12/PR13 — an analysis that was not saved
# ---------------------------------------------------------------------------
# Measured at b7713e0 (PR12) with a repository whose files cannot be written:
# the page showed the result and nothing else — no st.error, no st.warning —
# and the result was not on disk. The user had spent LLM quota on a result that
# was gone after a reload, and the page gave them no way to know.
#
# PR13 (user decision (a), 2026-11-22): the result stays on screen and a
# warning under it says it was not saved. The two PR12 tests were
# xfail(strict) under K-E3 and are ordinary tests now, their design-neutral
# assertions unchanged; the exact messages are pinned by the tests after them.


class _CountingLLM:
    """A provider that always answers; counts calls so the test knows the
    analysis really ran before it looks at what the page said."""

    def __init__(self):
        self.calls = 0

    def analyze(self, system_prompt, user_prompt):
        self.calls += 1
        return {
            "reasoning": "stub reasoning",
            "affected_modules": ["Authentication"],
            "test_scenarios": [],
            "recommended_actions": [],
        }


def _unsaved_analysis_page(monkeypatch, tmp_path):
    """The analysis page over a repository that cannot write (its files' parent
    is a regular file, so mkdir raises) and a stub LLM."""
    blocker = tmp_path / "blocker"
    blocker.write_text("a file, not a directory", encoding="utf-8")
    repository = ResultsRepository(
        results_file=blocker / "analysis_results.json",
        webhook_results_file=blocker / "webhook_results.json",
        defect_density_file=blocker / "defect_density.json",
    )
    llm = _CountingLLM()
    monkeypatch.setattr(analysis_service_module, "ResultsRepository", lambda: repository)
    monkeypatch.setattr(analysis_service_module, "create_llm_provider", lambda: llm)
    return _open("pages/analiz.py"), repository, llm


def test_a_single_analysis_that_was_not_saved_says_so(monkeypatch, tmp_path):
    at, repository, llm = _unsaved_analysis_page(monkeypatch, tmp_path)
    _type(at, _TR["common.bug_key"], "AP-101")

    _button(at, _TR["analysis.run"]).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert llm.calls == 1, "precondition: the analysis ran"
    assert repository.load_results() == [], "precondition: nothing was saved"
    told = [e.value for e in at.error] + [w.value for w in at.warning]
    assert told, "the result was not saved and the page said nothing"


def test_a_bulk_analysis_whose_results_were_not_saved_says_so(monkeypatch, tmp_path):
    at, repository, llm = _unsaved_analysis_page(monkeypatch, tmp_path)
    found = [box for box in at.multiselect if box.label == _TR["analysis.bulk.select"]]
    assert found, f"multiselect missing: {[box.label for box in at.multiselect]}"
    found[0].set_value(["AP-101", "AP-102"])

    _button(at, _TR["analysis.bulk.run"]).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert llm.calls == 2, "precondition: both analyses ran"
    assert repository.load_results() == [], "precondition: nothing was saved"
    told = [e.value for e in at.error] + [w.value for w in at.warning]
    assert told, "neither result was saved and the page said nothing"


def _saved_analysis_page(monkeypatch, tmp_path):
    """The analysis page over a repository that writes, and a stub LLM."""
    repository = ResultsRepository(
        results_file=tmp_path / "analysis_results.json",
        webhook_results_file=tmp_path / "webhook_results.json",
        defect_density_file=tmp_path / "defect_density.json",
    )
    llm = _CountingLLM()
    monkeypatch.setattr(analysis_service_module, "ResultsRepository", lambda: repository)
    monkeypatch.setattr(analysis_service_module, "create_llm_provider", lambda: llm)
    return _open("pages/analiz.py"), repository, llm


def _run_single(at):
    _type(at, _TR["common.bug_key"], "AP-101")
    _button(at, _TR["analysis.run"]).click().run()
    assert not at.exception, [f"{e.value}" for e in at.exception]


def _run_bulk(at):
    found = [box for box in at.multiselect if box.label == _TR["analysis.bulk.select"]]
    assert found, f"multiselect missing: {[box.label for box in at.multiselect]}"
    found[0].set_value(["AP-101", "AP-102"])
    _button(at, _TR["analysis.bulk.run"]).click().run()
    assert not at.exception, [f"{e.value}" for e in at.exception]


def test_an_unsaved_single_analysis_keeps_its_result_and_warns_under_it(monkeypatch, tmp_path):
    at, _, llm = _unsaved_analysis_page(monkeypatch, tmp_path)

    _run_single(at)

    assert llm.calls == 1
    assert [w.value for w in at.warning] == [_on_screen("analysis.not_saved")]
    assert not at.error
    # The result is still shown: its reasoning is on the page.
    assert any("stub reasoning" in m.value for m in at.markdown), "the result is gone"


def test_an_unsaved_bulk_analysis_names_the_bugs_whose_results_were_not_saved(
    monkeypatch, tmp_path
):
    at, _, llm = _unsaved_analysis_page(monkeypatch, tmp_path)

    _run_bulk(at)

    assert llm.calls == 2
    expected = _TR["analysis.bulk.not_saved"].format(bug_keys="AP-101, AP-102")
    assert [w.value for w in at.warning] == [expected.removeprefix("⚠️ ")]
    assert len(at.expander) == 2, "the results are gone"


def test_a_saved_single_analysis_has_no_warning(monkeypatch, tmp_path):
    at, repository, llm = _saved_analysis_page(monkeypatch, tmp_path)

    _run_single(at)

    assert llm.calls == 1
    assert [r["bug_key"] for r in repository.load_results()] == ["AP-101"]
    assert not at.warning and not at.error


def test_a_saved_bulk_analysis_has_no_warning(monkeypatch, tmp_path):
    at, repository, llm = _saved_analysis_page(monkeypatch, tmp_path)

    _run_bulk(at)

    assert llm.calls == 2
    assert [r["bug_key"] for r in repository.load_results()] == ["AP-101", "AP-102"]
    assert not at.warning and not at.error


def _answers(monkeypatch, llm, *modules):
    """The LLM's next answers, differing only in `affected_modules`."""
    queue = list(modules)
    good = llm.analyze

    def analyze(system_prompt, user_prompt):
        return {**good(system_prompt, user_prompt), "affected_modules": queue.pop(0)}

    monkeypatch.setattr(llm, "analyze", analyze)


def test_an_analysis_with_a_wrong_type_is_shown_and_said_to_be_unsaved(monkeypatch, tmp_path):
    """6E-2 PR17: measured at 0e53cf6, the result was drawn, written to disk
    and nothing was said. It is still drawn; PR13's warning now covers it."""
    at, repository, llm = _saved_analysis_page(monkeypatch, tmp_path)
    _answers(monkeypatch, llm, None)

    _run_single(at)

    assert llm.calls == 1
    assert repository.load_results() == []
    assert [w.value for w in at.warning] == [_on_screen("analysis.not_saved")]
    assert not at.error
    assert any("stub reasoning" in m.value for m in at.markdown), "the result is gone"


def test_a_bulk_analysis_names_only_the_bug_with_a_wrong_type(monkeypatch, tmp_path):
    at, repository, llm = _saved_analysis_page(monkeypatch, tmp_path)
    _answers(monkeypatch, llm, ["Authentication"], "Authentication")

    _run_bulk(at)

    assert llm.calls == 2
    assert [r["bug_key"] for r in repository.load_results()] == ["AP-101"]
    expected = _TR["analysis.bulk.not_saved"].format(bug_keys="AP-102")
    assert [w.value for w in at.warning] == [expected.removeprefix("⚠️ ")]
    assert len(at.expander) == 2, "the results are gone"


# ---------------------------------------------------------------------------
# 6E-3c — "Test Connection" says what is wrong
# ---------------------------------------------------------------------------

def _refusing_llm(monkeypatch, error) -> None:
    from defect_risk_analyzer import llm_provider

    class _Llm:
        def test_connection(self):
            if isinstance(error, Exception):
                raise error
            return error

    monkeypatch.setattr(llm_provider, "create_llm_provider", lambda *a, **k: _Llm())


_LLM_TEST_RESULTS = [
    ("key", LLMKeyError("raw", "Groq"), "error.llm_key", {"provider": "Groq"}),
    ("model", LLMModelError("raw", "Groq", "old-model"), "error.llm_model",
     {"provider": "Groq", "model": "old-model"}),
    ("other", False, None, {"provider": "Groq"}),
]


@pytest.mark.parametrize(
    "result,key,params", [case[1:] for case in _LLM_TEST_RESULTS],
    ids=[case[0] for case in _LLM_TEST_RESULTS],
)
def test_the_settings_page_names_the_cause_of_a_failed_llm_test(
    restorable_env, monkeypatch, result, key, params
):
    _refusing_llm(monkeypatch, result)
    at = _open("pages/ayarlar.py")
    _type(at, _TR["common.groq_api_key"], "typed-key")
    errors = _record_success(monkeypatch, "error")

    _button(at, _TR["settings.llm.test"]).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert _TR[key or "settings.llm.failed"].format(**params) in errors


@pytest.mark.parametrize(
    "result,key,params", [case[1:] for case in _LLM_TEST_RESULTS],
    ids=[case[0] for case in _LLM_TEST_RESULTS],
)
def test_the_wizard_names_the_cause_of_a_failed_llm_test(
    unconfigured, monkeypatch, result, key, params
):
    _stub_connection_tests(monkeypatch)
    _refusing_llm(monkeypatch, result)
    at = _open()
    _fill_live_wizard(at)
    warnings = _record_success(monkeypatch, "warning")

    _button(at, _TR["wizard.save"]).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert _TR[key or "wizard.llm.failed"].format(**params) in warnings


# ---------------------------------------------------------------------------
# Faz 7a — a password field left with Tab
# ---------------------------------------------------------------------------
# Streamlit 1.68 drops what was typed into a password field when Tab is
# pressed, unless the field is in a form: the page saved the OLD credential and
# said "saved". AppTest sets a field's value without a browser, so no page test
# can see it; it was measured in a real one. What can be held here is the form.

#: Password fields per file. Pinned, so the guard cannot pass by finding none.
PASSWORD_FIELDS = {"ui/pages/ayarlar.py": 3, "ui/setup_wizard.py": 3}


def _called(node: ast.AST, name: str) -> bool:
    return isinstance(node, ast.Call) and _is_named(node.func, name)


def _keyword(call: ast.Call, name: str):
    """The keyword's literal value; None when it is absent or not a literal."""
    for keyword in call.keywords:
        if keyword.arg == name and isinstance(keyword.value, ast.Constant):
            return keyword.value.value
    return None


def _password_fields(tree: ast.AST) -> tuple[int, list[str]]:
    """(password fields, what is wrong with them or with their form)."""
    fields = 0
    problems: list[str] = []

    def walk(node: ast.AST, form: ast.Call | None) -> None:
        nonlocal fields
        if isinstance(node, ast.With):
            opened = [i.context_expr for i in node.items if _called(i.context_expr, "form")]
            form = opened[0] if opened else form
        if _called(node, "text_input") and _keyword(node, "type") == "password":
            fields += 1
            if form is None:
                problems.append(f"line {node.lineno}: a password field outside a form")
            elif _keyword(form, "enter_to_submit") is not False:
                problems.append(f"line {node.lineno}: Enter submits this field's form")
        if _called(node, "selectbox") and form is not None:
            # The provider decides which key field is drawn. In a form it would
            # report nothing until a button is pressed.
            problems.append(f"line {node.lineno}: a selectbox inside a form")
        for child in ast.iter_child_nodes(node):
            walk(child, form)

    walk(tree, None)
    return fields, problems


def test_every_password_field_is_in_a_form_that_enter_does_not_submit():
    package_root = Path(config.__file__).resolve().parent

    found = {}
    problems = {}
    for path in sorted(package_root.rglob("*.py")):
        fields, wrong = _password_fields(ast.parse(path.read_text(encoding="utf-8")))
        relative = path.relative_to(package_root).as_posix()
        if fields:
            found[relative] = fields
        if wrong:
            problems[relative] = wrong

    assert not problems, f"password fields that can lose what was typed: {problems}"
    assert found == PASSWORD_FIELDS


def test_the_password_guard_flags_every_way_out():
    source = (
        "with st.form('a', enter_to_submit=False):\n"
        "    st.text_input('ok', type='password')\n"
        "    col.selectbox('provider', [])\n"
        "st.text_input('bare', type='password')\n"
        "with st.form('b'):\n"
        "    st.text_input('enter', type='password')\n"
        "with st.form('c', enter_to_submit=True):\n"
        "    with st.columns(2)[0]:\n"
        "        col.text_input('enter', type='password')\n"
        "st.text_input('plain')\n"
    )

    fields, problems = _password_fields(ast.parse(source))

    assert fields == 4
    assert problems == [
        "line 3: a selectbox inside a form",
        "line 4: a password field outside a form",
        "line 6: Enter submits this field's form",
        "line 9: Enter submits this field's form",
    ]


@pytest.mark.parametrize("section", ["jira", "llm"])
def test_a_connection_test_tries_what_is_typed_and_saves_nothing(
    restorable_env, monkeypatch, section
):
    """The buttons sit in the save button's form now; they still only test."""
    from defect_risk_analyzer import jira_client, llm_provider

    tried = []

    class _Connection:
        def test_connection(self):
            return True

    def jira(url, email, token, project):
        tried.append(token)
        return _Connection()

    def llm(provider, api_key=None):
        tried.append(api_key)
        return _Connection()

    monkeypatch.setattr(jira_client, "JiraClient", jira)
    monkeypatch.setattr(llm_provider, "create_llm_provider", llm)
    before = config.ENV_FILE.read_bytes()
    at = _open("pages/ayarlar.py")
    for label, value in (
        ("common.jira_url", "https://example.atlassian.net"),
        ("common.jira_email", "tests@example.com"),
        ("common.jira_token", "typed-jira"),
        ("common.groq_api_key", "typed-llm"),
    ):
        _type(at, _TR[label], value)

    _button(at, _TR[f"settings.{section}.test"]).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert tried == [f"typed-{section}"]
    assert config.ENV_FILE.read_bytes() == before


@pytest.mark.parametrize("field,message", [
    ("common.groq_api_key", "wizard.error.no_llm_key"),
    ("common.jira_token", "wizard.error.jira_incomplete"),
    ("common.jira_project", "wizard.error.jira_incomplete"),
])
def test_the_wizard_names_a_missing_field_and_saves_nothing(
    unconfigured, monkeypatch, field, message
):
    calls = _stub_connection_tests(monkeypatch)
    before = config.ENV_FILE.read_bytes()
    at = _open()
    _fill_live_wizard(at)
    _type(at, _TR[field], "")

    _button(at, _TR["wizard.save"]).click().run()

    assert not at.exception, [f"{e.value}" for e in at.exception]
    assert [e.value for e in at.error] == [_TR[message]]
    assert config.ENV_FILE.read_bytes() == before
    assert calls == []
