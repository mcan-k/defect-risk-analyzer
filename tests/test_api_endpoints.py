"""
What every endpoint of api.py answers today, over HTTP (Faz 6E-2, PR 18).

PINS TODAY'S BEHAVIOUR. Nothing here says an answer is the best one, only that
it is the one a client gets; changing a status code or a body is a user decision
first. The suite reached api.py in pieces before this file: POST /refresh
(tests/test_api_refresh.py), the fixed 500 sentences
(tests/test_api_error_responses.py), and the results files' failure modes
(tests/test_failed_result_writes.py, tests/test_llm_output_validation.py). What
was left is here: the 4xx and 429 branches, /reload-config, /rate-limit, /bugs,
the success bodies, startup, and the API key on every route — every earlier HTTP
test of an endpoint's body overrides the key dependency, so dropping it from a
route turned almost nothing red.

FOUR DEFECTS MEASURED WHILE WRITING IT are xfail(strict) at the end (K-E3): the
fix is another PR's, and what the claims ask for fits more than one fix.

THE REAL KEY CHECK RUNS. Requests carry X-API-Key against a synthetic
config.API_KEY instead of overriding the dependency.

Isolation: `api.analyzer` is swapped through monkeypatch for a service with a
stub LLM, a stub vector store and a repository in tmp_path. No network, no
ChromaDB, no Jira, no real `.env`; the lifespan runs only in the startup tests,
with `config.init` replaced.
"""

import logging
import runpy
import sys
import types
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from test_analysis_service_breaker import (  # sibling modules, not a package
    BUGS,
    StubAnonymizer,
    StubLLM,
    StubVectorStore,
)
from test_failed_result_writes import WEBHOOK_BUG, _repository
from test_pattern_detector import StubCollection

from defect_risk_analyzer import api, config, jira_client
from defect_risk_analyzer.jira_client import FetchResult
from defect_risk_analyzer.llm_provider import LLMError, RateLimitError
from defect_risk_analyzer.services import analysis_service
from defect_risk_analyzer.services.analysis_service import AnalysisService

KEY = "test-key"

#: Every route that needs the key: (method, path with a value in it).
PROTECTED = [
    ("POST", "/reload-config"),
    ("GET", "/rate-limit"),
    ("POST", "/analyze"),
    ("POST", "/analyze/bulk"),
    ("GET", "/patterns"),
    ("GET", "/patterns/AP-1/duplicates"),
    ("GET", "/risks"),
    ("POST", "/refresh"),
    ("GET", "/bugs"),
    ("GET", "/results"),
    ("GET", "/results/webhook"),
    ("GET", "/blind-spots"),
    ("POST", "/webhook/jira"),
]
#: Every route that does not: the health check and FastAPI's own documentation.
PUBLIC = ["/health", "/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc"]

# The environment names config.reload() reads.
SETTINGS = [
    "JIRA_URL", "JIRA_EMAIL", "JIRA_API_TOKEN", "JIRA_PROJECT_KEY", "LLM_PROVIDER",
    "GROQ_API_KEY", "OPENAI_API_KEY", "LLM_MODEL", "API_KEY", "MAX_DAILY_REQUESTS",
    "GROQ_SLEEP", "MAX_RETRIES", "USE_MOCK_DATA", "ANONYMIZE_DATA", "DRA_LANGUAGE",
    "API_HOST", "API_PORT", "STREAMLIT_PORT", "LOG_LEVEL",
]


class SpokenLLM(StubLLM):
    """StubLLM with an answer that fills every field the LLM supplies."""

    def analyze(self, system_prompt, user_prompt):
        super().analyze(system_prompt, user_prompt)
        return {
            "reasoning": "because",
            "affected_modules": ["Payment"],
            "test_scenarios": ["retry the payment"],
            "recommended_actions": ["add a test"],
        }


class StoreWithCollection(StubVectorStore):
    """StubVectorStore plus the collection the pattern endpoints read."""

    def __init__(self, bugs):
        self.collection = StubCollection(bugs)


@pytest.fixture(autouse=True)
def _config(monkeypatch):
    monkeypatch.setattr(config, "API_KEY", KEY)
    monkeypatch.setattr(config, "GROQ_SLEEP", 0)
    monkeypatch.setattr(config, "MAX_DAILY_REQUESTS", 50)


@pytest.fixture
def service_with(monkeypatch, tmp_path):
    """Put a service behind the endpoints: `service_with(llm, bugs=…, store=…)`."""

    def _build(llm=None, bugs=BUGS, store=None):
        service = AnalysisService(
            vector_store=store or StubVectorStore(),
            repository=_repository(tmp_path),
            anonymizer=StubAnonymizer(),
            llm=llm or SpokenLLM(),
        )
        service.load_bugs([dict(bug) for bug in bugs], index=False)
        monkeypatch.setattr(api, "analyzer", service)
        return service

    return _build


