"""Shut the computer down or put it to sleep, after a clear yes and a countdown: the executor (Web M5-B5).

The sixth engine file that uses ``integrations.windows`` (Owner decision of 2026-12-25).

* **Only after a yes** to exactly this, which counts once. Without it the executor refuses, whatever led to it.
* **Countdown.** The user can stop it until its last moment. The end of KYRON stops it as well.
* **Never forced.** What Windows is asked for can still be held up by a program with unsaved work, so EREN says that it
  has asked, never that the computer is off.
* Restart, hibernation and log-off do not exist.

``watch_end`` lets KYRON Web finish its own work when Windows ends, whoever wanted that, or when its window is closed.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from typing import Protocol

from eren.execution.registry import ActionResult, ExecutorMetadata, completed, refused
from eren.planning.plan import Action
from integrations.windows.power import EndSignal, WindowsPower

_LOGGER = logging.getLogger(__name__)

ENGINE = "POWER"
SHUT_DOWN, SLEEP = "SHUT_DOWN", "SLEEP"
COUNTDOWN_SECONDS = 10.0
POLL_SECONDS = 0.1


class Power(Protocol):
    """The two requests to Windows."""

    def shut_down(self) -> bool: ...

    def sleep(self) -> bool: ...


class PowerExecutor:
    """Counts down and asks Windows, on the mission worker."""

    def __init__(self, power: Power, clock: Callable[[], float], sleep: Callable[[float], None]) -> None:
        self._power, self._clock, self._sleep = power, clock, sleep
        self._agreed = ""
        self._stop = threading.Event()
        self._closing = threading.Event()

    @property
    def metadata(self) -> ExecutorMetadata:
        return ExecutorMetadata(engine=ENGINE, name="Shutdown and sleep", contract_version="1", action_timeout=20.0)

    @property
    def capabilities(self) -> frozenset[str]:
        return frozenset({SHUT_DOWN, SLEEP})

    def next_stop(self) -> threading.Event:
        """Return the sign that ends the next countdown; each has its own."""
        self._stop = threading.Event()
        return self._stop

    def agree(self, what: str) -> None:
        """The user has said yes to exactly this; it counts once. An empty text takes it back."""
        self._agreed = what

    def close(self) -> None:
        """KYRON stops: no countdown goes on."""
        self._closing.set()

    def execute(self, action: Action) -> ActionResult:
        """Do what the user has agreed to, after the countdown."""
        stop, agreed, self._agreed = self._stop, self._agreed, ""
        if action.action not in self.capabilities or action.details or agreed != action.action:
            return refused("That needs a clear yes first, so nothing was done.")
        end = self._clock() + COUNTDOWN_SECONDS
        while self._clock() < end:
            if stop.is_set() or self._closing.is_set():
                break
            self._sleep(POLL_SECONDS)
        if stop.is_set() or self._closing.is_set():
            _LOGGER.info("Power action %s: stopped.", action.action)
            return refused("You stopped it. The PC stays on.")
        _LOGGER.info("Power action %s: Windows is asked now.", action.action)
        try:
            taken = self._power.shut_down() if action.action == SHUT_DOWN else self._power.sleep()
        except OSError:
            taken = False
        if not taken:
            _LOGGER.warning("Power action %s: refused by Windows.", action.action)
            return refused("Windows refused it, so the PC stays on.")
        if action.action == SHUT_DOWN:
            return completed("I asked Windows to shut down. If a program has unsaved work, Windows shows it, and you decide "
                             "there.")
        return completed("I asked Windows to put the PC to sleep. If you read this, it is awake again.")

    def shutdown(self) -> None:
        """Nothing to stop. (This is the end of the executor, not of the computer.)"""


class SystemPower:
    """Shutdown and sleep for the core. It hands out nothing of the integrations."""

    def __init__(self, power: Power | None = None, signal: EndSignal | None = None, *,
                 clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep) -> None:
        """Nothing is asked yet. A test hands over a stand-in for ``power``."""
        self._executor = PowerExecutor(power if power is not None else WindowsPower(), clock, sleep)
        self._signal = signal if signal is not None else EndSignal()

    @property
    def executor(self) -> PowerExecutor:
        """For the registry of the Mission Manager."""
        return self._executor

    def next_stop(self) -> threading.Event:
        """Return the sign with which the user ends the next countdown."""
        return self._executor.next_stop()

    def agree(self, what: str) -> None:
        """The user has said yes to exactly this; an empty text takes it back."""
        self._executor.agree(what)

    def watch_end(self, ends: Callable[[], None]) -> bool:
        """Call ``ends`` once when Windows ends or KYRON's window is closed; it may take a few seconds. Return whether that can be heard."""
        def told() -> None:
            _LOGGER.info("Windows ends, or KYRON's window was closed.")
            ends()
        try:
            self._signal.start(told)
        except OSError as error:
            _LOGGER.warning("The end of Windows cannot be heard (%s).", type(error).__name__)
            return False
        return True

    def close(self) -> None:
        """KYRON stops."""
        self._executor.close()
        self._signal.close()
