"""
How a free-text query picks the module it scores.

calculate_risk_for_query is the second of the three checks lost when
baseline/compare_service.py was retired (KNOWN-DEBT:316-343), and it has had
no coverage since. The Canlı Analiz page's "Serbest Metin" tab runs entirely
through it, and so does analyze_query at analysis_service.py:352.

It has two ways of choosing a module and they behave nothing alike:

    keyword  — the query names the module, as a word (tests/test_query_module_match.py)
    fallback — the most common component among vector-similar bugs

Only the first is deterministic. The second reaches the vector store, which is
why this was never covered: the existing stubs return [] from query_similar and
exercise only the empty leg. RecordingVectorStore below returns controlled
similar bugs, which is what opens the fallback branch.

One behaviour here is pinned as a characterization, named in its own docstring:
the fallback can name a module it has no score for. The other one this file used
to pin, a keyword match that scores 0 being discarded, was fixed in 6E-3a.

No network, no ChromaDB, no LLM: every collaborator is injected, and bugs are
seeded straight into _bugs so load_bugs() never drives the vector store —
same approach as test_analysis_service_indexing.py:preload.
"""

from typing import Any

import pytest

from defect_risk_analyzer import config
from defect_risk_analyzer.services.analysis_service import AnalysisService

# Two modules, deliberately different sizes so their scores differ. Statuses
# and priorities are chosen to make Authentication clearly the riskier one.
BUGS = [
    {"key": "AP-1", "summary": "login fails", "component": "Authentication",
     "priority": "Highest", "status": "Open", "created": "2026-03-15T10:00:00.000+0300"},
    {"key": "AP-2", "summary": "token expiry", "component": "Authentication",
     "priority": "Highest", "status": "Open", "created": "2026-03-16T10:00:00.000+0300"},
    {"key": "AP-3", "summary": "session drop", "component": "Authentication",
     "priority": "High", "status": "Open", "created": "2026-03-17T10:00:00.000+0300"},
    {"key": "AP-4", "summary": "refund stuck", "component": "Payment",
     "priority": "Medium", "status": "Closed", "created": "2026-03-18T10:00:00.000+0300"},
]


class RecordingVectorStore:
    """Returns a fixed similar-bug list and records what it was asked.

    Unlike the stub in test_analysis_service_breaker.py this one can return
    results, because the fallback branch is unreachable without them.
    """

    def __init__(self, similar: list[dict[str, Any]] | None = None) -> None:
        self.similar = similar or []
        self.queries: list[tuple[str, int]] = []

    def upsert_bugs(self, bugs: list[dict]) -> int:
        return len(bugs)

    def query_similar(self, query: str, n_results: int = 5) -> list[dict]:
        self.queries.append((query, n_results))
        return list(self.similar)

    def count(self) -> int:
        return len(self.similar)


def make_service(bugs=BUGS, similar=None) -> tuple[AnalysisService, RecordingVectorStore]:
    store = RecordingVectorStore(similar)
    svc = AnalysisService(vector_store=store)
    # Seeded directly: load_bugs() would drive the vector store, and these
    # tests care about which calls happen.
    svc._bugs = [dict(bug) for bug in bugs]
    return svc, store


# =============================================================================
# The early return
# =============================================================================

def test_no_bugs_at_all_scores_zero_against_unknown():
    svc, store = make_service(bugs=[])

    assert svc.calculate_risk_for_query("anything") == (0, "LOW", "Unknown")
    # The early return happens before any similarity lookup.
    assert store.queries == []


# =============================================================================
# The keyword path
# =============================================================================

def test_a_module_named_in_the_query_is_matched_without_the_vector_store():
    svc, store = make_service()

    score, level, module = svc.calculate_risk_for_query(
        "authentication is dropping sessions"
    )

    assert module == "Authentication"
    assert score > 0
    assert level in {"CRITICAL", "HIGH", "MEDIUM", "LOW"}
    assert store.queries == [], "keyword match must not consult the vector store"


def test_the_match_is_the_module_name_inside_the_query_not_the_reverse():
    """The query has to name the module — direction matters.

    A query shorter than the module name cannot match, however obviously it
    refers to it: "ware" does not find "Warehouse". The module is one the
    classifier has no words for; "auth", used here until 6E-3d, is one of its
    keywords and now reaches Authentication that way.
    """
    svc, store = make_service(bugs=[_bug("Warehouse")])

    assert svc.calculate_risk_for_query("ware") == (0, "LOW", "Unknown")
    assert len(store.queries) == 1


def test_matching_is_case_insensitive():
    svc, _ = make_service()

    assert svc.calculate_risk_for_query("AUTHENTICATION broken")[2] == "Authentication"


