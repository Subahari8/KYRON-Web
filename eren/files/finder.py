"""Find files and folders in the Owner's two workspaces, by looking at the disk (Web M5-B3).

* **No index.** Every search lists the workspaces again, so the answer is always current and no file name is saved.
* **Only the two workspaces**, by their real place. They are written here; no request can name another folder.
* It reads names, sizes and dates, never what is in a file, and changes nothing. Links are not followed.
* A search ends after ``SEARCH_SECONDS`` or ``MOST_ENTRIES``; the answer then says that it is not complete.
* ``unchanged`` tells, directly before something is opened, whether it is still exactly what was found.
"""

from __future__ import annotations

import os
import stat
import time
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass

from eren.files.scanner import ScanReport, scan
from shared.contracts.files import FileRecord

SEARCH_SECONDS = 10.0
MOST_ENTRIES = 100_000
MOST_SHOWN = 20
_NOT_SHOWN = frozenset({"desktop.ini", "thumbs.db"})


@dataclass(frozen=True)
class Workspace:
    """One of the Owner's folders."""

    letter: str
    path: str


WORKSPACES = (Workspace("C", r"C:\Kyron WorkSpace D-C"), Workspace("E", r"E:\Kyron WorkSpace D-E"))


@dataclass(frozen=True)
class Query:
    """What to look for; an empty part does not matter."""

    words: str = ""  # every one of them must be in the name
    extensions: frozenset[str] = frozenset()  # with the dot, in lower case
    workspace: str = ""  # its letter
    folders: bool = True
    files: bool = True
    whole_name: bool = False  # if something has exactly this name, only that


@dataclass(frozen=True)
class Mark:
    """What together says that it is still the same file."""

    volume: int
    number: int
    size: int
    changed: int


@dataclass(frozen=True)
class Found:
    """One file or folder, with what is needed to recognise it later."""

    record: FileRecord
    workspace: Workspace
    mark: Mark


@dataclass(frozen=True)
class Findings:
    """The newest matches (at most ``MOST_SHOWN``), and what could not be searched."""

    found: tuple[Found, ...] = ()
    total: int = 0
    missing: tuple[str, ...] = ()  # letters of workspaces that are not there
    limited: bool = False  # by the time or the number of entries
    unreadable: int = 0
    stopped: bool = False  # by the user


class Finder:
    """Searches the workspaces. It keeps nothing."""

    def __init__(self, workspaces: tuple[Workspace, ...] = WORKSPACES, *,
                 clock: Callable[[], float] = time.monotonic, most_entries: int = MOST_ENTRIES) -> None:
        self._workspaces, self._clock, self._most = workspaces, clock, most_entries

    @property
    def workspaces(self) -> tuple[Workspace, ...]:
        """The folders that are searched."""
        return self._workspaces

    def search(self, query: Query, stopped: Callable[[], bool]) -> Findings:
        """Return what matches ``query``, the last changed first."""
        end, late = self._clock() + SEARCH_SECONDS, False

        def enough() -> bool:
            nonlocal late
            late = late or self._clock() >= end
            return late or stopped()
        report, matches, missing = ScanReport(), [], []
        for workspace in self._workspaces:
            if query.workspace not in ("", workspace.letter):
                continue
            if not _is_there(workspace.path):
                missing.append(workspace.letter)
                continue
            matches += [(record, workspace) for record in scan(workspace.path, limit=self._most, report=report,
                                                               should_stop=enough)
                        if _fits(record, workspace, query)]
            if report.stopped or report.capped:
                break
        if query.whole_name:
            wanted = _plain(query.words)
            matches = [one for one in matches if wanted in (_plain(one[0].name), _plain(os.path.splitext(one[0].name)[0]))
                       ] or matches
        matches.sort(key=lambda one: (-one[0].modified_time, one[0].path))
        found = tuple(one for record, workspace in matches[:MOST_SHOWN] if (one := _marked(record, workspace)) is not None)
        return Findings(found, len(matches), tuple(missing), late or report.capped, report.unreadable,
                        report.stopped and not late)

    def folder_of(self, found: Found) -> Found | None:
        """Return the folder in which ``found`` lies: at most the workspace itself, never one above it."""
        if _same(found.record.path, found.workspace.path):
            return found
        return self._folder(found.record.parent, found.workspace)

    def workspace(self, letter: str) -> Found | None:
        """Return the workspace itself, or ``None`` if it is not there."""
        for workspace in self._workspaces:
            if workspace.letter == letter and _is_there(workspace.path):
                return self._folder(workspace.path, workspace)
        return None

    def unchanged(self, found: Found) -> bool:
        """Whether ``found`` is still the same, really lies in its workspace, and no part of its path is a link."""
        path, root = found.record.path, found.workspace.path
        if not _is_there(root) or not (_same(path, root) or _inside(path, root)):
            return False
        try:
            if not _same(os.path.realpath(path, strict=True), path):
                return False
        except (OSError, ValueError):
            return False
        now = _mark(path, found.record.is_directory)
        return now is not None and now == found.mark

    @staticmethod
    def _folder(path: str, workspace: Workspace) -> Found | None:
        name, parent = os.path.basename(path), os.path.dirname(path)
        return _marked(FileRecord(name, path, parent, "", 0, 0.0, True), workspace)


def _is_there(root: str) -> bool:
    """Whether the workspace is a real folder at exactly this place, and not a link to another one."""
    try:
        return os.path.isdir(root) and _same(os.path.realpath(root, strict=True), root)
    except (OSError, ValueError):
        return False


def _fits(record: FileRecord, workspace: Workspace, query: Query) -> bool:
    if not (query.folders if record.is_directory else query.files):
        return False
    below = record.path[len(workspace.path):].strip("\\/").replace("/", "\\").split("\\")
    if any(part.startswith(".") for part in below) or record.name.startswith("~$") or (
            record.name.casefold() in _NOT_SHOWN):
        return False  # what programs keep for themselves
    if query.extensions and record.extension.lower() not in query.extensions:
        return False
    name = _plain(record.name)
    return all(word in name for word in _plain(query.words).split())


def _marked(record: FileRecord, workspace: Workspace) -> Found | None:
    mark = _mark(record.path, record.is_directory)
    return Found(record, workspace, mark) if mark is not None else None


def _mark(path: str, is_directory: bool) -> Mark | None:
    """Return the mark, or ``None`` if there is nothing of this kind. What is in a folder may change."""
    try:
        now = os.lstat(path)
    except (OSError, ValueError):
        return None
    if now.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT and now.st_reparse_tag in (
            stat.IO_REPARSE_TAG_SYMLINK, stat.IO_REPARSE_TAG_MOUNT_POINT):
        return None
    if not (stat.S_ISDIR if is_directory else stat.S_ISREG)(now.st_mode):
        return None
    return Mark(now.st_dev, now.st_ino, *((0, 0) if is_directory else (now.st_size, now.st_mtime_ns)))


def _plain(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


def _same(one: str, other: str) -> bool:
    return os.path.normcase(os.path.normpath(one)) == os.path.normcase(os.path.normpath(other))


def _inside(path: str, root: str) -> bool:
    return os.path.normcase(os.path.normpath(path)).startswith(os.path.normcase(os.path.normpath(root)) + os.sep)
