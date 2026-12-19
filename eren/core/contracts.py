"""Typed contracts between KYRON Desktop and the EREN facade (M3).

All values are immutable snapshots (ADR-011 D15 rule 5). The desktop imports
them only through ``eren.core`` (ADR-011 D4/D5; validator V-2).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol

from eren.brain.thought import Thought
from eren.execution.mission_manager import MissionObserver, MissionUnavailableError
from eren.execution.models import ActionRecord, ActionStatus, MissionSnapshot, MissionStatus, MissionsView
from eren.files.service import FileObserver
from shared.contracts.files import FileRecord, IndexState, IndexStatus, SearchResult

# M4: mission values reach the desktop only through eren.core (ADR-011 D5; validator V-2).
# M5: so do the file discovery values.
__all__ = [
    "MAX_REQUEST_LENGTH",
    "ActionRecord",
    "ActionStatus",
    "ErenObserver",
    "ErenRequest",
    "ErenResult",
    "ErenUnavailableError",
    "FacadeState",
    "FileObserver",
    "FileRecord",
    "IndexState",
    "IndexStatus",
    "SearchResult",
    "FacadeStatus",
    "InvalidRequestError",
    "MissionObserver",
    "MissionSnapshot",
    "MissionStatus",
    "MissionUnavailableError",
    "MissionsView",
    "RequestSource",
    "ResultStatus",
]

MAX_REQUEST_LENGTH = 2000
CHAT_RESULT_KIND = "chat"  # M9 (AI-010): ``ErenResult.kind`` of an answer from the local chat model
MEMORY_RESULT_KIND = "memory"  # M10 (MM-004, AA-M5): ``ErenResult.kind`` of a user-memory answer
WEB_RESULT_KIND = "web"  # M12 (EX-004, AA-W5): ``ErenResult.kind`` of a web command answer
REST_RESULT_KIND = "rest"  # M14 (SY-003, AA-T9): EREN rests; the desktop hides its window on this kind
MISSION_SUMMARY_RESULT_KIND = "mission_summary"  # SY-004 (DS-5): ``ErenResult.kind`` of today's mission summary


class InvalidRequestError(ValueError):
    """The request is empty, blank, not text, or too long."""


class ErenUnavailableError(RuntimeError):
    """The facade is not running, so the request was not accepted."""


class RequestSource(str, Enum):
    """Where a request came from. Only typed input exists in M3; voice is later (B-11)."""

    TYPED = "typed"


@dataclass(frozen=True)
class ErenRequest:
    """One user request.

    Raises:
        InvalidRequestError: On construction, if ``text`` is not a string, is
            blank, or is longer than ``MAX_REQUEST_LENGTH`` once stripped.
    """

    text: str
    source: RequestSource = RequestSource.TYPED

    def __post_init__(self) -> None:
        if not isinstance(self.text, str):
            raise InvalidRequestError("Request text must be a string.")
        stripped = self.text.strip()
        if not stripped:
            raise InvalidRequestError("Request text is empty.")
        if len(stripped) > MAX_REQUEST_LENGTH:
            raise InvalidRequestError(f"Request text is longer than {MAX_REQUEST_LENGTH} characters.")
        object.__setattr__(self, "text", stripped)


class ResultStatus(str, Enum):
    """Final status of one request."""

    COMPLETED = "completed"
    UNSUPPORTED = "unsupported"
    ERROR = "error"


class FacadeState(str, Enum):
    """Lifecycle state of the facade."""

    NOT_STARTED = "not_started"
    IDLE = "idle"
    PROCESSING = "processing"
    STOPPED = "stopped"


@dataclass(frozen=True)
class ErenResult:
    """The answer to one request.

    ``kind`` names how the request was understood (``understood``,
    ``incomplete``, ``ambiguous``, ``not_understood``), ``mission_created``
    (M4) or ``error``. ``thought`` is the Brain's understanding; ``None`` on
    error. ``error`` names the exception type on error; it never contains the
    request text. ``mission_id`` is set when the request created a mission.
    """

    request_id: int
    status: ResultStatus
    kind: str
    message: str
    reason: str
    thought: Thought | None = None
    error: str | None = None
    mission_id: str | None = None


@dataclass(frozen=True)
class FacadeStatus:
    """Snapshot of the facade's state and how many requests are waiting."""

    state: FacadeState
    pending: int = 0
    current_request: int | None = field(default=None)


class ErenObserver(Protocol):
    """Receives facade updates.

    Called synchronously on the EREN worker thread (ADR-011 D15 rule 3).
    Implementations must return quickly, must not call back into the facade,
    and must not touch Qt widgets directly. An exception is logged and ignored.
    """

    def on_status(self, status: FacadeStatus) -> None: ...

    def on_result(self, result: ErenResult) -> None: ...
