"""
An LLM answer with a field of the wrong type is not written to disk (6E-2 PR17).

Measured at 0e53cf6 with a stub LLM: `affected_modules`, `test_scenarios`,
`recommended_actions` and `reasoning` went from the answer to the results file
unchecked, and `BugRiskResult` looked at them only after the write. So POST
/analyze answered 400 and POST /analyze/bulk and /webhook/jira 500 — while the
record stayed on disk (in both files for a webhook), replacing the bug's
previous good one. With `affected_modules` null, a number, or an array holding
arrays or objects, every GET /blind-spots after it answered 500.

User decision 3a (2026-12-22): such an answer is not saved. Nothing the three
endpoints say changes — any change to an HTTP status code or body is a user
decision first — so each test here pins the answer next to the files.

Fields READ from a file somebody edited by hand are a different decision (3a,
2026-12-21: v1.1) and not covered here.
"""

import json
import logging

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from test_analysis_service_breaker import (  # sibling modules, not a package
    BUGS,
    StubAnonymizer,
    StubVectorStore,
)
from test_failed_result_writes import WEBHOOK_BUG, _repository

from defect_risk_analyzer import api, config
from defect_risk_analyzer.anonymizer import DataAnonymizer
from defect_risk_analyzer.api_auth import require_api_key
from defect_risk_analyzer.api_models import BugRiskResult
from defect_risk_analyzer.services.analysis_service import AnalysisService

GOOD = {
    "reasoning": "Şifre akışı kırılgan.",
    "affected_modules": ["Payment"],
    "test_scenarios": ["retry"],
    "recommended_actions": ["add a test"],
}

# (field, value, what the log calls it)
_LIST = "array of strings"
WRONG = [
    ("affected_modules", None, _LIST, "null"),
    ("affected_modules", 5, _LIST, "number"),
    ("affected_modules", True, _LIST, "boolean"),
    ("affected_modules", "Payment", _LIST, "string"),
    ("affected_modules", {"a": 1}, _LIST, "object"),
    ("affected_modules", ["ok", 1, None, 2], _LIST, "array containing null, number"),
    ("affected_modules", [["x"]], _LIST, "array containing array"),
    ("test_scenarios", None, _LIST, "null"),
    ("test_scenarios", "retry", _LIST, "string"),
    ("test_scenarios", ["ok", {"step": 1}], _LIST, "array containing object"),
    ("recommended_actions", None, _LIST, "null"),
    ("recommended_actions", "add a test", _LIST, "string"),
    ("recommended_actions", ["ok", False], _LIST, "array containing boolean"),
    ("reasoning", None, "string", "null"),
    ("reasoning", 5, "string", "number"),
    ("reasoning", ["because"], "string", "array"),
    ("reasoning", {"why": "because"}, "string", "object"),
]
WRONG_IDS = [f"{field}-{found.replace(' ', '-')}" for field, _, _, found in WRONG]

ENDPOINTS = {
    "analyze": ("/analyze", {"bug_key": "AP-1"}),
    "analyze-bulk": ("/analyze/bulk", {"bug_keys": ["AP-1"]}),
    "webhook": ("/webhook/jira", WEBHOOK_BUG),
}

# What was on disk before: compact on purpose, so that rewriting a file — even
# with the same content — changes its bytes. AP-1 and AP-9 are the bugs the
# requests analyse: their old records must survive.
_OLD_RESULTS = [
    {"bug_key": "AP-1", "affected_modules": ["Authentication"], "analyzed_at": "2026-01-01"},
    {"bug_key": "AP-2", "affected_modules": [], "analyzed_at": "2026-01-02"},
    {"bug_key": "AP-9", "affected_modules": [], "analyzed_at": "2026-01-03"},
]
_OLD_WEBHOOK = [{"bug_key": "AP-9", "affected_modules": [], "analyzed_at": "2026-01-03"}]


class AnsweringLLM:
    """Gives the answers in order, one per call."""

    def __init__(self, *answers):
        self._answers = list(answers)

    def analyze(self, system_prompt, user_prompt):
        return self._answers.pop(0)


