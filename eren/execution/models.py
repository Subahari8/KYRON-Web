"""Mission state values (ADR-011 D10).

Reworked from KYRON ``services/application/models/mission_status.py`` and
``mission.py`` (``7485b60``): the same seven states; a mission is now an
immutable snapshot that also carries its plan's action records. The desktop
receives only these snapshots (D15 rule 5).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from eren.planning.plan import Action

INTERRUPTED_NOTE = "outcome unknown"


class MissionStatus(str, Enum):
    """Lifecycle state of a mission."""

    CREATED = "created"
    QUEUED = "queued"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

    @property
    def terminal(self) -> bool:
        """Return whether the mission has finished."""
        return self in (MissionStatus.COMPLETED, MissionStatus.FAILED, MissionStatus.CANCELLED)


class ActionStatus(str, Enum):
    """State of one action inside a mission."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass(frozen=True)
class ActionRecord:
    """One action and what happened to it."""

    action: Action
    status: ActionStatus = ActionStatus.PENDING
    message: str = ""
    outcome: str | None = None  # r9 ActionOutcome value once the action has finished (M6)
    partial: str | None = None  # r9 PartialChanges value once the action has finished (M6)
    applied: tuple[str, ...] = ()  # what the application reported as applied (r9 §4.4)


@dataclass(frozen=True)
class MissionSnapshot:
    """Immutable view of one mission.

    ``failure`` explains a failed or cancelled mission. ``interrupted`` is
    true when shutdown or a crash ended it; such a mission is never completed.
    """

    id: str
    title: str
    status: MissionStatus
    created_at: datetime
    actions: tuple[ActionRecord, ...]
    started_at: datetime | None = None
    finished_at: datetime | None = None
    failure: str | None = None
    interrupted: bool = False

    def current_action(self) -> ActionRecord | None:
        """Return the running action, else the next pending one, else ``None``."""
        for status in (ActionStatus.RUNNING, ActionStatus.PENDING):
            for record in self.actions:
                if record.status is status:
                    return record
        return None


@dataclass(frozen=True)
class MissionsView:
    """Snapshot of all missions: the active one, the queue, and recent history (newest first)."""

    active: MissionSnapshot | None = None
    queued: tuple[MissionSnapshot, ...] = ()
    history: tuple[MissionSnapshot, ...] = ()
