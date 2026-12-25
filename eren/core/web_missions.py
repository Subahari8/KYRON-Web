"""Hand one action to the Mission Manager and wait for what its executor has seen (moved here from M5-A for M5-B1)."""

from __future__ import annotations

import threading
from collections.abc import Callable

from eren.execution.mission_manager import MissionManager
from eren.execution.models import MissionSnapshot

LOOK_SECONDS = 0.05
CANCEL_SECONDS = 0.5  # for the executor to say how far it was, after the user has stopped it


def result_of(missions: MissionManager, number: str, stop: threading.Event, closing: threading.Event,
              clock: Callable[[], float], seconds: float) -> MissionSnapshot | None:
    """Wait for the end of the mission ``number``, but only a moment once the user has stopped it (``stop``)."""
    end, stopped = clock() + seconds, False
    while clock() < end:
        for mission in missions.view().history:
            if mission.id == number:
                return mission
        if stop.is_set() and not stopped:
            stopped, end = True, clock() + CANCEL_SECONDS
            missions.cancel(number)  # if it has not begun, it never does
        if closing.wait(LOOK_SECONDS):
            return None
    return None
