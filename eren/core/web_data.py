"""Which data files KYRON Web has, how they are protected, and what they are worth (M1 step 5; M3).

The stores repair or replace a file they cannot use, and some keep only the newest damaged version. So
``webui`` checks the files here before EREN opens them. ``check()`` writes nothing; only SQLite itself may
finish undoing a write that a crash interrupted.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable
from contextlib import closing
from datetime import date
from enum import Enum
from pathlib import Path

from eren.conversation import continuity
from eren.core.web_purge import clean_folders, clean_memory
from eren.execution import history
from eren.execution.history import MissionStore, parse_missions
from eren.files.folders import parse_folders
from eren.memory import user_memory
from shared.configuration.experimental_paths import ExperimentalPaths
from shared.storage.safe_file import ProtectedFile

_VERSIONS = {"memory": user_memory.FORMAT_VERSION, "missions": history.FORMAT_VERSION,
             "briefing": continuity.FORMAT_VERSION}
EMPTY_MEMORY = user_memory.store_content([])
_NOT_DAMAGE = {sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED, sqlite3.SQLITE_IOERR, sqlite3.SQLITE_CANTOPEN,
               sqlite3.SQLITE_READONLY, sqlite3.SQLITE_PERM, sqlite3.SQLITE_AUTH, sqlite3.SQLITE_FULL}


class Condition(Enum):
    """What a data file is worth."""

    GOOD = "good"
    MISSING = "missing"
    DAMAGED = "damaged"
    UNREADABLE = "unreadable"  # it cannot be opened now, so nobody knows
    NEWER = "newer"  # a later version wrote it


def protected_files(paths: ExperimentalPaths) -> dict[str, ProtectedFile]:
    """The files whose every change is recorded and copied, by kind.

    Missions cannot be deleted by the user, so nothing is ever forgotten there. An old damaged index holds
    only names that indexing finds again; it is removed when a folder is.
    """
    return {
        "memory": ProtectedFile(paths.memory, paths.backups, valid=user_memory.is_store, clean=clean_memory,
                                worth_keeping=user_memory.has_facts),
        "missions": ProtectedFile(paths.missions, paths.backups, valid=_valid(parse_missions)),
        "folders": ProtectedFile(paths.files_root / "folders.json", paths.backups, valid=_valid(parse_folders),
                                 clean=clean_folders, rebuildable=("index",)),
    }


def _valid(parse: Callable[[bytes], object]) -> Callable[[bytes], bool]:
    def valid(content: bytes) -> bool:
        try:
            parse(content)
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
            return False
        return True
    return valid


def check(kind: str, path: Path) -> Condition:
    """Return the condition of the ``kind`` file (memory, missions, folders, briefing or index) at ``path``."""
    if not path.exists():
        return Condition.MISSING
    if kind == "index":
        return _check_index(path)
    try:
        content = path.read_bytes()
        data = json.loads(content.decode("utf-8"))
    except OSError:
        return Condition.UNREADABLE
    except (ValueError, RecursionError):
        return Condition.DAMAGED
    version = data.get("format_version") if isinstance(data, dict) else None
    if type(version) is int and version > _VERSIONS.get(kind, version):
        return Condition.NEWER
    try:
        if kind == "memory":
            return Condition.GOOD if user_memory.is_store(content) else Condition.DAMAGED
        if kind == "missions":
            parse_missions(content)
        elif kind == "folders":
            parse_folders(content)
        elif data["format"] != continuity.FORMAT:
            return Condition.DAMAGED
        else:
            date.fromisoformat(data["last_briefing"])
    except (ValueError, KeyError, TypeError, AttributeError):
        return Condition.DAMAGED
    return Condition.GOOD


def facts_in(content: bytes) -> int | None:
    """Return how many facts a memory file's ``content`` holds, or ``None`` if it is damaged."""
    return len(json.loads(content)["facts"]) if user_memory.is_store(content) else None


def merge_memory(before: bytes, now: bytes) -> bytes:
    """Return the good memory ``now`` with every fact of ``before``; ``ValueError`` if that is too much."""
    return user_memory.merged(before, now)


def lost_memory(paths: ExperimentalPaths) -> int:
    """Return how many of EREN's facts were lost by something else than a command (``user_memory.lost_elsewhere``).

    A missing memory file whose copy is still there may have been deleted on purpose; ``webui.recovery`` handles it.
    """
    file = protected_files(paths)["memory"]
    if not file.path.exists() and file.copy.exists():
        return 0
    return user_memory.lost_elsewhere(file)


def unfinished_missions(path: Path) -> int:
    """Return how many missions a good mission file at ``path`` holds that never finished."""
    return len(MissionStore(path).read().unfinished) if path.exists() else 0


def _check_index(path: Path) -> Condition:
    try:
        with closing(sqlite3.connect(path, timeout=1.0)) as connection:
            if connection.execute("PRAGMA quick_check(1)").fetchone()[0] != "ok":
                return Condition.DAMAGED
            if connection.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()[0]:
                connection.execute("SELECT path, name, name_folded, parent, extension, size, modified_time, "
                                   "is_directory FROM files LIMIT 1").fetchone()
    except sqlite3.Error as error:
        code = getattr(error, "sqlite_errorcode", sqlite3.SQLITE_CORRUPT) & 0xFF
        return Condition.UNREADABLE if code in _NOT_DAMAGE else Condition.DAMAGED
    return Condition.GOOD
