"""Finished downloads: notice them, check them, and sort them after a clear yes (Web M5-E1), or by themselves if the
user has turned that on (Web M5-E3).

The seventh engine file that uses ``integrations.windows`` (Owner decisions DL-1 to DL-6 of 2026-12-25).

* **Only one folder**, ``E:\\Downloads``, without its subfolders. The destinations lie on the same drive, so a move is one
  step of Windows: a crash can never leave half a file.
* **Finished** is a file whose size and identity have not changed for ``QUIET_SECONDS``, to which nobody writes, that is not
  empty and has no temporary name. Its time says nothing: Neat Download Manager lets it stand still while the file grows.
* **Sorted** is only what Defender finds nothing in, and whose content fits its ending. Everything else stays.
* **Nothing is deleted, overwritten or opened.** Directly before the move it must still be the file that was checked.
* The same checks count for both ways. What is sorted by itself is only what has just arrived, never what lay there.
* **Privacy.** Names go into EREN's answer only. A mission holds a number, and nothing here logs a name.
"""

from __future__ import annotations

import hashlib
import itertools
import logging
import os
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from eren.execution.registry import (
    ActionOutcome,
    ActionResult,
    ExecutorMetadata,
    PartialChanges,
    completed,
    refused,
)
from eren.files.finder import WORKSPACES, Mark, _is_there, _mark
from eren.files.kinds import HEAD, category_of, fits
from eren.planning.plan import Action
from integrations.windows.downloads import Scan, WindowsDownloads

_LOGGER = logging.getLogger(__name__)

ENGINE = "DOWNLOADS"
ORGANISE, UNDO = "ORGANISE", "UNDO"
FOLDER = r"E:\Downloads"
QUIET_SECONDS = 10.0
LOOK_SECONDS = 2.0
WATCH_NAME = "eren-download-watch"
MOST_FILES = 50
_TEMPORARY = re.compile(r"^(?:~|\.)|\.(?:part|partial|crdownload|download|tmp|temp|!ut|opdownload|aria2|unconfirmed|ndm)$", re.IGNORECASE)
_KEPT_BY_WINDOWS = frozenset({"desktop.ini", "thumbs.db"})
_UNSEEN = re.compile(r"[\x00-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]+")

GROWING, READY = "still arriving", "ready"
UNKNOWN_KIND = "I do not sort this kind of file"
WRONG_CONTENT = "its content does not fit its ending"
NOT_CLEAR = "Defender did not clearly find it clean"
SAME = "the same file is there already"
CHANGED = "it changed meanwhile"
NOT_READABLE = "it cannot be read now"


@dataclass(frozen=True)
class Download:
    """One file in the folder, as the core may know it. ``name`` is private: for the answer only."""

    name: str
    size: int
    state: str


@dataclass(frozen=True)
class Listing:
    """What is in the folder now."""

    there: bool  # the folder itself
    files: tuple[Download, ...] = ()
    folders: int = 0


@dataclass(frozen=True)
class Proposal:
    """What would be moved, and what stays and why. ``number`` is needed for the yes."""

    number: int
    moves: tuple[tuple[str, str], ...]  # name, and the category with the new name if that differs
    stays: tuple[tuple[str, str], ...]  # name and reason
    threat: bool  # Defender did not find one of them clean
    more: int  # beyond ``MOST_FILES``
    stopped: bool


@dataclass(frozen=True)
class _Seen:
    mark: Mark
    since: float


@dataclass(frozen=True)
class _Move:
    source: str
    target: str
    mark: Mark


Identity = tuple[int, int]  # of a file on its drive; it stays the same when the file is renamed