@pytest.fixture
def client(service_with):
    service_with()
    return TestClient(api.app, raise_server_exceptions=False, headers={"X-API-Key": KEY})


def _without(body: dict, *names: str) -> dict:
    return {k: v for k, v in body.items() if k not in names}


# ---------------------------------------------------------------------------
# The API key
# ---------------------------------------------------------------------------

class Untouchable:
    """An analyzer no refused request may reach."""

    def __getattr__(self, name):
        raise AssertionError(f"a refused request reached analyzer.{name}")


@pytest.mark.parametrize("method,path", PROTECTED, ids=[f"{m} {p}" for m, p in PROTECTED])
def test_a_protected_route_refuses_every_request_without_the_right_key(
    monkeypatch, method, path
):
    monkeypatch.setattr(api, "analyzer", Untouchable())
    monkeypatch.setattr(config, "reload", lambda: pytest.fail("config was reloaded"))
    client = TestClient(api.app)

    missing = client.request(method, path)
    wrong = client.request(method, path, headers={"X-API-Key": "wrong"})
    monkeypatch.setattr(config, "API_KEY", "")
    monkeypatch.setattr(config, "UNREADABLE_SECRETS", frozenset())
    keyless_server = client.request(method, path, headers={"X-API-Key": ""})

    assert (missing.status_code, missing.json()) == (
        401, {"detail": "X-API-Key header is missing."}
    )
    assert (wrong.status_code, wrong.json()) == (403, {"detail": "Invalid API key."})
    assert (keyless_server.status_code, keyless_server.json()) == (
        503, {"detail": "Server has no API key configured. Set API_KEY in .env."}
    )


def test_every_route_is_listed_as_protected_or_public():
    """A new route has to be put in one of the two lists above; one added
    without the key dependency cannot slip in unnoticed."""
    routes = {
        (method, route.path)
        for route in api.app.routes
        for method in route.methods - {"HEAD"}
    }

    assert routes == {
        (method, path.replace("AP-1", "{bug_key}")) for method, path in PROTECTED
    } | {("GET", path) for path in PUBLIC}


@pytest.mark.parametrize("path", PUBLIC)
def test_a_public_route_answers_without_a_key_even_on_a_keyless_server(
    client, monkeypatch, path
):
    monkeypatch.setattr(config, "API_KEY", "")

    assert TestClient(api.app).get(path).status_code == 200


def test_a_browser_on_any_origin_may_call_the_api(client):
    """CORS as it is configured: every origin, method and header. The key is a
    header, not a cookie, so the origin alone opens nothing."""
    origin = "http://dashboard.example"

    preflight = client.options("/analyze", headers={
        "Origin": origin,
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "X-API-Key",
    })
    answer = client.get("/health", headers={"Origin": origin})

    assert preflight.status_code == 200
    assert "POST" in preflight.headers["access-control-allow-methods"]
    assert preflight.headers["access-control-allow-headers"] == "X-API-Key"
    for response in (preflight, answer):
        assert response.headers["access-control-allow-origin"] in ("*", origin)
        assert response.headers["access-control-allow-credentials"] == "true"


# ---------------------------------------------------------------------------
# GET /health, GET /rate-limit
# ---------------------------------------------------------------------------

def _configure(monkeypatch, *, jira: bool, llm: bool, mock: bool) -> None:
    for name in ("JIRA_URL", "JIRA_EMAIL", "JIRA_API_TOKEN", "JIRA_PROJECT_KEY"):
        monkeypatch.setattr(config, name, "set" if jira else "")
    monkeypatch.setattr(config, "LLM_PROVIDER", "groq")
    monkeypatch.setattr(config, "GROQ_API_KEY", "set" if llm else "")
    monkeypatch.setattr(config, "USE_MOCK_DATA", mock)


@pytest.mark.parametrize(
    "jira,llm,mock",
    [(True, False, False), (False, True, False), (False, False, True)],
    ids=["jira", "llm", "mock"],
)
def test_health_reports_each_setting_and_the_counts(client, monkeypatch, jira, llm, mock):
    _configure(monkeypatch, jira=jira, llm=llm, mock=mock)
    monkeypatch.setattr(config, "MAX_DAILY_REQUESTS", 7)
    client.post("/analyze", json={"bug_key": "AP-1"})

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "jira_configured": jira,
        "llm_configured": llm,
        "mock_mode": mock,
        "bugs_loaded": 3,
        "daily_requests_used": 1,
        "daily_requests_limit": 7,
    }


