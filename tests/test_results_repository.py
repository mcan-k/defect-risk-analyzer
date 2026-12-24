"""
`adapters/results_repository.py` — every read and write path (Faz 6E-2, PR 12).

The 6E discovery measured this module at 47.8% of lines and 25% of branches:
the suite only ever reached the "file does not exist" path, through the
services that use it. Nothing ran a read of an existing file, the quarantine,
any of the three writers or `_write_json` at all (KNOWN-DEBT, "6E keşfinde
bulunan küçük test boşlukları", results_repository row).

What is pinned here is today's behaviour, including the two failure contracts
the service relies on:

  * a read that cannot be used comes back empty — `[]` for the two result
    lists, `{}` for the density map — and a file that is not valid JSON is
    moved aside to `<name>.corrupt-<timestamp>` rather than left to be
    overwritten by the next write;
  * a write that fails returns False and logs; it never raises.

PR13 (6E-2) added three contracts, pinned at the end of this file:

  * a file that is not valid UTF-8 is quarantined like one that is not JSON
    (user decision 1a, 2026-11-22);
  * the two writers that read first refuse to write — False, file untouched —
    when the read failed or a corrupt file could not be moved aside (2a);
  * every write is atomic: a failure part way, an OSError from the final
    replace or a value json cannot serialise (which still raises) leaves the
    previous file byte for byte and no temporary file behind.

PR14 (6E-2, user decision (a), 2026-12-20) treats valid JSON of the wrong
shape — anything but an array in the two result files, anything but an object
in the density map — like corrupt JSON: moved aside byte for byte with a
WARNING that names the path and the two JSON types, never a value. PR12 had
pinned the opposite ("nothing is quarantined"): the next write then replaced
the file with a single record. Pinned at the end of this file.

PR15 (6E-2, user decisions (a), 1a and 2a, 2026-12-21) goes one level down:
a result array with an element that is not an object, or a density map with a
module whose value is not an object, is the wrong shape too and is moved
aside the same way — the whole file, valid records included, nothing filtered
out. Only the element TYPE is checked; the fields inside the objects are not
(v1.1). Pinned after the PR14 tests.

Whether a caller learns that a write failed is tested where the callers are
(tests/test_failed_result_writes.py, tests/test_dashboard_pages.py).

Every repository gets explicit paths under tmp_path, so no test reads or writes
config's data directory — except the one that checks the defaults, which only
compares paths.
"""

import builtins
import json
import logging
import re
from pathlib import Path

import pytest

from defect_risk_analyzer import config
from defect_risk_analyzer.adapters import json_file
from defect_risk_analyzer.adapters import results_repository as results_repository_module
from defect_risk_analyzer.adapters.results_repository import ResultsRepository

LOGGER = "defect_risk_analyzer.adapters.results_repository"


def _repository(directory: Path) -> ResultsRepository:
    return ResultsRepository(
        results_file=directory / "analysis_results.json",
        webhook_results_file=directory / "webhook_results.json",
        defect_density_file=directory / "defect_density.json",
    )


def _blocked_repository(tmp_path: Path) -> ResultsRepository:
    """Every file's parent is a regular file, so `mkdir` fails with an OSError.

    Chosen over a read-only file or directory because it fails the same way on
    Windows, on Linux and for root, who ignores permission bits.
    """
    blocker = tmp_path / "blocker"
    blocker.write_text("a file, not a directory", encoding="utf-8")
    return _repository(blocker)


def _data_files(directory: Path) -> list[Path]:
    """What is in the directory, without the empty lock file (6E-3e)."""
    return [p for p in directory.iterdir() if p.name != "results.lock"]


def _errors(caplog) -> list[str]:
    return [
        record.getMessage()
        for record in caplog.records
        if record.name == LOGGER and record.levelno >= logging.ERROR
    ]


def _result(bug_key: str | None, score: int, query: str = "q") -> dict:
    return {"bug_key": bug_key, "query": query, "risk_score": score}


# ---------------------------------------------------------------------------
# Reads
# ---------------------------------------------------------------------------


def test_missing_files_read_as_empty_without_creating_anything(tmp_path, caplog):
    repository = _repository(tmp_path)

    assert repository.load_results() == []
    assert repository.load_webhook_results() == []
    assert repository.load_defect_density() == {}
    assert list(tmp_path.iterdir()) == []
    assert _errors(caplog) == [], "a missing file is the normal first run, not an error"


