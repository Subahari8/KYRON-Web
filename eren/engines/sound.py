"""Volume and mute for EREN: the executor, and what the core may know (Web M5-B4).

**Approved exception.** The older plan for KYRON Desktop places volume control in V2 (ADR-011 Addendum C). On 2026-12-25
the Owner approved reading and changing the volume and the mute state for KYRON Web V1. Nothing else of V2 is meant.

The third and last engine file that uses ``integrations.windows``. Texts of a mission hold the action, its number and
the state; the name of the device is private, stays in memory and goes into EREN's answer only.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass

from eren.execution.registry import (
    ActionOutcome,
    ActionResult,
    ExecutorMetadata,
    PartialChanges,
    completed,
    refused,
)
from eren.learning.operations import Operation, Step
from eren.planning.plan import Action
from integrations.windows.sound import Did, Heard, Sound, State

_LOGGER = logging.getLogger(__name__)

ENGINE = "SOUND"
SET_VOLUME, CHANGE_VOLUME, MUTE, UNMUTE = "SET_VOLUME", "CHANGE_VOLUME", "MUTE", "UNMUTE"

UNCONFIRMED, REFUSED = "unconfirmed", "refused"  # fixed names of problems, for EREN's memory
_ACTS = {SET_VOLUME: "volume", CHANGE_VOLUME: "volume", MUTE: "mute state", UNMUTE: "mute state"}
NO_DEVICE = "Windows reports no playback device now, so nothing was changed."
LOST = "The playback device disappeared or changed in the middle, so I cannot say what you hear now. Please ask me again."


@dataclass(frozen=True)
class SoundView:
    """The present state for the core, or why there is none (``problem``)."""

    text: str = ""
    device: str = ""  # private: for the answer only
    problem: str = ""


class SoundExecutor:
    """Changes the volume or the mute state, on the mission worker."""

    def __init__(self, sound: Sound, heard: Callable[[Heard], None]) -> None:
        self._sound, self._heard = sound, heard
        self._stop = threading.Event()
        self._closing = threading.Event()

    @property
    def metadata(self) -> ExecutorMetadata:
        return ExecutorMetadata(engine=ENGINE, name="System sound", contract_version="1", action_timeout=5.0)

    @property
    def capabilities(self) -> frozenset[str]:
        return frozenset({SET_VOLUME, CHANGE_VOLUME, MUTE, UNMUTE})

    def next_stop(self) -> threading.Event:
        """Return the sign that ends the next action; each has its own."""
        self._stop = threading.Event()
        return self._stop

    def close(self) -> None:
        """KYRON stops: change nothing any more."""
        self._closing.set()

    def execute(self, action: Action) -> ActionResult:
        """Do one action. Its number is checked here again, whatever led to the mission."""
        stop = self._stop
        number = dict(action.details).get("percent")

        def stopped() -> bool:
            return stop.is_set() or self._closing.is_set()
        try:
            if action.action == SET_VOLUME:
                heard = self._sound.set_volume(number, stopped)  # type: ignore[arg-type]
            elif action.action == CHANGE_VOLUME:
                heard = self._sound.change_volume(number, stopped)  # type: ignore[arg-type]
            elif action.action in (MUTE, UNMUTE) and not action.details:
                heard = self._sound.set_muted(action.action == MUTE, stopped)
            else:
                return refused("That is no action for the system sound, so nothing was changed.")
        except ValueError:
            return refused("That number is not possible, so nothing was changed.")
        self._heard(heard)
        _LOGGER.info("Sound action %s: %s.", action.action, heard.did.value)
        return told(action.action, heard)

    def operation(self, action: Action) -> Operation | None:
        """Describe ``action``, so that EREN can learn from it. "Louder by 10" is never repeated: it could happen twice."""
        if action.action not in _ACTS:
            return None
        again = Step("once more", "set the same value once more", lambda _: self.execute(action), lasting=False)
        what = _ACTS[action.action]
        return Operation("", "", "Sound", {UNCONFIRMED: f"The {what} reads differently after it was set", REFUSED: f"Windows refuses to change the {what}"},
                         {} if action.action == CHANGE_VOLUME else {UNCONFIRMED: (again,)})

    def shutdown(self) -> None:
        """Nothing to stop."""


def told(what: str, heard: Heard) -> ActionResult:
    """Say what was read, without the name of the device."""
    state = f" {describe(heard.state)}" if heard.state is not None else ""
    if heard.did is Did.DONE:
        return completed(state.strip())
    if heard.did is Did.ALREADY:
        return completed(f"That was so already.{state}")
    if heard.did is Did.UNCONFIRMED:
        return ActionResult(ActionOutcome.FAILED, f"Windows took the request, but I read something else afterwards.{state}",
                            PartialChanges.UNKNOWN, problem=UNCONFIRMED)
    if heard.did is Did.LOST:
        return ActionResult(ActionOutcome.OUTCOME_UNKNOWN, LOST, PartialChanges.UNKNOWN)
    if heard.did is Did.STOPPED:
        return refused(f"You stopped me first, so nothing was changed.{state}")
    if heard.did is Did.NO_DEVICE:
        return refused(NO_DEVICE)
    return ActionResult(ActionOutcome.FAILED, "Windows refused the request and gave an error. Please look at the volume "
                        "control in the taskbar.", PartialChanges.UNKNOWN, problem=REFUSED)


def describe(state: State) -> str:
    """Return volume and mute as the two different things that they are."""
    if state.muted:
        return f"Volume is {state.volume}%. The system is muted, so you hear nothing."
    if state.volume == 0:
        return "Volume is 0%. The system is not muted, but you hear nothing."
    return f"Volume is {state.volume}%. The system is not muted."


class SystemSound:
    """The system sound for the core. It hands out nothing of the integrations."""

    def __init__(self, sound: Sound | None = None) -> None:
        """Nothing is read yet. A test hands over ``sound``."""
        self._sound = sound if sound is not None else Sound()
        self._device = ""  # of the last action, in memory only
        self._executor = SoundExecutor(self._sound, self._remember)

    @property
    def executor(self) -> SoundExecutor:
        """For the registry of the Mission Manager."""
        return self._executor

    def close(self) -> None:
        """KYRON stops."""
        self._executor.close()
        self._device = ""

    def next_stop(self) -> threading.Event:
        """Return the sign with which the user ends the next action."""
        self._device = ""
        return self._executor.next_stop()

    def last_device(self) -> str:
        """Return the name of the device that the last action used, for the answer only."""
        return self._device

    def read(self) -> SoundView:
        """Return the present volume and mute state."""
        heard = self._sound.read()
        if heard.state is not None:
            return SoundView(describe(heard.state), _name(heard.state))
        return SoundView(problem={Did.NO_DEVICE: "Windows reports no playback device now.", Did.LOST: LOST}.get(
            heard.did, "Windows gave an error, so I cannot read the volume now."))

    def _remember(self, heard: Heard) -> None:
        self._device = _name(heard.state) if heard.state is not None else ""


def _name(state: State) -> str:
    return " ".join("".join(sign if sign.isprintable() else " " for sign in state.device).split())
