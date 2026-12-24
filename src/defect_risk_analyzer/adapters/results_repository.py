"""
JSON persistence for analysis results and the defect density map.

All reads and writes of `data/*.json` go through here so the analysis service
never touches the filesystem directly.

Corrupted files are quarantined rather than ignored: a file that is not valid
JSON — or not valid UTF-8 — is renamed to `<name>.corrupt-<timestamp>` before an
empty result is returned. Silently returning `[]` would let the next write
replace a damaged — but possibly recoverable — history with a single record.
Valid JSON of the wrong shape — anything but an array in the two result files,
anything but an object in the density map — is set aside the same way, with a
WARNING that names the path and the two JSON types but no value from the file.
(Faz 6E-2, PR 14.) So is a result array with an element that is not an object,
or a density map with a module value that is not an object — the whole file,
valid records included; only the element type is checked, not the fields
inside the objects. (Faz 6E-2, PR 15.)

For the same reason the two writers that read before they write (results and
webhook history) refuse to write when the read failed: a file that could not be
opened, or a corrupt one that could not be moved aside, is left exactly as it
was and the write returns False. (Faz 6E-2, PR 13.)

Every write is atomic: the JSON goes to a temporary file next to the target and
replaces it in one step, so a write that fails part way — disk full, a value
json cannot serialise — leaves the previous file byte for byte. The same
pattern as `jira_client._write_json_atomically`; it is copied here rather than
shared (KNOWN-DEBT, Faz 7 cleanup).

The dashboard and the API server use these files at the same time, so every
access holds one lock, `results.lock` next to the results file (Faz 6E-3e).
Without it a write was lost whenever the other process wrote between this one's
read and its replace, although both had returned True. Readers take the lock
too: on Windows a file that is open for reading cannot be replaced, and one
that is being replaced cannot be opened, so an unlocked reader made writes fail
and now and then showed an empty history. Retrying the replace instead would
only have covered the first half, and only while the reader pauses; a short
retry is there for programs that are not ours (`_replace`).

The lock is a separate file because os.replace swaps the target itself. A
writer that cannot get it in LOCK_TIMEOUT_SECONDS does not write and returns
False; a reader then reads anyway, as it always did.
"""

import contextlib
import json
import logging
import os
import time
import uuid
from collections.abc import Callable, Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

from defect_risk_analyzer import config
from defect_risk_analyzer.adapters.file_lock import exclusive_lock

logger = logging.getLogger(__name__)

#: Longest wait for the other process. One write holds the lock for well under
#: a second even with 10,000 saved results (docs/ROADMAP-v2.md, question j), so
#: reaching this means the holder is stuck, not busy.
LOCK_TIMEOUT_SECONDS = 10.0

#: Seconds to wait after each refused replace, before the last try (see _replace).
_REPLACE_PAUSES = (0.01, 0.02, 0.05, 0.1, 0.2)


def json_type(value: Any) -> str:
    """The JSON name of a parsed value's type — for the log, never the value."""
    if value is None:
        return "null"
    if isinstance(value, bool):  # before int: bool is a subclass of int
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    return "object"


class _UnreadableFile(Exception):
    """The file exists but its contents could not be read or set aside.

    Internal: public reads turn it into an empty result, the writers that read
    first turn it into a refused write.
    """


