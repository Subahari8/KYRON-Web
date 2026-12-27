"""Storage, startup apps and the network of this computer for EREN (Web SY-1 to SY-4).

Looking changes nothing. A startup entry of the user is switched only by an action for which the user has just said yes, and it can be switched back. Names of
entries and folders are in no log and no mission, and nothing that is read is saved.
"""

from __future__ import annotations

import logging
import os
import secrets
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path

from eren.execution.registry import ActionResult, ExecutorMetadata, completed, refused
from eren.planning.plan import Action
from integrations.windows.computer import PAGES, Drive, Entry, Network, WindowsComputer

_LOGGER = logging.getLogger(__name__)
ENGINE, SWITCH = "STARTUP", "SWITCH"
MOST_ENTRIES = 400_000  # files and folders of one place
MOST_SECONDS = 120.0  # for one place
NOT_AGREED = "That needs a clear yes first, so nothing was changed."
NOT_SWITCHED = "Windows did not let me switch it, so it is as before. Please try it in the Windows settings."
LOW_SHARE, LOW_BYTES = 0.1, 30 * 2 ** 30  # a drive is nearly full


@dataclass(frozen=True)
class App:
    """A startup app as the page may know it."""

    key: int
    name: str
    on: bool
    own: bool


@dataclass(frozen=True)
class Place:
    """A known place and its size in bytes; ``None``: not measured yet. ``whole``: whether everything was counted."""

    name: str
    size: int | None = None
    whole: bool = True


@dataclass(frozen=True)
class Traffic:
    """The network now; ``down`` and ``up`` in bytes a second, ``None`` before the second look."""

    level: str
    kind: str
    speed: int
    down: int | None = None
    up: int | None = None


class StartupExecutor:
    """Switches one startup entry, on the mission worker."""

    def __init__(self, windows: WindowsComputer) -> None:
        self._windows, self._guard = windows, threading.Lock()
        self._agreed: tuple[Entry, bool] | None = None
        self._closed = False

    @property
    def metadata(self) -> ExecutorMetadata:
        return ExecutorMetadata(engine=ENGINE, name="Startup apps", contract_version="1", action_timeout=20.0)

    @property
    def capabilities(self) -> frozenset[str]:
        return frozenset({SWITCH})

    def agree(self, entry: Entry, on: bool) -> None:
        """The user has said yes to exactly this; it counts once."""
        with self._guard:
            self._agreed = (entry, on)

    def execute(self, action: Action) -> ActionResult:
        with self._guard:
            agreed, self._agreed = self._agreed, None
        if action.action != SWITCH or action.details or agreed is None or self._closed:
            return refused(NOT_AGREED)
        worked = self._windows.switch(*agreed)
        _LOGGER.info("A startup app was %sswitched %s.", "" if worked else "not ", "on" if agreed[1] else "off")
        return completed("Switched.") if worked else refused(NOT_SWITCHED)

    def shutdown(self) -> None:
        """KYRON stops."""
        self._closed = True


