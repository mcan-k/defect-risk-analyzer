"""
What must hold for EVERY bug list, not only for the snapshot's (Faz 6E-3a, d + e).

test_scoring_units.py pins the formula factor by factor and
test_scoring_regression.py pins the sample data. Neither says that the score is
the documented formula for data nobody picked, that a heavier bug cannot lower
it, or that the order of the list does not matter. Measured on M28 (`3b66aa0`)
with 20,000 random modules before these tests were written.

`_readme_score` is a second implementation of README's "Risk Scoring Formula",
in exact fractions and written from the README, not from the code. Random data
comes from a fixed seed, so a failure repeats.

Not claimed, because it is not true and the formula says so: an old or a closed
bug can lower its module's score (trend, open ratio), a low-priority one can too
(the average), and a bug added to one module lowers the others (density).
"""

import json
import os
import random
import subprocess
import sys
from datetime import datetime
from fractions import Fraction

import pytest

from defect_risk_analyzer.core import scoring

NOW = datetime(2026, 4, 1, 12, 0)
RECENT = "2026-03-25T10:00:00.000+0300"
OLD = "2025-12-01T10:00:00.000+0300"

WEIGHTS = {"Highest": 5, "High": 4, "Medium": 3, "Low": 2, "Lowest": 1}
CLOSED = ("Done", "Closed", "Resolved")
STATUSES = (*CLOSED, "Open", "In Progress", "Backlog")


def _bug(component="A", priority="Highest", status="Open", created=RECENT) -> dict:
    return {"component": component, "priority": priority, "status": status, "created": created}


def _random_bugs(rnd: random.Random, modules="ABC", most=20) -> list[dict]:
    """At least one bug in module A."""
    return [_bug()] + [
        _bug(rnd.choice(modules), rnd.choice([*WEIGHTS, "Bogus"]), rnd.choice(STATUSES),
             rnd.choice([RECENT, OLD, ""]))
        for _ in range(rnd.randint(0, most))
    ]


def _scores(bugs: list[dict]) -> dict[str, int]:
    stats = scoring.calculate_module_stats(bugs, now=NOW)
    return {module: scoring.calculate_risk_score(module, s) for module, s in stats.items()}


def _readme_score(bugs: list[dict], module: str) -> Fraction:
    """README's formula before rounding, clamped."""
    mine = [b for b in bugs if b["component"] == module]
    count = len(mine)
    priority = sum(Fraction(WEIGHTS.get(b["priority"], Fraction(5, 2))) for b in mine)
    is_open = Fraction(sum(b["status"] not in CLOSED for b in mine), count)
    recent = sum(b["created"] == RECENT for b in mine)
    trend = Fraction(13, 10) if 2 * recent > count else Fraction(8, 10)
    if 2 * recent == count:
        trend = Fraction(1)
    base = priority / (5 * count) * 60 + Fraction(count, len(bugs)) * 40
    volume = Fraction(4, 10) + Fraction(min(count, 4), 4) * Fraction(6, 10)
    return min(Fraction(100), base * (1 + is_open / 2) * trend * volume)


def test_the_score_is_the_readme_formula_for_random_data():
    """Within half a point, the most that rounding to an integer can move it."""
    rnd = random.Random(1)
    checked = 0
    for _ in range(400):
        bugs = _random_bugs(rnd)
        for module, score in _scores(bugs).items():
            exact = _readme_score(bugs, module)
            assert abs(score - exact) <= Fraction(1, 2), (module, float(exact), score, bugs)
            checked += 1
    assert checked > 800, "sanity: the loop scored modules"


def test_an_open_recent_highest_bug_never_lowers_its_module():
    rnd = random.Random(2)
    for _ in range(400):
        bugs = _random_bugs(rnd)
        assert _scores([*bugs, _bug()])["A"] >= _scores(bugs)["A"], bugs