@pytest.mark.parametrize("limit,remaining", [(7, 5), (2, 0), (1, 0)])
def test_rate_limit_counts_down_and_stops_at_zero(client, monkeypatch, limit, remaining):
    """A limit lowered below what was already used leaves 0, not a negative."""
    client.post("/analyze/bulk", json={"bug_keys": ["AP-1", "AP-2"]})
    monkeypatch.setattr(config, "MAX_DAILY_REQUESTS", limit)

    response = client.get("/rate-limit")

    assert response.status_code == 200
    assert _without(response.json(), "resets_at") == {
        "daily_used": 2, "daily_limit": limit, "remaining": remaining,
    }


def test_rate_limit_resets_at_the_next_local_midnight(client, monkeypatch):
    class NewYearsEve(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 31, 23, 59, 58, 123456)

    monkeypatch.setattr(api, "datetime", NewYearsEve)

    assert client.get("/rate-limit").json()["resets_at"] == "2027-01-01T00:00:00"


# ---------------------------------------------------------------------------
# POST /reload-config
# ---------------------------------------------------------------------------

@pytest.fixture
def write_env(monkeypatch, tmp_path):
    """A throwaway `.env` for the real config.reload(), with everything reload()
    writes — config's settings, the credential store's globals, os.environ —
    recorded first, so nothing leaks into another module (conftest docstring)."""
    for name, value in list(vars(config).items()):
        if name.isupper() or name.startswith("_secret_store"):
            monkeypatch.setattr(config, name, value)
    for name in SETTINGS:
        monkeypatch.setenv(name, "")  # records "was absent"; see test_config_secret_store
        monkeypatch.delenv(name)
    env_file = tmp_path / "settings.env"
    monkeypatch.setattr(config, "ENV_FILE", env_file)

    def _write(**values):
        lines = {"API_KEY": KEY, "GROQ_SLEEP": "0"} | values
        env_file.write_text("".join(f"{k}={v}\n" for k, v in lines.items()), encoding="utf-8")

    return _write


JIRA_ENV = {
    "JIRA_URL": "https://jira.example", "JIRA_EMAIL": "a@example.com",
    "JIRA_API_TOKEN": "synthetic-jira-token", "JIRA_PROJECT_KEY": "AP",
}


@pytest.mark.parametrize(
    "env,answer",
    [
        (
            {**JIRA_ENV, "LLM_PROVIDER": "openai"},
            {"jira_configured": True, "llm_configured": False,
             "llm_provider": "openai", "mock_mode": False},
        ),
        (
            {"GROQ_API_KEY": "synthetic-groq-key"},
            {"jira_configured": False, "llm_configured": True,
             "llm_provider": "groq", "mock_mode": False},
        ),
        (
            {"USE_MOCK_DATA": "true"},
            {"jira_configured": False, "llm_configured": False,
             "llm_provider": "groq", "mock_mode": True},
        ),
    ],
    ids=["jira", "llm", "mock"],
)
def test_reload_config_answers_with_what_the_env_file_now_says(
    client, write_env, caplog, env, answer
):
    write_env(**env)

    with caplog.at_level(logging.INFO):
        response = client.post("/reload-config")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", **answer}
    assert "synthetic-" not in response.text + caplog.text, "a credential was shown"
    assert KEY not in response.text + caplog.text, "the API key was shown"


def test_reload_config_makes_the_next_analysis_use_a_new_provider(
    client, write_env, monkeypatch
):
    class NewLLM(StubLLM):
        def analyze(self, system_prompt, user_prompt):
            return super().analyze(system_prompt, user_prompt) | {"reasoning": "new provider"}

    monkeypatch.setattr(analysis_service, "create_llm_provider", NewLLM)
    write_env()

    before = client.post("/analyze", json={"bug_key": "AP-1"}).json()["reasoning"]
    client.post("/reload-config")
    after = client.post("/analyze", json={"bug_key": "AP-1"}).json()["reasoning"]

    assert (before, after) == ("because", "new provider")


def test_reload_config_puts_a_changed_api_key_into_force(client, write_env):
    write_env(API_KEY="rotated-key")

    assert client.post("/reload-config").status_code == 200

    assert client.get("/bugs").status_code == 403
    assert client.get("/bugs", headers={"X-API-Key": "rotated-key"}).status_code == 200


@pytest.mark.parametrize("value", ["", "abc"], ids=["empty", "not-a-number"])
def test_a_groq_sleep_nobody_can_use_does_not_stop_the_reload(
    client, write_env, monkeypatch, value
):
    """Faz 7a, decision 4a. It was a plain-text 500 with the provider already
    new (read before GROQ_SLEEP) and the mock mode still old (read after it)."""
    monkeypatch.setattr(config, "LLM_PROVIDER", "groq")
    monkeypatch.setattr(config, "USE_MOCK_DATA", False)
    write_env(LLM_PROVIDER="openai", GROQ_SLEEP=value, USE_MOCK_DATA="true")

    response = client.post("/reload-config")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok", "jira_configured": False, "llm_configured": False,
        "llm_provider": "openai", "mock_mode": True,
    }
    assert config.GROQ_SLEEP == 2.0


