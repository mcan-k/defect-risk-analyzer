"""
Two processes, one set of result files (Faz 6E-3e).

The dashboard and the API server both save to data/analysis_results.json, and
each save reads the whole file and writes it back. Measured on `dbd9eab` with
two real processes writing 100 records each: about 120 calls returned True and
about 30 of those records were not in the file, and some 80 more calls failed
because the other process had the file open. A steady reader alone made 57-65
of 100 writes fail.

Every access now holds one lock, taken from the operating system on a separate
file. What is pinned here: nothing is lost or refused between two real
processes, the lock dies with the process that held it, waiting is limited, and
no access skips the lock.

The operating system's lock is the real one in every test; nothing here touches
ChromaDB or the network.
"""

import contextlib
import json
import logging
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

import defect_risk_analyzer
from defect_risk_analyzer import config
from defect_risk_analyzer.adapters import file_lock
from defect_risk_analyzer.adapters import results_repository as results_repository_module
from defect_risk_analyzer.adapters.file_lock import LockTimeout, exclusive_lock
from defect_risk_analyzer.adapters.results_repository import ResultsRepository

LOGGER = "defect_risk_analyzer.adapters.results_repository"
REPO_ROOT = Path(__file__).resolve().parents[1]
SRC = str(Path(defect_risk_analyzer.__file__).resolve().parents[1])

_MARKER = "MARKER-that-must-not-reach-the-log"
_OLD = [{"bug_key": "OLD-1", "query": _MARKER, "risk_score": 10}]
_OLD_DENSITY = {"Payment": {"risk_score": 10}}
_NEW = {"bug_key": "NEW-1", "query": _MARKER, "risk_score": 20}

READERS = {
    "results": ResultsRepository.load_results,
    "webhook": ResultsRepository.load_webhook_results,
    "density": ResultsRepository.load_defect_density,
}
WRITERS = {
    "upsert": lambda repository: repository.upsert_result(_NEW),
    "append-webhook": lambda repository: repository.append_webhook_result(_NEW),
    "save-density": lambda repository: repository.save_defect_density({"New": {}}),
}


def _repository(directory: Path) -> ResultsRepository:
    return ResultsRepository(
        results_file=directory / "analysis_results.json",
        webhook_results_file=directory / "webhook_results.json",
        defect_density_file=directory / "defect_density.json",
    )


def _with_history(directory: Path) -> ResultsRepository:
    for name, content in (
        ("analysis_results.json", _OLD),
        ("webhook_results.json", _OLD),
        ("defect_density.json", _OLD_DENSITY),
    ):
        (directory / name).write_text(json.dumps(content), encoding="utf-8")
    return _repository(directory)


def _contents(directory: Path) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in directory.iterdir() if p.name != "results.lock"}


def _messages(caplog, level: int) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == LOGGER and r.levelno == level]


