"""The Runtime member interface (RT-001 M-1, FR-008)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class RuntimeMember(Protocol):
    """A Runtime member: synchronous ``initialize()`` and ``shutdown()``.

    ``initialize()`` returning normally means success; raising means failure,
    and the member cleans up its own partial work. ``shutdown()`` is called by
    Runtime at most once, and only after a successful ``initialize()``.
    """

    def initialize(self) -> None:
        """Initialize the member."""

    def shutdown(self) -> None:
        """Shut the member down."""
