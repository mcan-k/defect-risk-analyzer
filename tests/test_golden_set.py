"""
The golden set (tests/data/golden-set.json) and the metrics scored on it.

The labels were approved by the user on 2026-12-24 and are frozen: they are
what the tool is measured against, so changing one because the tool disagrees
would measure nothing. The tool itself runs by hand
(tests/tools/golden_set_eval.py) because it needs ChromaDB; what can go wrong
without it, a damaged file or a wrong formula, is checked here.
"""

import hashlib
import importlib.util
import json
from collections import Counter, defaultdict
from pathlib import Path

import pytest

from defect_risk_analyzer.component_classifier import COMPONENT_KEYWORDS

TESTS = Path(__file__).resolve().parent
DATA = json.loads((TESTS / "data" / "golden-set.json").read_text(encoding="utf-8"))
RECORDS, QUERIES = DATA["records"], DATA["queries"]

_spec = importlib.util.spec_from_file_location(
    "golden_set_eval", TESTS / "tools" / "golden_set_eval.py"
)
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)

# Over (no, module, same_issue, pattern, split). A new value needs a user
# decision and a dated reason in docs/DECISIONS.md, not a red test.
FROZEN = "8070a3120ef5a11211e6878d09c4e109ed916e363cbe77f9fbd735c69b207018"


def _groups(field: str) -> dict[str, list[dict]]:
    groups = defaultdict(list)
    for r in RECORDS:
        if r[field] is not None:
            groups[r[field]].append(r)
    return groups


def test_every_record_has_the_schema():
    for r in RECORDS:
        assert list(r) == [
            "no", "lang", "summary", "description", "module", "same_issue",
            "pattern", "lookalikes", "reason", "confidence", "split",
        ], r["no"]
        assert all(isinstance(r[f], str) for f in ("summary", "description", "reason")), r["no"]
        assert r["summary"].strip() and r["reason"].strip(), r["no"]
        assert r["confidence"] in ("high", "low") and r["split"] in ("dev", "test"), r["no"]
        assert r["pattern"] is None or r["pattern"] in DATA["pattern_names"], r["no"]


def test_every_query_has_the_schema():
    for q in QUERIES:
        assert list(q) == [
            "no", "lang", "query", "module", "names_module", "reason", "confidence",
        ], q["no"]
        assert q["query"].strip() and q["confidence"] in ("high", "low"), q["no"]
        # The two are scored apart, so the flag has to say what the text does.
        assert q["names_module"] is (q["module"].lower() in q["query"].lower()), q["no"]


def test_numbers_are_unique_and_complete():
    assert [r["no"] for r in RECORDS] == list(range(1, 81))
    assert [q["no"] for q in QUERIES] == [f"S{i}" for i in range(1, 21)]


def test_languages_are_even():
    assert Counter(r["lang"] for r in RECORDS) == {"TR": 40, "EN": 40}
    assert Counter(q["lang"] for q in QUERIES) == {"TR": 10, "EN": 10}


def test_modules_are_the_classifiers_own():
    """A module the classifier cannot return would count as a miss forever."""
    assert DATA["modules"] == [*COMPONENT_KEYWORDS, "Genel"]
    assert {r["module"] for r in RECORDS} == set(DATA["modules"])
    assert {q["module"] for q in QUERIES} <= set(DATA["modules"])


@pytest.mark.parametrize("field", ["same_issue", "pattern"])
def test_no_group_is_split_between_the_halves(field):
    for name, members in _groups(field).items():
        assert len(members) >= 2, name
        assert len({r["split"] for r in members}) == 1, name


def test_a_same_issue_group_lies_inside_one_pattern():
    for name, members in _groups("same_issue").items():
        patterns = {r["pattern"] for r in members}
        assert len(patterns) == 1 and None not in patterns, name


def test_lookalikes_are_mutual_and_never_the_same_issue():
    by_no = {r["no"]: r for r in RECORDS}
    for r in RECORDS:
        for other in (by_no[n] for n in r["lookalikes"]):
            assert r["no"] in other["lookalikes"], (r["no"], other["no"])
            assert r["same_issue"] is None or r["same_issue"] != other["same_issue"], r["no"]


def test_the_labels_are_frozen():
    labels = [[r[f] for f in ("no", "module", "same_issue", "pattern", "split")] for r in RECORDS]
    labels += [[q["no"], q["module"]] for q in QUERIES]
    assert hashlib.sha256(json.dumps(labels).encode()).hexdigest() == FROZEN
    assert sum(r["split"] == "test" for r in RECORDS) == DATA["split"]["test_size"]


# -- the metrics --------------------------------------------------------------

@pytest.mark.parametrize(
    ("hits", "n", "low", "high"),
    # Published Wilson intervals (Newcombe 1998, table I) and the two edges.
    [(81, 263, 0.2553, 0.3662), (15, 148, 0.0624, 0.1605), (0, 20, 0.0, 0.1611),
     (20, 20, 0.8389, 1.0), (0, 0, 0.0, 1.0)],
)
def test_wilson_interval(hits, n, low, high):
    assert tool.wilson(hits, n) == pytest.approx((low, high), abs=5e-5)


def test_pairs_are_scored_by_pair_not_by_group():
    groups = {1: "A", 2: "A", 3: "A", 4: "B", 5: None, 6: None}
    rows = [{"no": n, "g": g} for n, g in groups.items()]
    truth = tool.group_pairs(rows, "g")
    assert truth == {frozenset(p) for p in ((1, 2), (1, 3), (2, 3))}
    found = {frozenset(p) for p in ((2, 1), (3, 4))}
    assert tool.pair_counts(found, truth) == (1, 1, 2)
    assert tool.pair_report(found, truth).startswith("precision 1/2 = 50.0%")
    assert "recall 1/3 = 33.3%" in tool.pair_report(found, truth)
    assert "F1 40.0%" in tool.pair_report(found, truth)