def _files(directory):
    """Name to content, without the empty lock file (6E-3e)."""
    return {p.name: p.read_bytes() for p in directory.iterdir() if p.name != "results.lock"}


@pytest.fixture
def data_dir(tmp_path):
    directory = tmp_path / "data"
    directory.mkdir()
    for name, content in (
        ("analysis_results.json", _OLD_RESULTS),
        ("webhook_results.json", _OLD_WEBHOOK),
        ("defect_density.json", {"Authentication": {"bug_density": 0.5}}),
    ):
        (directory / name).write_text(json.dumps(content), encoding="utf-8", newline="\n")
    return directory


@pytest.fixture(autouse=True)
def _no_api_key_no_sleep(monkeypatch):
    monkeypatch.setitem(api.app.dependency_overrides, require_api_key, lambda: "test-key")
    monkeypatch.setattr(config, "GROQ_SLEEP", 0)


@pytest.fixture
def service_for(data_dir):
    def _build(*answers, anonymizer=None, bugs=BUGS):
        service = AnalysisService(
            vector_store=StubVectorStore(),
            repository=_repository(data_dir),
            anonymizer=anonymizer or StubAnonymizer(),
            llm=AnsweringLLM(*answers),
        )
        service.load_bugs([dict(bug) for bug in bugs], index=False)
        return service

    return _build


@pytest.fixture
def client_for(monkeypatch, service_for):
    def _build(*answers, **kwargs):
        monkeypatch.setattr(api, "analyzer", service_for(*answers, **kwargs))
        return TestClient(api.app, raise_server_exceptions=False)

    return _build


def _todays_answer(endpoint, wrong):
    """What the endpoint said at 0e53cf6 — measured, and rebuilt here without
    the service: /analyze carries BugRiskResult's own message."""
    if endpoint == "analyze":
        with pytest.raises(ValidationError) as caught:
            BugRiskResult(query="q", risk_score=0, risk_level="LOW", **wrong)
        return 400, json.dumps({"detail": str(caught.value)})
    if endpoint == "analyze-bulk":
        return 500, "Internal Server Error"
    return 500, json.dumps({"detail": api.WEBHOOK_FAILED_DETAIL})


def _body(response):
    try:
        return response.json()
    except json.JSONDecodeError:
        return response.text


def _service_warnings(caplog):
    return [
        r.getMessage()
        for r in caplog.records
        if r.levelno == logging.WARNING and r.name.startswith("defect_risk_analyzer")
    ]


# ---------------------------------------------------------------------------
# The answer stays, the files stay
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("field,value,expected,found", WRONG, ids=WRONG_IDS)
@pytest.mark.parametrize("endpoint", ENDPOINTS)
def test_a_wrong_type_is_answered_as_before_and_no_file_changes(
    client_for, data_dir, endpoint, field, value, expected, found
):
    path, body = ENDPOINTS[endpoint]
    before = _files(data_dir)

    response = client_for({**GOOD, field: value}).post(path, json=body)

    status, text = _todays_answer(endpoint, {field: value})
    assert response.status_code == status, response.text
    assert _body(response) == (text if endpoint == "analyze-bulk" else json.loads(text))
    assert _files(data_dir) == before


def test_a_mixed_batch_saves_the_good_results_and_only_those(client_for, data_dir):
    """One bad item still turns the whole answer into a 500, as before; the old
    record of the bad one is the one that stays."""
    client = client_for(GOOD, {**GOOD, "affected_modules": None}, GOOD)

    response = client.post("/analyze/bulk", json={"bug_keys": ["AP-1", "AP-2", "AP-3"]})

    assert (response.status_code, response.text) == (500, "Internal Server Error")
    saved = json.loads((data_dir / "analysis_results.json").read_text(encoding="utf-8"))
    assert [r["bug_key"] for r in saved] == ["AP-2", "AP-9", "AP-1", "AP-3"]
    assert saved[0] == _OLD_RESULTS[1]
    assert [r["affected_modules"] for r in saved[2:]] == [["Payment"], ["Payment"]]


