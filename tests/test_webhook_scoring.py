"""
A webhook's bug gets the score it would have after the next sync
(Faz 6E-3a, decision K2).

Until then the bug was not counted at all and not classified: without a component
it scored 0 LOW under "Unknown", and so did the first bug of a new module. The
status codes and the response's fields are the same as before; only the score and
the level moved (measured with 488 payloads, whole, incomplete and malformed).
"""

import json
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from test_analysis_service_breaker import StubAnonymizer, StubVectorStore
from test_failed_result_writes import _repository

from defect_risk_analyzer import api, config
from defect_risk_analyzer.jira_client import normalize_webhook_issue
from defect_risk_analyzer.services.analysis_service import AnalysisService

KEY = "test-key"


class _LLM:
    def __init__(self):
        self.prompt = ""

    def analyze(self, system_prompt, user_prompt):
        self.prompt = user_prompt
        return {"reasoning": "r", "affected_modules": [], "test_scenarios": [],
                "recommended_actions": []}


@pytest.fixture
def sample(sample_bugs_path) -> list[dict]:
    return json.loads(sample_bugs_path.read_text(encoding="utf-8"))


@pytest.fixture
def service_with(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "GROQ_SLEEP", 0)

    def _build(bugs):
        service = AnalysisService(
            vector_store=StubVectorStore(), repository=_repository(tmp_path),
            anonymizer=StubAnonymizer(), llm=_LLM(),
        )
        service.load_bugs([dict(bug) for bug in bugs], index=False)
        return service

    return _build


def _issue(key="AP-900", summary="Login çöküyor", **fields) -> dict:
    return {"key": key, "fields": {
        "issuetype": {"name": "Bug"}, "summary": summary, "description": "",
        "priority": {"name": "Highest"}, "status": {"name": "Open"},
        "components": [], "created": "2026-03-01T10:00:00.000+0300", **fields,
    }}


@pytest.mark.parametrize(
    "summary,component,module",
    [
        ("Login çöküyor", "Authentication", "Authentication"),
        ("Login olurken şifre hatası, oturum düşüyor", None, "Authentication"),
        ("Ödeme iki kez alındı, kredi kartı", None, "Payment"),
        ("Anlamsız metin", None, "Genel"),
        ("Uygulama açılmıyor", "Mobil", "Mobil"),
    ],
    ids=["named", "classified", "classified-payment", "matches-nothing", "new-module"],
)
def test_the_webhook_score_is_the_score_after_a_sync(
    service_with, sample, summary, component, module
):
    components = [{"name": component}] if component else []
    bug = normalize_webhook_issue(_issue(summary=summary, components=components))
    webhook = service_with(sample).analyze_bug_for_webhook(bug)

    synced = service_with([*sample, bug])
    assert synced.get_bug("AP-900")["component"] == module
    after = synced.analyze(bug_key="AP-900")

    assert (webhook["risk_score"], webhook["risk_level"]) == (
        after["risk_score"], after["risk_level"]
    )
    assert webhook["risk_score"] > 0


@pytest.mark.parametrize("days", [0, 29, 31])
def test_a_date_in_milliseconds_scores_like_the_same_date_as_text(service_with, sample, days):
    """Jira Automation sends `created` as a number. It was read as "no date", so
    a new bug did not count as recent: up to 36 points too low (2026-12-26)."""
    opened = datetime.now(UTC).replace(microsecond=0) - timedelta(days=days, hours=1)

    def score(bugs, created):
        issue = _issue(created=created, components=[{"name": "Mobil"}])
        bug = normalize_webhook_issue(issue)
        return service_with(bugs).analyze_bug_for_webhook(bug)["risk_score"]

    for bugs in ([], sample):
        assert score(bugs, int(opened.timestamp() * 1000)) == score(bugs, opened.isoformat())
    counts_as_recent = score(sample, opened.isoformat()) > score(sample, "")
    assert counts_as_recent is (days < 30), "sanity: the date matters to this score"


