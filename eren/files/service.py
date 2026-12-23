"""Read-only file discovery: folders, one indexing thread, and search (ADR-011 D12, D15; M5).

Reworked from KYRON ``services/file_intelligence/indexer.py``,
``index_manager.py``, ``search_engine.py`` and
``services/application/search_service.py`` (``7485b60``).

* ``add_folder``, ``remove_folder`` and ``reindex`` are requests: they return
  immediately and run on the one indexing thread, which also does every
  folder-list and index write (D15 rule 7). Indexing runs only when asked;
  there is no background watching.
* A re-index scans every chosen folder (metadata only, no links or
  junctions, at most ``index_cap`` entries) and then replaces the index in one
  transaction. A scan stopped by shutdown leaves the previous index as it was.
* ``search`` reads the index and returns at most ``result_cap`` entries. The
  facade calls it on the EREN request worker, so a long re-index never delays
  a search.
* ``begin_stop`` is called as soon as EREN's shutdown begins: nothing new is
  accepted, waiting requests are dropped and a running scan ends. Only a write
  that has already begun is finished, because each one is a complete step.
* ``stop`` ends the indexing thread within ``stop_timeout`` and never raises.

Nothing here opens, writes, moves, renames or deletes a user file. Logs carry
counts and outcomes only: never search text, file names or paths (D16).
"""

from __future__ import annotations

import logging
import queue
import threading
from collections.abc import Callable
from dataclasses import replace
from typing import Protocol

from eren.files.folders import FolderError, FolderStore, refuse_original_kyron, validate_folder
from eren.files.scanner import ScanReport, scan
from shared.contracts.files import FileRecord, IndexState, IndexStatus, SearchResult
from shared.storage.file_index import FileIndex, FileIndexError

_LOGGER = logging.getLogger(__name__)

INDEX_CAP = 200_000  # Owner boundary (M5)
RESULT_CAP = 200  # Owner boundary (M5)
DEFAULT_STOP_TIMEOUT = 5.0  # Owner decision F-7
PROGRESS_EVERY = 1_000
WORKER_NAME = "eren-index-worker"

INDEX_FAILED = "The file index could not be updated. The problem has been logged."
CAPPED = "Indexing stopped at the 200,000-entry limit; some files are not included."
FOLDER_SAVE_FAILED = "The folder list could not be saved."


class FileObserver(Protocol):
    """Receives index status and search results. Must return quickly and not call back in."""

    def on_index_status(self, status: IndexStatus) -> None: ...

    def on_search_result(self, result: SearchResult) -> None: ...


class _Stop:
    """Queue sentinel that ends the indexing thread."""