def test_corrupt_json_is_quarantined_byte_for_byte_and_not_overwritten(tmp_path, caplog):
    repository = _repository(tmp_path)
    damaged = b'[{"bug_key": "AP-1", "risk_score": 4'
    (tmp_path / "analysis_results.json").write_bytes(damaged)

    assert repository.load_results() == []

    files = sorted(p.name for p in _data_files(tmp_path))
    assert len(files) == 1
    assert re.fullmatch(r"analysis_results\.json\.corrupt-\d{8}-\d{6}", files[0]), files
    assert (tmp_path / files[0]).read_bytes() == damaged
    errors = _errors(caplog)
    assert any(message.startswith("Corrupt JSON in ") for message in errors), errors
    assert any(message.startswith("Moved corrupt file to ") for message in errors), errors

    # The next write starts a new file; the quarantined one is still there.
    assert repository.upsert_result(_result("AP-2", 10)) is True
    assert repository.load_results() == [_result("AP-2", 10)]
    assert (tmp_path / files[0]).read_bytes() == damaged


def test_a_quarantine_that_cannot_move_the_file_leaves_it_and_logs(
    tmp_path, monkeypatch, caplog
):
    repository = _repository(tmp_path)
    damaged = b"{not json"
    target = tmp_path / "webhook_results.json"
    target.write_bytes(damaged)

    def refuse(self, destination):
        raise PermissionError(13, "Permission denied", str(self))

    monkeypatch.setattr(Path, "rename", refuse)

    assert repository.load_webhook_results() == []
    assert target.read_bytes() == damaged
    assert [p.name for p in _data_files(tmp_path)] == ["webhook_results.json"]
    assert any(message.startswith("Could not quarantine ") for message in _errors(caplog))


def test_a_file_that_cannot_be_read_reads_as_empty_and_is_left_alone(tmp_path, caplog):
    """A directory where the file should be: open() raises an OSError
    (PermissionError on Windows, IsADirectoryError elsewhere). That is not
    corruption, so nothing is moved."""
    repository = _repository(tmp_path)
    (tmp_path / "defect_density.json").mkdir()

    assert repository.load_defect_density() == {}
    assert (tmp_path / "defect_density.json").is_dir()
    assert [p.name for p in _data_files(tmp_path)] == ["defect_density.json"]
    errors = _errors(caplog)
    assert any(message.startswith("Could not read ") for message in errors), errors
    assert not any("corrupt" in message.lower() for message in errors), errors


# ---------------------------------------------------------------------------
# Writes
# ---------------------------------------------------------------------------


def test_an_upserted_result_reads_back_and_is_written_as_readable_utf8(tmp_path):
    repository = _repository(tmp_path)
    result = {"bug_key": "AP-1", "query": "Giriş başarısız — şifre sıfırlama", "risk_score": 72}

    assert repository.upsert_result(result) is True

    assert repository.load_results() == [result]
    assert repository.load_webhook_results() == [], "only the analysis results file is written"
    written = (tmp_path / "analysis_results.json").read_text(encoding="utf-8")
    # ensure_ascii=False, indent=2: the file stays readable by a person.
    assert json.loads(written) == [result]
    assert written == json.dumps([result], ensure_ascii=False, indent=2)
    assert not (tmp_path / "webhook_results.json").exists()


def test_upsert_replaces_the_result_with_the_same_bug_key(tmp_path):
    repository = _repository(tmp_path)
    repository.upsert_result(_result("AP-1", 10))
    repository.upsert_result(_result("AP-2", 20))

    assert repository.upsert_result(_result("AP-1", 30)) is True

    # The replaced result moves to the end; the other one is untouched.
    assert repository.load_results() == [_result("AP-2", 20), _result("AP-1", 30)]


def test_results_without_a_bug_key_are_always_appended(tmp_path):
    """Free-text analyses carry bug_key None. They are never deduplicated:
    neither against each other nor against keyed results."""
    repository = _repository(tmp_path)
    repository.upsert_result(_result("AP-1", 10))
    repository.upsert_result(_result(None, 20, query="login"))

    assert repository.upsert_result(_result(None, 30, query="login")) is True

    assert repository.load_results() == [
        _result("AP-1", 10), _result(None, 20, query="login"), _result(None, 30, query="login"),
    ]


