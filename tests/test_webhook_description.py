"""
A webhook description that arrives as an ADF document (Faz 6E-3b, question a).

Atlassian's own webhook example shows plain text; a sender that builds the body
from the v3 issue sends the ADF document instead. On M29 that document went into
the prompt as it was: nothing in it masked, and no cut at 500 characters. The
answer over HTTP is the same as before.
"""

import json

import pytest
from fastapi.testclient import TestClient
from test_analysis_service_breaker import StubVectorStore
from test_failed_result_writes import _repository
from test_webhook_scoring import _LLM, KEY, _issue

from defect_risk_analyzer import api, config
from defect_risk_analyzer.anonymizer import DataAnonymizer
from defect_risk_analyzer.jira_client import normalize_webhook_issue
from defect_risk_analyzer.services.analysis_service import AnalysisService

ADDRESS = "deneme.kisi@ornek.invalid"


def _text(value) -> dict:
    return {"type": "text", "text": value}


def _doc(*content) -> dict:
    return {"type": "doc", "version": 1, "content": [
        {"type": "paragraph", "content": [node]} for node in content
    ]}


@pytest.fixture
def service(tmp_path, monkeypatch, sample_bugs_path):
    monkeypatch.setattr(config, "GROQ_SLEEP", 0)
    monkeypatch.setattr(config, "ANONYMIZE_DATA", True)
    built = AnalysisService(
        vector_store=StubVectorStore(), repository=_repository(tmp_path),
        anonymizer=DataAnonymizer(), llm=_LLM(),
    )
    built.load_bugs(json.loads(sample_bugs_path.read_text(encoding="utf-8")), index=False)
    return built


def _prompt(service, description) -> str:
    service.analyze_bug_for_webhook(normalize_webhook_issue(_issue(description=description)))
    return service._llm.prompt


def test_the_document_reaches_the_llm_as_masked_text(service):
    prompt = _prompt(service, _doc(_text(f"Yazan {ADDRESS}"), _text("ekran dondu")))
    assert "Description: Yazan [EMAIL_001] ekran dondu\n" in prompt


def test_a_long_document_is_cut_like_any_other_description(service):
    words = "kelime " * 200
    assert _prompt(service, _doc(_text(words))) == _prompt(service, words)
    assert f"Description: {words[:500]}...\n" in service._llm.prompt


UNREADABLE = {
    "text-is-a-number": _doc(_text(5), _text(ADDRESS)),
    "content-is-a-number": {"type": "doc", "content": 5, "note": ADDRESS},
    "mention-without-attrs": _doc({"type": "mention", "attrs": None}, _text(ADDRESS)),
    "empty-with-a-number": {"type": "doc", "text": 5, "note": ADDRESS},
    "not-a-document": {"body": {"deep": [{"deeper": ADDRESS}]}},
    "a-list": [_doc(_text(ADDRESS)), [ADDRESS]],
}


@pytest.mark.parametrize("description", UNREADABLE.values(), ids=UNREADABLE.keys())
def test_a_document_nobody_can_read_is_still_masked_and_still_answered(
    service, monkeypatch, description
):
    monkeypatch.setattr(api, "analyzer", service)
    monkeypatch.setattr(config, "API_KEY", KEY)
    client = TestClient(api.app, raise_server_exceptions=False, headers={"X-API-Key": KEY})

    response = client.post("/webhook/jira", json={
        "webhookEvent": "jira:issue_created", "issue": _issue(description=description)
    })

    assert response.status_code == 200, response.text
    assert ADDRESS not in service._llm.prompt
    assert "[EMAIL_001]" in service._llm.prompt


@pytest.mark.parametrize("description", ["düz metin", "", None], ids=repr)
def test_a_plain_description_is_passed_on_as_it_came(description):
    assert normalize_webhook_issue(_issue(description=description))["description"] == description
