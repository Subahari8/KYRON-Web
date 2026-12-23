"""One running KYRON Web, decided by a Windows lock on a file (M1 step 3).

Windows frees the lock when the program ends, also after a crash, so nothing here judges the age or
content of a file that was left behind. KYRON Desktop's ``SingleInstance`` needs Qt and is not used.
"""

from __future__ import annotations

import msvcrt
import os
from pathlib import Path


class InstanceLock:
    """An exclusive lock on one file."""

    def __init__(self, path: Path) -> None:
        """Remember ``path``; nothing is opened yet."""
        self._path = path
        self._file: int | None = None

    def acquire(self) -> bool:
        """Return whether this program now holds the lock; ``False`` means another one does.

        Raises:
            OSError: If the file cannot be opened, so that nobody can tell.
        """
        file = os.open(self._path, os.O_RDWR | os.O_CREAT)
        try:
            msvcrt.locking(file, msvcrt.LK_NBLCK, 1)
        except OSError:
            os.close(file)
            return False
        self._file = file
        return True

    def release(self) -> None:
        """Free the lock and remove its file; safe to call more than once."""
        if self._file is None:
            return
        os.close(self._file)  # closing the file frees the lock
        self._file = None
        try:
            os.remove(self._path)
        except OSError:
            pass  # another start has just opened it: it is theirs now