# ---------------------------------------------------------------------------
# POST /analyze
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "request_body", [{"bug_key": "AP-2"}, {"bug_key": "AP-2", "query": "Frontend"}],
    ids=["key", "key-and-query"],
)
def test_analyze_by_key_answers_the_full_result(service_with, client, request_body):
    """With both given, the key wins and the query is not used."""
    service = service_with()
    score = service.calculate_risk_score(service.calculate_module_stats()["Payment"])

    response = client.post("/analyze", json=request_body)

    assert response.status_code == 200
    body = response.json()
    datetime.fromisoformat(body["analyzed_at"])
    assert score > 0
    assert _without(body, "analyzed_at", "risk_level") == {
        "bug_key": "AP-2",
        "query": "second",
        "risk_score": score,
        "reasoning": "because",
        "affected_modules": ["Payment"],
        "test_scenarios": ["retry the payment"],
        "recommended_actions": ["add a test"],
        "source": "live_analysis",
        "persisted": True,
    }
    assert body["risk_level"] == service.calculate_risk_for_query("Payment")[1]


def test_analyze_by_text_has_no_bug_key_and_takes_the_module_named_in_it(service_with, client):
    service = service_with()
    score, level, module = service.calculate_risk_for_query("Payment is slow")
    assert (module, score > 0) == ("Payment", True)

    response = client.post("/analyze", json={"query": "Payment is slow"})

    assert response.status_code == 200
    body = response.json()
    assert (body["bug_key"], body["query"], body["risk_score"], body["risk_level"]) == (
        None, "Payment is slow", score, level
    )


@pytest.mark.parametrize(
    "request_body,status,detail",
    [
        ({}, 400, "Provide either 'bug_key' or 'query'."),
        ({"bug_key": "", "query": ""}, 400, "Provide either 'bug_key' or 'query'."),
        ({"bug_key": "NOPE-1"}, 404, "Bug 'NOPE-1' not found in loaded data."),
    ],
    ids=["nothing", "both-empty", "unknown-key"],
)
def test_a_refused_analyze_says_why_and_costs_no_llm_call(
    service_with, client, request_body, status, detail
):
    llm = SpokenLLM()
    service_with(llm)

    response = client.post("/analyze", json=request_body)

    assert (response.status_code, response.json()) == (status, {"detail": detail})
    assert llm.calls == 0


RATE_LIMITED = [("/analyze", {"bug_key": "AP-1"}), ("/webhook/jira", WEBHOOK_BUG)]


@pytest.mark.parametrize("path,request_body", RATE_LIMITED, ids=["analyze", "webhook"])
def test_the_daily_limit_is_a_429_and_costs_no_llm_call(
    service_with, client, monkeypatch, path, request_body
):
    llm = SpokenLLM()
    service_with(llm)
    monkeypatch.setattr(config, "MAX_DAILY_REQUESTS", 1)
    assert client.post(path, json=request_body).status_code == 200

    response = client.post(path, json=request_body)

    assert response.status_code == 429
    assert response.json() == {
        "detail": "Daily LLM request limit reached (1). Resets at midnight."
    }
    assert llm.calls == 1


@pytest.mark.parametrize("path,request_body", RATE_LIMITED, ids=["analyze", "webhook"])
def test_the_providers_own_rate_limit_is_a_429_with_its_text(
    service_with, client, path, request_body
):
    service_with(SpokenLLM(RateLimitError("Rate limit hit. Try again in 9s."), fail_on_call=1))

    response = client.post(path, json=request_body)

    assert (response.status_code, response.json()) == (
        429, {"detail": "Rate limit hit. Try again in 9s."}
    )


@pytest.mark.parametrize(
    "path,request_body,location",
    [
        ("/analyze", {"bug_key": 5}, ["body", "bug_key"]),
        ("/analyze", {"query": ["x"]}, ["body", "query"]),
        ("/analyze/bulk", {}, ["body", "bug_keys"]),
        ("/analyze/bulk", {"bug_keys": []}, ["body", "bug_keys"]),
        ("/analyze/bulk", {"bug_keys": ["AP-1", 2]}, ["body", "bug_keys", 1]),
        ("/webhook/jira", {"webhookEvent": None, "issue": {}}, ["body", "webhookEvent"]),
        ("/webhook/jira", {"timestamp": 1766743200000}, ["body", "issue"]),
        ("/webhook/jira", {"webhookEvent": "jira:issue_created"}, ["body", "issue"]),
        ("/webhook/jira", {"webhookEvent": "jira:issue_created", "issue": None},
         ["body", "issue"]),
    ],
    ids=["analyze-key-type", "analyze-query-type", "bulk-missing", "bulk-empty",
         "bulk-item-type", "webhook-null-event", "webhook-no-event-no-issue",
         "webhook-no-issue", "webhook-null-issue"],
)
def test_a_body_of_the_wrong_shape_is_a_422_naming_the_field(
    service_with, client, path, request_body, location
):
    llm = SpokenLLM()
    service_with(llm)

    response = client.post(path, json=request_body)

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [location]
    assert llm.calls == 0


