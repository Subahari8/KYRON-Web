"""What a crash or the end of KYRON has interrupted (Web M5-H; Owner decision HR-1): explained, and never repeated.

Only the saved list of missions is read. It holds kinds of work and numbers, no names and no texts, so EREN can say what to
look at, but not which file or text it was. Nothing more is saved for this.
"""

from __future__ import annotations

from datetime import datetime, timezone

from eren.conversation.control import interrupted_wanted
from eren.core.contracts import ResultStatus
from eren.core.web_apps import AppAnswer
from eren.execution.history import HISTORY_LIMIT
from eren.execution.mission_manager import MissionManager
from eren.execution.models import ActionStatus, MissionSnapshot

MOST_TOLD = 5
NOTHING = "I know of no work that was interrupted."
STEPS = ("I repeat nothing by myself. If your message had more steps, I do not know the later ones, because I never save them. Please tell me "
         "again what you still need.")

_KINDS = {  # for each kind of work: its name, and what to look at if it had begun
    "WINDOWS": ("Opening an application", "Please look whether it is open."),
    "DESK": ("Work with a window", "Please look at your windows."),
    "SOUND": ("Changing the sound", "Please look at the volume."),
    "FILES": ("Opening a file or folder", "Please look whether it is open."),
    "TYPING": ("Work in Notepad", "Please look at the newest tab in Notepad."),
    "POWER": ("Shutdown or sleep", "Nothing needs to be checked."),
    "KEEPER": ("Work with files in EREN's own space", "Your originals in the Shared Workspace are unchanged. Please say \"show my references\" to see what is there."),
    "KNOWLEDGE": ("Work in EREN's own space", "Please look at the Knowledge Galaxy. Nothing of yours was changed."),
    "RECORDER": ("Starting a recording", "Please look at OBS: it may be recording."),
    "POWERPLAN": ("Changing the power plan", "Please look at Power management in System."),
    "STARTUP": ("Switching a startup app", "Please look at Startup apps in System."),
    "CODE": ("Running your code", "It was ended together with KYRON. Please look at what your program was working on."),
    "DOWNLOADS": ("Sorting or moving back downloads", "Please look at E:\\Downloads and at your E workspace. No file is lost or half moved."),
}
_OTHER = ("Other work", "Please look at what it was about.")


class Interrupted:
    """Tells what was interrupted. ``answer`` is called on EREN's request worker only."""

    def __init__(self, missions: MissionManager) -> None:
        """Nothing is read yet."""
        self._missions, self._made = missions, datetime.now(timezone.utc)

    def found(self) -> bool:
        """Whether this start has found interrupted work; an earlier start has told about older one."""
        return any(mission.finished_at is not None and mission.finished_at >= self._made for mission in self._known())

    def answer(self, text: str) -> AppAnswer | None:
        """Answer a question about interrupted work, or return ``None``."""
        if not interrupted_wanted(text):
            return None
        known = self._known()
        if not known:
            return AppAnswer(ResultStatus.COMPLETED, NOTHING, "interrupted: nothing")
        more = [f"and {len(known) - MOST_TOLD} older ones."] if len(known) > MOST_TOLD else []
        return AppAnswer(ResultStatus.COMPLETED, "\n".join((*map(told, known[:MOST_TOLD]), *more, STEPS)), "interrupted")

    def _known(self) -> tuple[MissionSnapshot, ...]:
        return tuple(mission for mission in self._missions.view(HISTORY_LIMIT).history if mission.interrupted)


def told(mission: MissionSnapshot) -> str:
    """Say what kind of work ``mission`` was, how far it was, and what to look at."""
    engine = mission.actions[0].action.engine if mission.actions else ""
    work, look = _KINDS.get(engine, _OTHER)
    states = {record.status for record in mission.actions}
    when = f"{mission.created_at.astimezone():%Y-%m-%d %H:%M}"
    if states == {ActionStatus.PENDING}:
        return f"{when}: {work} had not begun, so nothing was changed."
    if states == {ActionStatus.COMPLETED}:
        return f"{when}: {work} was done. Only its end was not saved."
    return f"{when}: {work} had begun, and I do not know how it ended. {look}"
