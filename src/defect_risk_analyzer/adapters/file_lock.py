"""
An exclusive lock between processes, held by the operating system.

The lock belongs to an open file, not to the file's existence: when the process
holding it dies, the system closes the file and the lock is gone. A leftover
lock file therefore means nothing, and nobody ever has to delete one. Deleting
it would even be wrong — another process could still hold the old file while a
third locks a new one.

`flock` on POSIX, `msvcrt.locking` (one byte) on Windows. Both are tied to the
file handle, so two threads that each open the file exclude each other as well.
"""

import contextlib
import errno
import os
import sys
import time
from collections.abc import Iterator
from pathlib import Path

if sys.platform == "win32":
    import msvcrt
else:
    import fcntl

#: How often a waiting caller tries again. There is no portable way to wait for
#: the lock with a time limit, so waiting is asking repeatedly.
_POLL_SECONDS = 0.002

#: What "somebody else holds it" looks like; anything else is a real error.
_HELD_BY_ANOTHER = {errno.EACCES, errno.EAGAIN, errno.EDEADLK}


class LockTimeout(OSError):
    """The lock stayed with someone else for the whole waiting time."""


@contextlib.contextmanager
def exclusive_lock(path: Path, timeout: float, *, create: bool = True) -> Iterator[None]:
    """Hold the lock on `path` for the duration of the block.

    Args:
        path: The lock file. Its contents are never read or written.
        timeout: Longest wait, in seconds.
        create: Create the file when it is missing.

    Raises:
        LockTimeout: someone else held the lock for `timeout` seconds.
        OSError: the file could not be opened (FileNotFoundError when it is
            missing and `create` is False) or the file system cannot lock.
    """
    # Read-only is enough to lock, and lets two accounts share the file.
    fd = os.open(path, os.O_RDONLY | (os.O_CREAT if create else 0), 0o666)
    try:
        deadline = time.monotonic() + timeout
        while not _try_lock(fd):
            if time.monotonic() >= deadline:
                raise LockTimeout(f"still held by another process after {timeout:g} s")
            time.sleep(_POLL_SECONDS)
        try:
            yield
        finally:
            _unlock(fd)
    finally:
        os.close(fd)


def _try_lock(fd: int) -> bool:
    """Take the lock if it is free. False when someone else holds it."""
    try:
        if sys.platform == "win32":
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as e:
        if e.errno in _HELD_BY_ANOTHER:
            return False
        raise
    return True


def _unlock(fd: int) -> None:
    if sys.platform == "win32":
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
    else:
        fcntl.flock(fd, fcntl.LOCK_UN)
