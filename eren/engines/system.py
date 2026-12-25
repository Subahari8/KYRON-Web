"""How busy the computer is, for EREN and the System page (Web M5-F1; Owner decisions MO-4 and MO-5).

The eighth engine file that uses ``integrations.windows``. It only reads, so it is no executor and makes no mission.
Every look runs on a short thread of its own: a graphics driver that does not answer never holds up EREN or the page.
Values are neither logged nor saved.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from integrations.windows.system import Reading, WindowsSystem

_LOGGER = logging.getLogger(__name__)

WAIT_SECONDS = 3.0
FRESH_SECONDS = 1.0  # several questions at the same time share one look
_GB = 2 ** 30


@dataclass(frozen=True)
class SystemValues:
    """Percent, GB and degrees Celsius. ``None``: not available."""

    processor: int | None = None
    graphics: int | None = None
    memory: int | None = None
    disk: int | None = None
    memory_used: float | None = None
    memory_total: float | None = None
    video_used: float | None = None
    video_total: float | None = None
    graphics_temperature: int | None = None


class SystemState:
    """The present values. Safe to use from any thread."""

    def __init__(self, read: Callable[[], Reading] | None = None, *, wait: float = WAIT_SECONDS,
                 clock: Callable[[], float] = time.monotonic) -> None:
        """Nothing is read yet. A test hands over ``read``."""
        self._read, self._wait, self._clock = read or WindowsSystem().read, wait, clock
        self._lock = threading.Lock()
        self._look: _Look | None = None

    def values(self) -> SystemValues:
        """Return the present values; after a few seconds without an answer, none."""
        with self._lock:
            look = self._look
            if look is None or (look.done.is_set() and self._clock() - look.time >= FRESH_SECONDS):
                look = self._look = _Look()
                threading.Thread(target=self._run, args=(look,), name="eren-system", daemon=True).start()
        return look.values if look.done.wait(self._wait) else SystemValues()

    def _run(self, look: _Look) -> None:
        try:
            look.values = _values(self._read())
        except Exception as error:  # noqa: BLE001 - then nothing is available
            _LOGGER.warning("The system values cannot be read (%s).", type(error).__name__)
        look.time = self._clock()
        look.done.set()


class _Look:
    def __init__(self) -> None:
        self.done, self.time, self.values = threading.Event(), 0.0, SystemValues()


def _values(found: Reading) -> SystemValues:
    return SystemValues(
        _whole(found.processor), _whole(found.graphics),
        round(100 * found.memory_used / found.memory_total) if found.memory_used is not None and found.memory_total else None,
        _whole(found.disk), _gb(found.memory_used), _gb(found.memory_total), _gb(found.video_used), _gb(found.video_total),
        found.graphics_temperature)


def _whole(number: float | None) -> int | None:
    return None if number is None else round(number)


def _gb(size: int | None) -> float | None:
    return None if size is None else round(size / _GB, 1)