def test_raising_a_priority_or_reopening_never_lowers_the_module():
    rnd = random.Random(3)
    for _ in range(400):
        bugs = _random_bugs(rnd)
        i = rnd.choice([i for i, b in enumerate(bugs) if b["component"] == "A"])
        before = _scores(bugs)["A"]
        for change in ({"priority": "Highest"}, {"status": "Open"}):
            heavier = [*bugs[:i], {**bugs[i], **change}, *bugs[i + 1:]]
            assert _scores(heavier)["A"] >= before, (change, i, bugs)


def test_a_bug_reaches_other_modules_only_through_density():
    """It can lower their score, never raise it, and leaves their own counts alone."""
    rnd = random.Random(4)
    for _ in range(300):
        bugs = _random_bugs(rnd)
        before = scoring.calculate_module_stats(bugs, now=NOW)
        after = scoring.calculate_module_stats([*bugs, _bug("Z")], now=NOW)
        for module, stats in before.items():
            assert {**after[module], "bug_density": None} == {**stats, "bug_density": None}
            assert after[module]["bug_density"] < stats["bug_density"]
            assert scoring.calculate_risk_score(module, after[module]) <= (
                scoring.calculate_risk_score(module, stats)
            )


def test_the_order_of_bugs_and_of_their_fields_changes_nothing():
    rnd = random.Random(5)
    for _ in range(200):
        bugs = _random_bugs(rnd)
        shuffled = [dict(reversed(list(b.items()))) for b in rnd.sample(bugs, len(bugs))]
        assert scoring.calculate_module_stats(shuffled, now=NOW) == (
            scoring.calculate_module_stats(bugs, now=NOW)
        )


_CHILD = """
import json, random
from datetime import datetime
from defect_risk_analyzer.core import scoring
bugs = json.load(open({path!r}, encoding="utf-8"))
stats = scoring.calculate_module_stats(bugs, now=datetime(2026, 4, 1, 12))
print(json.dumps([stats, [scoring.calculate_risk_score(m, s) for m, s in stats.items()]]))
"""


def test_every_process_gives_the_same_bytes(sample_bugs_path):
    """Python hashes strings with a new seed per process; the output must not show it."""
    code = _CHILD.format(path=str(sample_bugs_path))
    outputs = {
        subprocess.run(
            [sys.executable, "-c", code], env={**os.environ, "PYTHONHASHSEED": seed},
            capture_output=True, text=True, check=True,
        ).stdout
        for seed in ("0", "1", "random")
    }
    assert len(outputs) == 1
    assert len(json.loads(outputs.pop())[1]) == 6, "sanity: six sample modules were scored"


@pytest.mark.parametrize("status", ["Done", "Closed", "Resolved", "DONE", "resolved"])
def test_these_status_names_count_as_closed(status):
    stats = scoring.calculate_module_stats([_bug(status=status), _bug()], now=NOW)["A"]
    assert (stats["open_bugs"], stats["closed_bugs"], stats["open_ratio"]) == (1, 1, 0.5)


@pytest.mark.parametrize("status", ["Open", "To Do", "In Progress", "Backlog", "Reopened", ""])
def test_every_other_status_name_counts_as_open(status):
    stats = scoring.calculate_module_stats([_bug(status=status)], now=NOW)["A"]
    assert (stats["open_bugs"], stats["closed_bugs"]) == (1, 0)


@pytest.mark.parametrize(
    "bug", [{}, {"component": None}, {"component": ""}], ids=["missing", "null", "empty"]
)
def test_a_bug_without_a_component_is_filed_under_unknown(bug):
    assert list(scoring.calculate_module_stats([bug], now=NOW)) == ["Unknown"]


def test_the_quietest_module_real_bugs_can_build_still_scores_five():
    """One closed, old, Lowest bug at vanishing density: 12 * 0.8 * 0.55 = 5.28."""
    crowd = [_bug("Z") for _ in range(5000)]
    assert _scores([_bug(priority="Lowest", status="Closed", created=OLD), *crowd])["A"] == 5
