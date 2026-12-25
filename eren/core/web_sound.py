"""Volume and mute in the conversation (Web M5-B4): understand, hand one mission over, and say what was read back.

There are no questions here: a number that the user names is set, "louder" and "quieter" are one small step, and what is
not possible changes nothing. The name of the device is only in EREN's answer.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

from eren.conversation.sound import STEP, SoundWish, understand
from eren.core.contracts import ResultStatus
from eren.core.web_apps import AppAnswer
from eren.core.web_missions import result_of
from eren.engines.sound import CHANGE_VOLUME, ENGINE, MUTE, SET_VOLUME, UNMUTE, SystemSound
from eren.execution.mission_manager import MissionManager, MissionUnavailableError
from eren.execution.registry import ActionOutcome
from eren.planning.plan import Action, Plan, Step

MISSION_SECONDS = 15.0  # longer than any action takes

BAD_VOLUME = "The volume can only be a whole number from 0 to 100, so nothing was changed. Say for example: set volume to 40."
BAD_STEP = ("I can change the volume only by a whole number from 1 to 100, so nothing was changed. Say for example: decrease "
            "volume by 5.")
ONE_ONLY = ("I can only change the sound of the whole system, not of one program, tab or other device. Nothing was changed. "
            "You can do that in Windows' volume mixer.")
NO_MISSIONS = "Missions are not available right now, so nothing was changed."
STILL_WAITING = "I have not heard yet what happened to the sound. Please ask me for the volume."
_REFUSALS = {"bad volume": BAD_VOLUME, "bad step": BAD_STEP, "one": ONE_ONLY}


class SoundControl:
    """Answers requests about the system sound. ``answer`` is called on EREN's request worker only."""

    def __init__(self, sound: SystemSound, missions: MissionManager, *,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._sound, self._missions, self._clock = sound, missions, clock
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
        self._sound.close()

    def answer(self, text: str) -> AppAnswer | None:
        """Answer ``text``, or return ``None`` if it has nothing to do with the system sound."""
        wish = understand(text)
        if wish is None:
            return None
        if wish.what in _REFUSALS:
            return AppAnswer(ResultStatus.UNSUPPORTED, _REFUSALS[wish.what], wish.what)
        if wish.what == "read":
            view = self._sound.read()
            if view.problem:
                return AppAnswer(ResultStatus.UNSUPPORTED, view.problem, "cannot be read")
            return AppAnswer(ResultStatus.COMPLETED, _with_device(view.text, view.device), "read")
        return self._mission(*_action(wish))

    def _mission(self, goal: str, action: Action) -> AppAnswer:
        """Hand one action over and answer with what its executor has read."""
        stop = self._sound.next_stop()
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
        if done is None or not done.message:
            return AppAnswer(ResultStatus.ERROR, STILL_WAITING, "still waiting")
        status = {ActionOutcome.COMPLETED.value: ResultStatus.COMPLETED,
                  ActionOutcome.REFUSED.value: ResultStatus.UNSUPPORTED}.get(done.outcome or "", ResultStatus.ERROR)
        return AppAnswer(status, _with_device(done.message, self._sound.last_device()), done.outcome or "unknown")


def _action(wish: SoundWish) -> tuple[str, Action]:
    if wish.what == "set":
        return f"Set the volume to {wish.percent}%", Action(ENGINE, SET_VOLUME, (("percent", wish.percent),))
    if wish.what == "change":
        goal = f"{'Increase' if wish.percent > 0 else 'Decrease'} the volume by {abs(wish.percent)}"
        return goal, Action(ENGINE, CHANGE_VOLUME, (("percent", wish.percent),))
    return ("Mute the system", Action(ENGINE, MUTE)) if wish.what == "mute" else (
        "Unmute the system", Action(ENGINE, UNMUTE))


def _with_device(text: str, device: str) -> str:
    return f"{text} Device: {device}." if device else text


__all__ = ["BAD_STEP", "BAD_VOLUME", "ONE_ONLY", "STEP", "SoundControl"]
