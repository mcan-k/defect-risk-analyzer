"""
A result that could not be saved (Faz 6E-2: measured in PR 12, fixed in PR 13).

KNOWN-DEBT, "Failed result writes are logged, not surfaced". Measured at b7713e0
with a repository whose files cannot be written (their parent is a regular
file, so `mkdir` raises — the same on Windows, Linux and for root):

  * POST /analyze, /analyze/bulk and /webhook/jira answered 200 with the full
    result, and nothing in the response differed from a saved one; bulk counted
    the unsaved results as `analyzed`;
  * the result was not on disk afterwards; only the server log knew.

PR13 (user decision (a), 2026-11-22) adds a `persisted` field to those three
responses and changes nothing else in them: same status codes, same fields with
the same meaning — bulk still counts an unsaved result as `analyzed`. What
`persisted` means per endpoint is pinned below. The dashboard's face of the
same defect is in tests/test_dashboard_pages.py.

A second face was measured in PR12 (PLAN DIŞI): `_write_json` opened the
target itself with "w", so a write that failed part way — disk full — left a
truncated file. The next read quarantined it, and the quarantined copy was the
truncated one: the history that was on disk before the write was gone for good.
PR13 made the write atomic; that test is an ordinary one now.

PR13 also quarantines a results file that is not valid UTF-8 (user decision 1a,
2026-11-22) and refuses to write over a file it could not read (2a); what the
endpoints answer in both cases is pinned at the end.

PR14 (user decision (a), 2026-12-20) moves aside a file of valid JSON but the
wrong shape the same way; the endpoints' answers do not change (measured at
074a87f and pinned below the UTF-8 tests).

PR15 (user decisions (a), 1a and 2a, 2026-12-21) moves aside a result array
with an element that is not an object, and a density map with a module value
that is not an object. Unlike PR14 this changes answers — the ones the user
approved, and only in these cases; pinned after the PR14 test.

The four tests that were xfail(strict) under K-E3 in PR12 are ordinary tests
now, their assertions unchanged: design-neutral on purpose, they only require
that a caller CAN tell an unsaved result from a saved one.

Same isolation as tests/test_api_error_responses.py: `api.analyzer` swapped
through monkeypatch, the API-key dependency through dependency_overrides, no
lifespan; every collaborator but the repository is a stub.
"""

import builtins
import json
import logging
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from test_analysis_service_breaker import (  # sibling module, not a package
    BUGS,
    StubAnonymizer,
    StubLLM,
    StubVectorStore,
)

from defect_risk_analyzer import api, config
from defect_risk_analyzer.adapters import json_file
from defect_risk_analyzer.adapters import results_repository as results_repository_module
from defect_risk_analyzer.adapters.results_repository import ResultsRepository
from defect_risk_analyzer.api_auth import require_api_key
from defect_risk_analyzer.services.analysis_service import AnalysisService

WEBHOOK_BUG = {
    "webhookEvent": "jira:issue_created",
    "issue": {
        "key": "AP-9",
        "fields": {
            "issuetype": {"name": "Bug"},
            "summary": "Login fails",
            "components": [{"name": "Authentication"}],
        },
    },
}

# Headers that differ between any two responses whatever was saved.
_VOLATILE_HEADERS = {"date", "content-length"}


def _repository(directory: Path) -> ResultsRepository:
    return ResultsRepository(
        results_file=directory / "analysis_results.json",
        webhook_results_file=directory / "webhook_results.json",
        defect_density_file=directory / "defect_density.json",
    )


def _blocked_repository(tmp_path: Path) -> ResultsRepository:
    blocker = tmp_path / "blocker"
    blocker.write_text("a file, not a directory", encoding="utf-8")
    return _repository(blocker)


def _service(repository: ResultsRepository) -> AnalysisService:
    service = AnalysisService(
        vector_store=StubVectorStore(),
        repository=repository,
        anonymizer=StubAnonymizer(),
        llm=StubLLM(),
    )
    service.load_bugs([dict(bug) for bug in BUGS], index=False)
    return service


def _without_timestamps(value):
    """`analyzed_at` differs between any two runs; nothing else should."""
    if isinstance(value, dict):
        return {k: _without_timestamps(v) for k, v in value.items() if k != "analyzed_at"}
    if isinstance(value, list):
        return [_without_timestamps(v) for v in value]
    return value


