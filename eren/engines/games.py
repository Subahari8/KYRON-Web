"""Notice that a game begins and ends, and that the computer runs out of something meanwhile (Web M5-F2; MO-6 to MO-9).

The ninth engine file that uses ``integrations.windows``. It only looks, so it is no executor and makes no mission. One
thread looks every few seconds which program is in front; while a game runs, it also reads the measurements.

Names and paths of programs are private: they are in memory, in the user's own list and in EREN's answers, never in a log.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from eren.engines.system import SystemValues
from integrations.windows.games import GameWindows, Running, is_never, lies_with_games
from shared.storage.games import MOST, GameListStore

_LOGGER = logging.getLogger(__name__)

WATCH_NAME = "eren-games"
LOOK_SECONDS = 2.5
FRONT_SECONDS = 10.0  # a program that is only passed by does not count
END_SECONDS = 60.0  # some games start themselves again
MEASURE_SECONDS = 5.0
LASTS_SECONDS = 30.0  # before a warning
LOW_MEMORY, LOW_VIDEO, HOT = 1.5, 0.4, 87  # GB, GB, degrees Celsius: estimates until real games were measured (MO-8)


class Short(Enum):
    """What the computer runs out of."""

    MEMORY = "memory"
    VIDEO = "video memory"
    HEAT = "heat"


class Added(Enum):
    """What became of a change of the list."""

    DONE = "done"
    ALREADY = "already"
    FULL = "full"
    NOT_SAVED = "not saved"


@dataclass(frozen=True)
class Events:
    """What is told, on the thread of the watcher."""

    began: Callable[[], None] = lambda: None
    ended: Callable[[], None] = lambda: None
    short: Callable[[Short], None] = lambda what: None


class GameWatch:
    """Watches. Questions may come from any thread."""

    def __init__(self, store: GameListStore, measure: Callable[[], SystemValues], windows: GameWindows | None = None, *,
                 clock: Callable[[], float] = time.monotonic) -> None:
        """Nothing is read yet."""
        self._store, self._measure, self._windows, self._clock = store, measure, windows or GameWindows(), clock
        self._lock = threading.Lock()
        self._own: tuple[str, ...] = ()
        self._usable = True
        self._events = Events()
        self._waiting: tuple[Running, float] | None = None  # a game that is in front, and since when
        self._game: Running | None = None
        self._gone: float | None = None  # since when the game does not run any more
        self._other: Path | None = None  # the last program in front that could be a game
        self._since: dict[Short, float] = {}
        self._told: set[Short] = set()
        self._measured = float("-inf")
        self._ended = threading.Event()
        self._watcher = threading.Thread(target=self._watch, name=WATCH_NAME, daemon=True)

    def begin(self, events: Events) -> bool:
        """KYRON starts: load the list and watch from now on. Return whether the list could be used."""
        self._events = events
        good = True
        try:
            self._own, aside = self._store.load()
            good = not aside
        except OSError as error:
            self._usable = good = False  # and it is not overwritten
            _LOGGER.error("The list of games cannot be read (%s).", type(error).__name__)
        if not self._ended.is_set() and not self._watcher.is_alive():
            self._watcher.start()
        return good

    def close(self) -> None:
        """KYRON stops."""
        self._ended.set()
        if self._watcher.is_alive():
            self._watcher.join(1.0)

    # -- for the core ------------------------------------------------------------------------------------------------

    def running(self) -> str:
        """Return the name of the game that runs now, or an empty text."""
        with self._lock:
            return self._game.path.stem if self._game is not None and self._gone is None else ""

    def last_other(self) -> Path | None:
        """Return the last program in front that is no browser and no part of Windows."""
        with self._lock:
            return self._other

    def own(self) -> tuple[str, ...]:
        """Return the user's own list."""
        with self._lock:
            return self._own

    def add(self, path: Path) -> Added:
        """Put ``path`` on the user's own list."""
        with self._lock:
            if self._is_game(path):
                return Added.ALREADY
            if len(self._own) >= MOST:
                return Added.FULL
            return self._save((*self._own, str(path)))

    def remove(self, path: str) -> Added:
        """Take ``path`` off the user's own list."""
        with self._lock:
            if path not in self._own:
                return Added.ALREADY
            return self._save(tuple(one for one in self._own if one != path))

    def _save(self, programs: tuple[str, ...]) -> Added:
        if not self._usable:
            return Added.NOT_SAVED
        try:
            self._store.save(programs)
        except OSError as error:
            _LOGGER.error("The list of games cannot be saved (%s).", type(error).__name__)
            return Added.NOT_SAVED
        self._own = programs
        return Added.DONE

    # -- watching ----------------------------------------------------------------------------------------------------

    def _watch(self) -> None:
        problem = ""
        while not self._ended.is_set():
            try:
                self.look()
                problem = ""
            except Exception as error:  # noqa: BLE001 - the next look may succeed
                if type(error).__name__ != problem:
                    problem = type(error).__name__
                    _LOGGER.warning("Looking for games failed (%s).", problem)
            self._ended.wait(LOOK_SECONDS)

    def look(self) -> None:
        """Look once, and tell what has changed."""
        front, now = self._windows.in_front(), self._clock()
        began = ended = False
        with self._lock:
            if front is not None and not is_never(front.path):
                self._other = front.path
            game = front if front is not None and self._is_game(front.path) else None
            if self._game is not None:
                ended = self._goes_on(game, now)
            elif game is None:
                self._waiting = None
            elif self._waiting is None or self._waiting[0] != game:
                self._waiting = (game, now)
            elif now - self._waiting[1] >= FRONT_SECONDS:
                self._game, self._gone, self._waiting = game, None, None
                self._since, self._told, self._measured = {}, set(), float("-inf")
                began = True
            plays = self._game is not None and self._gone is None
        if began:
            _LOGGER.info("A game began.")
            self._events.began()
        if ended:
            _LOGGER.info("The game ended.")
            self._events.ended()
        if plays and now - self._measured >= MEASURE_SECONDS:
            self._measured = now
            self._check(self._measure(), now)

    def _goes_on(self, front: Running | None, now: float) -> bool:
        """Follow the present game; return whether it is over. Called with the lock."""
        assert self._game is not None
        if self._windows.runs(self._game):
            self._gone = None
        elif front is not None:  # it started itself again, or the next game came at once
            self._game, self._gone = front, None
        elif self._gone is None:
            self._gone = now
        elif now - self._gone >= END_SECONDS:
            self._game = self._gone = None
            return True
        return False

    def _is_game(self, path: Path) -> bool:
        return any(os.path.normcase(one) == os.path.normcase(str(path)) for one in self._own) or lies_with_games(path)

    def _check(self, values: SystemValues, now: float) -> None:
        """Tell once per game what has been short for a while. A value that is not available is no warning."""
        free = None if values.memory_total is None or values.memory_used is None else values.memory_total - values.memory_used
        video = None if values.video_total is None or values.video_used is None else values.video_total - values.video_used
        heat = values.graphics_temperature
        for what, short in ((Short.MEMORY, free is not None and free < LOW_MEMORY), (Short.VIDEO, video is not None and video < LOW_VIDEO),
                            (Short.HEAT, heat is not None and heat > HOT)):
            if not short:
                self._since.pop(what, None)
            elif now - self._since.setdefault(what, now) >= LASTS_SECONDS and what not in self._told:
                self._told.add(what)
                _LOGGER.info("During the game: short of %s.", what.value)
                self._events.short(what)
