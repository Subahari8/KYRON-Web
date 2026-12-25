"""Stand-ins for Windows' measurements and for the program in front, in the tests of Web M5-F."""

from __future__ import annotations

from pathlib import Path

from eren.engines.system import SystemState
from integrations.windows.games import Running
from integrations.windows.system import Reading

GB = 2 ** 30
INVENTED = Reading(12.4, 8 * GB, 16 * GB, 3.2, 41.0, 5 * GB, 6 * GB, 61)


class FakeSystem:
    """Counts the looks; ``now`` may be changed by a test."""

    def __init__(self, now: Reading = INVENTED) -> None:
        self.now, self.looks, self.time = now, 0, 100.0
        self.state = SystemState(self._read, clock=self._clock)

    def _read(self) -> Reading:
        self.looks += 1
        return self.now

    def _clock(self) -> float:
        self.time += 5  # so that every question looks again
        return self.time


class FakeGames:
    """The programs of an invented user. ``front`` is what they work with."""

    def __init__(self) -> None:
        self.front: Running | None = None
        self.alive: set[Running] = set()
        self._numbers = 0

    def start(self, path: Path | str) -> Running:
        self._numbers += 1
        self.front = Running(4, self._numbers, Path(path))  # always the same process number, as Windows may do
        self.alive.add(self.front)
        return self.front

    def end(self, program: Running) -> None:
        self.alive.discard(program)
        if self.front == program:
            self.front = None

    def in_front(self) -> Running | None:
        return self.front

    def runs(self, program: Running) -> bool:
        return program in self.alive