# ---------------------------------------------------------------------------
# POST /analyze/bulk
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "error,expected",
    [
        (None, {"analyzed": ["AP-1", "AP-2", "AP-3"], "skipped": ["NOPE-1"], "breaker": False}),
        (
            LLMError("provider down"),
            {"analyzed": ["AP-1", "AP-3"], "skipped": ["NOPE-1", "AP-2"], "breaker": False},
        ),
        (
            RateLimitError("quota spent"),
            {"analyzed": ["AP-1"], "skipped": ["NOPE-1", "AP-2", "AP-3"], "breaker": True},
        ),
    ],
    ids=["all-good", "one-llm-error", "rate-limited"],
)
def test_bulk_is_a_200_that_accounts_for_every_key(service_with, client, error, expected):
    """A rate limit is not a 429 here: the answer is 200 with the breaker flag."""
    service_with(SpokenLLM(error, fail_on_call=2))

    response = client.post(
        "/analyze/bulk", json={"bug_keys": ["AP-1", "NOPE-1", "AP-2", "AP-3"]}
    )

    assert response.status_code == 200
    body = response.json()
    assert _without(body, "results") == {
        "total": 4,
        "analyzed": len(expected["analyzed"]),
        "skipped": len(expected["skipped"]),
        "skipped_keys": expected["skipped"],
        "circuit_breaker_triggered": expected["breaker"],
        "persisted": True,
    }
    assert [r["bug_key"] for r in body["results"]] == expected["analyzed"]
    assert {(r["source"], r["reasoning"]) for r in body["results"]} == {
        ("bulk_analysis", "because")
    }


# ---------------------------------------------------------------------------
# POST /webhook/jira
# ---------------------------------------------------------------------------

def _webhook(event="jira:issue_created", **fields):
    issue = WEBHOOK_BUG["issue"]
    return {
        "webhookEvent": event,
        "issue": {**issue, "fields": {**issue["fields"], **fields}},
    }


@pytest.mark.parametrize(
    "event", ["jira:issue_deleted", "comment_created", "JIRA:ISSUE_CREATED", ""]
)
def test_any_other_webhook_event_is_a_400_and_costs_no_llm_call(service_with, client, event):
    llm = SpokenLLM()
    service_with(llm)

    response = client.post("/webhook/jira", json=_webhook(event))

    assert (response.status_code, response.json()) == (
        400, {"detail": f"Unsupported webhook event: {event}"}
    )
    assert llm.calls == 0


@pytest.mark.parametrize("event", ["jira:issue_created", "jira:issue_updated"])
@pytest.mark.parametrize("type_name", ["Bug", "BUG"])
def test_a_webhook_bug_is_analysed_and_joins_both_histories(client, event, type_name):
    response = client.post("/webhook/jira", json=_webhook(event, issuetype={"name": type_name}))

    assert response.status_code == 200
    body = response.json()
    assert (body["bug_key"], body["query"], body["reasoning"], body["source"]) == (
        "AP-9", "Login fails", "because", "webhook"
    )
    assert body["risk_score"] > 0, "scored by its component, Authentication"
    saved = [_without(body, "persisted")]
    assert client.get("/results").json() == saved
    assert client.get("/results/webhook").json() == saved


def _automation(**fields) -> dict:
    """What Jira Automation's "Send web request" sends as "Work item data (Jira
    format)": the shape of Atlassian's own example (read 2026-12-26), with made-up
    values. No webhookEvent, dates in milliseconds, and null for an empty list.
    """
    person = {"accountId": "a" * 24, "displayName": "Test User", "active": True}
    opened = 1766656800000  # 2025-12-25T10:00:00Z
    return {
        "issue": {
            "self": "https://example.atlassian.net/rest/api/2/issue/10009",
            "id": 10009,
            "key": "AP-9",
            "changelog": {"startAt": 0, "maxResults": 0, "total": 0, "histories": None},
            "fields": {
                "issuetype": {"id": 10004, "name": "Bug", "subtask": False, "fields": None},
                "project": {"id": 10000, "key": "AP", "name": "Test Project"},
                "summary": "Login fails",
                "description": "The login page answers 500.",
                "priority": {"id": 2, "name": "High", "namedValue": "High"},
                "status": {
                    "name": "To Do",
                    "statusCategory": {"id": 2, "key": "new", "name": "To Do"},
                },
                "components": None,
                "created": opened,
                "updated": opened,
                "reporter": person,
                **fields,
            },
            "renderedFields": None,
        },
        "comment": None,
        "user": person,
        "timestamp": opened + 1000,
    }


