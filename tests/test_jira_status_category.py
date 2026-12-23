"""
Open or closed comes from Jira's status category, not from the status's name
(Faz 6E-3a, decision K1).

Jira Cloud writes names in the language of the account's profile, and a team can
name a status anything. Scoring knew three English names, so with a Turkish
profile every bug counted as open and every priority as unknown: with the sample
data all six module scores moved and two changed level.

NOT CHECKED AGAINST A LIVE JIRA. That the two headers make Jira answer in English
is Atlassian's documentation; the category keys are the documented ones. The live
check belongs to the user's own run in 6E-3b+3c. An unknown or missing category
therefore falls back to the name, which is what a bugs.json from before 6E-3a has.
"""

import pytest

from defect_risk_analyzer.adapters.vector_store import build_document, build_metadata
from defect_risk_analyzer.core import scoring
from defect_risk_analyzer.jira_client import JiraClient, normalize_webhook_issue


@pytest.fixture
def jira() -> JiraClient:
    return JiraClient(
        url="https://jira.example.invalid", email="tester@example.invalid",
        api_token="test-key", project_key="AP",
    )


def _issue(name, category) -> dict:
    status = {"name": name}
    if category is not None:
        status["statusCategory"] = category
    return {"key": "AP-1", "fields": {"summary": "s", "status": status}}


def _open(bug: dict) -> int:
    (stats,) = scoring.calculate_module_stats([bug]).values()
    return stats["open_bugs"]


def test_the_client_asks_jira_for_english_names(jira):
    """Jira Cloud ignores Accept-Language unless the second header comes with it."""
    headers = jira._session.headers
    assert (headers["Accept-Language"], headers["X-Force-Accept-Language"]) == ("en", "true")


@pytest.mark.parametrize("source", ["sync", "webhook"])
@pytest.mark.parametrize(
    "name,key,is_open",
    [
        ("Won't Do", "done", 0), ("Bitti", "done", 0), ("Done", "done", 0),
        ("Yapılacaklar", "new", 1), ("QA", "indeterminate", 1),
        # The category wins over the name in both directions.
        ("Closed", "indeterminate", 1), ("Closed", "new", 1), ("Open", "done", 0),
    ],
)
def test_the_category_decides_whatever_the_status_is_called(jira, source, name, key, is_open):
    issue = _issue(name, {"id": 1, "key": key})
    bug = jira._normalize_issue(issue) if source == "sync" else normalize_webhook_issue(issue)

    assert (bug["status"], bug["status_category"]) == (name, key), "the name is kept"
    assert _open(bug) == is_open


@pytest.mark.parametrize(
    "category", [None, "done", [], {}, {"key": None}, {"key": 3}, {"key": "undefined"}],
    ids=["missing", "text", "list", "empty", "key-null", "key-number", "key-undefined"],
)
@pytest.mark.parametrize("name,is_open", [("Closed", 0), ("Open", 1)])
def test_without_a_known_category_the_name_decides(jira, category, name, is_open):
    bug = jira._normalize_issue(_issue(name, category))
    assert _open(bug) == is_open
    assert isinstance(bug["status_category"], str), "GET /bugs: text, whatever Jira sent"


@pytest.mark.parametrize("name,is_open", [("Closed", 0), ("RESOLVED", 0), ("Won't Do", 1)])
def test_a_bug_saved_before_the_field_existed_scores_as_it_did(name, is_open):
    assert _open({"status": name}) == is_open


def test_an_issue_without_a_status_is_open_and_has_no_category(jira):
    bug = jira._normalize_issue({"key": "AP-1", "fields": {"status": None}})
    assert (bug["status"], bug["status_category"], _open(bug)) == ("Open", "", 1)


def test_the_new_field_does_not_reindex_a_bug(jira):
    """The vector store compares document and metadata; neither carries the field."""
    bug = jira._normalize_issue(_issue("Done", {"key": "done"}))
    old = {k: v for k, v in bug.items() if k != "status_category"}
    assert (build_document(bug), build_metadata(bug)) == (build_document(old), build_metadata(old))
