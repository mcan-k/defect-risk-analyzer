"""
A free-text query names a module as a word, not as letters inside another word
(Faz 6E-3a, decision K4).

Until then `module_name.lower() in query.lower()` decided. "Capital" named the API
module and "genellikle" (usually) named "Genel", the module every unclassified bug
is filed under, so the query got a score that had nothing to do with it; and
"ödeme işlemleri" did not name "Ödeme İşlemleri", because lower() turns İ into two
characters. The rule is now the classifier's own: a whole word and at most one
inflection, with the four forms of i folded.
"""

import pytest
from test_analysis_service_query import make_service

from defect_risk_analyzer.component_classifier import mentions


@pytest.mark.parametrize(
    "module,query",
    [
        ("API", "API'ye istek düşüyor"), ("API", "the api, again"), ("Payment", "Payments page"),
        ("Payment", "Payment'ta hata"), ("Frontend", "frontenddeki hata"), ("Genel", "GENEL durum"),
        ("Ödeme İşlemleri", "ödeme işlemleri takıldı"), ("ÇIKIŞ", "çıkış yapılamıyor"),
        ("Backend API", "backend api timeout"), ("C++", "C++ derlemesi"),
        (".NET", "yeni .NET sürümü"),
    ],
)
def test_the_query_names_the_module(module, query):
    assert mentions(query, module)


@pytest.mark.parametrize(
    "module,query",
    [
        ("API", "Capital raporu yanlış"), ("UI", "Build kuyruğu takıldı"),
        ("Genel", "Ekran genellikle geç açılıyor"), ("Auth", "Author alanı boş"),
        ("Backend API", "backend timeout"), ("API", ""), ("API", "   "),
    ],
)
def test_letters_inside_another_word_are_not_the_module(module, query):
    assert not mentions(query, module)


def _bug(component, priority="Highest", status="Open"):
    return {"key": f"{component}-1", "summary": "s", "component": component,
            "priority": priority, "status": status, "created": "2026-03-15T10:00:00.000+0300"}


BUGS = [_bug("API"), _bug("Genel"), _bug("Ödeme İşlemleri"), _bug("Search", "Low", "Closed")]
SIMILAR = [{"key": "Search-1", "component": "Search"}]


@pytest.mark.parametrize(
    "query,module,asks_the_store",
    [
        ("Capital raporu yanlış", "Search", True),
        ("Ekran genellikle geç açılıyor", "Search", True),
        ("API yavaş", "API", False),
        ("ödeme işlemleri takıldı", "Ödeme İşlemleri", False),
    ],
)
def test_the_score_is_the_named_module_s_or_the_similar_bugs_(query, module, asks_the_store):
    svc, store = make_service(bugs=BUGS, similar=SIMILAR)
    expected = svc.calculate_risk_score(module, svc.calculate_module_stats()[module])

    score, _, found = svc.calculate_risk_for_query(query)

    assert (found, score) == (module, expected)
    assert bool(store.queries) is asks_the_store