def _answer(monkeypatch, repository, path, body):
    """What a caller sees: status, body (timestamps out) and stable headers."""
    monkeypatch.setattr(api, "analyzer", _service(repository))
    response = TestClient(api.app).post(path, json=body)
    headers = {
        name.lower(): value
        for name, value in response.headers.items()
        if name.lower() not in _VOLATILE_HEADERS
    }
    return response.status_code, _without_timestamps(response.json()), headers


@pytest.fixture(autouse=True)
def _no_api_key_no_sleep(monkeypatch):
    monkeypatch.setitem(api.app.dependency_overrides, require_api_key, lambda: "test-key")
    # GROQ_SLEEP defaults to 2.0 and is read at call time (test_analysis_service_breaker).
    monkeypatch.setattr(config, "GROQ_SLEEP", 0)


@pytest.mark.parametrize(
    "path,body,saved_file",
    [
        ("/analyze", {"bug_key": "AP-1"}, "analysis_results.json"),
        ("/analyze/bulk", {"bug_keys": ["AP-1", "AP-2"]}, "analysis_results.json"),
        ("/webhook/jira", WEBHOOK_BUG, "webhook_results.json"),
    ],
    ids=["analyze", "analyze-bulk", "webhook"],
)
def test_a_caller_can_tell_an_unsaved_result_from_a_saved_one(
    monkeypatch, tmp_path, path, body, saved_file
):
    saved_directory = tmp_path / "saved"
    saved = _answer(monkeypatch, _repository(saved_directory), path, body)
    assert saved[0] == 200, f"precondition: the saved request succeeds, got {saved}"
    assert (saved_directory / saved_file).is_file(), "precondition: the result was saved"

    blocked = _blocked_repository(tmp_path)
    unsaved = _answer(monkeypatch, blocked, path, body)
    assert blocked.load_results() == [] and blocked.load_webhook_results() == [], (
        "precondition: nothing was saved"
    )

    assert unsaved != saved, (
        f"{path}: a result that was not saved is answered exactly like one that was"
    )


def test_a_write_that_fails_part_way_keeps_the_history_it_replaces(tmp_path, monkeypatch):
    """Disk full on the fourth chunk json.dump writes. Measured at b7713e0: the
    file was cut to its first chunks, the next read moved that cut file aside,
    and the two results that were on disk before the write were in neither.
    xfail(strict) in PR12; PR13's atomic write fixed it (the chunks go to a
    temporary file, which is removed)."""
    repository = _repository(tmp_path)
    old = [{"bug_key": "OLD-1", "risk_score": 10}, {"bug_key": "OLD-2", "risk_score": 20}]
    for result in old:
        assert repository.upsert_result(result) is True
    real_open = builtins.open

    class _FillsUp:
        """A file object whose fourth write raises ENOSPC."""

        def __init__(self, handle):
            self._handle = handle
            self._writes = 0

        def write(self, text):
            self._writes += 1
            if self._writes > 3:
                raise OSError(28, "No space left on device")
            return self._handle.write(text)

        def __getattr__(self, name):
            return getattr(self._handle, name)

        def __enter__(self):
            return self

        def __exit__(self, *exc_info):
            return self._handle.__exit__(*exc_info)

    def filling_open(file, mode="r", *args, **kwargs):
        handle = real_open(file, mode, *args, **kwargs)
        # Any mode that writes: PR13's atomic write creates its temporary
        # file with "x".
        return _FillsUp(handle) if set(mode) & set("wxa") else handle

    # Module-level `open` shadows the builtin for json_file only.
    with monkeypatch.context() as patch:
        patch.setattr(json_file, "open", filling_open, raising=False)
        assert repository.upsert_result({"bug_key": "NEW-1", "risk_score": 30}) is False

    assert repository.load_results() == old, (
        "a write that failed part way destroyed the history it was replacing"
    )
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "analysis_results.json", "results.lock"
    ], (
        "the failed write left a temporary or quarantined file behind"
    )


# ---------------------------------------------------------------------------
# A results file that is not valid UTF-8 (PR13, user decision 1a, 2026-11-22)
# ---------------------------------------------------------------------------
# Measured at f9fb47a: UnicodeDecodeError is a ValueError, not a
# JSONDecodeError, so nothing caught it. POST /analyze answered 400 with the
# codec's message as `detail`, POST /webhook/jira and the three GETs 500, and
# bulk analysis skipped every bug. Now the file is quarantined like corrupt
# JSON. These status changes, and only these, are the user's decision 1a.