class Downloads:
    """Watches, checks and moves."""

    def __init__(self, folder: str | None = None, workspace: str = WORKSPACES[1].path, windows: WindowsDownloads | None = None, *,
                 clock: Callable[[], float] = time.monotonic, notify: Callable[[int], None] = lambda waiting: None) -> None:
        """``notify`` is called with the number of finished files when a new one is finished. Nothing is read yet.
        The real folder is private, also for automated tests: these see none."""
        if folder is None:
            folder = "" if os.environ.get("KYRON_TEST_NO_PROGRAMS") else FOLDER
        self._folder, self._workspace, self._clock, self._notify = folder, workspace, clock, notify
        self._windows = windows if windows is not None else WindowsDownloads()
        self._lock = threading.Lock()
        self._seen: dict[str, _Seen] = {}
        self._told: set[Mark] | None = None  # what was finished already; ``None`` before the first look
        self._returned: set[tuple[int, int]] = set()  # what "undo" has put back is no news either
        self._numbers = itertools.count(1)
        self._plans: dict[int, tuple[_Move, ...]] = {}  # never more than one
        self._done: tuple[_Move, ...] = ()  # of the last run, for "undo"
        self.report: tuple[tuple[str, str], ...] = ()  # name and problem, of the last run
        self.moved = 0  # how many files the last run has moved
        self.done_at = 0.0  # when that was
        self._arrived: Callable[[frozenset[Identity]], bool] = lambda new: False
        self._looked: Callable[[], None] = lambda: None
        self._ended = threading.Event()
        self._watcher = threading.Thread(target=self._watch, name=WATCH_NAME, daemon=True)
        self.executor = DownloadExecutor(self)

    def begin(self, arrived: Callable[[frozenset[Identity]], bool] | None = None, looked: Callable[[], None] | None = None) -> None:
        """KYRON starts: watch the folder from now on.

        ``arrived`` gets what has just finished and returns whether it takes care of it; otherwise ``notify`` is called.
        ``looked`` is called after every look. Both are called on the watcher's thread.
        """
        self._arrived, self._looked = arrived or self._arrived, looked or self._looked
        if not self._ended.is_set() and not self._watcher.is_alive():
            self._watcher.start()

    def close(self) -> None:
        """KYRON stops."""
        self._ended.set()
        self.executor.close()
        if self._watcher.is_alive():
            self._watcher.join(1.0)
        with self._lock:
            self._plans, self._done, self.report = {}, (), ()

    # -- looking ---------------------------------------------------------------------------------------------------

    def look(self) -> Listing:
        """Look at the folder; remember since when every file has not changed."""
        if not _is_there(self._folder):
            with self._lock:
                self._seen = {}
            return Listing(False)
        found: dict[str, _Seen] = {}
        folders, now = 0, self._clock()
        with self._lock:
            before = self._seen
        try:
            names = sorted(os.listdir(self._folder), key=str.casefold)
        except OSError:
            return Listing(False)
        files = []
        for name in names:
            path = os.path.join(self._folder, name)
            if os.path.isdir(path):
                folders += 1
                continue
            mark = _mark(path, is_directory=False)  # ``None`` for a link, and for what has just gone
            if mark is None or name.casefold() in _KEPT_BY_WINDOWS:
                continue
            old = before.get(name)
            found[name] = old if old is not None and old.mark == mark else _Seen(mark, now)
            files.append(Download(_shown(name), mark.size, READY if self._finished(name, found[name]) else GROWING))
        with self._lock:
            self._seen = found
        return Listing(True, tuple(files), folders)

    def _finished(self, name: str, seen: _Seen) -> bool:
        if _TEMPORARY.search(name) or not seen.mark.size or self._clock() - seen.since < QUIET_SECONDS:
            return False
        try:
            return not self._windows.is_busy(os.path.join(self._folder, name))
        except OSError:
            return False

    def _watch(self) -> None:
        problem = ""
        while not self._ended.is_set():
            try:
                self.notice()
                problem = ""
            except Exception as error:  # noqa: BLE001 - the next look may succeed
                if type(error).__name__ != problem:
                    problem = type(error).__name__
                    _LOGGER.warning("The downloads could not be looked at (%s).", problem)
            self._ended.wait(LOOK_SECONDS)

    def notice(self) -> None:
        """Tell about files that are finished now and were not before. What lay there at the start is no news."""
        self.look()
        with self._lock:
            seen, first = dict(self._seen), self._told is None
        ready = {one.mark for name, one in seen.items() if self._finished(name, one)}
        if first:
            self._told = {one.mark for one in seen.values()}
            return
        assert self._told is not None
        with self._lock:
            known = {(mark.volume, mark.number) for mark in self._told} | self._returned
        new = [mark for mark in ready if (mark.volume, mark.number) not in known]
        self._told = {mark for mark in self._told if any((one.mark.volume, one.mark.number) == (mark.volume, mark.number)
                                                         for one in seen.values())} | set(new)
        if new:
            _LOGGER.info("%d download(s) finished.", len(new))
            if not self._arrived(frozenset((mark.volume, mark.number) for mark in new)):
                self._notify(len(ready))
        self._looked()

    def still(self, files: frozenset[Identity]) -> tuple[frozenset[Identity], frozenset[Identity]]:
        """Return which of ``files`` are finished now, and which are in the folder at all."""
        with self._lock:
            seen = {(one.mark.volume, one.mark.number): (name, one) for name, one in self._seen.items()}
        there = files & seen.keys()
        return frozenset(one for one in there if self._finished(*seen[one])), there

    # -- checking ----------------------------------------------------------------------------------------------------

    def propose(self, only: frozenset[Identity] | None = None) -> Proposal | None:
        """Check every finished file, or ``only`` these, and say what would be moved. Moves nothing. ``None`` without the folder."""
        self.moved = 0
        listing = self.look()
        if not listing.there or not _is_there(self._workspace):
            return None
        with self._lock:
            seen = {name: one for name, one in self._seen.items() if only is None or (one.mark.volume, one.mark.number) in only}
        ready = [name for name, one in seen.items() if self._finished(name, one)]
        moves: list[_Move] = []
        shown: list[tuple[str, str]] = []
        stays = [(_shown(name), GROWING) for name in seen if name not in ready]
        threat = stopped = False
        for name in ready[:MOST_FILES]:
            if self.executor.stopped():
                stopped = True
                break
            path, mark = os.path.join(self._folder, name), seen[name].mark
            category, why = self._judge(path, name)
            if not why:
                scan = self._windows.scan(path, self.executor.stopped)
                stopped = stopped or scan is Scan.STOPPED
                if stopped:
                    break
                why = "" if scan is Scan.NOTHING_FOUND else NOT_CLEAR
                threat = threat or bool(why)
            if not why and _mark(path, is_directory=False) != mark:
                why = CHANGED
            target = ""
            if not why:
                target, why = self._target(path, name, mark, category, {move.target.casefold() for move in moves})
            if why:
                stays.append((_shown(name), why))
            else:
                moves.append(_Move(path, target, mark))
                new = os.path.basename(target)
                shown.append((_shown(name), category + (f", as {_shown(new)}" if new != name else "")))
        number = next(self._numbers)
        with self._lock:
            self._plans = {number: tuple(moves)} if moves and not stopped else {}
        _LOGGER.info("Downloads checked: %d can be sorted, %d stay.", len(moves), len(stays))
        return Proposal(number, tuple(shown), tuple(stays), threat, max(0, len(ready) - MOST_FILES), stopped)

    @staticmethod
    def _judge(path: str, name: str) -> tuple[str, str]:
        ending = os.path.splitext(name)[1]
        category = category_of(ending)
        if not category:
            return "", UNKNOWN_KIND
        try:
            with open(path, "rb") as file:
                head = file.read(HEAD)
        except OSError:
            return "", NOT_READABLE
        return (category, "") if fits(ending, head) else ("", WRONG_CONTENT)

    def _target(self, path: str, name: str, mark: Mark, category: str, taken: set[str]) -> tuple[str, str]:
        """Return the place for the file, or why it stays."""
        folder = os.path.join(self._workspace, category)
        try:
            there = list(os.scandir(folder)) if _is_there(folder) else []
            if any(one.is_file(follow_symlinks=False) and one.stat(follow_symlinks=False).st_size == mark.size
                   and self._same(path, one.path) for one in there):
                return "", SAME
        except OSError:
            return "", NOT_READABLE
        used = {one.path.casefold() for one in there} | taken
        stem, ending = os.path.splitext(name)
        for number in itertools.count(1):
            target = os.path.join(folder, name if number == 1 else f"{stem} ({number}){ending}")
            if target.casefold() not in used:
                return target, ""
        raise AssertionError("not reachable")

    @staticmethod
    def _same(one: str, other: str) -> bool:
        def checksum(path: str) -> str:
            with open(path, "rb") as file:
                return hashlib.file_digest(file, "sha256").hexdigest()
        return checksum(one) == checksum(other)

    # -- moving, on the mission worker ----------------------------------------------------------------------------------

    def forget(self, number: int) -> None:
        """There was no yes to this proposal: nothing of it is moved."""
        with self._lock:
            self._plans.pop(number, None)

    def take(self, number: int) -> tuple[_Move, ...] | None:
        """Return the checked moves behind ``number``; they count once."""
        with self._lock:
            return self._plans.pop(number, None)

    def move(self, moves: tuple[_Move, ...], stopped: Callable[[], bool]) -> tuple[int, int]:
        """Do ``moves`` one by one; return how many were done and how many were left out because of a stop."""
        done: list[_Move] = []
        report: list[tuple[str, str]] = []
        left = 0
        for place, move in enumerate(moves):
            if stopped():
                left = len(moves) - place
                break
            why = self._move(move)
            if why:
                report.append((_shown(os.path.basename(move.source)), why))
                continue
            done.append(move)
            if not self._windows.add_mark(move.target):
                report.append((_shown(os.path.basename(move.target)), "it was moved, but Windows' mark could not be added"))
        with self._lock:
            self._done, self.report, self.moved = tuple(done), tuple(report), len(done)
            self.done_at = self._clock()
        return len(done), left

    def undo(self, stopped: Callable[[], bool]) -> tuple[int, int]:
        """Move the files of the last run back; return how many were moved back and how many could not be."""
        with self._lock:
            moves, self._done = self._done, ()
        back, report, rest = 0, [], []
        for move in reversed(moves):
            if stopped():
                rest.append(move)
                continue
            with self._lock:  # before the move, because the watcher may look at any moment
                self._returned.add((move.mark.volume, move.mark.number))
            now = _mark(move.target, is_directory=False)
            same = now is not None and (now.volume, now.number, now.size) == (move.mark.volume, move.mark.number, move.mark.size)
            why = self._move(_Move(move.target, move.source, now)) if same and now is not None else CHANGED
            if why:
                report.append((_shown(os.path.basename(move.target)), why))
            else:
                back += 1
        with self._lock:
            self._done, self.report = tuple(reversed(rest)), tuple(report)
        return back, len(report) + len(rest)

    def can_undo(self) -> int:
        """Return how many files the last run has moved."""
        with self._lock:
            return len(self._done)

    def last(self) -> tuple[tuple[str, str], ...]:
        """Return the files of the last run, as name and category. Names are for EREN's answer only."""
        with self._lock:
            return tuple((_shown(os.path.basename(move.target)), os.path.basename(os.path.dirname(move.target))) for move in self._done)

    def _move(self, move: _Move) -> str:
        """Move one file, never over another one; return why not, or an empty text."""
        root = self._folder if os.path.dirname(move.target) == self._folder else self._workspace
        folder = os.path.dirname(move.target)
        try:
            if not _is_there(root):
                return "the destination is not there"
            if folder != root:
                Path(folder).mkdir(exist_ok=True)
            if not _is_there(folder):
                return "the destination is a link"
            if _mark(move.source, is_directory=False) != move.mark or self._windows.is_busy(move.source):
                return CHANGED
            os.rename(move.source, move.target)  # on Windows it never replaces a file and never copies to another drive
        except FileExistsError:
            return "something with this name is there now"
        except OSError as error:
            _LOGGER.warning("A download could not be moved (%s).", type(error).__name__)
            return "Windows refused it"
        now = _mark(move.target, is_directory=False)
        return "" if now is not None and replace(now, changed=0) == replace(move.mark, changed=0) else (
            "it could not be confirmed at its new place")


