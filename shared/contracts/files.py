"""File discovery values shared across layers (ADR-011 D12; M5).

Reworked from KYRON ``services/file_intelligence/metadata.py`` (``7485b60``).
Metadata only: no file contents are ever read or stored. Standard library only
(validator V-5).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


@dataclass(frozen=True)
class FileRecord:
    """Metadata of one indexed file or folder."""

    name: str
    path: str
    parent: str
    extension: str
    size: int
    modified_time: float
    is_directory: bool


class IndexState(str, Enum):
    """State of the file index."""

    NOT_STARTED = "not_started"
    IDLE = "idle"
    INDEXING = "indexing"
    STOPPED = "stopped"


@dataclass(frozen=True)
class IndexStatus:
    """Snapshot of the index: folders, entry count and what is happening.

    ``message`` is a short user-facing note (for example a refused folder);
    it never contains search text.
    """

    state: IndexState
    folders: tuple[str, ...] = ()
    indexed: int = 0
    scanned: int = 0
    capped: bool = False
    message: str | None = None


@dataclass(frozen=True)
class SearchResult:
    """The answer to one search: at most the result cap, and how many matched.

    ``error`` is a short user-facing message when the search failed.
    """

    search_id: int
    records: tuple[FileRecord, ...]
    total: int
    error: str | None = None

    @property
    def truncated(self) -> bool:
        """Return whether more entries matched than are returned."""
        return self.total > len(self.records)