def test_webhook_results_keep_every_event_in_their_own_file(tmp_path):
    repository = _repository(tmp_path)
    first, second = _result("AP-9", 40), _result("AP-9", 50)

    assert repository.append_webhook_result(first) is True
    assert repository.append_webhook_result(second) is True

    # A history, not a map: the same key twice is two entries.
    assert repository.load_webhook_results() == [first, second]
    assert repository.load_results() == []
    assert not (tmp_path / "analysis_results.json").exists()


def test_the_defect_density_map_round_trips(tmp_path):
    repository = _repository(tmp_path)
    density = {"Ödeme": {"bug_density": 0.4, "risk_score": 55}, "Auth": {"bug_density": 0.1}}

    assert repository.save_defect_density(density) is True

    assert repository.load_defect_density() == density
    assert sorted(p.name for p in _data_files(tmp_path)) == ["defect_density.json"]


def test_a_write_creates_missing_parent_directories(tmp_path):
    repository = _repository(tmp_path / "not" / "yet" / "there")

    assert repository.append_webhook_result(_result("AP-1", 10)) is True

    assert (tmp_path / "not" / "yet" / "there" / "webhook_results.json").is_file()
    assert repository.load_webhook_results() == [_result("AP-1", 10)]


def test_a_failed_write_returns_false_logs_and_never_raises(tmp_path, caplog):
    repository = _blocked_repository(tmp_path)

    assert repository.upsert_result(_result("AP-1", 10)) is False
    assert repository.append_webhook_result(_result("AP-1", 10)) is False
    assert repository.save_defect_density({"Auth": {"bug_density": 0.1}}) is False

    errors = _errors(caplog)
    assert len(errors) == 3, errors
    # "Did not write": since 6E-3e the lock file is the first thing that cannot
    # be created there.
    assert all(message.startswith("Did not write ") for message in errors), errors
    assert (tmp_path / "blocker").read_text(encoding="utf-8") == "a file, not a directory"


# ---------------------------------------------------------------------------
# Construction
# ---------------------------------------------------------------------------


def test_the_default_paths_come_from_config():
    repository = ResultsRepository()

    assert repository._results_file == config.ANALYSIS_RESULTS_FILE
    assert repository._webhook_results_file == config.WEBHOOK_RESULTS_FILE
    assert repository._defect_density_file == config.DEFECT_DENSITY_FILE


# ---------------------------------------------------------------------------
# PR13 — atomic writes
# ---------------------------------------------------------------------------

_OLD = [_result("OLD-1", 10), _result("OLD-2", 20)]


def _with_history(tmp_path: Path) -> tuple[ResultsRepository, bytes]:
    repository = _repository(tmp_path)
    for result in _OLD:
        assert repository.upsert_result(result) is True
    return repository, (tmp_path / "analysis_results.json").read_bytes()


def test_a_successful_write_leaves_no_temporary_file(tmp_path):
    repository, _ = _with_history(tmp_path)

    assert repository.append_webhook_result(_result("AP-1", 10)) is True
    assert repository.save_defect_density({"Auth": {"bug_density": 0.1}}) is True

    assert sorted(p.name for p in _data_files(tmp_path)) == [
        "analysis_results.json",
        "defect_density.json",
        "webhook_results.json",
    ]


def test_a_value_json_cannot_serialise_raises_and_leaves_the_file_as_it_was(tmp_path):
    """Measured at f9fb47a: the TypeError left the file cut short, and the next
    read quarantined it — the two results before it were gone. It still raises
    (it is a bug, not a disk problem), but the file is no longer touched."""
    repository, before = _with_history(tmp_path)

    with pytest.raises(TypeError):
        repository.upsert_result({"bug_key": "AP-9", "value": object()})

    assert (tmp_path / "analysis_results.json").read_bytes() == before
    assert [p.name for p in _data_files(tmp_path)] == ["analysis_results.json"]
    assert repository.load_results() == _OLD


def test_a_replace_that_fails_returns_false_and_leaves_the_file_as_it_was(
    tmp_path, monkeypatch, caplog
):
    repository, before = _with_history(tmp_path)

    def refuse(source, destination):
        raise PermissionError(13, "Permission denied", str(destination))

    monkeypatch.setattr(json_file.os, "replace", refuse)
    monkeypatch.setattr(json_file, "_REPLACE_PAUSES", (0.001,))

    assert repository.upsert_result(_result("AP-9", 90)) is False

    assert (tmp_path / "analysis_results.json").read_bytes() == before
    assert [p.name for p in _data_files(tmp_path)] == ["analysis_results.json"]
    assert any(message.startswith("Failed to write ") for message in _errors(caplog))


