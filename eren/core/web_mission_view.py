"""What Mission Center shows (Web MC-1): the present mission, what waits, and what has ended, the newest first.

Only looking: nothing here stops, repeats or removes a mission. **Privacy.** A title is shown only for KYRON Web's own kinds of
work, whose titles are made in the core and hold no file, window or typed text. A reason comes from the table below; the text
that a mission has kept is only compared with it and never passed on.
"""

from __future__ import annotations

from datetime import datetime

from eren.execution.models import ActionRecord, ActionStatus, MissionSnapshot, MissionsView, MissionStatus

DONE, FAILED, STOPPED, UNKNOWN, RUNNING, WAITING = "done", "failed", "stopped", "unknown", "running", "waiting"
OWN = frozenset({"WINDOWS", "DESK", "FILES", "SOUND", "TYPING", "POWER", "DOWNLOADS", "KNOWLEDGE", "KEEPER", "CODE", "STARTUP", "POWERPLAN", "RECORDER"})
OTHER_WORK = "Work with another program"
INTERRUPTED = "KYRON ended before this was finished, so the result is not known."
STOPPED_BY_USER = "You stopped it."
STOPPED_AT_END = "KYRON was closing, so this was not finished."
NOT_KNOWN = "It is not certain whether this worked. Please look yourself."
PARTLY = "Only a part of it was done."
NOT_DONE = "It was not done, and nothing was changed."
DID_NOT_WORK = "It did not work."
_REASONS = (  # a part of a kept text, and what is shown for it
    ("administrator rights", "That program has administrator rights, so Windows does not let KYRON control it."),
    ("is OFF for", "The application is OFF for EREN. You can turn it ON in System, under Applications."),
    ("no playback device", "Windows reported no playback device."),
    ("has no program for this kind of file", "Windows has no program for this kind of file."),
    ("is not there any more", "It was not there any more."),
    ("no open window any more", "It had no open window any more."),
    ("needs a clear yes", "It needed a clear yes from you."),
    ("Windows refused", "Windows refused it."),
    ("in the taskbar", "Windows did not let KYRON put the window in front."),
    ("did not open, so", "The program did not open in time."),
)
_STOPS = ("You stopped", "you stopped me first", "Cancelled by the user", "Cancelled before it started")
_AT_END = ("KYRON was closing", "KYRON closed before this mission started")


def shown(view: MissionsView) -> dict[str, object]:
    """Return ``view`` as the page may show it: ``now`` (or ``None``), ``waiting`` and ``ended``."""
    return {"now": _line(view.active) if view.active is not None else None,
            "waiting": [_line(mission) for mission in view.queued],
            "ended": [_line(mission) for mission in view.history]}


def _line(mission: MissionSnapshot) -> dict[str, object]:
    result = _result(mission)
    own = all(record.action.engine in OWN for record in mission.actions)
    began = mission.started_at or mission.created_at
    return {"what": mission.title if own else OTHER_WORK, "result": result, "began": _seconds(began),
            "took": max(0.0, round(_seconds(mission.finished_at) - _seconds(began), 1)) if mission.finished_at else None,
            "steps": [_step(record) for record in mission.actions], "reason": _reason(mission, result)}


def _seconds(when: datetime) -> float:
    return when.timestamp()


def _step(record: ActionRecord) -> str:
    if record.outcome == "outcome_unknown":
        return UNKNOWN
    if record.status is ActionStatus.FAILED and any(stop in record.message for stop in _STOPS):
        return STOPPED
    return {ActionStatus.COMPLETED: DONE, ActionStatus.FAILED: FAILED, ActionStatus.RUNNING: RUNNING}.get(record.status, WAITING)


def _result(mission: MissionSnapshot) -> str:
    if not mission.status.terminal:
        return RUNNING if mission.status is MissionStatus.RUNNING else WAITING
    if mission.status is MissionStatus.COMPLETED:
        return DONE
    if mission.interrupted or any(record.outcome == "outcome_unknown" for record in mission.actions):
        return UNKNOWN
    if mission.status is MissionStatus.CANCELLED or any(stop in (mission.failure or "") for stop in _STOPS):
        return STOPPED
    return FAILED


def _reason(mission: MissionSnapshot, result: str) -> str:
    if result in (DONE, RUNNING, WAITING):
        return ""
    if mission.interrupted:
        return INTERRUPTED
    if result == STOPPED:
        return STOPPED_AT_END if any(end in (mission.failure or "") for end in _AT_END) else STOPPED_BY_USER
    if result == UNKNOWN:
        return NOT_KNOWN
    kept = mission.failure or ""
    known = next((words for part, words in _REASONS if part in kept), None)
    if known is not None:
        return known
    if any(record.partial == "yes" for record in mission.actions):
        return PARTLY
    if any(record.outcome == "refused" for record in mission.actions):
        return NOT_DONE
    return DID_NOT_WORK
