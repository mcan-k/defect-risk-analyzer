"""
The 30-day trend window compares instants (Faz 6E-3a, question e, decision K3).

The trend multiplies the score by 1.3, 1.0 or 0.8, so a bug landing on the wrong
side of the window moves its module's score by up to 35 points. Until 6E-3a the
two dates were compared as text, and the same data scored differently in a UTC
container and on a Turkish machine: 30 of 3000 sampled hours with the sample
data, Payment 90 instead of 55 in the worst one.

TZ strings are POSIX ("TRT-3" is three hours AHEAD of UTC); both glibc and the
Windows C runtime read them, which is why the zone test runs in child processes.
"""

import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta, timezone

import pytest

from defect_risk_analyzer.core import scoring

NOW = datetime(2026, 4, 1, 9, 0, tzinfo=UTC)   # window opens 2026-03-02T09:00Z


def _recent(created, now=NOW) -> int:
    bug = {"component": "M", "priority": "High", "status": "Open", "created": created}
    return scoring.calculate_module_stats([bug], now=now)["M"]["recent_bug_count"]


@pytest.mark.parametrize(
    "created,recent",
    [
        ("2026-03-02T09:00:00.000+0000", 1),   # the line itself is inside
        ("2026-03-02T08:59:59.999+0000", 0),
        ("2026-03-02T12:00:00.000+0300", 1),   # the same two instants, Turkish clock
        ("2026-03-02T11:59:59.999+0300", 0),   # text comparison said recent
        ("2026-03-02T01:00:00.000-0800", 1),   # text comparison said old
        ("2026-03-02T09:00:00Z", 1),
        ("2099-01-01T00:00:00.000+0300", 1),   # a future date is recent
        ("", 0), (None, 0), ("zzz", 0),
    ],
)
def test_the_window_is_drawn_at_one_instant(created, recent):
    assert _recent(created) == recent


@pytest.mark.parametrize("hours", [-8, 0, 3, 14])
def test_the_offset_of_now_does_not_matter(hours):
    now = NOW.astimezone(timezone(timedelta(hours=hours)))
    assert (_recent("2026-03-02T12:00:00.000+0300", now),
            _recent("2026-03-02T11:59:59.000+0300", now)) == (1, 0)


_CHILD = """
from datetime import UTC, datetime
from defect_risk_analyzer.core import scoring

class Frozen(datetime):
    @classmethod
    def now(cls, tz=None):
        return datetime.fromtimestamp(datetime(2026, 4, 1, 9, tzinfo=UTC).timestamp(), tz)

scoring.datetime = Frozen
def recent(created):
    return scoring.calculate_module_stats([{"component": "M", "created": created}])["M"][
        "recent_bug_count"]
aware = [recent(f"2026-03-02T{h:02}:30:00.000+0300") for h in range(24)]
naive = [recent(f"2026-03-02T{h:02}:30:00") for h in range(24)]
print(datetime(2026, 4, 1, 9).astimezone().utcoffset(), aware.index(1), naive.index(1))
"""


def test_the_default_clock_gives_the_same_answer_in_every_time_zone():
    """12:30+0300 is the first half hour inside, wherever the server runs. A date
    without an offset is the machine's own wall time, so that one does move."""
    seen = {
        zone: subprocess.run(
            [sys.executable, "-c", _CHILD], env={**os.environ, "TZ": zone},
            capture_output=True, text=True, check=True,
        ).stdout.split()
        for zone in ("UTC0", "TRT-3")
    }
    assert seen == {"UTC0": ["0:00:00", "12", "9"], "TRT-3": ["3:00:00", "12", "12"]}
