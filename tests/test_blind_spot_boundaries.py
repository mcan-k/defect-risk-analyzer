"""
The lines blind_spot_detector.py draws, each from both sides (Faz 6E-3a, d + e).

test_blind_spots.py pins the sample data and the shape of a finding. Mutating the
detector on M28 (`3b66aa0`) showed what it does not see: the exact 14-day line,
the level thresholds, most of the status names, the order of the rising list, and
the "Z" suffix all survived the full suite. Each test here turns one of them red.
"""

from datetime import timedelta, timezone

import pytest
from test_blind_spots import NOW, _bug, _stats  # sibling module, not a package

from defect_risk_analyzer.blind_spot_detector import detect_blind_spots


def _spots(bugs=(), *, stats=None, scores=None, now=NOW) -> dict:
    return detect_blind_spots(list(bugs), stats or {}, [], scores or {}, now=now)


def _ago(**age) -> str:
    return (NOW - timedelta(**age)).isoformat()


def test_fourteen_whole_days_is_stale_and_a_second_less_is_not():
    spots = _spots([
        _bug("IN", created=_ago(days=14)),
        _bug("OUT", created=_ago(days=13, hours=23, minutes=59, seconds=59)),
    ])
    assert [(b["key"], b["days_open"]) for b in spots["stale_bugs"]] == [("IN", 14)]


@pytest.mark.parametrize(
    "status,stale,neglected",
    [
        ("To Do", True, True), ("Open", True, True), ("Backlog", True, True),
        ("New", True, True), ("In Progress", True, False), ("In Review", True, False),
        ("Reopened", True, False), ("Done", False, False), ("Closed", False, False),
    ],
)
def test_which_statuses_can_be_stale_and_which_neglected(status, stale, neglected):
    spots = _spots([_bug("S-1", status=status, priority="High", created=_ago(days=30))])
    assert (bool(spots["stale_bugs"]), bool(spots["neglected_critical_bugs"])) == (
        stale, neglected,
    )


@pytest.mark.parametrize(
    "score,level",
    [(35, "MEDIUM"), (59, "MEDIUM"), (60, "HIGH"), (79, "HIGH"), (80, "CRITICAL")],
)
def test_the_level_of_an_unanalyzed_module(score, level):
    """The detector keeps its own copy of scoring.get_risk_level's thresholds."""
    (found,) = _spots(stats={"M": _stats()}, scores={"M": score})["unanalyzed_risky_modules"]
    assert (found["risk_level"], found["params"]["risk_level"]) == (level, level)


def test_rising_modules_are_listed_by_their_recent_bugs():
    stats = {
        name: _stats(trend="increasing", recent=recent)
        for name, recent in (("few", 1), ("most", 9), ("some", 4))
    }
    assert [m["module"] for m in _spots(stats=stats)["rising_unattended"]] == [
        "most", "some", "few",
    ]


@pytest.mark.parametrize("created", ["2026-03-18T09:00:00.000Z", "2026-03-18T12:00:00.000+0300"])
def test_days_open_counts_from_the_instant_whatever_offset_wrote_it(created):
    """Both strings name one instant, exactly 14 days before 2026-04-01T09:00Z."""
    (bug,) = _spots([_bug("S-1", created=created)])["stale_bugs"]
    assert bug["days_open"] == 14


def test_a_date_without_an_offset_is_this_machine_s_wall_time():
    """An hour short of 14 days on the local clock, whatever offset `now` carries."""
    local = NOW.astimezone().replace(tzinfo=None)
    bug = _bug("S-1", priority="High", created=(local - timedelta(days=13, hours=23)).isoformat())
    far_ahead = NOW.astimezone(timezone(timedelta(hours=14)))
    (found,) = _spots([bug], now=far_ahead)["neglected_critical_bugs"]
    assert found["days_open"] == 13