@pytest.mark.parametrize(
    "value,expected",
    [
        (1766656800000, "2025-12-25T10:00:00+00:00"),
        (1766656800123.0, "2025-12-25T10:00:00.123000+00:00"),
        ("2026-03-01T10:00:00.000+0300", "2026-03-01T10:00:00.000+0300"),
        (10**30, ""), (True, True), (None, None),
    ],
    ids=str,
)
def test_only_a_number_is_read_as_milliseconds(value, expected):
    assert normalize_webhook_issue(_issue(created=value))["created"] == expected


def test_a_bug_that_is_already_loaded_is_not_counted_twice(service_with, sample):
    """An "updated" event with unchanged content leaves every module as it was."""
    service = service_with(sample)
    now = {
        module: service.calculate_risk_score(stats)
        for module, stats in service.calculate_module_stats().items()
    }
    for bug in sample:
        assert service.analyze_bug_for_webhook(bug)["risk_score"] == now[bug["component"]], bug
        total = f"Total bugs: {sum(b['component'] == bug['component'] for b in sample)}"
        assert total in service._llm.prompt, "the LLM reads the same count"


def test_the_new_content_replaces_the_loaded_bug(service_with, sample):
    """Closed and moved to another module: the old copy counts in neither."""
    moved = next(b for b in sample if b["component"] == "Authentication" and b["status"] == "Open")
    event = {**moved, "component": "Payment", "status": "Closed"}

    score = service_with(sample).analyze_bug_for_webhook(event)["risk_score"]

    synced = service_with([event if b["key"] == moved["key"] else b for b in sample])
    assert score == synced.analyze(bug_key=moved["key"])["risk_score"]
    doubled = service_with([*sample, event])
    assert score != doubled.calculate_risk_for_query("Payment")[0], "sanity: a double count shows"


def test_the_event_changes_no_loaded_bug_no_file_and_no_density(
    service_with, sample, monkeypatch, tmp_path
):
    bugs_file = tmp_path / "bugs.json"
    bugs_file.write_text("[]", encoding="utf-8")
    monkeypatch.setattr(config, "BUGS_FILE", bugs_file)
    service = service_with(sample)
    before, risks = json.dumps(service.get_bugs()), service.get_risk_summary()["module_risks"]
    event = normalize_webhook_issue(_issue())
    sent = dict(event)

    service.analyze_bug_for_webhook(event)

    assert event == sent, "the caller's bug is not modified"
    assert json.dumps(service.get_bugs()) == before
    assert bugs_file.read_text(encoding="utf-8") == "[]"
    assert service.get_risk_summary()["module_risks"] == risks
    assert {m: d["total_bugs"] for m, d in service.get_defect_density().items()} == {
        m: r["bug_count"] for m, r in risks.items()
    }


@pytest.mark.parametrize("anonymize", [True, False])
def test_the_llm_is_told_the_module_the_bug_was_scored_by(
    service_with, sample, monkeypatch, anonymize
):
    monkeypatch.setattr(config, "ANONYMIZE_DATA", anonymize)
    service = service_with(sample)
    service.analyze_bug_for_webhook(normalize_webhook_issue(_issue()))
    assert "Module/Component: Authentication" in service._llm.prompt


@pytest.mark.parametrize(
    "fields",
    [
        {"priority": None}, {"priority": {"name": None}}, {"priority": {"name": ["x"]}},
        {"status": None}, {"status": {"name": None}}, {"status": {"name": 5}},
        {"created": None}, {"created": 5}, {"created": "not a date"}, {"description": None},
        {"components": None}, {"components": [{"name": None}]}, {"components": [{"name": 5}]},
        {"status": {"name": "Open", "statusCategory": ["x"]}},
    ],
    ids=str,
)
def test_an_incomplete_payload_is_still_answered(service_with, sample, monkeypatch, fields):
    """The score now reads fields the webhook used to ignore; 200 stays 200."""
    monkeypatch.setattr(api, "analyzer", service_with(sample))
    monkeypatch.setattr(config, "API_KEY", KEY)
    client = TestClient(api.app, raise_server_exceptions=False, headers={"X-API-Key": KEY})

    response = client.post(
        "/webhook/jira", json={"webhookEvent": "jira:issue_updated", "issue": _issue(**fields)}
    )

    assert response.status_code == 200, response.text
    assert response.json()["risk_score"] > 0
