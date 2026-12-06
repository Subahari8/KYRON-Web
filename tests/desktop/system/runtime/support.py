"""Test members for Runtime tests."""

from __future__ import annotations

from collections.abc import Callable


class InitializeFailure(Exception):
    """Raised by a probe member whose initialize() is set to fail."""


class ShutdownFailure(Exception):
    """Raised by a probe member whose shutdown() is set to fail."""


class ProbeMember:
    """A Runtime member that records its calls in a shared journal."""

    def __init__(
        self,
        name: str,
        journal: list[tuple[str, str]],
        *,
        fail_initialize: bool = False,
        fail_shutdown: bool = False,
        on_initialize: Callable[[], None] | None = None,
        on_shutdown: Callable[[], None] | None = None,
    ) -> None:
        self.name = name
        self.journal = journal
        self.fail_initialize = fail_initialize
        self.fail_shutdown = fail_shutdown
        self.on_initialize = on_initialize
        self.on_shutdown = on_shutdown
        self.initialize_error = InitializeFailure(name)
        self.shutdown_error = ShutdownFailure(name)

    def initialize(self) -> None:
        self.journal.append(("initialize", self.name))
        if self.on_initialize is not None:
            self.on_initialize()
        if self.fail_initialize:
            raise self.initialize_error

    def shutdown(self) -> None:
        self.journal.append(("shutdown", self.name))
        if self.on_shutdown is not None:
            self.on_shutdown()
        if self.fail_shutdown:
            raise self.shutdown_error


class EqualProbeMember(ProbeMember):
    """A probe member that compares equal to every other EqualProbeMember."""

    def __eq__(self, other: object) -> bool:
        return isinstance(other, EqualProbeMember)

    def __hash__(self) -> int:
        return 0
