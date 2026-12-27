"""The Knowledge Galaxy for the page (Web K1): look into a place, open something there, and make the missing folders.

Opening follows exactly the rules of ``eren.engines.files``, also with a clear yes to the program where that is needed. Called on
the threads of the page's server; what is opened or made goes through the Mission Manager like everything else.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import asdict

from eren.core.web_missions import result_of
from eren.engines.files import ENGINE as FILES
from eren.engines.files import OPEN_FILE, OPEN_FOLDER, SystemFiles
from eren.engines.knowledge import ENGINE, MAKE_FOLDERS, SystemKnowledge
from eren.execution.mission_manager import MissionManager, MissionUnavailableError
from eren.planning.plan import Action, Plan, Step

MISSION_SECONDS = 40.0
GONE = "This is not there any more, or it has changed. Please open the folder again."
NEVER = "EREN never opens this kind of file. You can open its folder."
NO_PROGRAM = "Windows has no program for this kind of file. You can open its folder."
NOT_NOW = "This is not possible now, because KYRON is starting or stopping."
STILL = "This takes longer than usual. Please look at Mission Center."
NOTHING: dict[str, object] = {"names": [], "key": 0, "lines": [], "total": 0, "unreadable": False, "incomplete": False}


class KnowledgeControl:
    """What the page may ask about the galaxy. Safe to use from several threads."""

    def __init__(self, knowledge: SystemKnowledge, files: SystemFiles, missions: MissionManager, *,
                 clock: Callable[[], float] = time.monotonic, words_of: Callable[[int], tuple[str, str]] = lambda key: ("", "")) -> None:
        """``words_of``: the user's and the model's words about a file."""
        self._words_of = words_of
        self._knowledge, self._files, self._missions, self._clock = knowledge, files, missions, clock
        self._closing = threading.Event()
        self._one = threading.Lock()  # one thing is opened or made at a time

    def close(self) -> None:
        """KYRON stops."""
        self._closing.set()
        self._knowledge.close()

    def counts(self) -> dict[str, int]:
        """Return how many files every star holds."""
        return self._knowledge.counts()

    def look(self, place: str = "", key: int = 0) -> dict[str, object]:
        """Return what a place or a shown folder holds; without ``names`` if it is not there."""
        look = self._knowledge.look(place, key)
        if look is None:
            return dict(NOTHING)
        told = {**asdict(look), "incomplete": self._knowledge.incomplete()}
        for line in told["lines"]:
            line["own"], line["words"] = ("", "") if line["folder"] else self._words_of(line["key"])
        return told

    def about(self, key: int) -> dict[str, object] | None:
        """Return what is known of a file that was shown, with its folders in ``names``, or ``None`` if it is not there any more."""
        known = self._knowledge.about(key)
        if known is None:
            return None
        own, words = self._words_of(key)
        return {**asdict(known[0]), "own": own, "words": words, "names": known[1]}

    def picture(self, key: int) -> bytes:
        """Return a small picture of a file, or nothing."""
        return self._knowledge.picture(key)

    def open(self, key: int, agreed: bool) -> dict[str, object]:
        """Open the file or folder ``key``. Returns what to tell, and in ``ask`` the program that needs a yes first."""
        found = self._files.behind(key)
        verdict = self._files.may_open(key)
        if found is None or verdict.what == "gone":
            return _told(GONE)
        if verdict.what in ("never", "no program"):
            return _told(NEVER if verdict.what == "never" else NO_PROGRAM)
        if verdict.what == "ask":
            if not agreed:
                return {"told": "", "ask": verdict.program}
            self._files.agree(key, verdict.program)
        is_folder = found.record.is_directory
        goal, what = ("Open a folder", OPEN_FOLDER) if is_folder else ("Open a file", OPEN_FILE)
        return _told(self._mission(goal, Action(FILES, what, (("item", key),)), before=self._files.next_stop))

    def make_folders(self) -> dict[str, object]:
        """The Owner has said yes: make the folders of the galaxy that are missing."""
        return _told(self._mission("Make the folders of the galaxy", Action(ENGINE, MAKE_FOLDERS), before=self._knowledge.agree))

    def _mission(self, goal: str, action: Action, before: Callable[[], object]) -> str:
        with self._one:
            if self._closing.is_set():
                return NOT_NOW
            before()
            try:
                number = self._missions.submit(Plan(goal, (Step(goal, (action,)),)))
            except MissionUnavailableError:
                return NOT_NOW
            mission = result_of(self._missions, number, threading.Event(), self._closing, self._clock, MISSION_SECONDS)
        done = mission.actions[0] if mission is not None else None
        return done.message if done is not None and done.message else STILL


def _told(text: str) -> dict[str, object]:
    return {"told": text, "ask": ""}
