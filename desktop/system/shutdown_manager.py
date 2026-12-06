"""Application shutdown orchestration (RT-001 FR-013, SM-1 to SM-7).

One idempotent sequence for every trigger (ADR-009 Addendum B):

1. ``Runtime.stop()``, at most once, only if a Runtime was attached.
2. Application cleanup callbacks, in reverse registration order, continuing
   after individual failures.
3. ``LogManager.shutdown()``, last, exactly once.

LogManager stays usable through steps 1 and 2. Failures are logged and
recorded, never raised, so an earlier startup failure stays the root cause.
ApplicationContext creates and owns the ShutdownManager (G-1).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Protocol

_LOGGER = logging.getLogger(__name__)


class ShutdownInProgressError(RuntimeError):
    """Raised when cleanup is registered after shutdown has started (B1)."""


class _Stoppable(Protocol):
    def stop(self) -> None: ...


class _LogShutdown(Protocol):
    def shutdown(self) -> None: ...


class ShutdownManager:
    """Run KYRON's shutdown sequence once, in the approved order."""

    def __init__(self, log_manager: _LogShutdown) -> None:
        """Create the manager with the shared LogManager it shuts down last."""
        self._log_manager = log_manager
        self._runtime: _Stoppable | None = None
        self._cleanups: list[Callable[[], None]] = []
        self._started = False
        self._recorded_errors: list[BaseException] = []

    @property
    def recorded_errors(self) -> tuple[BaseException, ...]:
        """Return the failures recorded during shutdown, in order."""
        return tuple(self._recorded_errors)

    def attach_runtime(self, runtime: _Stoppable) -> None:
        """Attach the Runtime once it has been constructed (SM-7).

        Raises:
            ShutdownInProgressError: If shutdown has already started.
            RuntimeError: If a Runtime is already attached.
        """
        if self._started:
            raise ShutdownInProgressError(
                "Cannot attach a Runtime after shutdown has started.",
            )
        if self._runtime is not None:
            raise RuntimeError("A Runtime is already attached.")
        self._runtime = runtime

    def register_cleanup(self, callback: Callable[[], None]) -> None:
        """Register an application cleanup callback (SM-4, SM-7).

        Raises:
            ShutdownInProgressError: If shutdown has already started (B1).
        """
        if self._started:
            raise ShutdownInProgressError(
                "Cannot register cleanup after shutdown has started.",
            )
        self._cleanups.append(callback)

    def shutdown(self) -> None:
        """Run the shutdown sequence on the first call; later calls do nothing."""
        if self._started:
            return
        self._started = True

        if self._runtime is not None:
            try:
                self._runtime.stop()
            except Exception as error:
                self._record("Runtime stop failed", error)

        for callback in reversed(self._cleanups):
            try:
                callback()
            except Exception as error:
                self._record("Application cleanup failed", error)

        try:
            self._log_manager.shutdown()
        except Exception as error:
            self._recorded_errors.append(error)

    def _record(self, message: str, error: BaseException) -> None:
        self._recorded_errors.append(error)
        _LOGGER.error("%s: %r", message, error, exc_info=error)
