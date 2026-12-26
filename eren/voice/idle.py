"""End a program that has not been used for a while (Web VO1 and VO2)."""

from __future__ import annotations

import threading
from collections.abc import Callable


class Idle:
    """Calls ``end`` once, ``seconds()`` after the last use. Safe to use from any thread."""

    def __init__(self, end: Callable[[], None], seconds: Callable[[], float], name: str) -> None:
        """Nothing is started yet."""
        self._end, self._seconds, self._name = end, seconds, name
        self._guard = threading.Lock()
        self._timer: threading.Timer | None = None
        self._closed = False

    def begin(self) -> bool:
        """The program is not needed from now on. Return ``False`` after ``close``."""
        with self._guard:
            if self._closed:
                return False
            if self._timer is not None:
                self._timer.cancel()
            self._timer = threading.Timer(self._seconds(), self._end)
            self._timer.daemon, self._timer.name = True, self._name
            self._timer.start()
            return True

    def cancel(self) -> None:
        """The program is needed now."""
        with self._guard:
            timer, self._timer = self._timer, None
        if timer is not None:
            timer.cancel()

    def close(self) -> None:
        """KYRON stops."""
        with self._guard:
            self._closed = True
        self.cancel()