def test_the_highest_scoring_module_wins_when_several_are_named():
    """Both names appear; the comparison is on score, not on position."""
    svc, _ = make_service()

    score, _, module = svc.calculate_risk_for_query(
        "payment and authentication both look bad"
    )

    auth_stats = svc.calculate_module_stats()["Authentication"]
    assert module == "Authentication"
    assert score == svc.calculate_risk_score("Authentication", auth_stats)


# =============================================================================
# The classifier, when no module is named (6E-3d, decision 1a)
# =============================================================================
#
# On the golden set the similarity vote alone gave 11 of 17 unnamed queries the
# right module, Turkish ones 4 of 9: the embedding ranks by language before it
# ranks by topic.

def _bug(component: str, priority: str = "High") -> dict[str, Any]:
    return {"key": f"{component}-1", "summary": "s", "component": component,
            "priority": priority, "status": "Open", "created": "2026-03-15T10:00:00.000+0300"}


SIMILAR_AUTH = [{"key": "AP-1", "component": "Authentication"}]


@pytest.mark.parametrize("query", ["kart ile ödeme takılıyor", "refund is stuck"])
def test_an_unnamed_query_gets_the_module_the_classifier_reads(query):
    svc, store = make_service(similar=SIMILAR_AUTH)
    stats = svc.calculate_module_stats()["Payment"]
    expected = svc.calculate_risk_score("Payment", stats)

    score, _, module = svc.calculate_risk_for_query(query)

    assert (module, score) == ("Payment", expected)
    assert score > 0
    assert store.queries == [], "the classifier answered; no similarity lookup"


def test_a_named_module_is_not_put_to_the_classifier():
    """The query reads as Payment to the classifier and names Authentication."""
    svc, _ = make_service()

    assert svc.calculate_risk_for_query("Authentication: refund refund")[2] == "Authentication"


def test_a_module_the_loaded_bugs_do_not_have_falls_back_to_similarity():
    """A Jira whose component is called "Ödeme İşlemleri" has no "Payment".

    Answering "Payment" anyway would report 0 / LOW for a module that has open
    bugs under another name.
    """
    bugs = [_bug("Ödeme İşlemleri"), _bug("Kargo", "Low")]
    svc, store = make_service(bugs=bugs, similar=[{"component": "Ödeme İşlemleri"}])

    score, _, module = svc.calculate_risk_for_query("refund is stuck")

    assert module == "Ödeme İşlemleri"
    assert score > 0
    assert len(store.queries) == 1


def test_the_classifiers_no_idea_falls_back_even_when_genel_is_a_module():
    """Bugs nothing matched are filed under "Genel", so it does have stats."""
    svc, store = make_service(bugs=[*BUGS, _bug("Genel")], similar=SIMILAR_AUTH)

    assert svc.calculate_risk_for_query("users cannot get in")[2] == "Authentication"
    assert len(store.queries) == 1


# =============================================================================
# The vector fallback
# =============================================================================

def test_the_fallback_takes_the_most_common_component_among_similar_bugs():
    similar = [
        {"key": "AP-1", "component": "Authentication"},
        {"key": "AP-2", "component": "Authentication"},
        {"key": "AP-4", "component": "Payment"},
    ]
    svc, store = make_service(similar=similar)

    score, _, module = svc.calculate_risk_for_query("users cannot get in")

    assert module == "Authentication"
    assert score > 0
    assert store.queries == [("users cannot get in", 3)], "fallback asks for 3"


def test_no_similar_bugs_leaves_the_query_unattributed():
    svc, store = make_service(similar=[])

    assert svc.calculate_risk_for_query("something unrecognisable") == (0, "LOW", "Unknown")
    assert len(store.queries) == 1


def test_a_similar_bug_with_no_component_falls_back_to_unknown():
    """Counter is fed b.get("component", "Unknown"), so missing components are
    a real bucket that can win the vote."""
    svc, _ = make_service(similar=[{"key": "X-1"}, {"key": "X-2"}])

    assert svc.calculate_risk_for_query("mystery") == (0, "LOW", "Unknown")


# =============================================================================
# A named module that scores zero
# =============================================================================

def test_no_module_built_from_real_bugs_can_score_zero():
    """Why the zero below has to be injected.

    An unrecognised priority still weighs DEFAULT_PRIORITY_WEIGHT (2.5) and the
    lowest real weight is Lowest at 1.0, so priority_factor bottoms out at 0.2.
    The quietest possible module — one closed Lowest bug, decreasing trend,
    negligible density — still scores 5:

        (0.2 * 60 + 0.0 * 40) * 1.0 * 0.8 * 0.55 = 5.28 -> 5

    A module with no bugs at all would score 0, but it cannot appear in
    module_stats, which is built by grouping bugs.
    """
    svc, _ = make_service()

    stats = svc.calculate_module_stats()
    assert stats, "sanity: the fixture produced stats"
    for name, module_stats in stats.items():
        assert svc.calculate_risk_score(name, module_stats) > 0, name