@contextlib.contextmanager
def _child(source: str, *args: object):
    """A real second process, waited for until it prints "ready"."""
    process = subprocess.Popen(
        [sys.executable, "-c", source, *map(str, args)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        env={**os.environ, "PYTHONPATH": SRC},
    )
    try:
        assert process.stdout.readline().strip() == "ready"
        yield process
    finally:
        process.kill()
        process.communicate()


# ---------------------------------------------------------------------------
# Two real processes
# ---------------------------------------------------------------------------

_WRITER = """
import sys
from pathlib import Path
from defect_risk_analyzer.adapters.results_repository import ResultsRepository

directory, who, count = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])
repository = ResultsRepository(
    directory / "analysis_results.json",
    directory / "webhook_results.json",
    directory / "defect_density.json",
)
print("ready", flush=True)
sys.stdin.readline()
refused = 0
for i in range(count):
    record = {"bug_key": f"{who}-{i}", "reasoning": "x" * 200}
    refused += not repository.upsert_result(record)
    refused += not repository.append_webhook_result(record)
print(refused, flush=True)
"""


def test_two_processes_writing_at_once_lose_and_refuse_nothing(tmp_path):
    """This process reads all along, as an open dashboard page would."""
    count = 25
    repository = _with_history(tmp_path)

    with (
        _child(_WRITER, tmp_path, "A", count) as first,
        _child(_WRITER, tmp_path, "B", count) as second,
    ):
        for process in (first, second):
            process.stdin.write("go\n")
            process.stdin.flush()
        empty_reads = 0
        while first.poll() is None or second.poll() is None:
            empty_reads += not repository.load_results()
            empty_reads += not repository.load_webhook_results()
            time.sleep(0.001)
        refused = [int(process.stdout.read()) for process in (first, second)]

    expected = sorted(["OLD-1", *(f"{who}-{i}" for who in "AB" for i in range(count))])
    assert sorted(r["bug_key"] for r in repository.load_results()) == expected
    assert sorted(r["bug_key"] for r in repository.load_webhook_results()) == expected
    assert refused == [0, 0]
    assert empty_reads == 0, "the history looked empty while the other process was writing"


_HOLDER = """
import sys, time
from pathlib import Path
from defect_risk_analyzer.adapters.file_lock import exclusive_lock

with exclusive_lock(Path(sys.argv[1]), 5):
    print("ready", flush=True)
    time.sleep(120)
"""


def test_the_lock_dies_with_the_process_that_held_it(tmp_path, monkeypatch):
    repository = _with_history(tmp_path)

    with _child(_HOLDER, tmp_path / "results.lock") as holder:
        monkeypatch.setattr(results_repository_module, "LOCK_TIMEOUT_SECONDS", 0.05)
        assert repository.upsert_result(_NEW) is False

        holder.kill()
        holder.wait()
        monkeypatch.setattr(results_repository_module, "LOCK_TIMEOUT_SECONDS", 10.0)
        assert repository.upsert_result(_NEW) is True

    assert repository.load_results() == [*_OLD, _NEW]


# ---------------------------------------------------------------------------
# Waiting is limited
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("write", WRITERS.values(), ids=WRITERS)
def test_a_writer_that_cannot_get_the_lock_in_time_writes_nothing(
    tmp_path, monkeypatch, caplog, write
):
    repository = _with_history(tmp_path)
    before = _contents(tmp_path)
    monkeypatch.setattr(results_repository_module, "LOCK_TIMEOUT_SECONDS", 0.1)

    with exclusive_lock(tmp_path / "results.lock", 1):
        started = time.monotonic()
        assert write(repository) is False
        assert time.monotonic() - started >= 0.1, "it must wait before it gives up"

    assert _contents(tmp_path) == before
    (message,) = _messages(caplog, logging.ERROR)
    assert message.startswith("Did not write ") and "could not lock" in message
    assert _MARKER not in caplog.text

    assert write(repository) is True, "the lock was free again"


@pytest.mark.parametrize(
    "read,expected",
    [(READERS["results"], _OLD), (READERS["webhook"], _OLD), (READERS["density"], _OLD_DENSITY)],
    ids=READERS,
)
def test_a_reader_that_cannot_get_the_lock_in_time_reads_anyway(
    tmp_path, monkeypatch, caplog, read, expected
):
    """A stuck lock must not make a history that is there look empty."""
    repository = _with_history(tmp_path)
    monkeypatch.setattr(results_repository_module, "LOCK_TIMEOUT_SECONDS", 0.05)

    with exclusive_lock(tmp_path / "results.lock", 1):
        assert read(repository) == expected

    (message,) = _messages(caplog, logging.WARNING)
    assert message.startswith("Reading ") and "without the lock" in message


def test_the_waiting_time_is_generous_but_not_endless():
    assert 1 <= results_repository_module.LOCK_TIMEOUT_SECONDS <= 30


# ---------------------------------------------------------------------------
# No access skips the lock
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("access", [*READERS.values(), *WRITERS.values()], ids=[*READERS, *WRITERS])
def test_every_access_holds_the_lock_and_gives_it_back(tmp_path, monkeypatch, access):
    repository = _with_history(tmp_path)
    lock_file = tmp_path / "results.lock"
    held = []

    def probed(name):
        original = getattr(ResultsRepository, name)

        def probe(*args):
            try:
                with exclusive_lock(lock_file, 0):
                    held.append(False)
            except LockTimeout:
                held.append(True)
            return original(*args)

        return probe

    # Instance attributes, so `self` is already bound for _load.
    monkeypatch.setattr(repository, "_load", probed("_load").__get__(repository))
    monkeypatch.setattr(repository, "_write_json", probed("_write_json"))

    access(repository)

    assert held and all(held), held
    with exclusive_lock(lock_file, 0):
        pass


def test_the_dashboard_and_the_api_lock_the_same_file():
    assert ResultsRepository()._lock_file == config.DATA_DIR / "results.lock"
    for ignore_file in (".gitignore", ".dockerignore"):
        lines = (REPO_ROOT / ignore_file).read_text(encoding="utf-8").splitlines()
        assert "data/results.lock" in lines, ignore_file


# ---------------------------------------------------------------------------
# A lock that cannot be taken at all
# ---------------------------------------------------------------------------


def test_without_a_usable_lock_file_nothing_is_written_and_reads_still_work(tmp_path):
    repository = _with_history(tmp_path)
    before = _contents(tmp_path)
    (tmp_path / "results.lock").mkdir()  # opening a directory fails everywhere

    for write in WRITERS.values():
        assert write(repository) is False
    assert repository.load_results() == _OLD
    assert _contents(tmp_path) == before


def test_an_error_other_than_held_is_raised_at_once(tmp_path, monkeypatch):
    """A file system without locks must not look like a busy one."""
    lock_file = tmp_path / "results.lock"

    with exclusive_lock(lock_file, 1):
        monkeypatch.setattr(file_lock, "_HELD_BY_ANOTHER", frozenset())
        with pytest.raises(OSError) as raised, exclusive_lock(lock_file, 60):
            pass

    assert not isinstance(raised.value, LockTimeout)


# ---------------------------------------------------------------------------
# Programs that do not know the lock
# ---------------------------------------------------------------------------


def _refusing_replace(monkeypatch, error: OSError, times: int) -> list[int]:
    real_replace, calls = os.replace, []

    def replace(source, target):
        calls.append(1)
        if len(calls) <= times:
            raise error
        real_replace(source, target)

    monkeypatch.setattr(results_repository_module.os, "replace", replace)
    monkeypatch.setattr(results_repository_module, "_REPLACE_PAUSES", (0.001, 0.001))
    return calls


def test_a_target_that_is_briefly_in_use_is_tried_again(tmp_path, monkeypatch):
    """A virus scanner opening the file it just saw appear (1 in 3,000 writes)."""
    repository = _with_history(tmp_path)
    calls = _refusing_replace(monkeypatch, PermissionError(13, "in use"), times=2)

    assert repository.upsert_result(_NEW) is True
    assert len(calls) == 3
    assert repository.load_results() == [*_OLD, _NEW]


def test_the_retries_end_and_only_cover_a_target_in_use(tmp_path, monkeypatch):
    repository = _with_history(tmp_path)
    before = _contents(tmp_path)

    calls = _refusing_replace(monkeypatch, PermissionError(13, "in use"), times=99)
    assert repository.upsert_result(_NEW) is False
    assert len(calls) == 3

    monkeypatch.undo()
    calls = _refusing_replace(monkeypatch, OSError(28, "No space left on device"), times=99)
    assert repository.upsert_result(_NEW) is False
    assert len(calls) == 1

    assert _contents(tmp_path) == before
