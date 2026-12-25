"""Shutdown and sleep in the conversation (Web M5-B5): name the open programs, ask, count down, hand one mission over.

A yes counts only as the very next message and within thirty seconds. Everything else drops the question. During the
countdown the Stop button ends it. Names of programs are only in the question. An application of the Microsoft Store has
no other name than the title of its window; of that, only the last part is shown, where the application puts its name.
"""

from __future__ import annotations

import re
import threading
import time
from collections.abc import Callable

from eren.conversation.power import understand
from eren.core.contracts import ResultStatus
from eren.core.web_apps import NO, TO_EREN, YES, AppAnswer
from eren.core.web_missions import result_of
from eren.engines.power import COUNTDOWN_SECONDS, ENGINE, SHUT_DOWN, SLEEP, SystemPower
from eren.engines.windows import OpenWindow, OpenWindows
from eren.execution.mission_manager import MissionManager, MissionUnavailableError
from eren.execution.registry import ActionOutcome
from eren.planning.plan import Action, Plan, Step

QUESTION_SECONDS = 30.0
MISSION_SECONDS = COUNTDOWN_SECONDS + 15.0
AWAKE_SECONDS = 5.0  # the clock goes on while the computer sleeps, so the answer may be there only now
MOST_NAMED = 10

_WORDS = {SHUT_DOWN: ("Shut the PC down", "shut down"), SLEEP: ("Put the PC to sleep", "go to sleep")}
OTHER = ("I can only shut the PC down now or put it to sleep now. Restart, hibernate, lock, log-off and a later time are not "
         "possible, so nothing was done.")
KYRON = "I cannot end KYRON from here. Press Ctrl+C in its black window. The PC stays on."
CANCEL = "No shutdown is being prepared by me. During my countdown, the Stop button cancels it."
DECLINED = "All right, the PC stays on."
NO_MISSIONS = "Missions are not available right now, so nothing was done."
STOPPED = "You stopped it. The PC stays on."
STILL_WAITING = "I have not heard yet what Windows did."


class PowerControl:
    """Answers requests to shut down or sleep. ``answer`` is called on EREN's request worker only."""

    def __init__(self, power: SystemPower, windows: OpenWindows, missions: MissionManager, *,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._power, self._windows, self._missions, self._clock = power, windows, missions, clock
        self._question: tuple[str, float] | None = None
        self._closing = threading.Event()
        self._guard = threading.Lock()
        self._stop: threading.Event | None = None  # of the countdown that runs now

    def watch_end(self, ends: Callable[[], None]) -> bool:
        """Call ``ends`` once when Windows ends; return whether that can be heard."""
        return self._power.watch_end(ends)

    def cancel(self) -> bool:
        """End the countdown at once, from any thread; return whether there was one."""
        with self._guard:
            if self._stop is None:
                return False
            self._stop.set()
            return True

    def close(self) -> None:
        """KYRON stops: no countdown goes on."""
        self._closing.set()
        self._power.close()

    def drop_question(self) -> None:
        """Another part of EREN has taken the message, so it was no answer."""
        self._question = None

    def answer(self, text: str) -> AppAnswer | None:
        """Answer ``text``, or return ``None`` if it has nothing to do with shutdown or sleep."""
        question, self._question = self._question, None
        if question is not None and self._clock() - question[1] < QUESTION_SECONDS:
            reply = TO_EREN.sub("", " ".join(text.split())).strip(" .!?")
            if NO.fullmatch(reply):
                return AppAnswer(ResultStatus.COMPLETED, DECLINED, "declined")
            if YES.fullmatch(reply):
                return self._mission(question[0])
        wish = understand(text)
        if wish in ("shut down", "sleep"):
            return self._ask(SHUT_DOWN if wish == "shut down" else SLEEP)
        refusal = {"other": OTHER, "kyron": KYRON, "cancel": CANCEL}.get(wish or "")
        return AppAnswer(ResultStatus.UNSUPPORTED, refusal, wish or "") if refusal else None

    def _ask(self, what: str) -> AppAnswer:
        text = f"{self._open_programs()}Shall the PC {_WORDS[what][1]} now? Please answer yes or no. After a yes I wait " \
               f"{COUNTDOWN_SECONDS:.0f} seconds, and the Stop button cancels it."
        self._question = (what, self._clock())
        return AppAnswer(ResultStatus.COMPLETED, text, "question")

    def _open_programs(self) -> str:
        names = sorted({_name(window) for window in self._windows.all()}, key=str.casefold)
        if not names:
            return ""
        more = f" and {len(names) - MOST_NAMED} more" if len(names) > MOST_NAMED else ""
        return (f"Open now: {', '.join(names[:MOST_NAMED])}{more}. I cannot see whether one of them has unsaved work, or is "
                "recording, rendering or downloading.\n")

    def _mission(self, what: str) -> AppAnswer:
        """Hand the action over that the user has just agreed to."""
        goal, stop = _WORDS[what][0], self._power.next_stop()
        with self._guard:
            self._stop = stop
        self._power.agree(what)
        try:
            number = self._missions.submit(Plan(goal, (Step(goal, (Action(ENGINE, what),)),)))
            mission = result_of(self._missions, number, stop, self._closing, self._clock, MISSION_SECONDS) or result_of(
                self._missions, number, stop, self._closing, self._clock, AWAKE_SECONDS)
        except MissionUnavailableError:
            return AppAnswer(ResultStatus.ERROR, NO_MISSIONS, "no missions")
        finally:
            self._power.agree("")
            with self._guard:
                self._stop = None
        done = mission.actions[0] if mission is not None else None
        if stop.is_set() and mission is not None and not done.message:
            return AppAnswer(ResultStatus.COMPLETED, STOPPED, "stopped")  # it never began
        if done is None or not done.message:
            return AppAnswer(ResultStatus.ERROR, STILL_WAITING, "still waiting")
        status = {ActionOutcome.COMPLETED.value: ResultStatus.COMPLETED,
                  ActionOutcome.REFUSED.value: ResultStatus.UNSUPPORTED}.get(done.outcome or "", ResultStatus.ERROR)
        return AppAnswer(status, done.message, done.outcome or "unknown")


def _name(window: OpenWindow) -> str:
    """Return the name of the program, and never a whole title."""
    if window.app or window.name != window.title:
        return window.name
    return re.split(r" [-\u2013\u2014] ", window.title)[-1].strip() or "another program"