class ResultsRepository:
    """Reads and writes the JSON files under `data/`."""

    def __init__(
        self,
        results_file: Path | None = None,
        webhook_results_file: Path | None = None,
        defect_density_file: Path | None = None,
    ) -> None:
        self._results_file = results_file or config.ANALYSIS_RESULTS_FILE
        self._webhook_results_file = webhook_results_file or config.WEBHOOK_RESULTS_FILE
        self._defect_density_file = defect_density_file or config.DEFECT_DENSITY_FILE
        self._lock_file = self._results_file.with_name("results.lock")

    # ------------------------------------------------------------------
    # Analysis results
    # ------------------------------------------------------------------

    def load_results(self) -> list[dict[str, Any]]:
        """Load all analysis results."""
        with self._locked_for_reading(self._results_file):
            return self._read_json_list(self._results_file)

    def upsert_result(self, result: dict[str, Any]) -> bool:
        """Insert or replace an analysis result, keyed by bug_key.

        Returns False without writing when the existing file could not be read,
        or when the other process did not release the lock in time.
        """

        def upsert() -> bool:
            results = self._read_list_for_update(self._results_file)
            if results is None:
                return False

            bug_key = result.get("bug_key")
            if bug_key:
                results = [r for r in results if r.get("bug_key") != bug_key]

            results.append(result)
            return self._write_json(self._results_file, results)

        return self._write_locked(self._results_file, upsert)

    # ------------------------------------------------------------------
    # Webhook results
    # ------------------------------------------------------------------

    def load_webhook_results(self) -> list[dict[str, Any]]:
        """Load webhook-triggered analysis results."""
        with self._locked_for_reading(self._webhook_results_file):
            return self._read_json_list(self._webhook_results_file)

    def append_webhook_result(self, result: dict[str, Any]) -> bool:
        """Append a webhook analysis result to the history.

        Returns False without writing when the existing file could not be read,
        or when the other process did not release the lock in time.
        """

        def append() -> bool:
            results = self._read_list_for_update(self._webhook_results_file)
            if results is None:
                return False
            results.append(result)
            return self._write_json(self._webhook_results_file, results)

        return self._write_locked(self._webhook_results_file, append)

    # ------------------------------------------------------------------
    # Defect density
    # ------------------------------------------------------------------

    def load_defect_density(self) -> dict[str, Any]:
        """Load the defect density map."""
        with self._locked_for_reading(self._defect_density_file):
            data = self._read_json(self._defect_density_file, dict)
        return {} if data is None else data

    def save_defect_density(self, density: dict[str, Any]) -> bool:
        """Persist the defect density map."""
        return self._write_locked(
            self._defect_density_file,
            lambda: self._write_json(self._defect_density_file, density),
        )

    # ------------------------------------------------------------------
    # Lock between processes
    # ------------------------------------------------------------------

    def _write_locked(self, path: Path, write: Callable[[], bool]) -> bool:
        """Run `write` under the lock. False, with nothing written, without it."""
        try:
            self._lock_file.parent.mkdir(parents=True, exist_ok=True)
            with exclusive_lock(self._lock_file, LOCK_TIMEOUT_SECONDS):
                return write()
        except OSError as e:
            logger.error("Did not write %s: could not lock %s: %s", path, self._lock_file, e)
            return False

    @contextlib.contextmanager
    def _locked_for_reading(self, path: Path) -> Iterator[None]:
        """Hold the lock while `path` is read, or read without it.

        Reading never creates the lock file unless there is something to read,
        so a first run still leaves an empty data directory empty.
        """
        with contextlib.ExitStack() as held:
            try:
                held.enter_context(
                    exclusive_lock(self._lock_file, LOCK_TIMEOUT_SECONDS, create=path.exists())
                )
            except FileNotFoundError:
                pass  # neither file exists yet: nothing was ever saved
            except OSError as e:
                logger.warning("Reading %s without the lock %s: %s", path, self._lock_file, e)
            yield

    # ------------------------------------------------------------------
    # File I/O — callers hold the lock
    # ------------------------------------------------------------------

    def _read_json_list(self, path: Path) -> list[dict[str, Any]]:
        """Read a JSON array file, returning an empty list when unusable."""
        data = self._read_json(path, list)
        return [] if data is None else data

    def _read_list_for_update(self, path: Path) -> list[dict[str, Any]] | None:
        """The list a writer appends to, or None when the write must not happen.

        None means the file exists but could not be read, or was corrupt (or of
        the wrong shape) and could not be moved aside: writing would replace
        what is on disk with a single record. The file is left as it is.
        """
        try:
            data = self._load(path, list)
        except _UnreadableFile:
            logger.error(
                "Did not write %s: its current contents could not be read, "
                "and writing would replace them.",
                path,
            )
            return None
        return [] if data is None else data

    def _read_json(self, path: Path, expected: type) -> Any:
        """Read a JSON file, quarantining it if the contents are corrupt."""
        try:
            return self._load(path, expected)
        except _UnreadableFile:
            return None

    def _load(self, path: Path, expected: type) -> Any:
        """Read a JSON file whose top level must be `expected` (list or dict)
        and whose elements (list) or values (dict) must all be objects.

        None when it does not exist or was quarantined: a file that is not
        valid JSON, or valid JSON of another shape, is moved aside.

        Raises:
            _UnreadableFile: it could not be opened or read, or it was corrupt
                or of the wrong shape and could not be moved aside.
        """
        if not path.exists():
            return None
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            # UnicodeDecodeError is a ValueError, not a JSONDecodeError: bytes
            # that are not UTF-8 are as corrupt as text that is not JSON.
            logger.error("Corrupt JSON in %s: %s", path, e)
            if not self._quarantine(path):
                raise _UnreadableFile(path) from e
            return None
        except OSError as e:
            logger.error("Could not read %s: %s", path, e)
            raise _UnreadableFile(path) from e
        if isinstance(data, expected):
            # One level down (user decisions (a) and 2a, 2026-12-21): every
            # element of a result array, every module value of the density map
            # must be an object. Only the type is checked, not the fields
            # inside. A mixed file goes aside whole: nothing is filtered out.
            elements = data if isinstance(data, list) else data.values()
            others = sorted({json_type(e) for e in elements if not isinstance(e, dict)})
            if not others:
                return data
            wanted = f"{json_type(expected())} of objects"
            found = f"{json_type(data)} containing {', '.join(others)}"
        else:
            wanted, found = json_type(expected()), json_type(data)
        # Valid JSON of the wrong shape: taking it as empty would let the next
        # write replace it with a single record (user decision (a), 2026-12-20).
        # Only JSON type names reach the log, never a value (or a key) from the file.
        logger.warning("Unexpected JSON shape in %s: expected %s, found %s.", path, wanted, found)
        if not self._quarantine(path):
            raise _UnreadableFile(path)
        return None

    @staticmethod
    def _quarantine(path: Path) -> bool:
        """Move an unparseable file aside so it is not silently overwritten.

        Returns False when the file could not be moved; it is then still in place.
        """
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        target = path.with_name(f"{path.name}.corrupt-{stamp}")
        try:
            path.rename(target)
            logger.error("Moved corrupt file to %s — inspect it before discarding.", target)
            return True
        except OSError as e:
            logger.error("Could not quarantine %s: %s", path, e)
            return False

    @staticmethod
    def _replace(source: Path, target: Path) -> None:
        """os.replace, tried again for a moment when the target is in use.

        The lock keeps our own processes apart, not a virus scanner or an
        indexer that opens the file just after a write: on Windows that made
        about 1 in 3,000 writes fail with a single process running (6E-3e).
        """
        for pause in _REPLACE_PAUSES:
            try:
                os.replace(source, target)
                return
            except PermissionError:
                time.sleep(pause)
        os.replace(source, target)

    @staticmethod
    def _write_json(path: Path, data: Any) -> bool:
        """Write data to a JSON file atomically. Returns False if the write failed.

        The JSON goes to a temporary file next to `path` and replaces it in one
        step (os.replace), so a write that fails part way leaves the previous
        file exactly as it was, and the temporary file is removed. An OSError is
        logged and returns False; a value json cannot serialise (TypeError,
        ValueError) still raises — it is a bug, not a disk problem — but it too
        leaves the previous file untouched.
        """
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex}.tmp")
            try:
                with open(tmp, "x", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                    f.flush()
                    os.fsync(f.fileno())
                ResultsRepository._replace(tmp, path)
            except BaseException:
                with contextlib.suppress(OSError):
                    tmp.unlink(missing_ok=True)
                raise
            return True
        except OSError as e:
            logger.error("Failed to write %s: %s", path, e)
            return False