def test_a_jira_automation_request_is_analysed_without_an_event(client):
    """Until 7b-3 this was a 422: `webhookEvent` was required, and Automation,
    the only sender in Jira Cloud that can set the X-API-Key header, has none."""
    response = client.post("/webhook/jira", json=_automation())

    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["bug_key"], body["query"], body["reasoning"], body["source"]) == (
        "AP-9", "Login fails", "because", "webhook"
    )
    assert body["risk_score"] > 0
    assert client.get("/results/webhook").json() == [_without(body, "persisted")]


def test_a_jira_automation_request_for_another_type_is_skipped(service_with, client):
    llm = SpokenLLM()
    service_with(llm)

    response = client.post("/webhook/jira", json=_automation(issuetype={"name": "Task"}))

    assert response.status_code == 200
    assert response.json()["query"] == "Skipped non-bug issue type: Task"
    assert llm.calls == 0
    assert client.get("/results/webhook").json() == []


@pytest.mark.parametrize("key,status", [(None, 401), ("wrong", 403)])
def test_a_jira_automation_request_needs_the_key(service_with, key, status):
    llm = SpokenLLM()
    service_with(llm)
    headers = {"X-API-Key": key} if key else {}

    response = TestClient(api.app, headers=headers).post("/webhook/jira", json=_automation())

    assert response.status_code == status
    assert llm.calls == 0


@pytest.mark.parametrize(
    "issue,type_name",
    [({"key": "AP-10", "fields": {"issuetype": {"name": "Story"}}}, "Story"), ({}, "")],
    ids=["story", "no-type"],
)
def test_a_webhook_issue_that_is_not_a_bug_is_skipped_with_a_200(
    service_with, client, issue, type_name
):
    """The issue's key is not in the answer: bug_key is null."""
    llm = SpokenLLM()
    service_with(llm)

    response = client.post(
        "/webhook/jira", json={"webhookEvent": "jira:issue_created", "issue": issue}
    )

    assert response.status_code == 200
    assert _without(response.json(), "analyzed_at") == {
        "bug_key": None,
        "query": f"Skipped non-bug issue type: {type_name}",
        "risk_score": 0,
        "risk_level": "LOW",
        "reasoning": f"Issue type '{type_name}' is not a Bug. Skipped.",
        "affected_modules": [],
        "test_scenarios": [],
        "recommended_actions": [],
        "source": "webhook",
        "persisted": False,
    }
    assert llm.calls == 0


# ---------------------------------------------------------------------------
# The read-only data endpoints and POST /refresh
# ---------------------------------------------------------------------------

def test_bugs_returns_the_loaded_bugs_whole_and_in_order(client):
    response = client.get("/bugs")

    assert response.status_code == 200
    assert response.json() == BUGS


@pytest.mark.parametrize(
    "path,save,other",
    [
        ("/results", "upsert_result", "/results/webhook"),
        ("/results/webhook", "append_webhook_result", "/results"),
    ],
    ids=["results", "results-webhook"],
)
def test_a_results_endpoint_returns_its_own_records_untouched(
    client, tmp_path, path, save, other
):
    """No response model: a field the app does not know comes back as it is."""
    record = {"bug_key": "AP-1", "query": "şifre", "from_another_version": {"x": [1, None]}}
    assert client.get(path).json() == []
    assert getattr(_repository(tmp_path), save)(record) is True

    response = client.get(path)

    assert (response.status_code, response.json()) == (200, [record])
    assert client.get(other).json() == []


def test_risks_sums_up_the_loaded_bugs_and_the_saved_results(service_with, client):
    service = service_with()
    stats = service.calculate_module_stats()
    analysed = client.post("/analyze", json={"bug_key": "AP-1"}).json()

    response = client.get("/risks")

    assert response.status_code == 200
    body = response.json()
    assert _without(body, "module_risks", "defect_density") == {
        "total_bugs": 3, "analyzed_count": 1, "last_updated": analysed["analyzed_at"],
    }
    assert body["defect_density"] == {
        name: stats[name]["bug_density"] for name in ("Authentication", "Payment", "Frontend")
    }
    assert set(body["module_risks"]) == set(body["defect_density"])
    payment = body["module_risks"]["Payment"]
    score, level, _ = service.calculate_risk_for_query("Payment")
    assert payment == {"score": score, "level": level, "bug_count": 1, "open_count": 1}


def test_risks_with_no_data_is_an_empty_summary(service_with, client):
    service_with(bugs=[])

    response = client.get("/risks")

    assert (response.status_code, response.json()) == (200, {
        "total_bugs": 0, "analyzed_count": 0, "module_risks": {},
        "defect_density": {}, "last_updated": None,
    })