# ---------------------------------------------------------------------------
# PR13 — a file that is not valid UTF-8 (user decision 1a, 2026-11-22)
# ---------------------------------------------------------------------------

_NOT_UTF8 = b'[{"bug_key": "OLD-1", "query": "\xff\xfe not utf-8"}]'


@pytest.mark.parametrize(
    "name,read,empty",
    [
        ("analysis_results.json", ResultsRepository.load_results, []),
        ("webhook_results.json", ResultsRepository.load_webhook_results, []),
        ("defect_density.json", ResultsRepository.load_defect_density, {}),
    ],
    ids=["results", "webhook", "density"],
)
def test_a_file_that_is_not_utf8_is_quarantined_byte_for_byte(
    tmp_path, caplog, name, read, empty
):
    """Measured at f9fb47a: UnicodeDecodeError was not caught — every read of
    the file raised, and nothing was moved aside."""
    (tmp_path / name).write_bytes(_NOT_UTF8)

    assert read(_repository(tmp_path)) == empty

    files = sorted(p.name for p in _data_files(tmp_path))
    assert len(files) == 1
    assert re.fullmatch(rf"{re.escape(name)}\.corrupt-\d{{8}}-\d{{6}}", files[0]), files
    assert (tmp_path / files[0]).read_bytes() == _NOT_UTF8
    assert any(message.startswith("Corrupt JSON in ") for message in _errors(caplog))


def test_after_a_not_utf8_file_is_quarantined_the_next_write_starts_a_new_file(tmp_path):
    repository = _repository(tmp_path)
    (tmp_path / "analysis_results.json").write_bytes(_NOT_UTF8)

    assert repository.upsert_result(_result("AP-2", 10)) is True

    assert repository.load_results() == [_result("AP-2", 10)]
    (moved,) = [p for p in _data_files(tmp_path) if ".corrupt-" in p.name]
    assert moved.read_bytes() == _NOT_UTF8


# ---------------------------------------------------------------------------
# PR13 — a writer does not replace what it could not read (user decision 2a)
# ---------------------------------------------------------------------------
# Measured at f9fb47a: when the read failed (OSError) or a corrupt file could
# not be moved aside, the writer took the history as empty and wrote a single
# record over it, returning True.

# A value that must not reach the log; only the path does.
_MARKER = "VALUE-THAT-STAYS-OUT-OF-THE-LOG"


def _unreadable(monkeypatch):
    real_open = builtins.open

    def refuse_reads(file, mode="r", *args, **kwargs):
        if not set(mode) & set("wxa+"):
            raise PermissionError(13, "Permission denied", str(file))
        return real_open(file, mode, *args, **kwargs)

    monkeypatch.setattr(results_repository_module, "open", refuse_reads, raising=False)


def _unmovable(monkeypatch):
    def refuse(self, destination):
        raise PermissionError(13, "Permission denied", str(self))

    monkeypatch.setattr(Path, "rename", refuse)


@pytest.mark.parametrize(
    "condition,content",
    [
        ("read-fails", json.dumps([_result("OLD-1", 10, query=_MARKER)]).encode("utf-8")),
        ("corrupt-and-unmovable", f'[{{"bug_key": "OLD-1", "query": "{_MARKER}"'.encode()),
        # PR14: valid JSON of the wrong shape that cannot be moved aside. Measured
        # at 074a87f: True, and the object was replaced by the new record.
        ("wrong-shape-and-unmovable",
         json.dumps({"bug_key": "OLD-1", "query": _MARKER}).encode("utf-8")),
        # PR15: an array with an element that is not an object, unmovable.
        # Measured at d03a320: upsert raised AttributeError, append returned
        # True and added the record next to the bad elements.
        ("elements-and-unmovable",
         json.dumps([{"bug_key": "OLD-1", "query": _MARKER}, 1]).encode("utf-8")),
    ],
    ids=["read-fails", "corrupt-and-unmovable", "wrong-shape-and-unmovable",
         "elements-and-unmovable"],
)
@pytest.mark.parametrize(
    "name,write",
    [
        ("analysis_results.json", ResultsRepository.upsert_result),
        ("webhook_results.json", ResultsRepository.append_webhook_result),
    ],
    ids=["upsert", "append-webhook"],
)
def test_a_writer_does_not_replace_a_file_it_could_not_read(
    tmp_path, monkeypatch, caplog, condition, content, name, write
):
    (tmp_path / name).write_bytes(content)
    (_unreadable if condition == "read-fails" else _unmovable)(monkeypatch)
    repository = _repository(tmp_path)

    assert write(repository, _result("NEW-1", 30)) is False

    assert (tmp_path / name).read_bytes() == content
    assert [p.name for p in _data_files(tmp_path)] == [name]
    errors = _errors(caplog)
    assert errors[-1] == (
        f"Did not write {tmp_path / name}: its current contents could not be read, "
        "and writing would replace them."
    ), errors
    assert not [m for m in caplog.messages if _MARKER in m or "NEW-1" in m], caplog.messages