_NOT_UTF8 = b'[{"bug_key": "OLD-1", "query": "\xff\xfe not utf-8"}]'
_CODEC_WORDS = ("codec", "decode", "utf-8", "0xff")


def _quarantined(directory: Path, name: str) -> list[Path]:
    return [p for p in directory.iterdir() if p.name.startswith(f"{name}.corrupt-")]


@pytest.mark.parametrize(
    "method,path,body,bad_file,expected",
    [
        ("post", "/analyze", {"bug_key": "AP-1"}, "analysis_results.json", None),
        ("post", "/analyze/bulk", {"bug_keys": ["AP-1", "AP-2"]}, "analysis_results.json",
         {"total": 2, "analyzed": 2, "skipped": 0, "skipped_keys": []}),
        ("post", "/webhook/jira", WEBHOOK_BUG, "webhook_results.json", None),
        ("get", "/results", None, "analysis_results.json", []),
        ("get", "/results/webhook", None, "webhook_results.json", []),
        ("get", "/risks", None, "defect_density.json", None),
    ],
    ids=["analyze", "analyze-bulk", "webhook", "results", "results-webhook", "risks"],
)
def test_a_results_file_that_is_not_utf8_is_quarantined_and_the_request_succeeds(
    monkeypatch, tmp_path, method, path, body, bad_file, expected
):
    (tmp_path / bad_file).write_bytes(_NOT_UTF8)
    monkeypatch.setattr(api, "analyzer", _service(_repository(tmp_path)))
    client = TestClient(api.app, raise_server_exceptions=False)

    response = client.post(path, json=body) if method == "post" else client.get(path)

    assert response.status_code == 200, (response.status_code, response.text)
    lowered = response.text.lower()
    assert not [word for word in _CODEC_WORDS if word in lowered], response.text
    if isinstance(expected, dict):
        assert {k: response.json()[k] for k in expected} == expected
    elif expected is not None:
        assert response.json() == expected
    moved = _quarantined(tmp_path, bad_file)
    assert len(moved) == 1, sorted(p.name for p in tmp_path.iterdir())
    assert moved[0].read_bytes() == _NOT_UTF8


# ---------------------------------------------------------------------------
# Valid JSON of the wrong shape (PR14, user decision (a), 2026-12-20)
# ---------------------------------------------------------------------------
# Measured at 074a87f: every endpoint answered exactly as it does with no file
# at all — same status, same body — and the three POSTs wrote over the file.
# Now the file is moved aside like corrupt JSON. The answers must not change:
# any change to an HTTP status code or body is a user decision first.

_WRONG_SHAPE = b'{"bug_key": "OLD-1", "query": "kept, not overwritten"}'
_WRONG_DENSITY = b'[{"Authentication": 1}]'


def _plain_answer(directory: Path, monkeypatch, method: str, path: str, body):
    monkeypatch.setattr(api, "analyzer", _service(_repository(directory)))
    client = TestClient(api.app, raise_server_exceptions=False)
    response = client.post(path, json=body) if method == "post" else client.get(path)
    return response.status_code, _without_timestamps(response.json())


@pytest.mark.parametrize(
    "method,path,body,bad_file,content",
    [
        ("post", "/analyze", {"bug_key": "AP-1"}, "analysis_results.json", _WRONG_SHAPE),
        ("post", "/analyze/bulk", {"bug_keys": ["AP-1", "AP-2"]}, "analysis_results.json",
         _WRONG_SHAPE),
        ("post", "/webhook/jira", WEBHOOK_BUG, "webhook_results.json", _WRONG_SHAPE),
        ("get", "/results", None, "analysis_results.json", _WRONG_SHAPE),
        ("get", "/results/webhook", None, "webhook_results.json", _WRONG_SHAPE),
        ("get", "/risks", None, "defect_density.json", _WRONG_DENSITY),
        ("get", "/blind-spots", None, "analysis_results.json", _WRONG_SHAPE),
    ],
    ids=["analyze", "analyze-bulk", "webhook", "results", "results-webhook", "risks",
         "blind-spots"],
)
def test_a_wrong_shape_file_is_moved_aside_and_the_answer_is_unchanged(
    monkeypatch, tmp_path, method, path, body, bad_file, content
):
    clean, shaped = tmp_path / "clean", tmp_path / "shaped"
    clean.mkdir()
    shaped.mkdir()
    (shaped / bad_file).write_bytes(content)

    expected = _plain_answer(clean, monkeypatch, method, path, body)
    answer = _plain_answer(shaped, monkeypatch, method, path, body)

    assert expected[0] == 200, f"precondition: {path} succeeds with no file, got {expected}"
    assert answer == expected
    moved = _quarantined(shaped, bad_file)
    assert len(moved) == 1, sorted(p.name for p in shaped.iterdir())
    assert moved[0].read_bytes() == content


