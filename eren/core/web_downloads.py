"""Downloads in the conversation (Web M5-E1): show them, check them, ask once, sort them, and undo it.

EREN starts no download itself (Owner decision DL-5): it only takes care of what has arrived.

The question belongs to the next message and to two minutes. Names of files are only in EREN's answer.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

from eren.conversation.downloads import understand
from eren.core.contracts import ResultStatus
from eren.core.web_apps import NO, TO_EREN, YES, AppAnswer
from eren.core.web_missions import result_of
from eren.engines.downloads import ENGINE, MOST_FILES, ORGANISE, READY, UNDO, Downloads
from eren.execution.mission_manager import MissionManager, MissionUnavailableError
from eren.execution.models import MissionSnapshot
from eren.execution.registry import ActionOutcome
from eren.planning.plan import Action, Plan, Step

QUESTION_SECONDS = 120.0
MISSION_SECONDS = 600.0  # as long as the longest run may take
MOST_LISTED = 30

NO_FOLDER = "The folder E:\\Downloads or your E workspace is not there now, so nothing was done."
EMPTY = "There are no files in E:\\Downloads."
NOTHING_TO_DO = "Nothing can be sorted now."
DECLINED = "All right, nothing was moved."
CHECK_STOPPED = "You stopped the check. Nothing was moved."
NOTHING_TO_UNDO = "There is nothing to undo. I can move back only the last files that I sorted since KYRON started."
CANNOT_START = ("I cannot start downloads. Please start it yourself. When the file is in E:\\Downloads, I tell you, and I can check "
                "and sort it.")
NO_MISSIONS = "Missions are not available right now, so nothing was moved."
STOPPED = "You stopped me before anything was moved."
STILL_WAITING = "I have not heard yet how it ended. Please have a look at E:\\Downloads."


class DownloadControl:
    """Answers requests about downloads. ``answer`` is called on EREN's request worker only."""

    def __init__(self, downloads: Downloads, missions: MissionManager, *,
                 unclear: Callable[[], None] = lambda: None, clock: Callable[[], float] = time.monotonic) -> None:
        self._downloads, self._missions, self._clock = downloads, missions, clock
        self._unclear = unclear  # called if Defender did not clearly find a file clean
        self._question: tuple[int, float] | None = None
        self._closing = threading.Event()
        self._guard = threading.Lock()
        self._stop: threading.Event | None = None

    def begin(self) -> None:
        """KYRON starts."""
        self._downloads.begin()

    def cancel(self) -> bool:
        """End the present check or run, from any thread; return whether there was one."""
        with self._guard:
            if self._stop is None:
                return False
            self._stop.set()
            return True

    def close(self) -> None:
        """KYRON stops."""
        self._closing.set()
        self._downloads.close()

    def drop_question(self) -> None:
        """Another part of EREN has taken the message, so it was no answer."""
        if self._question is not None:
            self._question = None
            self._downloads.forget()

    def answer(self, text: str) -> AppAnswer | None:
        """Answer ``text``, or return ``None`` if it has nothing to do with downloads."""
        question, self._question = self._question, None
        if question is not None and self._clock() - question[1] < QUESTION_SECONDS:
            reply = TO_EREN.sub("", " ".join(text.split())).strip(" .!?")
            if YES.fullmatch(reply):
                self._downloads.executor.agree(question[0])
                return self._run(ORGANISE, "Sort downloads", (("plan", question[0]),))
            if NO.fullmatch(reply):
                self._downloads.forget()
                return AppAnswer(ResultStatus.COMPLETED, DECLINED, "declined")
        if question is not None:
            self._downloads.forget()
        wish = understand(text)
        if wish is None:
            return None
        if wish == "start":
            return _no("start", CANNOT_START)
        if wish == "show":
            return self._show()
        if wish == "undo":
            return self._run(UNDO, "Undo sorting downloads", ()) if self._downloads.can_undo() else _no("nothing to undo", NOTHING_TO_UNDO)
        return self._propose()

    # -- the folder ----------------------------------------------------------------------------------------------------

    def _show(self) -> AppAnswer:
        listing = self._downloads.look()
        if not listing.there:
            return _no("no folder", NO_FOLDER)
        if not listing.files:
            return AppAnswer(ResultStatus.COMPLETED, EMPTY, "empty")
        lines = [f"{file.name} ({_size(file.size)}, {file.state})" for file in listing.files[:MOST_LISTED]]
        more = [f"and {len(listing.files) - MOST_LISTED} more"] if len(listing.files) > MOST_LISTED else []
        folders = [f"Folders, which I leave alone: {listing.folders}."] if listing.folders else []
        hint = ["Say \"organise my downloads\" to check and sort them."] if any(
            file.state == READY for file in listing.files) else []
        return AppAnswer(ResultStatus.COMPLETED, "\n".join(("In E:\\Downloads:", *lines, *more, *folders, *hint)), "show")

    def _propose(self) -> AppAnswer:
        with self._stoppable():
            proposal = self._downloads.propose()
        if proposal is None:
            return _no("no folder", NO_FOLDER)
        if proposal.threat:
            self._unclear()
        if proposal.stopped:
            return AppAnswer(ResultStatus.COMPLETED, CHECK_STOPPED, "stopped")
        stays = [f"{name}: {why}" for name, why in proposal.stays[:MOST_LISTED]]
        if len(proposal.stays) > MOST_LISTED:
            stays.append(f"and {len(proposal.stays) - MOST_LISTED} more")
        if stays:
            stays.insert(0, "These stay in E:\\Downloads:")
        if not proposal.moves:
            return AppAnswer(ResultStatus.COMPLETED, "\n".join((NOTHING_TO_DO, *stays)) if stays else EMPTY, "nothing to do")
        moves = [f"{name} -> {where}" for name, where in proposal.moves]
        more = [f"{proposal.more} more follow the next time; I do at most {MOST_FILES} at once."] if proposal.more else []
        self._question = (proposal.number, self._clock())
        return AppAnswer(ResultStatus.COMPLETED, "\n".join((
            "Defender found nothing in these files. I would move them into your E workspace:", *moves, *stays, *more,
            f"Shall I move {len(moves)} file{'s' if len(moves) != 1 else ''}? Please answer yes or no.")), "question: sort")

    def _run(self, what: str, goal: str, details: tuple[tuple[str, int], ...]) -> AppAnswer:
        """Hand one run over. The mission is saved to disk, so it holds a number and no name."""
        mission, stopped = self._mission(goal, Action(ENGINE, what, details))
        if mission is None and stopped is None:
            return AppAnswer(ResultStatus.ERROR, NO_MISSIONS, "no missions")
        done = mission.actions[0] if mission is not None else None
        if stopped and mission is not None and not done.message:
            return AppAnswer(ResultStatus.COMPLETED, STOPPED, "stopped")  # it never began
        if done is None or not done.message:
            return AppAnswer(ResultStatus.ERROR, STILL_WAITING, "still waiting")
        report = [f"{name}: {why}" for name, why in self._downloads.report]
        undo = ["Say \"undo that\" to move them back."] if what == ORGANISE and self._downloads.can_undo() else []
        status = {ActionOutcome.COMPLETED.value: ResultStatus.COMPLETED,
                  ActionOutcome.REFUSED.value: ResultStatus.UNSUPPORTED}.get(done.outcome or "", ResultStatus.ERROR)
        return AppAnswer(status, "\n".join((done.message, *report, *undo)), done.outcome or "unknown")

    # -- the parts ---------------------------------------------------------------------------------------------------------

    def _stoppable(self) -> _Stoppable:
        return _Stoppable(self)

    def _mission(self, goal: str, action: Action) -> tuple[MissionSnapshot | None, bool | None]:
        """Return the finished mission and whether the user has stopped it; ``None`` twice if there are no missions."""
        with self._stoppable() as stop:
            try:
                number = self._missions.submit(Plan(goal, (Step(goal, (action,)),)))
                return result_of(self._missions, number, stop, self._closing, self._clock, MISSION_SECONDS), stop.is_set()
            except MissionUnavailableError:
                return None, None


class _Stoppable:
    """While it lasts, ``DownloadControl.cancel`` ends the work."""

    def __init__(self, control: DownloadControl) -> None:
        self._control = control

    def __enter__(self) -> threading.Event:
        stop = self._control._downloads.executor.next_stop()
        with self._control._guard:
            self._control._stop = stop
        return stop

    def __exit__(self, *_: object) -> None:
        with self._control._guard:
            self._control._stop = None


def _size(size: float) -> str:
    if size < 1024:
        return f"{size:.0f} bytes"
    for unit in ("KB", "MB", "GB"):
        size /= 1024
        if size < 1024:
            break
    return f"{size:.1f} {unit}"


def _no(reason: str, message: str) -> AppAnswer:
    return AppAnswer(ResultStatus.UNSUPPORTED, message, reason)