# ---------------------------------------------------------------------------
# PR14 — valid JSON of the wrong shape (user decision (a), 2026-12-20)
# ---------------------------------------------------------------------------
# Measured at 074a87f: a result file holding valid JSON that is not an array
# (an object, a string, a number, true, null) read as [] with nothing in the
# log, and the next upsert or append wrote a single record over it and
# returned True. A density map that was not an object read as {}, and was left
# alone. Now all three are treated like corrupt JSON.

_LIST_SHAPES = [
    (f'{{"bug_key": "OLD-1", "query": "{_MARKER}"}}', "object"),
    (f'"{_MARKER}"', "string"),
    ("42", "number"),
    ("-1.5", "number"),
    ("true", "boolean"),
    ("null", "null"),
    ("{}", "object"),
]
_DENSITY_SHAPES = [
    (f'[{{"{_MARKER}": 1}}]', "array"),
    (f'"{_MARKER}"', "string"),
    ("null", "null"),
    ("[]", "array"),
]
_SHAPE_CASES = [
    pytest.param(name, read, empty, expected, content, found, id=f"{label}-{index}-{found}")
    for name, read, empty, expected, shapes, label in [
        ("analysis_results.json", ResultsRepository.load_results, [], "array",
         _LIST_SHAPES, "results"),
        ("webhook_results.json", ResultsRepository.load_webhook_results, [], "array",
         _LIST_SHAPES, "webhook"),
        ("defect_density.json", ResultsRepository.load_defect_density, {}, "object",
         _DENSITY_SHAPES, "density"),
    ]
    for index, (content, found) in enumerate(shapes)
]


def _warnings(caplog) -> list[str]:
    return [
        record.getMessage()
        for record in caplog.records
        if record.name == LOGGER and record.levelno == logging.WARNING
    ]


def _moved_aside(directory: Path, name: str) -> list[Path]:
    return [p for p in directory.iterdir() if p.name.startswith(f"{name}.corrupt-")]


@pytest.mark.parametrize("name,read,empty,expected,content,found", _SHAPE_CASES)
def test_valid_json_of_the_wrong_shape_is_quarantined_byte_for_byte(
    tmp_path, caplog, name, read, empty, expected, content, found
):
    """Replaces PR12's test_a_file_of_the_wrong_shape_reads_as_empty_and_is_left_alone,
    which pinned the measured behaviour this PR changes: "Valid JSON of the
    wrong shape is not corrupt: nothing is quarantined." """
    original = content.encode("utf-8")
    (tmp_path / name).write_bytes(original)

    assert read(_repository(tmp_path)) == empty

    files = sorted(p.name for p in _data_files(tmp_path))
    assert len(files) == 1, files
    assert re.fullmatch(rf"{re.escape(name)}\.corrupt-\d{{8}}-\d{{6}}", files[0]), files
    assert (tmp_path / files[0]).read_bytes() == original
    # The path and the two JSON types, never a value from the file.
    assert _warnings(caplog) == [
        f"Unexpected JSON shape in {tmp_path / name}: expected {expected}, found {found}."
    ]
    assert any(message.startswith("Moved corrupt file to ") for message in _errors(caplog))
    assert not [m for m in caplog.messages if _MARKER in m], caplog.messages