@pytest.mark.parametrize("mock", [True, False], ids=["mock", "jira"])
def test_refresh_replaces_the_bugs_and_reports_the_counts(client, monkeypatch, mock):
    monkeypatch.setattr(config, "USE_MOCK_DATA", mock)
    fresh = [dict(BUGS[1], key="NEW-1"), dict(BUGS[2], key="NEW-2")]
    monkeypatch.setattr(jira_client, "refresh_data", lambda: FetchResult(fresh))

    response = client.post("/refresh")

    assert (response.status_code, response.json()) == (200, {
        "status": "ok", "bugs_fetched": 2, "bugs_loaded": 2, "reindexed": True,
        "mock_mode": mock, "truncated": False,
    })
    assert [bug["key"] for bug in client.get("/bugs").json()] == ["NEW-1", "NEW-2"]


def test_a_refresh_that_brings_nothing_is_a_200_and_keeps_the_bugs(client, monkeypatch):
    monkeypatch.setattr(config, "USE_MOCK_DATA", False)
    monkeypatch.setattr(jira_client, "refresh_data", lambda: FetchResult([]))

    response = client.post("/refresh")

    assert (response.status_code, response.json()) == (200, {
        "status": "ok", "bugs_fetched": 0, "bugs_loaded": 0, "reindexed": False,
        "mock_mode": False, "truncated": False,
    })
    assert client.get("/bugs").json() == BUGS


# ---------------------------------------------------------------------------
# Patterns, duplicates, blind spots
# ---------------------------------------------------------------------------

CLUSTER = [
    {"key": "AP-1", "summary": "timeout", "description": "alfa",
     "component": "Payment", "priority": "High", "status": "Open"},
    {"key": "AP-2", "summary": "timeout", "description": "beta",
     "component": "Payment", "priority": "High", "status": "Open"},
]


def test_patterns_answers_the_clusters_without_the_bug_objects(service_with, client):
    service_with(bugs=CLUSTER, store=StoreWithCollection(CLUSTER))

    response = client.get("/patterns")

    assert response.status_code == 200
    (pattern,) = response.json()
    assert _without(pattern, "severity") == {
        "pattern_id": 1,
        "bug_keys": ["AP-1", "AP-2"],
        "common_keywords": ["timeout"],
        "common_component": "Payment",
        "common_priority": "High",
        "code": "pattern_theme",
        "params": {"bug_count": 2, "keywords": ["timeout"]},
        "bug_count": 2,
    }


def test_patterns_with_no_bugs_is_an_empty_list(service_with, client):
    service_with(bugs=[], store=StoreWithCollection([]))

    response = client.get("/patterns")

    assert (response.status_code, response.json()) == (200, [])


def test_duplicates_lists_the_other_bugs_with_their_similarity(service_with, client):
    service_with(bugs=CLUSTER, store=StoreWithCollection(CLUSTER))

    response = client.get("/patterns/AP-1/duplicates")

    assert (response.status_code, response.json()) == (200, {
        "bug_key": "AP-1",
        "potential_duplicates": [{"key": "AP-2", "similarity": 95.0}],
    })


def test_duplicates_of_an_unknown_bug_is_a_404(service_with, client):
    service_with(bugs=CLUSTER, store=StoreWithCollection(CLUSTER))

    response = client.get("/patterns/NOPE-1/duplicates")

    assert (response.status_code, response.json()) == (
        404, {"detail": "Bug 'NOPE-1' not found."}
    )


def test_blind_spots_drops_a_module_once_an_analysis_names_it(client):
    def unanalysed(response):
        assert response.status_code == 200
        return [spot["module"] for spot in response.json()["unanalyzed_risky_modules"]]

    before = client.get("/blind-spots")
    client.post("/analyze", json={"bug_key": "AP-2"})
    after = client.get("/blind-spots")

    assert unanalysed(before) == ["Payment", "Authentication"]
    assert unanalysed(after) == ["Authentication"]
    assert before.json()["summary"]["categories"]["unanalyzed_risky_modules"] == 2


# ---------------------------------------------------------------------------
# Startup and `python -m defect_risk_analyzer.api`
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "bugs,loaded,line",
    [
        (BUGS, 3, ("INFO", "Loaded 3 bugs into analyzer.")),
        ([], 0, ("WARNING", "No bugs loaded. Use /refresh or enable mock mode.")),
    ],
    ids=["bugs", "no-bugs"],
)
def test_startup_initialises_config_with_a_key_and_loads_the_bugs(
    service_with, monkeypatch, caplog, bugs, loaded, line
):
    service_with(bugs=[])
    steps = []
    monkeypatch.setattr(config, "init", lambda **kwargs: steps.append(("init", kwargs)))

    def load():
        steps.append(("load", {}))
        return [dict(bug) for bug in bugs]

    monkeypatch.setattr(api, "load_bugs_from_file", load)

    with caplog.at_level(logging.INFO, logger="defect_risk_analyzer.api"):
        with TestClient(api.app) as client:
            health = client.get("/health")

    assert steps == [("init", {"generate_api_key": True}), ("load", {})]
    assert (health.status_code, health.json()["bugs_loaded"]) == (200, loaded)
    assert line in [(r.levelname, r.getMessage()) for r in caplog.records]


