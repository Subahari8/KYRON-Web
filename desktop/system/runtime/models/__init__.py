"""Runtime state and health snapshots (RT-001 FR-011, FR-012)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class MemberStatus(StrEnum):
    """Health status of one Runtime member (AD-OI-3)."""

    NOT_STARTED = "not_started"
    INITIALIZED = "initialized"
    INIT_FAILED = "init_failed"
    STOPPED = "stopped"
    STOP_FAILED = "stop_failed"


class OverallStatus(StrEnum):
    """Overall Runtime health."""

    HEALTHY = "healthy"
    UNHEALTHY = "unhealthy"


@dataclass(frozen=True)
class RuntimeStateSnapshot:
    """The lifecycle state name and whether Runtime accepts work."""

    state: str
    accepting_work: bool


@dataclass(frozen=True)
class MemberHealth:
    """The status of the member at ``index`` in the injected member list."""

    index: int
    name: str
    status: MemberStatus


@dataclass(frozen=True)
class HealthReport:
    """Runtime health: lifecycle state, overall status and member statuses.

    Contains no container registrations and no version (AD-OI-8).
    """

    lifecycle_state: str
    status: OverallStatus
    members: tuple[MemberHealth, ...]