@pytest.mark.parametrize(
    "content",
    [f'{{"bug_key": "OLD-1", "query": "{_MARKER}"}}', "null"],
    ids=["object", "null"],
)
@pytest.mark.parametrize(
    "name,write,read",
    [
        ("analysis_results.json", ResultsRepository.upsert_result, ResultsRepository.load_results),
        ("webhook_results.json", ResultsRepository.append_webhook_result,
         ResultsRepository.load_webhook_results),
    ],
    ids=["upsert", "append-webhook"],
)
def test_a_writer_moves_a_wrong_shape_file_aside_and_starts_a_new_one(
    tmp_path, caplog, name, write, read, content
):
    original = content.encode("utf-8")
    (tmp_path / name).write_bytes(original)
    repository = _repository(tmp_path)

    assert write(repository, _result("NEW-1", 30)) is True

    assert read(repository) == [_result("NEW-1", 30)]
    moved = _moved_aside(tmp_path, name)
    assert len(moved) == 1, sorted(p.name for p in _data_files(tmp_path))
    assert moved[0].read_bytes() == original
    assert sorted(p.name for p in _data_files(tmp_path)) == sorted([name, moved[0].name])
    assert not [m for m in caplog.messages if _MARKER in m or "NEW-1" in m], caplog.messages


def test_after_a_wrong_shape_density_map_is_moved_aside_the_next_save_starts_a_new_file(
    tmp_path,
):
    """The density map is derived data and save_defect_density does not read
    first — as with corrupt JSON, the file is moved aside when it is read."""
    original = b"[1, 2]"
    (tmp_path / "defect_density.json").write_bytes(original)
    repository = _repository(tmp_path)
    density = {"Auth": {"bug_density": 0.1}}

    assert repository.load_defect_density() == {}
    assert repository.save_defect_density(density) is True

    assert repository.load_defect_density() == density
    moved = _moved_aside(tmp_path, "defect_density.json")
    assert len(moved) == 1, sorted(p.name for p in _data_files(tmp_path))
    assert moved[0].read_bytes() == original


# ---------------------------------------------------------------------------
# PR15 — elements that are not objects (user decisions (a), 2a, 2026-12-21)
# ---------------------------------------------------------------------------
# Measured at d03a320: a result array such as [1, "x"] read back as it was,
# with nothing in the log; upsert_result raised AttributeError on it and
# append_webhook_result added the new record next to the bad elements. A
# density map whose module value was not an object read back as it was too.
# Now the whole file is moved aside like any other wrong shape — a mixed array
# included, its valid records with it: nothing is filtered out. The log names
# the path and the JSON types of the offending elements, never a value (a
# density key is a module name from the file, so it stays out as well).

_OBJECT = {"bug_key": "OLD-1", "query": _MARKER, "risk_score": 10}

_ELEMENT_CASES = [
    # Listed out of order and with a repeat: the types are named once, sorted.
    pytest.param([_MARKER, 1, 2], "number, string", id="string-and-numbers"),
    pytest.param([_OBJECT, 1], "number", id="mixed-object-and-number"),
    pytest.param([None], "null", id="null"),
    pytest.param([[{"bug_key": "OLD-1"}]], "array", id="nested-array"),
    pytest.param([_MARKER], "string", id="string"),
    pytest.param([True], "boolean", id="boolean"),
]

_DENSITY_VALUE_CASES = [
    pytest.param({"Authentication": 1}, "number", id="number"),
    pytest.param({"Authentication": None}, "null", id="null"),
    pytest.param({"Authentication": [1]}, "array", id="array"),
    pytest.param({_MARKER: _MARKER}, "string", id="string"),
    pytest.param({"Authentication": {"bug_density": 0.1}, "Payment": True}, "boolean",
                 id="mixed-object-and-boolean"),
]

_LIST_FILES = [
    ("analysis_results.json", ResultsRepository.load_results),
    ("webhook_results.json", ResultsRepository.load_webhook_results),
]


def _assert_moved_aside_alone(directory: Path, name: str, original: bytes) -> None:
    files = sorted(p.name for p in _data_files(directory))
    assert len(files) == 1, files
    assert re.fullmatch(rf"{re.escape(name)}\.corrupt-\d{{8}}-\d{{6}}", files[0]), files
    assert (directory / files[0]).read_bytes() == original


@pytest.mark.parametrize("content,found", _ELEMENT_CASES)
@pytest.mark.parametrize("name,read", _LIST_FILES, ids=["results", "webhook"])
def test_an_array_with_an_element_that_is_not_an_object_is_quarantined_whole(
    tmp_path, caplog, name, read, content, found
):
    original = json.dumps(content).encode("utf-8")
    (tmp_path / name).write_bytes(original)

    assert read(_repository(tmp_path)) == []

    _assert_moved_aside_alone(tmp_path, name, original)
    assert _warnings(caplog) == [
        f"Unexpected JSON shape in {tmp_path / name}: "
        f"expected array of objects, found array containing {found}."
    ]
    assert any(message.startswith("Moved corrupt file to ") for message in _errors(caplog))
    assert not [m for m in caplog.messages if _MARKER in m], caplog.messages