@pytest.fixture
def run_as_main(monkeypatch):
    """Run api.py as `__main__` with uvicorn replaced: no server starts."""
    calls = []
    fake = types.ModuleType("uvicorn")
    fake.run = lambda *args, **kwargs: calls.append((args, kwargs))
    monkeypatch.setitem(sys.modules, "uvicorn", fake)

    def _run():
        runpy.run_path(api.__file__, run_name="__main__")
        return calls

    return _run


def test_running_the_module_starts_uvicorn_on_the_configured_address(run_as_main, monkeypatch):
    # Already initialised, so the module's own init() leaves these two alone.
    monkeypatch.setattr(config, "_initialized", True)
    monkeypatch.setattr(config, "API_HOST", "127.0.0.9")
    monkeypatch.setattr(config, "API_PORT", 9111)

    assert run_as_main() == [
        (
            ("defect_risk_analyzer.api:app",),
            {"host": "127.0.0.9", "port": 9111, "reload": True},
        )
    ]


def test_running_the_module_reads_the_address_from_the_env_file(
    run_as_main, write_env, monkeypatch
):
    """Faz 7a: `__main__` read config.API_HOST and API_PORT before config.init(),
    so it started on the defaults whatever `.env` said."""
    write_env(API_HOST="127.0.0.9", API_PORT="9111")
    monkeypatch.setattr(config, "_initialized", False)

    ((_, kwargs),) = run_as_main()

    assert (kwargs["host"], kwargs["port"]) == ("127.0.0.9", 9111)


@pytest.mark.parametrize(
    "env,host",
    [
        ({}, "127.0.0.1"),
        ({"API_HOST": ""}, "127.0.0.1"),
        ({"API_HOST": "0.0.0.0"}, "0.0.0.0"),
    ],
    ids=["not-set", "empty", "every-interface"],
)
def test_the_module_is_open_to_the_network_only_when_the_env_file_says_so(
    run_as_main, write_env, monkeypatch, env, host
):
    """Faz 7a, decision 3a. An empty host is the trap: uvicorn binds "" to every
    interface, so `API_HOST=` has to mean the default too."""
    write_env(**env)
    monkeypatch.setattr(config, "_initialized", False)

    ((_, kwargs),) = run_as_main()

    assert kwargs["host"] == host


# ---------------------------------------------------------------------------
# Defects measured at a0828c3, not fixed here (K-E3)
# ---------------------------------------------------------------------------

_DEBT = "KNOWN-DEBT.md, '6E-2 PR18 HTTP testlerinde ölçülen kusurlar'"


@pytest.mark.xfail(strict=True, reason=f"bare 500 on a malformed webhook issue: {_DEBT}")
@pytest.mark.parametrize(
    "fields",
    [None, {"issuetype": None}, {"issuetype": {"name": None}}, {"components": ["x"]}],
    ids=["fields-null", "issuetype-null", "issuetype-name-null", "component-not-an-object"],
)
def test_a_malformed_webhook_issue_gets_an_answer_the_api_wrote(client, fields):
    """Today the AttributeError escapes before the endpoint's try block: the
    caller gets a plain-text "Internal Server Error" and the api logger nothing.
    Any status will do, as long as it is JSON like every other answer."""
    body = _webhook(**(fields or {}))
    if fields is None:
        body["issue"]["fields"] = None

    response = client.post("/webhook/jira", json=body)

    assert response.headers["content-type"] == "application/json", response.text


@pytest.mark.xfail(strict=True, reason=f"a webhook answered 500 is saved anyway: {_DEBT}")
@pytest.mark.parametrize(
    "key,summary", [("AP-9", None), ("AP-9", 5), (9, "Login fails")],
    ids=["summary-null", "summary-number", "key-number"],
)
def test_a_webhook_that_is_answered_with_an_error_leaves_no_record(client, key, summary):
    """Today BugRiskResult refuses the type after both histories were written:
    500, and the record stays. 6E-2 PR17 checks the LLM's fields before the
    write, not the ones the webhook brings."""
    body = _webhook(summary=summary)
    body["issue"]["key"] = key

    status = client.post("/webhook/jira", json=body).status_code
    records = client.get("/results").json() + client.get("/results/webhook").json()

    assert status == 200 or records == [], (status, len(records))