class FileDiscovery:
    """Manage the chosen folders, the index and search."""

    def __init__(
        self,
        index: FileIndex,
        folders: FolderStore,
        *,
        stop_timeout: float = DEFAULT_STOP_TIMEOUT,
        index_cap: int = INDEX_CAP,
        result_cap: int = RESULT_CAP,
        scanner: Callable[..., object] = scan,
    ) -> None:
        """Prepare discovery; nothing is read and no thread starts until ``start``.

        Raises:
            ValueError: If a bound is not positive.
        """
        if stop_timeout <= 0 or index_cap <= 0 or result_cap <= 0:
            raise ValueError("Bounds must be positive.")
        self._index = index
        self._folders = folders
        self._stop_timeout = stop_timeout
        self._index_cap = index_cap
        self._result_cap = result_cap
        self._scan = scanner
        self._lock = threading.Lock()
        self._jobs: queue.Queue[tuple[str, str] | _Stop] = queue.Queue()
        self._status = IndexStatus(IndexState.NOT_STARTED)
        self._stopping = threading.Event()
        self._observers: list[FileObserver] = []
        self._thread: threading.Thread | None = None

    # -- calls from any thread; none of them touches the disk ----------------------

    def add_observer(self, observer: FileObserver) -> None:
        """Register ``observer`` for status and search results."""
        with self._lock:
            if observer not in self._observers:
                self._observers.append(observer)

    def remove_observer(self, observer: FileObserver) -> None:
        """Unregister ``observer``; unknown observers are ignored."""
        with self._lock:
            if observer in self._observers:
                self._observers.remove(observer)

    def status(self) -> IndexStatus:
        """Return the current status snapshot."""
        with self._lock:
            return self._status

    def add_folder(self, folder: str) -> bool:
        """Ask the indexing thread to add ``folder``; returns whether the request was accepted."""
        return self._post("add", folder)

    def remove_folder(self, folder: str) -> bool:
        """Ask the indexing thread to remove ``folder`` and its entries."""
        return self._post("remove", folder)

    def reindex(self) -> bool:
        """Ask the indexing thread to rebuild the index from the chosen folders."""
        return self._post("reindex", "")

    # -- called on the EREN request worker ------------------------------------------

    def search(self, search_id: int, query: str) -> SearchResult:
        """Search entry names; at most ``result_cap`` records.

        Raises:
            FileIndexError: If the index cannot be read.
        """
        records, total = self._index.search(query.strip(), self._result_cap)
        return SearchResult(search_id=search_id, records=records, total=total)

    def notify_search(self, result: SearchResult) -> None:
        """Deliver ``result`` to the observers (on the calling EREN thread)."""
        for observer in self._snapshot():
            try:
                observer.on_search_result(result)
            except Exception:  # noqa: BLE001 - listener errors are isolated (D15 rule 3)
                _LOGGER.exception("File observer failed in on_search_result.")

    # -- lifecycle -----------------------------------------------------------------

    def start(self) -> None:
        """Start the indexing thread, which loads the folder list and index count first.

        Raises:
            RuntimeError: If already started or stopped.
        """
        with self._lock:
            if self._status.state is not IndexState.NOT_STARTED or self._thread is not None:
                raise RuntimeError("File discovery cannot start twice.")
            self._status = IndexStatus(IndexState.IDLE)
            self._thread = threading.Thread(target=self._run, name=WORKER_NAME, daemon=True)
        self._jobs.put(("load", ""))
        self._thread.start()

    def begin_stop(self) -> None:
        """Refuse new requests, drop the waiting ones and end a running scan; returns at once."""
        with self._lock:  # as in _post(): a request is either refused or was there before
            self._stopping.set()
        self._jobs.put(_Stop())

    def stop(self) -> None:
        """Stop the indexing thread within ``stop_timeout``; never raises."""
        try:
            with self._lock:
                if self._status.state is IndexState.STOPPED:
                    return
                thread = self._thread
            self.begin_stop()
            if thread is not None:
                thread.join(self._stop_timeout)
                if thread.is_alive():
                    _LOGGER.warning("Indexing thread did not stop within %.1f s; left as a daemon thread.",
                                    self._stop_timeout)
            self._set(state=IndexState.STOPPED)
            _LOGGER.info("File discovery stopped.")
        except Exception:  # noqa: BLE001 - shutdown records failures, never raises (SM-6)
            _LOGGER.exception("File discovery stop failed.")

    # -- indexing thread ----------------------------------------------------------------

    def _post(self, kind: str, value: str) -> bool:
        with self._lock:
            if self._stopping.is_set() or self._status.state in (IndexState.NOT_STARTED, IndexState.STOPPED):
                return False
            self._jobs.put((kind, value))
        return True

    def _run(self) -> None:
        while True:
            job = self._jobs.get()
            if isinstance(job, _Stop) or self._stopping.is_set():
                return
            kind, value = job
            try:
                if kind == "load":
                    self._load()
                elif kind == "add":
                    self._add(value)
                elif kind == "remove":
                    self._remove(value)
                elif kind == "reindex":
                    self._reindex()
            except Exception as error:  # noqa: BLE001 - a failure must not end the thread
                _LOGGER.error("File discovery %s failed: %s.", kind, type(error).__name__, exc_info=error)
                self._set(state=IndexState.IDLE, message=INDEX_FAILED)

    def _load(self) -> None:
        folders = self._folders.load()
        self._set(folders=folders)  # first: an unusable index must not make the next saved list replace this one
        count = self._index.count()
        self._set(folders=folders, indexed=count, message=None)
        _LOGGER.info("File discovery started: %d folder(s), %d entries.", len(folders), count)

    def _add(self, folder: str) -> None:
        try:
            normalized = validate_folder(folder)
        except FolderError as error:
            self._set(message=str(error))
            return
        current = self.status().folders
        if normalized in current:
            self._set(message="That folder is already in the list.")
            return
        if self._stopping.is_set() or not self._save_folders(current + (normalized,)):  # checking can take a while
            return
        self._set(folders=current + (normalized,), message="Folder added. Re-index to include its files.")
        _LOGGER.info("Folder added; %d folder(s).", len(current) + 1)

    def _remove(self, folder: str) -> None:
        current = self.status().folders
        if folder not in current:
            self._set(message="That folder is not in the list.")
            return
        remaining = tuple(f for f in current if f != folder)
        # The entries go first: after a crash in between, names of a folder that is not listed must not be found.
        # Both steps are finished once begun, also when the shutdown begins meanwhile.
        removed = self._index.remove_under(folder)
        if not self._save_folders(remaining):
            self._set(indexed=self._index.count())
            return
        self._set(folders=remaining, indexed=self._index.count(), message="Folder removed from the index.")
        _LOGGER.info("Folder removed; %d entries removed.", removed)

    def _reindex(self) -> None:
        folders = self.status().folders
        if not folders:
            self._set(message="Add a folder first.")
            return
        try:
            for folder in folders:  # the saved list may have been edited or be older than the guard
                refuse_original_kyron(folder)
        except FolderError as error:
            self._set(message=str(error))
            return
        report = ScanReport()
        records: list[FileRecord] = []
        self._set(state=IndexState.INDEXING, scanned=0, capped=False, message=None)
        for folder in folders:
            for record in self._scan(folder, limit=self._index_cap, report=report,
                                     should_stop=self._stopping.is_set):
                records.append(record)
                if report.scanned % PROGRESS_EVERY == 0:
                    self._set(scanned=report.scanned)
            if report.stopped or report.capped:
                break
        if report.stopped or self._stopping.is_set():  # a finished scan is not written any more either
            _LOGGER.info("Re-index stopped at shutdown; previous index kept.")
            return
        count = self._index.replace_all(records)
        message = CAPPED if report.capped else None
        self._set(state=IndexState.IDLE, indexed=count, scanned=report.scanned, capped=report.capped,
                  message=message)
        _LOGGER.info("Re-index complete: %d entries (capped: %s, links skipped: %d, unreadable: %d).",
                     count, report.capped, report.skipped_links, report.unreadable)

    def _save_folders(self, folders: tuple[str, ...]) -> bool:
        try:
            self._folders.save(folders)
            return True
        except OSError:
            _LOGGER.exception("Folder list could not be saved.")
            self._set(message=FOLDER_SAVE_FAILED)
            return False

    # -- helpers ----------------------------------------------------------------------

    def _snapshot(self) -> tuple[FileObserver, ...]:
        with self._lock:
            return tuple(self._observers)

    def _set(self, **changes: object) -> None:
        with self._lock:
            if self._status.state is IndexState.STOPPED and changes.get("state") is not IndexState.STOPPED:
                return
            self._status = replace(self._status, **changes)  # type: ignore[arg-type]
            status = self._status
        for observer in self._snapshot():
            try:
                observer.on_index_status(status)
            except Exception:  # noqa: BLE001 - listener errors are isolated (D15 rule 3)
                _LOGGER.exception("File observer failed in on_index_status.")


__all__ = ["FileDiscovery", "FileIndexError", "FileObserver", "INDEX_CAP", "RESULT_CAP"]