class DownloadExecutor:
    """Sorts or undoes, on the mission worker. Without a yes to exactly this proposal it refuses."""

    def __init__(self, downloads: Downloads) -> None:
        self._downloads = downloads
        self._agreed = 0
        self._stop = threading.Event()
        self._closing = threading.Event()

    @property
    def metadata(self) -> ExecutorMetadata:
        return ExecutorMetadata(engine=ENGINE, name="Downloads", contract_version="1", action_timeout=60.0)

    @property
    def capabilities(self) -> frozenset[str]:
        return frozenset({ORGANISE, UNDO})

    def next_stop(self) -> threading.Event:
        """Return the sign that ends the next check or run; each has its own."""
        self._stop = threading.Event()
        return self._stop

    def stopped(self) -> bool:
        """Whether the user or the end of KYRON has stopped the present one."""
        return self._stop.is_set() or self._closing.is_set()

    def agree(self, number: int) -> None:
        """The user has said yes to exactly this proposal; it counts once."""
        self._agreed = number

    def close(self) -> None:
        """KYRON stops: begin no further file."""
        self._closing.set()

    def execute(self, action: Action) -> ActionResult:
        """Move what was checked and agreed to, or move the last run back."""
        stop, agreed, self._agreed = self._stop, self._agreed, 0
        details = dict(action.details)

        def stopped() -> bool:
            return stop.is_set() or self._closing.is_set()
        if action.action == UNDO and not details:
            back, not_back = self._downloads.undo(stopped)
            _LOGGER.info("Downloads undone: %d, not possible: %d.", back, not_back)
            return _told(f"Moved back: {back} file{'s' if back != 1 else ''}.", back, not_back)
        number = details.get("plan")
        if action.action != ORGANISE or set(details) != {"plan"} or type(number) is not int or number != agreed:
            return refused("That needs a check and a clear yes first, so nothing was moved.")
        moves = self._downloads.take(number)
        if not moves:
            return refused("That check is not valid any more, so nothing was moved. Please ask again.")
        done, left = self._downloads.move(moves, stopped)
        _LOGGER.info("Downloads sorted: %d of %d.", done, len(moves))
        text = f"Sorted: {done} of {len(moves)} file{'s' if len(moves) != 1 else ''}."
        return _told(text + (f" You stopped me; {left} stay where they were." if left else ""), done, len(moves) - done)

    def shutdown(self) -> None:
        """Nothing to stop."""


def _told(text: str, done: int, not_done: int) -> ActionResult:
    if not not_done:
        return completed(text)
    return ActionResult(ActionOutcome.FAILED, text, PartialChanges.YES if done else PartialChanges.NO)


def _shown(name: str) -> str:
    return _UNSEEN.sub(" ", name).strip()
