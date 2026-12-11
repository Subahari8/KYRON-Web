"""Test helpers for M5 file discovery: sample folder trees, a recording observer, fakes."""

from __future__ import annotations

import os
import threading
from pathlib import Path

from eren.files.folders import FolderStore
from eren.files.service import FileDiscovery
from shared.contracts.files import IndexState, IndexStatus, SearchResult
from shared.storage.file_index import FileIndex


def make_tree(root: Path) -> dict[str, Path]:
    """Create a small folder tree with distinctive names; return the important paths."""
    files = {
        "report": root / "Docs" / "Quarterly Report.pdf",
        "notes": root / "Docs" / "notes.txt",
        "photo": root / "Pictures" / "Holiday Photo.jpg",
        "deep": root / "Docs" / "Archive" / "2025" / "old report.docx",
    }
    for path in files.values():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"content " + path.name.encode())
    return files


def snapshot(root: Path) -> dict[str, tuple[int, int, bytes]]:
    """Return (mtime_ns, size, bytes) for every file below ``root``."""
    result = {}
    for dirpath, _dirs, filenames in os.walk(root):
        for name in filenames:
            path = Path(dirpath) / name
            info = path.stat()
            result[str(path)] = (info.st_mtime_ns, info.st_size, path.read_bytes())
    return result


class Recorder:
    """File observer that records statuses and results, and the threads they came on."""

    def __init__(self) -> None:
        self.statuses: list[IndexStatus] = []
        self.results: list[SearchResult] = []
        self.threads: set[str] = set()
        self.result_event = threading.Event()

    def on_index_status(self, status: IndexStatus) -> None:
        self.statuses.append(status)
        self.threads.add(threading.current_thread().name)

    def on_search_result(self, result: SearchResult) -> None:
        self.results.append(result)
        self.threads.add(threading.current_thread().name)
        self.result_event.set()

    def last(self) -> IndexStatus:
        return self.statuses[-1]

    def idle_with(self, **expected: object) -> bool:
        if not self.statuses:
            return False
        status = self.statuses[-1]
        return status.state is IndexState.IDLE and all(getattr(status, k) == v for k, v in expected.items())


def discovery(tmp_path: Path, **kwargs: object) -> FileDiscovery:
    """A FileDiscovery with an isolated index and folder list under ``tmp_path/data``."""
    data = tmp_path / "data"
    return FileDiscovery(FileIndex(data / "index.sqlite3"), FolderStore(data / "folders.json"), **kwargs)  # type: ignore[arg-type]