class Computer:
    """What EREN and the page may know of it. Safe to use from several threads."""

    def __init__(self, places: Mapping[str, Path], windows: WindowsComputer | None = None, *, clock: Callable[[], float] = time.monotonic) -> None:
        """``places`` are the known folders by the names that the user sees. Nothing is read yet."""
        self._places, self._windows, self._clock = dict(places), windows if windows is not None else WindowsComputer(), clock
        self.executor = StartupExecutor(self._windows)
        self._guard = threading.RLock()
        self._entries: dict[int, Entry] = {}
        self._next = secrets.randbelow(400_000_000) + 1  # so that a page from before a restart never means another entry
        self._sizes: dict[str, Place] = {name: Place(name) for name in places}
        self._last: tuple[float, Network] | None = None
        self.measuring = False
        self._closed = threading.Event()
        self.changed: Callable[[], None] = lambda: None
        self.news = 0

    def close(self) -> None:
        """KYRON stops."""
        self._closed.set()

    # -- storage -------------------------------------------------------------------------------------------------------

    def drives(self) -> tuple[Drive, ...]:
        """Return the built-in drives."""
        return self._windows.drives()

    def places(self) -> tuple[Place, ...]:
        """Return the known places that are there, as they were measured last."""
        return tuple(self._sizes[name] for name, path in self._places.items() if path.is_dir())

    def measure(self) -> bool:
        """Measure the known places on a thread of its own; return ``False`` if that is being done already."""
        with self._guard:
            if self.measuring or self._closed.is_set():
                return False
            self.measuring = True
        threading.Thread(target=self._measure, name="eren-storage", daemon=True).start()
        self._tell()
        return True

    def _measure(self) -> None:
        try:
            for name, path in self._places.items():
                if self._closed.is_set():
                    return
                if path.is_dir():
                    size, whole = _size(path, self._closed.is_set, self._clock)
                    self._sizes[name] = Place(name, size, whole)
                    self._tell()
        finally:
            self.measuring = False
            self._tell()

    # -- startup apps --------------------------------------------------------------------------------------------------

    def apps(self) -> tuple[App, ...]:
        """Return what starts with Windows, the user's own entries first."""
        with self._guard:
            found = []
            for entry in self._windows.entries():
                key = next((key for key, known in self._entries.items() if (known.place, known.name) == (entry.place, entry.name)), None)
                if key is None:
                    self._next += 1
                    key = self._next
                self._entries[key] = entry
                found.append(App(key, _clean(entry.shown), entry.on, entry.own))
            return tuple(found)

    def agree(self, key: int, on: bool) -> bool:
        """The user has said yes to switching this entry; return ``False`` if it is none of theirs."""
        with self._guard:
            entry = self._entries.get(key)
        if entry is None or not entry.own:
            return False
        self.executor.agree(entry, on)
        return True

    def switched(self) -> None:
        """An entry was switched: the page shows it."""
        self._tell()

    # -- network -------------------------------------------------------------------------------------------------------

    def network(self) -> Traffic:
        """Return the network now, and how much goes through it since the last look."""
        now, at = self._windows.network(), self._clock()
        with self._guard:
            before, self._last = self._last, (at, now)
        told = Traffic(now.level, now.kind, now.speed)
        if before is None or not 0.2 <= at - before[0] <= 60 or before[1].kind != now.kind or now.received < before[1].received or now.sent < before[1].sent:
            return told
        seconds = at - before[0]
        return replace(told, down=int((now.received - before[1].received) / seconds), up=int((now.sent - before[1].sent) / seconds))

    # -- Windows' own pages --------------------------------------------------------------------------------------------

    def show(self, page: str) -> bool:
        """Open Windows' page for ``storage``, ``startup`` or ``network``."""
        if page not in PAGES:
            raise ValueError("no such page")
        return self._windows.show(page)

    def _tell(self) -> None:
        self.news += 1
        self.changed()


def nearly_full(drive: Drive) -> bool:
    """Whether a drive has little room left."""
    return drive.free < min(LOW_BYTES, drive.total * LOW_SHARE)


def _clean(text: str) -> str:
    return "".join(sign for sign in text if sign.isprintable() and sign not in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069")[:80]


def _size(folder: Path, stopped: Callable[[], bool], clock: Callable[[], float]) -> tuple[int, bool]:
    """Return the bytes below ``folder``, and whether everything was counted. Links are not followed, and no name is kept."""
    size, seen, whole, end, waiting = 0, 0, True, clock() + MOST_SECONDS, [str(folder)]
    while waiting:
        if stopped() or seen >= MOST_ENTRIES or clock() > end:
            return size, False
        try:
            with os.scandir(waiting.pop()) as entries:
                for entry in entries:
                    seen += 1
                    try:
                        if entry.is_symlink() or entry.is_junction():
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            waiting.append(entry.path)
                        else:
                            size += entry.stat(follow_symlinks=False).st_size
                    except OSError:
                        whole = False
        except OSError:
            whole = False
    return size, whole
