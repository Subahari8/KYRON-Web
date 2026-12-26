"""Downloads in the conversation (Web M5-E1): show them, check them, ask once, sort them, and undo it; or sort by itself
what arrives, if the user has turned that on (Web M5-E3, Owner decision DL-8).

EREN starts no download itself (Owner decision DL-5): it only takes care of what has arrived.

The question belongs to the next message and to two minutes. Names of files are only in EREN's answer.

Sorting by itself runs on the thread that watches the folder. It never works at the same time as a request of the user,
never while a question is open, and not in Gaming Mode. A request of the user interrupts it, and it goes on afterwards.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager

from eren.conversation.downloads import understand
from eren.core.contracts import ResultStatus
from eren.core.web_apps import NO, TO_EREN, YES, AppAnswer
from eren.core.web_missions import result_of
from eren.core.web_notifications import Notifications
from eren.engines.downloads import ENGINE, MOST_FILES, ORGANISE, READY, UNDO, Downloads, Identity
from eren.execution.mission_manager import MissionManager, MissionUnavailableError
from eren.execution.models import MissionSnapshot
from eren.execution.registry import ActionOutcome
from eren.planning.plan import Action, Plan, Step
from shared.storage.downloads import DownloadSettingStore

_LOGGER = logging.getLogger(__name__)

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
ON = ("From now on I sort finished downloads into your E workspace by myself, if Defender finds nothing in them. What I am not sure about "
      "stays in E:\\Downloads. You get a notification each time, and \"undo that\" moves the last ones back. In Gaming Mode I wait. For the files "
      "that are there already, say \"organise my downloads\".")
ON_ALREADY = "I sort downloads automatically already."
OFF = "I do not sort downloads automatically any more. I tell you when one is ready."
OFF_ALREADY = "I do not sort downloads automatically. Say \"sort downloads automatically\" to turn it on."
NOT_SAVED = "I could not save this setting, so nothing was changed."
NOTHING_SORTED = "I have not sorted anything since KYRON started, or it was moved back."
STILL_WAITING = "I have not heard yet how it ended. Please have a look at E:\\Downloads."


class DownloadControl:
    """Answers requests about downloads. ``answer`` is called on EREN's request worker only."""

    def __init__(self, downloads: Downloads, missions: MissionManager, *,
                 notes: Notifications | None = None, setting: DownloadSettingStore | None = None,
                 gaming: Callable[[], bool] = lambda: False, clock: Callable[[], float] = time.monotonic) -> None:
        """``notes`` keeps what the user could miss, ``setting`` whether to sort automatically, and ``gaming`` tells
        whether Gaming Mode is on."""
        self._downloads, self._missions, self._clock = downloads, missions, clock
        self._notes, self._setting, self._gaming = notes, setting, gaming
        self._automatic = False
        self._waiting: frozenset[Identity] = frozenset()  # new files that are to be sorted automatically
        self._at_work = threading.RLock()  # held by the request of the user, or by sorting automatically
        self._own_stop: threading.Event | None = None  # while sorting automatically
        self._interrupted = False  # that was ended by a request, so it goes on later
        self._question: tuple[int, float] | None = None
        self._closing = threading.Event()
        self._guard = threading.Lock()
        self._stop: threading.Event | None = None

    def begin(self, looked: Callable[[], None] = lambda: None) -> None:
        """KYRON starts. ``looked`` is called after every look at the folder, about every two seconds."""
        try:
            self._automatic, unusable = self._setting.load() if self._setting is not None else (False, False)
        except OSError as error:
            _LOGGER.error("The setting for downloads cannot be read (%s).", type(error).__name__)
            self._setting, unusable = None, True  # it is not overwritten
        if unusable and self._notes is not None:
            self._notes.download_setting_unusable()

        def after_a_look() -> None:
            self._sort_waiting()
            looked()
        self._downloads.begin(self._arrived, after_a_look)

    def cancel(self) -> bool:
        """End the present check or run, from any thread; return whether there was one."""
        with self._guard:
            if self._stop is None:
                return False
            self._stop.set()
            return True

    def stop_automatic(self) -> bool:
        """The user has said stop: end sorting by itself, from any thread; return whether it was going on. The files stay."""
        with self._guard:
            if self._own_stop is None:
                return False
            self._own_stop.set()
            return True

    def close(self) -> None:
        """KYRON stops."""
        self._closing.set()
        self._downloads.close()

    def drop_question(self) -> None:
        """Another part of EREN has taken the message, so it was no answer."""
        question, self._question = self._question, None
        if question is not None:
            self._downloads.forget(question[0])

    def answer(self, text: str) -> AppAnswer | None:
        """Answer ``text``, or return ``None`` if it has nothing to do with downloads."""
        if self._question is None and understand(text) not in ("organise", "undo"):
            return self._answer(text)
        with self._first():
            return self._answer(text)

    def _answer(self, text: str) -> AppAnswer | None:
        question, self._question = self._question, None
        if question is not None and self._clock() - question[1] < QUESTION_SECONDS:
            reply = TO_EREN.sub("", " ".join(text.split())).strip(" .!?")
            if YES.fullmatch(reply):
                self._downloads.executor.agree(question[0])
                return self._run(ORGANISE, "Sort downloads", (("plan", question[0]),))
            if NO.fullmatch(reply):
                self._downloads.forget(question[0])
                return AppAnswer(ResultStatus.COMPLETED, DECLINED, "declined")
        if question is not None:
            self._downloads.forget(question[0])
        wish = understand(text)
        if wish is None:
            return None
        if wish == "start":
            return _no("start", CANNOT_START)
        if wish == "show":
            return self._show()
        if wish in ("automatic on", "automatic off"):
            return self._set_automatic(wish == "automatic on")
        if wish == "automatic":
            return AppAnswer(ResultStatus.COMPLETED, ON_ALREADY if self._automatic else OFF_ALREADY, wish)
        if wish == "sorted":
            return self._sorted()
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
        if proposal.threat and self._notes is not None:
            self._notes.download_unclear()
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

    def _sorted(self) -> AppAnswer:
        last = self._downloads.last()
        if not last:
            return AppAnswer(ResultStatus.COMPLETED, NOTHING_SORTED, "sorted")
        lines = [f"{name} -> {category}" for name, category in last]
        return AppAnswer(ResultStatus.COMPLETED, "\n".join((
            "The last files that I sorted into your E workspace:", *lines, "Say \"undo that\" to move them back.")), "sorted")

    # -- sorting by itself ------------------------------------------------------------------------------------------------

    def _set_automatic(self, on: bool) -> AppAnswer:
        reason = "automatic on" if on else "automatic off"
        if on == self._automatic:
            return AppAnswer(ResultStatus.COMPLETED, ON_ALREADY if on else OFF_ALREADY, reason)
        if self._setting is None:
            return AppAnswer(ResultStatus.ERROR, NOT_SAVED, "not saved")
        try:
            self._setting.save(on)
        except OSError as error:
            _LOGGER.error("The setting for downloads cannot be saved (%s).", type(error).__name__)
            return AppAnswer(ResultStatus.ERROR, NOT_SAVED, "not saved")
        with self._guard:
            self._automatic = on
            waiting, self._waiting = self._waiting, frozenset()
        if not on:
            self.stop_automatic()
        stay = f" {len(waiting)} new download{'s stay' if len(waiting) > 1 else ' stays'} in E:\\Downloads." if waiting else ""
        return AppAnswer(ResultStatus.COMPLETED, ON if on else OFF + stay, reason)

    def _arrived(self, new: frozenset[Identity]) -> bool:
        """Take care of files that have just finished, if that is wanted. On the watcher's thread, as the next one."""
        with self._guard:
            if self._automatic:
                self._waiting |= new
            return self._automatic

    def _sort_waiting(self) -> None:
        """Sort what has arrived, unless the user needs something else now; then after a later look."""
        if not self._waiting or self._gaming() or self._closing.is_set() or not self._at_work.acquire(blocking=False):
            return
        try:
            if self._question is not None and self._clock() - self._question[1] < QUESTION_SECONDS:
                return
            ready, there = self._downloads.still(self._waiting)
            now = frozenset(sorted(ready)[:MOST_FILES])
            with self._guard:
                self._waiting &= there
                if not now or not self._automatic:
                    return
                self._own_stop, self._interrupted = self._downloads.executor.next_stop(), False
            try:
                again = self._sort(now, self._own_stop)
            finally:
                with self._guard:
                    self._own_stop = None
            if not again:
                with self._guard:
                    self._waiting -= now  # each is tried once
        finally:
            self._at_work.release()

    def _sort(self, files: frozenset[Identity], stop: threading.Event) -> bool:
        """Check and move ``files`` without a question; return whether a request has interrupted it."""
        proposal = self._downloads.propose(files)
        if proposal is not None and proposal.threat and self._notes is not None:
            self._notes.download_unclear()
        if proposal is not None and proposal.moves and not proposal.stopped:
            self._downloads.executor.agree(proposal.number)
            try:
                number = self._missions.submit(Plan("Sort downloads automatically", (
                    Step("Sort downloads", (Action(ENGINE, ORGANISE, (("plan", proposal.number),)),)),)))
                result_of(self._missions, number, stop, self._closing, self._clock, MISSION_SECONDS)
            except MissionUnavailableError:
                self._downloads.forget(proposal.number)
        if self._closing.is_set():
            return False
        moved, stopped = self._downloads.moved, stop.is_set()
        if self._notes is not None:
            quiet = stopped or (proposal is not None and proposal.threat)  # the user knows it, or was just told
            self._notes.downloads_sorted(moved, 0 if quiet else len(files) - moved)
        return stopped and self._interrupted

    @contextmanager
    def _first(self) -> Iterator[None]:
        """A request of the user goes first: interrupt sorting by itself and keep it away meanwhile."""
        with self._guard:
            if self._own_stop is not None:
                self._interrupted = True
                self._own_stop.set()
        with self._at_work:
            yield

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
