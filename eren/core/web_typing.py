"""Type into Notepad and scroll it in the conversation (Web M5-B2): understand, hand one mission over, say what was seen.

There are no questions here. The text of the user is kept in memory for one action only; the mission says "type a text",
and neither the text nor what a note contains is logged or answered.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

from eren.conversation.typing import understand
from eren.core.contracts import ResultStatus
from eren.core.web_apps import AppAnswer
from eren.core.web_missions import result_of
from eren.engines.typing import ENGINE, OFF, SCROLL, TYPE_TEXT, SystemTyping
from eren.execution.mission_manager import MissionManager, MissionUnavailableError
from eren.execution.registry import ActionOutcome
from eren.planning.plan import Action, Plan, Step

MISSION_SECONDS = 50.0  # longer than any action takes, also if Notepad must be opened first

QUOTES = ("I type only your exact words. Please put them in quotation marks, for example: write \"hello world\" in Notepad. "
          "Nothing was typed.")
ELSEWHERE = "I can type and scroll only in Notepad so far, so nothing was done."
WHERE = "Please say where: I can type and scroll only in Notepad. For example: type hello in Notepad, or scroll down in Notepad."
NEVER_TYPED = "I never type passwords, passcodes or PINs, so nothing was typed. Please type it yourself."
CONTROL = "I cannot press keys, click or open menus. I can type your words into a new Notepad tab and scroll Notepad."
NOT_TYPEABLE = "That text is too long, or has signs that cannot be typed, so nothing was typed."
NO_MISSIONS = "Missions are not available right now, so nothing was done."
STOPPED = "You stopped me before anything was done in Notepad."
STILL_WAITING = "I have not heard yet what happened in Notepad. Please have a look."
_REFUSALS = {"quotes": QUOTES, "elsewhere": ELSEWHERE, "where": WHERE, "secret": NEVER_TYPED, "control": CONTROL}


class TypingControl:
    """Answers requests to type or scroll. ``answer`` is called on EREN's request worker only."""

    def __init__(self, typing: SystemTyping, missions: MissionManager, *,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._typing, self._missions, self._clock = typing, missions, clock
        self._closing = threading.Event()
        self._guard = threading.Lock()
        self._stop: threading.Event | None = None  # of the action that is being done now

    def cancel(self) -> bool:
        """End the present action at once, from any thread; return whether there was one."""
        with self._guard:
            if self._stop is None:
                return False
            self._stop.set()
            return True

    def close(self) -> None:
        """KYRON stops: wait for nothing any more."""
        self._closing.set()
        self._typing.close()

    def answer(self, text: str) -> AppAnswer | None:
        """Answer ``text``, or return ``None`` if it is no request to type or scroll."""
        wish = understand(text)
        if wish is None:
            return None
        if wish.what in _REFUSALS:
            return AppAnswer(ResultStatus.UNSUPPORTED, _REFUSALS[wish.what], wish.what)
        if not self._typing.is_allowed():
            return AppAnswer(ResultStatus.UNSUPPORTED, OFF, "off")
        if wish.what == "scroll":
            return self._mission("Scroll in Notepad", Action(ENGINE, SCROLL, (("pages", wish.pages),)))
        key = self._typing.keep(wish.text)
        if not key:
            return AppAnswer(ResultStatus.UNSUPPORTED, NOT_TYPEABLE, "not typeable")
        try:
            return self._mission("Type a text into Notepad", Action(ENGINE, TYPE_TEXT, (("text", key),)))
        finally:
            self._typing.forget()

    def _mission(self, goal: str, action: Action) -> AppAnswer:
        """Hand one action over and answer with what its executor has seen."""
        stop = self._typing.next_stop()
        with self._guard:
            self._stop = stop
        try:
            number = self._missions.submit(Plan(goal, (Step(goal, (action,)),)))
            mission = result_of(self._missions, number, stop, self._closing, self._clock, MISSION_SECONDS)
        except MissionUnavailableError:
            return AppAnswer(ResultStatus.ERROR, NO_MISSIONS, "no missions")
        finally:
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
