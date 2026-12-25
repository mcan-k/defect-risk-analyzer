"""
One atomic way to write a JSON file, for everything the program saves as JSON.

The JSON goes to a temporary file next to the target and replaces it in one step
(os.replace). A write that fails part way — disk full, a killed process, a value
json cannot serialise — leaves the previous file byte for byte, and the temporary
file is removed. The temporary name is unique, so two writers cannot share one,
and plain open() gives the new file the permissions a direct write would.

Errors are raised, not logged: bugs.json and the result files report a failed
write differently (jira_client.fetch_and_save, results_repository._write_json).
"""

import contextlib
import json
import os
import time
import uuid
from pathlib import Path
from typing import Any

#: Seconds to wait after each refused replace, before the last try (see _replace).
_REPLACE_PAUSES = (0.01, 0.02, 0.05, 0.1, 0.2)


def write_json_atomically(path: Path, data: Any) -> None:
    """Write `data` to `path`, or raise and leave the file that was there.

    Raises:
        OSError: a disk problem, or a target still in use after the retries.
        TypeError, ValueError: json cannot serialise `data`.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        with open(tmp, "x", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        _replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            tmp.unlink(missing_ok=True)
        raise


def _replace(source: Path, target: Path) -> None:
    """os.replace, tried again for a moment when the target is in use.

    On Windows a file somebody has open cannot be replaced. That is a virus
    scanner or an indexer looking at the file just after a write (about 1 write
    in 3,000 with a single process running, 6E-3e), or another process of ours
    reading bugs.json, which has no lock.
    """
    for pause in _REPLACE_PAUSES:
        try:
            os.replace(source, target)
            return
        except PermissionError:
            time.sleep(pause)
    os.replace(source, target)