# ---------------------------------------------------------------------------
# Elements that are not objects (PR15, user decisions (a), 1a, 2a, 2026-12-21)
# ---------------------------------------------------------------------------
# Measured at d03a320 with [1, "x"] in analysis_results.json: POST /analyze,
# POST /webhook/jira and GET /blind-spots answered 500 with their fixed detail,
# GET /risks a bare 500 "Internal Server Error", POST /analyze/bulk 200 with
# both keys skipped (analyzed 0, results []), GET /results 200 with [1, "x"].
# With it in webhook_results.json only GET /results/webhook differed: [1, "x"].
# With {"Authentication": 1} in defect_density.json GET /risks answered 500.
#
# The user approved exactly these changes: each of those answers becomes the
# answer with no file at all. Every other answer was already that one and must
# stay so; the file is moved aside only by an endpoint that reads it.

_BAD_ELEMENTS = b'[1, "x"]'
_BAD_DENSITY_VALUE = b'{"Authentication": 1}'

_ELEMENT_ENDPOINTS = [
    # (method, path, body, reads analysis_results.json, reads webhook_results.json)
    ("post", "/analyze", {"bug_key": "AP-1"}, True, False),
    ("post", "/analyze/bulk", {"bug_keys": ["AP-1", "AP-2"]}, True, False),
    ("post", "/webhook/jira", WEBHOOK_BUG, True, True),
    ("get", "/results", None, True, False),
    ("get", "/results/webhook", None, False, True),
    ("get", "/risks", None, True, False),
    ("get", "/blind-spots", None, True, False),
]
_ELEMENT_CASES = [
    pytest.param(
        method, path, body, bad_file,
        reads_analysis if bad_file.startswith("analysis") else reads_webhook,
        id=f"{bad_file.split('_')[0]}-{path.strip('/').replace('/', '-')}",
    )
    for bad_file in ("analysis_results.json", "webhook_results.json")
    for method, path, body, reads_analysis, reads_webhook in _ELEMENT_ENDPOINTS
]


@pytest.mark.parametrize("method,path,body,bad_file,reads_it", _ELEMENT_CASES)
def test_bad_elements_are_moved_aside_and_the_answer_is_the_no_file_answer(
    monkeypatch, tmp_path, method, path, body, bad_file, reads_it
):
    clean, shaped = tmp_path / "clean", tmp_path / "shaped"
    clean.mkdir()
    shaped.mkdir()
    (shaped / bad_file).write_bytes(_BAD_ELEMENTS)

    expected = _plain_answer(clean, monkeypatch, method, path, body)
    answer = _plain_answer(shaped, monkeypatch, method, path, body)

    assert expected[0] == 200, f"precondition: {path} succeeds with no file, got {expected}"
    assert answer == expected
    moved = _quarantined(shaped, bad_file)
    if reads_it:
        assert len(moved) == 1, sorted(p.name for p in shaped.iterdir())
        assert moved[0].read_bytes() == _BAD_ELEMENTS
    else:
        assert moved == [], sorted(p.name for p in shaped.iterdir())
        assert (shaped / bad_file).read_bytes() == _BAD_ELEMENTS