@pytest.mark.parametrize("value", [None, 5, [["x"]]], ids=["null", "number", "nested-array"])
def test_blind_spots_still_answers_after_a_wrong_type(client_for, value):
    """Measured at 0e53cf6: 500 on every request until the file was repaired."""
    client = client_for({**GOOD, "affected_modules": value})
    before = client.get("/blind-spots")
    assert before.status_code == 200, "precondition"

    client.post("/analyze", json={"bug_key": "AP-1"})
    after = client.get("/blind-spots")

    assert (after.status_code, after.json()) == (200, before.json())


# ---------------------------------------------------------------------------
# The log: field and type names, never a value
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("field,value,expected,found", WRONG, ids=WRONG_IDS)
def test_the_warning_names_the_field_and_both_types(
    service_for, caplog, field, value, expected, found
):
    with caplog.at_level(logging.WARNING):
        service_for({**GOOD, field: value}).analyze(bug_key="AP-1")

    assert _service_warnings(caplog) == [
        f"LLM answer not saved: {field} expected {expected}, found {found}."
    ]


@pytest.mark.parametrize("endpoint", ENDPOINTS)
def test_one_warning_covers_every_wrong_field_and_carries_no_value(client_for, caplog, endpoint):
    path, body = ENDPOINTS[endpoint]
    wrong = {
        "reasoning": ["SENTINEL-1"],
        "affected_modules": "SENTINEL-2",
        "test_scenarios": {"SENTINEL-3": "SENTINEL-4"},
        "recommended_actions": ["SENTINEL-5", 6],
    }

    with caplog.at_level(logging.WARNING):
        client_for(wrong).post(path, json=body)

    assert _service_warnings(caplog) == [
        "LLM answer not saved: reasoning expected string, found array; "
        "affected_modules expected array of strings, found string; "
        "test_scenarios expected array of strings, found object; "
        "recommended_actions expected array of strings, found array containing number."
    ]


# ---------------------------------------------------------------------------
# What counts as wrong
# ---------------------------------------------------------------------------

_VALUES = [
    "", "text", 0, 5, 1.5, True, False, None, {}, {"a": "b"}, [], [""], ["a", "b"],
    [None], [1], [True], [[]], [["a"]], [{}], ["a", None],
]


@pytest.mark.parametrize("field", GOOD)
def test_a_result_is_saved_exactly_when_the_response_model_accepts_it(service_for, field):
    """The core may not import api_models (tests/tools/core_boundary_check.py),
    so the service states the types itself; this is what keeps the two equal."""
    for value in _VALUES:
        try:
            BugRiskResult(query="q", risk_score=0, risk_level="LOW", **{field: value})
            accepted = True
        except ValidationError:
            accepted = False
        answer = {**GOOD, field: value}
        service = service_for(answer, answer)

        single = service.analyze(bug_key="AP-1")
        webhook = service.analyze_bug_for_webhook({"key": "AP-9", "summary": "s"})

        assert (single["persisted"], webhook["persisted"]) == (accepted, accepted), repr(value)
        # Never repaired or coerced: the caller gets what the LLM said.
        assert single[field] == webhook[field] == value


@pytest.mark.parametrize("path", ["analysis", "webhook"])
def test_every_field_taken_from_the_answer_is_checked(service_for, path):
    """A field added to the result later must not slip past: the answer records
    which keys the service reads, and each of them is then sent as an object."""

    class Recording(dict):
        asked = []

        def get(self, key, default=None):
            self.asked.append(key)
            return super().get(key, default)

    def run(answer):
        service = service_for(answer)
        if path == "analysis":
            return service.analyze(bug_key="AP-1")
        return service.analyze_bug_for_webhook({"key": "AP-9", "summary": "s"})

    assert run(Recording(GOOD))["persisted"] is True, "precondition"
    asked = set(Recording.asked)
    assert asked == set(GOOD)
    for field in asked:
        assert run({**GOOD, field: {"a": 1}})["persisted"] is False, field


# ---------------------------------------------------------------------------
# Unchanged: good answers, and the two failures that never reached the file
# ---------------------------------------------------------------------------


def _saved_by(endpoint, response):
    body = response.json()
    record = body["results"][0] if endpoint == "analyze-bulk" else body
    assert record.pop("persisted") is True
    return record


