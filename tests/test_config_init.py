"""
What config does when init() is never called.

DOCUMENTING CURRENT BEHAVIOUR, NOT ENDORSING IT. Skipping init() does not raise
and does not warn: every setting silently keeps its module-level default, so a
fully configured .env is ignored and is_first_run() reports True. Consumers read
plausible-looking values that have nothing to do with the user's configuration.

The fix is Faz 6. These tests exist so that fix has a starting point, and so the
behaviour cannot change unnoticed in the meantime.

Order-independence: config._initialized is process-global and never reset, so
"defaults still hold" is only true if nothing earlier in the process called
init(). Rather than depend on that, each test reconstructs the pre-init() state
explicitly in its fixture — so the file passes alone and in a full run alike.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from defect_risk_analyzer import config

# The module-level defaults, written out literally rather than read back from
# config: reading them from the module under test would make the assertions
# circular — they would pass no matter what the defaults became.
CONFIG_DEFAULTS = {
    "JIRA_URL": "",
    "JIRA_EMAIL": "",
    "JIRA_API_TOKEN": "",
    "JIRA_PROJECT_KEY": "",
    "LLM_PROVIDER": "groq",
    "GROQ_API_KEY": "",
    "OPENAI_API_KEY": "",
    "LLM_MODEL": "",
    "API_KEY": "",
    "MAX_DAILY_REQUESTS": 50,
    "GROQ_SLEEP": 2.0,
    "MAX_RETRIES": 2,
    "USE_MOCK_DATA": False,
    "ANONYMIZE_DATA": True,
    "LANGUAGE": "tr",
    "API_HOST": "127.0.0.1",
    "API_PORT": 8000,
    "STREAMLIT_PORT": 8501,
    "LOG_LEVEL": "INFO",
}

# Deliberately different from every default above, so "the file was read" and
# "the default happened to match" can never be confused.
ENV_CONTENT = """\
JIRA_URL=https://example.atlassian.net
JIRA_EMAIL=someone@example.com
JIRA_API_TOKEN=token-sentinel
JIRA_PROJECT_KEY=SENTINEL
LLM_PROVIDER=openai
GROQ_API_KEY=groq-sentinel
OPENAI_API_KEY=openai-sentinel
MAX_DAILY_REQUESTS=7
GROQ_SLEEP=0
USE_MOCK_DATA=True
ANONYMIZE_DATA=False
DRA_LANGUAGE=en
LOG_LEVEL=debug
"""

ENV_KEYS = [line.split("=", 1)[0] for line in ENV_CONTENT.strip().splitlines()]


@pytest.fixture
def uninitialized_config(monkeypatch, tmp_path):
    """Reconstruct config's post-import, pre-init() state.

    monkeypatch restores every attribute and environment variable at teardown,
    so this cannot leak into other test modules either — the isolation runs both
    directions.
    """
    # load_dotenv(override=True) writes into os.environ. Registering each key
    # with monkeypatch first records its original value, so teardown restores it
    # regardless of what reload() does in between.
    for key in ENV_KEYS:
        monkeypatch.setenv(key, "__pre_test_sentinel__")

    env_file = tmp_path / ".env"
    env_file.write_text(ENV_CONTENT, encoding="utf-8")

    monkeypatch.setattr(config, "ENV_FILE", env_file)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(config, "_initialized", False)
    for name, default in CONFIG_DEFAULTS.items():
        monkeypatch.setattr(config, name, default)

    return config


# ===========================================================================
# Without init()
# ===========================================================================

def test_is_initialized_is_false_before_init(uninitialized_config):
    assert uninitialized_config.is_initialized() is False


def test_settings_keep_defaults_before_init(uninitialized_config):
    """The silent failure being documented.

    A populated .env sits on disk the whole time. Nothing raises, nothing warns,
    and every read returns a default — so a configured user is served as if they
    had configured nothing.
    """
    assert uninitialized_config.ENV_FILE.exists()

    for name, default in CONFIG_DEFAULTS.items():
        assert getattr(uninitialized_config, name) == default, name


def test_the_module_defaults_are_the_ones_written_in_this_file(tmp_path):
    """In a fresh interpreter, because the fixture above WRITES these values into
    config: every other test here passes whatever the module itself says. Found
    by a Faz 7a mutation — API_HOST back at 0.0.0.0 turned nothing red."""
    script = (
        "import json, sys; from defect_risk_analyzer import config; "
        "print(json.dumps({name: getattr(config, name) for name in sys.argv[1:]}))"
    )
    result = subprocess.run(
        [sys.executable, "-c", script, *CONFIG_DEFAULTS],
        env=os.environ | {
            "DRA_BASE_DIR": str(tmp_path),
            "PYTHONPATH": str(Path(config.__file__).resolve().parents[1]),
        },
        capture_output=True, text=True, check=True,
    )

    assert json.loads(result.stdout) == CONFIG_DEFAULTS


def test_is_first_run_is_true_before_init_despite_configured_env(uninitialized_config):
    """The user-visible consequence: the setup wizard reappears.

    is_first_run() is computed from the unpopulated globals, so a fully
    configured install looks brand new until init() has run.
    """
    assert uninitialized_config.is_first_run() is True


def test_llm_helpers_report_unconfigured_before_init(uninitialized_config):
    assert uninitialized_config.is_llm_configured() is False
    assert uninitialized_config.is_jira_configured() is False
    assert uninitialized_config.get_active_llm_key() == ""


# ===========================================================================
# After init()
# ===========================================================================

def test_init_populates_settings_from_env_file(uninitialized_config):
    uninitialized_config.init()

    assert uninitialized_config.is_initialized() is True
    assert uninitialized_config.JIRA_URL == "https://example.atlassian.net"
    assert uninitialized_config.JIRA_PROJECT_KEY == "SENTINEL"
    assert uninitialized_config.GROQ_API_KEY == "groq-sentinel"
    assert uninitialized_config.MAX_DAILY_REQUESTS == 7
    assert uninitialized_config.USE_MOCK_DATA is True
    assert uninitialized_config.ANONYMIZE_DATA is False
    assert uninitialized_config.LANGUAGE == "en"
    # Normalized on read: provider lowercased, log level uppercased.
    assert uninitialized_config.LLM_PROVIDER == "openai"
    assert uninitialized_config.LOG_LEVEL == "DEBUG"


def test_init_flips_is_first_run(uninitialized_config):
    assert uninitialized_config.is_first_run() is True
    uninitialized_config.init()
    assert uninitialized_config.is_first_run() is False


def test_init_creates_the_data_directory(uninitialized_config):
    assert not uninitialized_config.DATA_DIR.exists()
    uninitialized_config.init()
    assert uninitialized_config.DATA_DIR.is_dir()


def test_init_is_guarded_by_the_initialized_flag(uninitialized_config):
    """A second init() does not re-read .env.

    This is why the flag is a hazard rather than a mere optimization: once any
    caller has run init(), a later change to .env is invisible until the process
    restarts, and a test that forgets to reset the flag silently tests nothing.
    """
    uninitialized_config.init()
    assert uninitialized_config.MAX_DAILY_REQUESTS == 7

    uninitialized_config.ENV_FILE.write_text("MAX_DAILY_REQUESTS=99\n", encoding="utf-8")
    uninitialized_config.init()

    assert uninitialized_config.MAX_DAILY_REQUESTS == 7   # not 99

    # reload() bypasses the guard, which is how /reload-config picks up edits.
    uninitialized_config.reload()
    assert uninitialized_config.MAX_DAILY_REQUESTS == 99


# ===========================================================================
# Persisting one setting without re-reading the rest
# ===========================================================================

def test_persist_language_writes_the_file_and_the_global(uninitialized_config):
    """The edge the language picker was missing.

    set_env_value() alone updates .env and os.environ but leaves config.LANGUAGE
    on whatever the process booted with, and init() will not re-read it — the
    _initialized guard above is exactly why. Everything downstream of
    sample_bugs_file() then keeps serving the boot language.

    Narrower than reload() on purpose: one global, not seventeen. A language
    picker has no business re-reading Jira credentials or rate limits, nor
    picking up a half-finished .env edit as a side effect of a language toggle.

    WHY THE FILE IS EDITED FIRST. Asserting "the other settings did not change"
    means nothing while .env and the globals still agree — a re-read returns
    the same values and the assertion holds either way. Measured: an early
    version of this test let a `reload()` inside persist_language survive
    untouched. Making the file disagree first is what gives the assertion teeth.
    """
    cfg = uninitialized_config
    cfg.init()
    assert cfg.LANGUAGE == "en"

    untouched = cfg.LLM_PROVIDER, cfg.GROQ_API_KEY, cfg.MAX_DAILY_REQUESTS
    assert untouched == ("openai", "groq-sentinel", 7)

    # Somebody else's edit, or a half-written file. persist_language must not
    # adopt it; only an explicit reload() may.
    cfg.ENV_FILE.write_text(
        "LLM_PROVIDER=groq\nGROQ_API_KEY=rewritten\nMAX_DAILY_REQUESTS=99\n",
        encoding="utf-8",
    )

    assert cfg.persist_language("tr") is True

    assert cfg.LANGUAGE == "tr"
    assert "DRA_LANGUAGE=tr" in cfg.ENV_FILE.read_text(encoding="utf-8")
    assert (cfg.LLM_PROVIDER, cfg.GROQ_API_KEY, cfg.MAX_DAILY_REQUESTS) == untouched


def test_persist_language_normalizes_the_code(uninitialized_config):
    """.env and the global must never disagree about the same choice.

    config.reload() lowercases what it reads (config.py: DRA_LANGUAGE), so a
    stored "EN" would mean sample_bugs_file() picked the English set now and
    the Turkish one after a restart — the same split-brain this whole fix is
    about, just one process later.
    """
    cfg = uninitialized_config
    cfg.init()

    cfg.persist_language("EN")

    assert cfg.LANGUAGE == "en"
    assert "DRA_LANGUAGE=en" in cfg.ENV_FILE.read_text(encoding="utf-8")


def test_a_language_env_cannot_take_still_applies_and_is_reported(
    uninitialized_config, monkeypatch, caplog
):
    """6E-2 PR6: the choice holds for this process, the caller is told it was
    not saved, and the reason goes to the log — not to the screen."""
    cfg = uninitialized_config
    cfg.init()
    before = cfg.ENV_FILE.read_bytes()

    def unwritable(lines):
        raise PermissionError(13, "Permission denied", ".env")

    monkeypatch.setattr(cfg, "_atomic_write_lines", unwritable)

    with caplog.at_level("WARNING", logger="defect_risk_analyzer.config"):
        assert cfg.persist_language("TR") is False

    assert cfg.LANGUAGE == "tr"
    assert cfg.ENV_FILE.read_bytes() == before
    assert "PermissionError" in caplog.text, "the reason must reach the log"


# ===========================================================================
# Faz 6B — the legacy anon_map.json purge
# ===========================================================================
# WRITTEN BEFORE THE FIX. Every test in this block is EXPECTED RED today:
# config has no purge at all. Their subject is one rule — a file this project
# no longer writes, and which held credentials in plain text, must not be left
# on disk by an upgrade.
#
# The hook is config.init() and not DataAnonymizer.__init__, because the
# anonymizer is never constructed on the ci_analyzer path (measured), so an
# analyzer-only install would keep the file forever. init() is the one place
# every shipped entry point reaches, and tests/test_entry_points.py keeps that
# true in CI.

def test_init_deletes_a_legacy_anon_map(uninitialized_config, monkeypatch):
    """EXPECTED RED. The file is removed, and the flag records that it was."""
    cfg = uninitialized_config
    cfg.DATA_DIR.mkdir(parents=True, exist_ok=True)
    legacy = cfg.DATA_DIR / "anon_map.json"
    legacy.write_text('{"forward": {}, "reverse": {}}', encoding="utf-8")
    monkeypatch.setattr(cfg, "ANON_MAP_FILE", legacy)

    cfg.init()

    assert not legacy.exists(), "the legacy mapping file survived init()"
    assert cfg.LEGACY_ANON_MAP_REMOVED is True


def test_init_is_silent_when_there_is_no_legacy_file(uninitialized_config, monkeypatch):
    """EXPECTED RED. Idempotent: this runs on every start, not once.

    No marker file guards it. A marker would be new surface that can go stale,
    and it would miss the case that matters — a user who downgrades and comes
    back, recreating the file with the old code.
    """
    cfg = uninitialized_config
    cfg.DATA_DIR.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(cfg, "ANON_MAP_FILE", cfg.DATA_DIR / "anon_map.json")

    cfg.init()

    assert cfg.LEGACY_ANON_MAP_REMOVED is False


def test_a_failed_delete_does_not_stop_startup(uninitialized_config, monkeypatch):
    """EXPECTED RED. A locked or read-only file must not take the app down.

    The anonymizer works without the file; refusing to start because a leftover
    could not be removed would trade a plain-text mapping for an unusable
    install.
    """
    cfg = uninitialized_config
    cfg.DATA_DIR.mkdir(parents=True, exist_ok=True)
    legacy = cfg.DATA_DIR / "anon_map.json"
    legacy.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(cfg, "ANON_MAP_FILE", legacy)

    def _refuse(self, missing_ok=False):
        raise OSError("file is locked")

    monkeypatch.setattr(Path, "unlink", _refuse)

    cfg.init()  # must not raise

    assert cfg.LEGACY_ANON_MAP_REMOVED is False
    assert cfg.is_initialized() is True


def test_the_purge_never_reads_what_it_deletes(uninitialized_config, monkeypatch):
    """EXPECTED RED. The file holds secrets; opening it is what we are avoiding.

    Deleting is an unlink, not a read-then-unlink. Nothing may load the mapping
    to count entries, log categories or report what was in it — "anon_map.json
    removed" is the whole of what anyone needs to know, and a count is one
    refactor away from a value.
    """
    cfg = uninitialized_config
    cfg.DATA_DIR.mkdir(parents=True, exist_ok=True)
    legacy = cfg.DATA_DIR / "anon_map.json"
    legacy.write_text('{"reverse": {"[EMAIL_001]": "someone@example.invalid"}}',
                      encoding="utf-8")
    monkeypatch.setattr(cfg, "ANON_MAP_FILE", legacy)

    opened: list[str] = []
    real_open = Path.open

    def _record(self, *args, **kwargs):
        opened.append(str(self))
        return real_open(self, *args, **kwargs)

    monkeypatch.setattr(Path, "open", _record)

    cfg.init()

    assert str(legacy) not in opened, "the purge opened the file it was deleting"


# ===========================================================================
# 6E-2 PR6, T2(a) — an API key .env would not take is reported, not hidden
# ===========================================================================

def _unwritable(lines):
    raise PermissionError(13, "Permission denied", ".env")


def test_an_api_key_env_cannot_take_is_kept_for_the_process_and_reported(
    uninitialized_config, monkeypatch, caplog
):
    """The design is kept: the key still works in this process. What changed is
    that the caller learns it was not saved, and the log says why."""
    cfg = uninitialized_config
    monkeypatch.setenv("API_KEY", "")
    monkeypatch.setattr(cfg, "_atomic_write_lines", _unwritable)
    before = cfg.ENV_FILE.read_bytes()

    with caplog.at_level("WARNING", logger="defect_risk_analyzer.config"):
        result = cfg.ensure_api_key(rotate=True)

    assert result.saved is False
    assert result.key and cfg.API_KEY == result.key == os.environ["API_KEY"]
    assert cfg.ENV_FILE.read_bytes() == before
    assert "could not be saved" in caplog.text
    assert "PermissionError" in caplog.text, "the reason must reach the log"


def test_an_api_key_env_takes_is_reported_as_saved(uninitialized_config, monkeypatch):
    cfg = uninitialized_config
    monkeypatch.setenv("API_KEY", "")

    result = cfg.ensure_api_key(rotate=True)

    assert result.saved is True
    assert f"API_KEY={result.key}" in cfg.ENV_FILE.read_text(encoding="utf-8")


# ===========================================================================
# Faz 6E-3b, K3 — only an explicit "no" turns the masking off
# ===========================================================================
# On M29 every value but true/1/yes meant off: an empty line, "on" and a typo
# each sent the bug data to the LLM unmasked, and nothing said so.

def _anonymize_data(config, line: str) -> bool:
    config.ENV_FILE.write_text(
        ENV_CONTENT.replace("ANONYMIZE_DATA=False", line), encoding="utf-8"
    )
    config.init()
    return config.ANONYMIZE_DATA


@pytest.mark.parametrize("value", ["false", "False", "FALSE", "0", "no", "off", '"false"'])
def test_an_explicit_no_turns_the_masking_off(uninitialized_config, caplog, value):
    with caplog.at_level("WARNING", logger="defect_risk_analyzer.config"):
        assert _anonymize_data(uninitialized_config, f"ANONYMIZE_DATA={value}") is False
    assert "ANONYMIZE_DATA" not in caplog.text


@pytest.mark.parametrize("value", ["True", "true", "1", "yes", "on", ""])
def test_a_yes_or_an_empty_value_keeps_the_masking_on(uninitialized_config, caplog, value):
    with caplog.at_level("WARNING", logger="defect_risk_analyzer.config"):
        assert _anonymize_data(uninitialized_config, f"ANONYMIZE_DATA={value}") is True
    assert "ANONYMIZE_DATA" not in caplog.text


@pytest.mark.parametrize("value", ["fasle", "hayır", "kapali", "2", "none"])
def test_a_value_nobody_knows_keeps_the_masking_on_and_says_so(
    uninitialized_config, caplog, value
):
    with caplog.at_level("WARNING", logger="defect_risk_analyzer.config"):
        assert _anonymize_data(uninitialized_config, f"ANONYMIZE_DATA={value}") is True
    message, = [text for text in caplog.messages if "ANONYMIZE_DATA" in text]
    assert value not in message, "a misplaced secret would be printed with it"


@pytest.mark.parametrize("value,expected", [("on", False), ("", False), ("True", True)])
def test_the_other_switches_are_read_as_before(uninitialized_config, value, expected):
    uninitialized_config.ENV_FILE.write_text(
        ENV_CONTENT.replace("USE_MOCK_DATA=True", f"USE_MOCK_DATA={value}"), encoding="utf-8"
    )
    uninitialized_config.init()
    assert uninitialized_config.USE_MOCK_DATA is expected


# ===========================================================================
# Faz 7a, decision 4a — a GROQ_SLEEP nobody can sleep means the default
# ===========================================================================
# At 21cabde an empty value or a word raised ValueError in the middle of
# reload(): the settings above it were new, the ones below it old, and the
# server did not start. "-1" and "nan" were accepted and dropped the wait;
# "inf" was accepted and made time.sleep() raise before every LLM call.

def _groq_sleep(config, line: str) -> float:
    config.ENV_FILE.write_text(ENV_CONTENT.replace("GROQ_SLEEP=0", line), encoding="utf-8")
    config.init()
    return config.GROQ_SLEEP


@pytest.mark.parametrize(
    "value",
    ["", "abc", "1,5", "-1", "-0.001", "nan", "inf", "-inf", "1e400", "9223372037"],
)
def test_an_unusable_groq_sleep_means_two_seconds_and_says_so(
    uninitialized_config, caplog, value
):
    """9223372037 is the first whole second time.sleep() refuses (measured)."""
    with caplog.at_level("WARNING", logger="defect_risk_analyzer.config"):
        assert _groq_sleep(uninitialized_config, f"GROQ_SLEEP={value}") == 2.0
    # The settings read after it are new too: the reload went to its end.
    assert uninitialized_config.LOG_LEVEL == "DEBUG"
    message, = [text for text in caplog.messages if "GROQ_SLEEP" in text]
    assert not value or value not in message, "a misplaced secret would be printed with it"


@pytest.mark.parametrize(
    "line,expected",
    [
        ("GROQ_SLEEP=0", 0.0),
        ("GROQ_SLEEP=0.5", 0.5),
        ("GROQ_SLEEP=13", 13.0),
        ("GROQ_SLEEP=60", 60.0),
        ("GROQ_SLEEP=9223372036", 9223372036.0),
        ("", 2.0),
    ],
    ids=["zero", "fraction", "whole", "above-the-page-limit", "largest", "no-line"],
)
def test_a_usable_groq_sleep_is_kept_and_nothing_is_logged(
    uninitialized_config, monkeypatch, caplog, line, expected
):
    monkeypatch.delenv("GROQ_SLEEP")
    with caplog.at_level("WARNING", logger="defect_risk_analyzer.config"):
        assert _groq_sleep(uninitialized_config, line) == expected
    assert "GROQ_SLEEP" not in caplog.text