@pytest.mark.parametrize(
    "method,path,body,after",
    [
        ("get", "/risks", None, "moved"),
        # save_defect_density does not read first: the map is rewritten, as it
        # was at d03a320, and nothing is moved aside.
        ("post", "/analyze", {"bug_key": "AP-1"}, "rewritten"),
    ],
    ids=["risks", "analyze"],
)
def test_a_density_value_that_is_not_an_object_gives_the_no_file_answer(
    monkeypatch, tmp_path, method, path, body, after
):
    clean, shaped = tmp_path / "clean", tmp_path / "shaped"
    clean.mkdir()
    shaped.mkdir()
    (shaped / "defect_density.json").write_bytes(_BAD_DENSITY_VALUE)

    expected = _plain_answer(clean, monkeypatch, method, path, body)
    answer = _plain_answer(shaped, monkeypatch, method, path, body)

    assert expected[0] == 200, f"precondition: {path} succeeds with no file, got {expected}"
    assert answer == expected
    moved = _quarantined(shaped, "defect_density.json")
    if after == "moved":
        assert len(moved) == 1, sorted(p.name for p in shaped.iterdir())
        assert moved[0].read_bytes() == _BAD_DENSITY_VALUE
    else:
        assert moved == [], sorted(p.name for p in shaped.iterdir())
        rewritten = json.loads((shaped / "defect_density.json").read_text(encoding="utf-8"))
        assert rewritten == json.loads((clean / "defect_density.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# `persisted` (PR13, user decision (a), 2026-11-22): what it means per endpoint
# ---------------------------------------------------------------------------

class _FailingWrites(ResultsRepository):
    """Writes for real except the ones named, which fail like a disk error:
    nothing written, False returned. `fail_upsert_after` lets the first N
    upserts through."""

    def __init__(self, directory: Path, *, upsert=False, webhook=False, density=False,
                 fail_upsert_after: int = 0):
        super().__init__(
            results_file=directory / "analysis_results.json",
            webhook_results_file=directory / "webhook_results.json",
            defect_density_file=directory / "defect_density.json",
        )
        self._fail = {"upsert": upsert, "webhook": webhook, "density": density}
        self._upserts_left = fail_upsert_after

    def upsert_result(self, result):
        if self._fail["upsert"]:
            if self._upserts_left == 0:
                return False
            self._upserts_left -= 1
        return super().upsert_result(result)

    def append_webhook_result(self, result):
        return False if self._fail["webhook"] else super().append_webhook_result(result)

    def save_defect_density(self, density):
        return False if self._fail["density"] else super().save_defect_density(density)


def _post(monkeypatch, repository, path, body):
    monkeypatch.setattr(api, "analyzer", _service(repository))
    return TestClient(api.app, raise_server_exceptions=False).post(path, json=body)


def test_analyze_says_whether_its_result_was_saved_and_changes_nothing_else(
    monkeypatch, tmp_path
):
    saved = _post(monkeypatch, _repository(tmp_path / "saved"), "/analyze", {"bug_key": "AP-1"})
    unsaved = _post(monkeypatch, _blocked_repository(tmp_path), "/analyze", {"bug_key": "AP-1"})

    assert (saved.status_code, unsaved.status_code) == (200, 200)
    assert saved.json()["persisted"] is True
    assert unsaved.json()["persisted"] is False
    rest = [
        {k: v for k, v in _without_timestamps(r.json()).items() if k != "persisted"}
        for r in (saved, unsaved)
    ]
    assert rest[0] == rest[1]


@pytest.mark.parametrize("blocked", [False, True], ids=["saved", "unsaved"])
def test_bulk_says_it_per_result_and_overall_and_still_counts_unsaved_as_analyzed(
    monkeypatch, tmp_path, blocked
):
    repository = _blocked_repository(tmp_path) if blocked else _repository(tmp_path)

    response = _post(monkeypatch, repository, "/analyze/bulk", {"bug_keys": ["AP-1", "AP-2"]})

    assert response.status_code == 200
    body = response.json()
    assert (body["total"], body["analyzed"], body["skipped"]) == (2, 2, 0)
    assert [r["persisted"] for r in body["results"]] == [not blocked, not blocked]
    assert body["persisted"] is (not blocked)


def test_bulk_is_not_persisted_overall_when_one_result_was_not_saved(monkeypatch, tmp_path):
    repository = _FailingWrites(tmp_path, upsert=True, fail_upsert_after=1)

    body = _post(monkeypatch, repository, "/analyze/bulk", {"bug_keys": ["AP-1", "AP-2"]}).json()

    assert [r["persisted"] for r in body["results"]] == [True, False]
    assert body["persisted"] is False
    assert body["analyzed"] == 2
    assert [r["bug_key"] for r in repository.load_results()] == ["AP-1"]


def test_bulk_with_nothing_analyzed_has_nothing_unsaved(monkeypatch, tmp_path):
    body = _post(
        monkeypatch, _repository(tmp_path), "/analyze/bulk", {"bug_keys": ["NOPE-1"]}
    ).json()

    assert (body["analyzed"], body["skipped"], body["results"]) == (0, 1, [])
    assert body["persisted"] is True


@pytest.mark.parametrize(
    "fail,persisted",
    [({}, True), ({"webhook": True}, False), ({"upsert": True}, False)],
    ids=["both-saved", "webhook-history-failed", "analysis-history-failed"],
)
def test_a_webhook_result_counts_as_saved_only_when_both_histories_were(
    monkeypatch, tmp_path, fail, persisted
):
    repository = _FailingWrites(tmp_path, **fail)

    response = _post(monkeypatch, repository, "/webhook/jira", WEBHOOK_BUG)

    assert response.status_code == 200
    assert response.json()["persisted"] is persisted
    # Both writes are still attempted, whatever the other one did.
    assert len(repository.load_results()) == (0 if fail.get("upsert") else 1)
    assert len(repository.load_webhook_results()) == (0 if fail.get("webhook") else 1)


def test_a_skipped_non_bug_webhook_writes_nothing_and_says_persisted_false(
    monkeypatch, tmp_path
):
    """False here is "no record", not "the save failed": nothing is meant to be
    written for an issue that is not a bug."""
    event = {
        "webhookEvent": "jira:issue_created",
        "issue": {"key": "AP-10", "fields": {"issuetype": {"name": "Story"}, "summary": "s"}},
    }

    response = _post(monkeypatch, _repository(tmp_path), "/webhook/jira", event)

    assert response.status_code == 200
    assert response.json()["persisted"] is False
    assert list(tmp_path.iterdir()) == []


def test_the_flag_is_in_the_answer_but_never_on_disk(monkeypatch, tmp_path):
    _post(monkeypatch, _repository(tmp_path), "/analyze", {"bug_key": "AP-1"})
    _post(monkeypatch, _repository(tmp_path), "/webhook/jira", WEBHOOK_BUG)

    for name in ("analysis_results.json", "webhook_results.json"):
        records = json.loads((tmp_path / name).read_text(encoding="utf-8"))
        assert records and not [r for r in records if "persisted" in r], (name, records)


def test_a_density_map_that_was_not_saved_is_logged_and_does_not_count(
    monkeypatch, tmp_path, caplog
):
    """The density map is derived data, recomputed on every analysis: its
    failure is a WARNING, and `persisted` is about the result alone."""
    caplog.set_level(logging.WARNING, logger="defect_risk_analyzer.services.analysis_service")

    response = _post(
        monkeypatch, _FailingWrites(tmp_path, density=True), "/analyze", {"bug_key": "AP-1"}
    )

    assert response.json()["persisted"] is True
    assert [
        r.levelname for r in caplog.records
        if r.getMessage() == "Defect density map was not persisted."
    ] == ["WARNING"]


@pytest.mark.parametrize("condition", ["read-fails", "corrupt-and-unmovable"])
def test_a_history_that_could_not_be_read_is_kept_and_the_result_is_not_persisted(
    monkeypatch, tmp_path, condition
):
    """User decision 2a. Measured at f9fb47a: either condition let the write
    replace the whole history with the one new result, and say nothing."""
    target = tmp_path / "analysis_results.json"
    content = (
        json.dumps([{"bug_key": "OLD-1", "query": "q", "risk_score": 10}]).encode("utf-8")
        if condition == "read-fails"
        else b'[{"bug_key": "OLD-1", "qu'
    )
    target.write_bytes(content)
    if condition == "read-fails":
        real_open = builtins.open

        def refuse_reads(file, mode="r", *args, **kwargs):
            if Path(file) == target and not set(mode) & set("wxa+"):
                raise PermissionError(13, "Permission denied", str(file))
            return real_open(file, mode, *args, **kwargs)

        monkeypatch.setattr(results_repository_module, "open", refuse_reads, raising=False)
    else:
        def refuse(self, destination):
            raise PermissionError(13, "Permission denied", str(self))

        monkeypatch.setattr(Path, "rename", refuse)

    response = _post(monkeypatch, _repository(tmp_path), "/analyze", {"bug_key": "AP-1"})

    assert response.status_code == 200
    assert response.json()["persisted"] is False
    assert target.read_bytes() == content
