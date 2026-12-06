"""Runtime-internal HealthService (RT-001 FR-012; AD-OI-3).

HealthService is not a Runtime member and is never registered in the
container. It tracks one status per member, following the transitions in
``02_ARCHITECTURE.md`` §Health status transitions, and builds health reports.
"""

from __future__ import annotations

from collections.abc import Sequence

from desktop.system.runtime.models import (
    HealthReport,
    MemberHealth,
    MemberStatus,
    OverallStatus,
)


class HealthService:
    """Track member statuses for one Runtime."""

    def __init__(self, members: Sequence[object]) -> None:
        """Record every member as ``not_started``."""
        self._names = tuple(type(member).__name__ for member in members)
        self._statuses = [MemberStatus.NOT_STARTED] * len(members)

    def status_of(self, index: int) -> MemberStatus:
        """Return the status of the member at ``index``."""
        return self._statuses[index]

    def mark(self, index: int, status: MemberStatus) -> None:
        """Set the status of the member at ``index``."""
        self._statuses[index] = status

    def report(self, lifecycle_state: str, running: bool) -> HealthReport:
        """Build a health report.

        Overall status is healthy only while running with every member
        initialized; an empty member list is healthy while running.
        """
        healthy = running and all(
            status is MemberStatus.INITIALIZED for status in self._statuses
        )
        return HealthReport(
            lifecycle_state=lifecycle_state,
            status=OverallStatus.HEALTHY if healthy else OverallStatus.UNHEALTHY,
            members=tuple(
                MemberHealth(index=index, name=name, status=status)
                for index, (name, status) in enumerate(
                    zip(self._names, self._statuses, strict=True),
                )
            ),
        )
