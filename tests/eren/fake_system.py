"""A stand-in for Windows' measurements in the tests of Web M5-F1."""

from __future__ import annotations

from eren.engines.system import SystemState
from integrations.windows.system import Reading

GB = 2 ** 30
INVENTED = Reading(12.4, 8 * GB, 16 * GB, 3.2, 41.0, 5 * GB, 6 * GB, 61)


class FakeSystem:
    """Counts the looks; ``now`` may be changed by a test."""

    def __init__(self, now: Reading = INVENTED) -> None:
        self.now, self.looks, self.time = now, 0, 100.0
        self.state = SystemState(self._read, clock=lambda: self.time)

    def _read(self) -> Reading:
        self.looks += 1
        self.time += 5  # so that every question looks again
        return self.now
