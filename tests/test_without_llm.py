"""
What is left when the LLM cannot answer, and what it cannot touch when it does
(Faz 6E-3a, question d).

Measured on M28 with the real Groq client behind a mock transport (no key, daily
quota, 429, 401, 500) on the pages and the API: the overview, /risks and
/blind-spots do not need the LLM. /analyze does; it answers with an error and
does not show the module's score (KNOWN-DEBT, v1.1).
"""

import pytest
from fastapi.testclient import TestClient
from test_analysis_service_breaker import BUGS, StubAnonymizer, StubVectorStore
from test_failed_result_writes import _repository

from defect_risk_analyzer import api, config
from defect_risk_analyzer.llm_provider import LLMError, RateLimitError
from defect_risk_analyzer.services.analysis_service import AnalysisService

KEY = "test-key"


class _LLM:
    def __init__(self, answer):
        self.answer = answer

    def analyze(self, system_prompt, user_prompt):
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


@pytest.fixture
def client_with(monkeypatch, tmp_path):
    def _build(answer, bugs=BUGS):
        service = AnalysisService(
            vector_store=StubVectorStore(), repository=_repository(tmp_path),
            anonymizer=StubAnonymizer(), llm=_LLM(answer),
        )
        service.load_bugs([dict(bug) for bug in bugs], index=False)
        monkeypatch.setattr(api, "analyzer", service)
        monkeypatch.setattr(config, "API_KEY", KEY)
        monkeypatch.setattr(config, "GROQ_SLEEP", 0)
        return TestClient(api.app, raise_server_exceptions=False, headers={"X-API-Key": KEY})

    return _build


@pytest.mark.parametrize(
    "error,status",
    [(LLMError("no key"), 500), (RateLimitError("slow down", retry_after_seconds=1), 429)],
    ids=["llm-error", "rate-limit"],
)
def test_the_scores_are_there_when_the_llm_is_not(client_with, error, status):
    client = client_with(error)
    before = (client.get("/risks").json(), client.get("/blind-spots").json())

    assert client.post("/analyze", json={"bug_key": "AP-1"}).status_code == status

    assert (client.get("/risks").json(), client.get("/blind-spots").json()) == before
    assert {m: r["score"] > 0 for m, r in before[0]["module_risks"].items()} == {
        "Authentication": True, "Payment": True, "Frontend": True,
    }


def test_the_llm_cannot_set_the_score_or_the_level(client_with):
    client = client_with({"reasoning": "low risk", "risk_score": 1, "risk_level": "NONE"})
    expected = client.get("/risks").json()["module_risks"]["Authentication"]

    body = client.post("/analyze", json={"bug_key": "AP-1"}).json()

    assert (body["risk_score"], body["risk_level"]) == (expected["score"], expected["level"])
    assert body["risk_score"] != 1
