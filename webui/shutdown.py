"""The one controlled stop of the KYRON Web core (M1 step 4).

EREN, then the logs, then the runtime folders, and the lock last. A step that fails is recorded and the
rest still runs, with one exception: while EREN work is still running, the logs, folders and lock stay
as they are. Only the end of the program frees them then, so no second KYRON Web can meet that work.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from desktop.system.log_manager import LogManager
from eren.core.facade import ErenFacade
from shared.configuration.experimental_paths import ExperimentalPaths
from webui.instance_lock import InstanceLock

_LOGGER = logging.getLogger(__name__)

GRACE_SECONDS = 15.0  # for all of EREN; its own limits add up to 12 (requests 2, missions 5, file index 5)
POLL_SECONDS = 0.2


class StopRequest:
    """Somebody asked for the stop: Ctrl+C or the application.

    A plain value and a short sleep, not a ``threading.Event``: a signal handler that sets an event can
    block for ever if it interrupts that event's own ``wait()``.
    """

    def __init__(self) -> None:
        """Nobody has asked yet."""
        self.requested = False

    def set(self, *_signal: object) -> None:
        """Ask for the stop; from any thread or as a signal handler, any number of times."""
        self.requested = True

    def wait(self) -> None:
        """Return once the stop has been asked for."""
        while not self.requested:
            time.sleep(POLL_SECONDS)


@dataclass(frozen=True)
class StopReport:
    """How the stop went; ``failures`` name the step and the kind of error, never a path."""

    eren_finished: bool
    failures: tuple[str, ...]


class Shutdown:
    """What the start has taken so far, and the one way to give it back."""

    def __init__(self) -> None:
        """Nothing has been taken yet."""
        self.paths: ExperimentalPaths | None = None
        self.lock: InstanceLock | None = None
        self.logs: LogManager | None = None
        self.logging_ready = False
        self.eren: ErenFacade | None = None
        self._workers: set[threading.Thread] = set()
        self._once = threading.Lock()
        self._report: StopReport | None = None
        self._failures: list[str] = []

    @contextmanager
    def watch_workers(self) -> Iterator[None]:
        """Remember the threads that EREN starts in this block, also if it fails halfway."""
        before = set(threading.enumerate())
        try:
            yield
        finally:
            self._workers |= set(threading.enumerate()) - before

    def run(self, level: int, last_words: str) -> StopReport:
        """Stop once; every later or simultaneous caller gets the same report.

        ``last_words`` is the log line written after EREN has stopped.

        Raises:
            RuntimeError: If called on one of EREN's threads, which would wait for itself.
        """
        if threading.current_thread() in self._workers:
            raise RuntimeError("EREN's own threads must use request_stop().")
        with self._once:
            if self._report is None:
                self._report = self._run(level, last_words)
            return self._report

    def _run(self, level: int, last_words: str) -> StopReport:
        if self.eren is not None and not self._stop_eren(self.eren):
            return StopReport(False, tuple(self._failures))
        if self.logging_ready:
            _LOGGER.log(level, last_words)
        if self.logs is not None:
            self.logging_ready = False
            self._attempt("closing the logs", self.logs.shutdown)
        if self.paths is not None:
            self._attempt("releasing the runtime folders", self.paths.release)
        if self.lock is not None:
            self._attempt("releasing the lock", self.lock.release)
        return StopReport(True, tuple(self._failures))

    def _stop_eren(self, eren: ErenFacade) -> bool:
        """Stop EREN and return whether all its threads have ended within the grace period.

        EREN refuses new work first, but it can give up waiting for its own threads, and a stuck one could
        hold ``stop()`` itself. So ``stop()`` runs on a helper thread and every thread is checked here.
        """
        deadline = time.monotonic() + GRACE_SECONDS
        helper = threading.Thread(target=self._attempt, args=("stopping EREN", eren.stop), name="webui-stop-eren",
                                  daemon=True)
        self._workers.add(helper)
        self._attempt("stopping EREN", helper.start)
        for thread in (helper, *self._workers):
            if thread.is_alive():
                thread.join(max(0.0, deadline - time.monotonic()))
        running = sorted(thread.name for thread in self._workers if thread.is_alive())
        if running:
            _LOGGER.error("EREN did not finish within %.0f s (%s). The lock is kept until this program ends.",
                          GRACE_SECONDS, ", ".join(running))
        return not running

    def _attempt(self, what: str, action: Callable[[], None]) -> None:
        """Run one step; a failure is recorded, and logged while the logs are open."""
        try:
            action()
        except BaseException as error:  # noqa: BLE001 - nothing may keep the later steps from running
            self._failures.append(f"{what} ({type(error).__name__})")
            if self.logging_ready:
                _LOGGER.error("KYRON Web cleanup failed: %s.", self._failures[-1])