@pytest.mark.parametrize("endpoint", ENDPOINTS)
def test_a_good_answer_is_saved_as_before(client_for, data_dir, caplog, endpoint):
    path, body = ENDPOINTS[endpoint]

    with caplog.at_level(logging.WARNING):
        response = client_for(GOOD).post(path, json=body)

    assert response.status_code == 200, response.text
    record = _saved_by(endpoint, response)
    assert {k: record[k] for k in GOOD} == GOOD
    kept = [r for r in _OLD_RESULTS if r["bug_key"] != record["bug_key"]]
    files = _files(data_dir)

    def written(content):
        text = json.dumps(content, ensure_ascii=False, indent=2)
        return text.encode("utf-8")

    def unified(name):  # text mode writes the platform's line ending
        return files[name].replace(b"\r\n", b"\n")

    assert unified("analysis_results.json") == written([*kept, record])
    webhook = [*_OLD_WEBHOOK, record] if endpoint == "webhook" else None
    if webhook:
        assert unified("webhook_results.json") == written(webhook)
    else:
        assert files["webhook_results.json"] == json.dumps(_OLD_WEBHOOK).encode()
    assert "Payment" in json.loads(files["defect_density.json"])
    assert _service_warnings(caplog) == []


@pytest.mark.parametrize("endpoint", ["analyze", "webhook"])
def test_a_missing_field_still_gets_its_default_and_is_saved(client_for, endpoint):
    path, body = ENDPOINTS[endpoint]

    response = client_for({}).post(path, json=body)

    assert response.status_code == 200, response.text
    record = _saved_by(endpoint, response)
    assert [record[k] for k in GOOD] == ["", [], [], []]


@pytest.mark.parametrize(
    "endpoint,status", [("analyze", 400), ("analyze-bulk", 200), ("webhook", 500)]
)
def test_text_that_cannot_be_encoded_still_fails_at_the_write(
    client_for, data_dir, caplog, endpoint, status
):
    """A lone surrogate is a string, so the type check lets it through and the
    write raises, as before. BugRiskResult would refuse it: checking with the
    model would have turned the bulk answer — 200, key skipped — into a 500."""
    path, body = ENDPOINTS[endpoint]
    before = _files(data_dir)

    with caplog.at_level(logging.WARNING):
        response = client_for({**GOOD, "reasoning": "\ud800"}).post(path, json=body)

    assert response.status_code == status, response.text
    if endpoint == "analyze":
        assert "codec can't encode" in response.json()["detail"]
    elif endpoint == "analyze-bulk":
        assert response.json()["skipped_keys"] == ["AP-1"]
    else:
        assert response.json() == {"detail": api.WEBHOOK_FAILED_DETAIL}
    assert _files(data_dir) == before
    assert _service_warnings(caplog) == []


@pytest.mark.parametrize(
    "endpoint,status", [("analyze", 500), ("analyze-bulk", 200), ("webhook", 500)]
)
def test_reasoning_of_the_wrong_type_over_masked_text_still_fails_before_the_write(
    client_for, data_dir, monkeypatch, endpoint, status
):
    """With a value masked in the prompt the de-anonymizer meets the wrong type
    first and raises; that path never wrote anything and is left as it was."""
    monkeypatch.setattr(config, "ANONYMIZE_DATA", True)
    masked = "reported by alice@example.invalid"
    path, body = ENDPOINTS[endpoint]
    if endpoint == "webhook":
        fields = {**WEBHOOK_BUG["issue"]["fields"], "summary": masked}
        body = {**WEBHOOK_BUG, "issue": {"key": "AP-9", "fields": fields}}
    client = client_for(
        {**GOOD, "reasoning": None},
        anonymizer=DataAnonymizer(),
        bugs=[{**bug, "summary": masked} for bug in BUGS],
    )
    before = _files(data_dir)

    response = client.post(path, json=body)

    assert response.status_code == status, response.text
    if endpoint == "analyze-bulk":
        assert response.json()["skipped_keys"] == ["AP-1"]
    else:
        detail = api.ANALYZE_FAILED_DETAIL if endpoint == "analyze" else api.WEBHOOK_FAILED_DETAIL
        assert response.json() == {"detail": detail}
    assert _files(data_dir) == before