@pytest.mark.parametrize("content,found", _DENSITY_VALUE_CASES)
def test_a_density_map_with_a_module_value_that_is_not_an_object_is_quarantined(
    tmp_path, caplog, content, found
):
    name = "defect_density.json"
    original = json.dumps(content).encode("utf-8")
    (tmp_path / name).write_bytes(original)

    assert _repository(tmp_path).load_defect_density() == {}

    _assert_moved_aside_alone(tmp_path, name, original)
    assert _warnings(caplog) == [
        f"Unexpected JSON shape in {tmp_path / name}: "
        f"expected object of objects, found object containing {found}."
    ]
    assert not [m for m in caplog.messages if _MARKER in m], caplog.messages


@pytest.mark.parametrize(
    "content",
    [[1, "x"], [_OBJECT, 1]],
    ids=["number-and-string", "mixed-object-and-number"],
)
@pytest.mark.parametrize(
    "name,write,read",
    [
        ("analysis_results.json", ResultsRepository.upsert_result, ResultsRepository.load_results),
        ("webhook_results.json", ResultsRepository.append_webhook_result,
         ResultsRepository.load_webhook_results),
    ],
    ids=["upsert", "append-webhook"],
)
def test_a_writer_moves_an_array_with_bad_elements_aside_and_starts_a_new_one(
    tmp_path, caplog, name, write, read, content
):
    """The valid record of a mixed array goes aside with the rest, byte for
    byte; it is not carried into the new file (user decision, 2026-12-21)."""
    original = json.dumps(content).encode("utf-8")
    (tmp_path / name).write_bytes(original)
    repository = _repository(tmp_path)

    assert write(repository, _result("NEW-1", 30)) is True

    assert read(repository) == [_result("NEW-1", 30)]
    moved = _moved_aside(tmp_path, name)
    assert len(moved) == 1, sorted(p.name for p in _data_files(tmp_path))
    assert moved[0].read_bytes() == original
    assert sorted(p.name for p in _data_files(tmp_path)) == sorted([name, moved[0].name])
    assert not [m for m in caplog.messages if _MARKER in m or "NEW-1" in m], caplog.messages


def test_after_a_density_map_with_bad_values_is_moved_aside_the_next_save_starts_a_new_file(
    tmp_path,
):
    original = json.dumps({"Authentication": 1}).encode("utf-8")
    (tmp_path / "defect_density.json").write_bytes(original)
    repository = _repository(tmp_path)
    density = {"Auth": {"bug_density": 0.1}}

    assert repository.load_defect_density() == {}
    assert repository.save_defect_density(density) is True

    assert repository.load_defect_density() == density
    moved = _moved_aside(tmp_path, "defect_density.json")
    assert len(moved) == 1, sorted(p.name for p in _data_files(tmp_path))
    assert moved[0].read_bytes() == original


@pytest.mark.parametrize(
    "name,read,content",
    [
        ("analysis_results.json", ResultsRepository.load_results, [_OBJECT]),
        ("analysis_results.json", ResultsRepository.load_results, []),
        ("webhook_results.json", ResultsRepository.load_webhook_results, [_OBJECT]),
        ("webhook_results.json", ResultsRepository.load_webhook_results, []),
        ("defect_density.json", ResultsRepository.load_defect_density,
         {"Authentication": {"bug_density": 0.1}}),
        ("defect_density.json", ResultsRepository.load_defect_density, {}),
    ],
    ids=["results-objects", "results-empty", "webhook-objects", "webhook-empty",
         "density-objects", "density-empty"],
)
def test_files_whose_elements_are_all_objects_are_read_as_they_are(
    tmp_path, caplog, name, read, content
):
    """Guard: the element check leaves a well-formed file alone — and an empty
    array or map has no element to object to."""
    original = json.dumps(content).encode("utf-8")
    (tmp_path / name).write_bytes(original)

    assert read(_repository(tmp_path)) == content

    assert [p.name for p in _data_files(tmp_path)] == [name]
    assert (tmp_path / name).read_bytes() == original
    assert not [r for r in caplog.records if r.name == LOGGER], caplog.messages
