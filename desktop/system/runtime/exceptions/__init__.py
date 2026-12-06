"""Runtime error model (RT-001 E-1, FR-024).

Application-level errors live in their owning modules outside this package
(C4). No class here shadows Python's built-in ``RuntimeError``.
"""

from __future__ import annotations

from collections.abc import Iterable


class RuntimeFoundationError(Exception):
    """Base class of every error raised by the Runtime package."""


class RuntimeLifecycleError(RuntimeFoundationError):
    """An illegal lifecycle transition or an operation in the wrong state."""


class RuntimeDependencyError(RuntimeFoundationError):
    """A missing, non-conforming or duplicate Runtime dependency or member."""


class RuntimeStopError(RuntimeFoundationError):
    """One or more member shutdowns failed during ``Runtime.stop()`` (E-3)."""

    def __init__(self, cleanup_errors: Iterable[BaseException]) -> None:
        """Carry the member shutdown failures, in the order they occurred."""
        self.cleanup_errors: tuple[BaseException, ...] = tuple(cleanup_errors)
        super().__init__(
            f"{len(self.cleanup_errors)} member shutdown(s) failed during stop.",
        )
