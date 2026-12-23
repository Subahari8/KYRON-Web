"""SQLite file index (ADR-011 D12, D9; M5).

Reworked from KYRON ``storage/database/sqlite_database.py`` and
``file_database.py`` (``7485b60``). The database path is always injected; the
source default inside the repository (``storage/kyron_files.sqlite3``) is not
carried (D9). Each call opens its own connection, so the indexing thread and
the request worker can use the index at the same time. Metadata only.
Standard library only (validator V-5).
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from shared.contracts.files import FileRecord

_SCHEMA = """
CREATE TABLE IF NOT EXISTS files (
    path TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    name_folded TEXT NOT NULL,
    parent TEXT NOT NULL,
    extension TEXT NOT NULL,
    size INTEGER NOT NULL,
    modified_time REAL NOT NULL,
    is_directory INTEGER NOT NULL
)
"""
_COLUMNS = "name, path, parent, extension, size, modified_time, is_directory"


class FileIndexError(RuntimeError):
    """The index database could not be read or written."""


class FileIndex:
    """Store and search file metadata in one SQLite file."""

    def __init__(self, path: Path) -> None:
        """Use the database at ``path``; nothing is opened until first use."""
        self.path = path

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.path, timeout=5.0)) as connection:
                connection.execute(_SCHEMA)
                yield connection
        except sqlite3.Error as error:
            raise FileIndexError("The file index could not be used.") from error
        except OSError as error:
            raise FileIndexError("The file index folder could not be created.") from error

    def count(self) -> int:
        """Return the number of indexed entries (0 if the file does not exist yet)."""
        if not self.path.exists():
            return 0
        with self._connect() as connection:
            return int(connection.execute("SELECT COUNT(*) FROM files").fetchone()[0])

    def replace_all(self, records: Iterable[FileRecord]) -> int:
        """Replace the whole index with ``records`` in one transaction; return the count."""
        rows = [_row(record) for record in records]
        with self._connect() as connection:
            with connection:
                connection.execute("DELETE FROM files")
                connection.executemany(
                    "INSERT OR REPLACE INTO files (name, name_folded, path, parent, extension, size, "
                    "modified_time, is_directory) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    rows,
                )
        return len(rows)

    def remove_under(self, folder: str) -> int:
        """Remove the entries inside ``folder`` (the folder itself included); return how many."""
        prefix = folder.rstrip("\\/")
        with self._connect() as connection:
            connection.execute("PRAGMA secure_delete = ON")  # the names must not stay in the file's free space
            with connection:
                cursor = connection.execute(
                    "DELETE FROM files WHERE path = ? OR substr(path, 1, ?) IN (?, ?)",
                    (prefix, len(prefix) + 1, prefix + "\\", prefix + "/"),
                )
                return cursor.rowcount

    def search(self, query: str, limit: int) -> tuple[tuple[FileRecord, ...], int]:
        """Return up to ``limit`` entries whose name contains ``query`` (case-insensitive), and the total."""
        folded = query.casefold()
        if not folded or not self.path.exists():
            return (), 0
        with self._connect() as connection:
            total = int(connection.execute(
                "SELECT COUNT(*) FROM files WHERE instr(name_folded, ?) > 0", (folded,),
            ).fetchone()[0])
            rows = connection.execute(
                f"SELECT {_COLUMNS} FROM files WHERE instr(name_folded, ?) > 0 "
                "ORDER BY is_directory, name_folded, path LIMIT ?",
                (folded, limit),
            ).fetchall()
        return tuple(_record(row) for row in rows), total


def _row(record: FileRecord) -> tuple[object, ...]:
    return (
        record.name,
        record.name.casefold(),
        record.path,
        record.parent,
        record.extension,
        record.size,
        record.modified_time,
        int(record.is_directory),
    )


def _record(row: tuple[object, ...]) -> FileRecord:
    name, path, parent, extension, size, modified_time, is_directory = row
    return FileRecord(
        name=str(name),
        path=str(path),
        parent=str(parent),
        extension=str(extension),
        size=int(size),  # type: ignore[call-overload]
        modified_time=float(modified_time),  # type: ignore[arg-type]
        is_directory=bool(is_directory),
    )
