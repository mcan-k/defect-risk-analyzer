"""
The analysis service handle every page shares, plus the error boundary.

get_service is @st.cache_resource, which is keyed by function identity and
lives for the whole process. That is why it is defined here exactly once: a
copy per page would mean a separate cache entry per page, each with its own
empty bug list.
"""

import logging

import streamlit as st

from defect_risk_analyzer import config
from defect_risk_analyzer.adapters.demo_index import DemoIndex
from defect_risk_analyzer.jira_client import JiraFetchError, load_bugs_from_file
from defect_risk_analyzer.llm_provider import (
    LLMError,
    LLMKeyError,
    LLMModelError,
    RateLimitError,
)
from defect_risk_analyzer.services.analysis_service import (
    AnalysisService,
    BugNotFoundError,
)
from defect_risk_analyzer.ui.i18n import SOURCE_LANGUAGE, t, translate

logger = logging.getLogger(__name__)


def save_multiple_env(values: dict[str, str]) -> bool:
    """Save settings, and apply them to the running service.

    Returns True, so a caller going through `call()` can tell a save from a
    failure: `call()` returns None when it reports an error, and so did this
    function on success. Every caller goes through `call()` (6E-2 PR3, K-E4);
    tests/test_dashboard_pages.py holds that with a source-level guard.

    CREDENTIALS FOLLOW THE LAYER, everything else goes to `.env`. Without that
    split the first save after a migration would put the secret straight back
    into plain text: `config._get_secret` lets a non-empty `.env` win, so a
    credential written to the file would shadow the one in the store and the
    migration would be undone by the user's next visit to this page.

    `save_settings` falls back to `.env` when there is no store, which is the same
    thing `set_env_value` did before — so on Docker, on CI, and on a desktop
    without the extra this path is unchanged.

    ALL OR NOTHING (6E-2 PR6, T1(a)): `save_settings` writes the batch with one
    `.env` replace and puts the store back if that fails, so a failed save
    leaves neither half-saved settings nor a credential shadowed by its old
    plain-text line. The reload and reset below run only after a save.
    """
    config.save_settings(values)
    # The one place a re-read is still needed: .env just changed underneath us.
    config.reload()
    # The service holds a provider built from the old credentials; drop it so
    # the next analysis picks up what was just saved.
    get_service().reset_llm()
    return True

# The text is fixed when the module loads, before any session has a language.
_LOADING = translate("service.loading", "en" if config.DEMO else SOURCE_LANGUAGE)


@st.cache_resource(show_spinner=_LOADING)
def get_service() -> AnalysisService:
    """
    Return the process-wide analysis service, loading bug data on first use.

    Cached with @st.cache_resource deliberately: Streamlit re-executes this
    module top-to-bottom on every interaction, and a fresh AnalysisService per
    rerun would start with an empty bug list. Nothing would raise — every page
    would just quietly report "no data".
    """
    service = AnalysisService(vector_store=DemoIndex()) if config.DEMO else AnalysisService()

    bugs = load_bugs_from_file()
    if bugs:
        service.load_bugs(bugs)
        logger.info("Dashboard loaded %d bugs into the analysis service.", len(bugs))
    else:
        logger.warning("No bug data found. Use the sidebar sync button or mock mode.")

    return service

def llm_error_text(error: LLMError) -> str:
    """The line for a failed LLM call. The two causes the user can fix have their own."""
    if isinstance(error, LLMKeyError):
        return t("error.llm_key", provider=error.provider)
    if isinstance(error, LLMModelError):
        return t("error.llm_model", provider=error.provider, model=error.model)
    return t("error.llm", detail=error)

def call(fn, *args, **kwargs):
    """
    Run a service call, reporting failures inline instead of raising.

    Preserves the contract the old api_request() had: callers check the result
    with `if not result:` and never see a traceback. Without this, an exception
    from the service would surface as a raw Streamlit traceback.
    """
    try:
        return fn(*args, **kwargs)
    except RateLimitError as e:
        st.error(t("error.quota", detail=e))
    except LLMError as e:
        st.error(llm_error_text(e))
    except BugNotFoundError as e:
        st.error(t("error.plain", detail=e))
    except JiraFetchError:
        # A page of the Jira search failed; nothing was saved, so the data the
        # user had is still there and the message says so. No detail on screen:
        # the request error can name the Jira host. The log keeps it.
        logger.exception("Service call %s failed", getattr(fn, "__name__", fn))
        st.error(t("error.jira_fetch"))
    except ValueError as e:
        st.error(t("error.plain", detail=e))
    except OSError:
        # A file the app could not write (.env read-only, locked, disk full) or
        # a system call that failed. The message deliberately carries no detail:
        # an OSError's text usually names the path, and a path under the user's
        # home directory is their account name. The log keeps the full story.
        logger.exception("Service call %s failed", getattr(fn, "__name__", fn))
        st.error(t("error.os"))
    except Exception as e:
        logger.exception("Service call %s failed", getattr(fn, "__name__", fn))
        st.error(t("error.unexpected", detail=e))
    return None

def get_status() -> dict:
    """Local status for the sidebar — no HTTP, no backend process."""
    service = get_service()
    return {
        "bugs_loaded": len(service.get_bugs()),
        "daily_requests_used": service.get_daily_request_count(),
        "daily_requests_limit": config.MAX_DAILY_REQUESTS,
        "mock_mode": config.USE_MOCK_DATA,
    }