ZERO_SCORING = {
    "total_bugs": 1, "open_bugs": 0, "closed_bugs": 1, "open_ratio": 0.0,
    "bug_density": 0.0, "priority_distribution": {}, "weighted_priority_score": 0.0,
    "trend": "decreasing", "recent_bug_count": 0,
}


def test_a_named_module_that_scores_zero_is_still_the_match(monkeypatch):
    """The stats are injected; real bug data cannot score 0 (see above).

    Until 6E-3a the loop compared with `score > best_score` from 0, so a named
    module scoring 0 was treated as never named: the query fell through to the
    vector store and came back with another module's score.
    """
    svc, store = make_service(similar=[{"key": "AP-1", "component": "Authentication"}])
    real = svc.calculate_module_stats()
    monkeypatch.setattr(
        svc, "calculate_module_stats", lambda: {**real, "Payment": ZERO_SCORING}
    )

    assert svc.calculate_risk_for_query("payment refunds are stuck") == (0, "LOW", "Payment")
    assert store.queries == [], "a named module needs no similarity lookup"


@pytest.mark.parametrize("order", [("Payment", "Authentication"), ("Authentication", "Payment")])
def test_a_scoring_module_still_beats_a_named_one_at_zero(monkeypatch, order):
    svc, _ = make_service()
    stats = {**svc.calculate_module_stats(), "Payment": ZERO_SCORING}
    monkeypatch.setattr(svc, "calculate_module_stats", lambda: {m: stats[m] for m in order})

    assert svc.calculate_risk_for_query("payment and authentication")[2] == "Authentication"


# =============================================================================
# Characterizations — current behaviour, and wrong
# =============================================================================

def test_the_fallback_can_name_a_module_it_has_no_score_for():
    """Characterization, not endorsement.

    best_module is taken from the similar bugs' components, but the score is
    only recomputed if that component exists in module_stats. A component that
    appears in the vector store and not in the loaded bugs is returned with a
    score of 0 — indistinguishable from "no risk" rather than "no data".
    """
    similar = [{"key": "Z-1", "component": "Warehouse"}]
    svc, _ = make_service(similar=similar)

    assert svc.calculate_risk_for_query("pallets are missing") == (0, "LOW", "Warehouse")


@pytest.mark.parametrize("query", ["", "   "])
def test_an_empty_query_still_goes_through_the_fallback(query):
    """No guard on the query itself: "" contains no module name, so it reaches
    the vector store like any other unmatched string."""
    svc, store = make_service(similar=[])

    assert svc.calculate_risk_for_query(query) == (0, "LOW", "Unknown")
    assert len(store.queries) == 1


# =============================================================================
# Faz 6E-3b, K4 — the LLM is told whose score it explains
# =============================================================================
# On M29 a free-text prompt carried a score and the statistics of every module,
# and not the module the score came from: "Ödeme sayfası çok yavaş" was given
# Reporting's 34, beside the statistics of a Payment module that scores 55.

SCORED = "The score and the level are those of this module: "


def _prompt_for(monkeypatch, similar=None, bugs=BUGS, **target) -> str:
    prompts: list[str] = []

    class _LLM:
        def analyze(self, system_prompt, user_prompt):
            prompts.append(user_prompt)
            return {"reasoning": "r"}

    svc, _ = make_service(bugs=bugs, similar=similar)
    svc._llm = _LLM()
    monkeypatch.setattr(svc, "_persist", lambda *args: False)
    monkeypatch.setattr(config, "GROQ_SLEEP", 0)
    svc.analyze(**target)
    return prompts[0]


def test_the_prompt_names_the_module_a_query_mentions(monkeypatch):
    prompt = _prompt_for(monkeypatch, query="the payment page is slow")
    assert f"{SCORED}Payment\n" in prompt


def test_the_prompt_names_the_module_taken_from_similar_bugs(monkeypatch):
    prompt = _prompt_for(monkeypatch, similar=[BUGS[0]], query="cannot get in")
    assert f"{SCORED}Authentication\n" in prompt


@pytest.mark.parametrize(
    "similar,bugs", [([], BUGS), ([{**BUGS[0], "component": "Retired"}], BUGS), ([], [])],
    ids=["no-match", "module-without-bugs", "no-bugs"],
)
def test_the_prompt_attributes_no_score_to_a_module_that_has_none(monkeypatch, similar, bugs):
    assert SCORED not in _prompt_for(monkeypatch, similar=similar, bugs=bugs, query="cannot get in")


def test_a_bug_is_not_named_twice(monkeypatch):
    prompt = _prompt_for(monkeypatch, bug_key="AP-4")
    assert SCORED not in prompt
    assert "Module/Component: Payment" in prompt
