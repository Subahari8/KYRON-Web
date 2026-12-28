"""EREN knows where the user is in KYRON, and can go somewhere else (Web EH-1).

The page tells the workspace, the tab, the open folder of the Knowledge Galaxy and the chosen file, only as fixed words and as numbers that KYRON
has given out itself, never as a name or a path. When EREN goes somewhere, the page follows. Names are in the answer only, and in no log.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from eren.conversation import knowledge
from eren.conversation.home import MISSIONS, PLACES, STARS, TABS, PlaceWish, place_wish
from eren.core.contracts import ResultStatus
from eren.core.web_apps import NO, TO_EREN, YES, AppAnswer
from eren.core.web_choices import Menu, Option
from eren.core.web_knowledge import KnowledgeControl
from eren.files.knowledge import INSIDE

QUESTION_SECONDS = 120.0
FOR = {
    "home": "Home is where I tell you what is unfinished, and where we make plans.",
    "create": "Create is for making videos and pictures. Its panels are not connected yet, but I can show your recent videos and images and turn on Editing Mode.",
    "develop": "Develop is where I write programs and change them, and where you can run them.",
    "record": "Record is for recording your screen with OBS, with marks and with your newest recordings.",
    "learn": "Learn holds the Knowledge Galaxy with your references, and what I have learned.",
    "projects": "Projects holds your projects, each with its plan, programs, files and history.",
    "system": "System shows how this computer and KYRON are doing, your storage, startup apps and network, and which applications I may open.",
}
FOR_SHORT = {"home": "What is unfinished, and plans", "create": "Videos and pictures", "develop": "Programs", "record": "Recording with OBS", "learn": "References, notes and flashcards",
             "projects": "Your projects", "system": "This computer and KYRON"}
WHERE_TO = "Where do you want to go?"
TAB_FOR = {"notes": "Here are your notes and collections. Tell me \"write this down: ...\", and I keep it.", "cards": "Here are your own flashcards. Say \"quiz me\", and I ask you.", "flashcards": "Here is what I have learned from our work."}
NOW_IN = "We are in {name} now."
ALREADY = "We are in {name} already."
MISSIONS_OPEN = "Mission Center is open."
NOTHING_CHOSEN = "Nothing is chosen here. Please open a folder in the Knowledge Galaxy, or choose a file."
ASK_PROGRAM = "Shall I open it with {program}? Please answer yes or no."
NOT_OPENED = "All right, I open nothing."
GONE = "This is not there any more, or it has changed. Please open the folder again."


@dataclass(frozen=True)
class At:
    """Where the page is: ``folder`` is a fixed place or a number, ``item`` the number of a file, or of the open note in the tab with the notes, or 0."""

    place: str = "home"
    tab: str = "galaxy"
    folder: str = ""
    item: int = 0


class PlaceControl:
    """Where the user is. ``answer`` is called on EREN's request worker, everything else on any thread."""

    def __init__(self, knowledge: KnowledgeControl, show_star: Callable[[str], None], *, clock: Callable[[], float] = time.monotonic) -> None:
        """``show_star`` lets the page open a star of the galaxy."""
        self._knowledge, self._show_star, self._clock = knowledge, show_star, clock
        self._guard = threading.Lock()
        self._at = At()
        self._question: tuple[int, float] | None = None  # the file that waits for a yes to its program
        self.wanted = (0, "")  # a number that changes, and where the page shall go
        self.in_notes: Callable[[], AppAnswer | None] = lambda: None  # which note is open
        self.in_develop: Callable[[], AppAnswer | None] = lambda: None  # what is open there
        self.changed: Callable[[], None] = lambda: None

    @property
    def at(self) -> At:
        """Where the page is now."""
        return self._at

    def told(self, content: str) -> None:
        """The page tells where it is. Raises ``ValueError`` if this is no such place."""
        data = json.loads(content)
        if not isinstance(data, dict) or set(data) != {"place", "tab", "folder", "item"}:
            raise ValueError("not a place")
        at = At(**data)
        if not all(isinstance(one, str) for one in (at.place, at.tab, at.folder)) or type(at.item) is not int:
            raise ValueError("not a place")
        known = at.folder in ("", *INSIDE, *STARS) or (at.folder.isascii() and at.folder.isdigit() and len(at.folder) < 16)
        if at.place not in PLACES or at.tab not in TABS or not known or at.item < 0:
            raise ValueError("not a place")
        self._at = at

    def go(self, to: str) -> None:
        """Let the page go to a workspace, to ``learn/notes``, ``projects/files`` or Mission Center, or show a file by its number: ``develop/123``."""
        place, tab = (to + "/").split("/")[:2]
        with self._guard:
            self.wanted = (self.wanted[0] + 1, to)
        if place in PLACES:
            self._at = At(place, tab if tab in TABS else (self._at.tab if self._at.place == place else "galaxy"))
        self.changed()

    def drop_question(self) -> None:
        """Another part of EREN has taken the message."""
        self._question = None

    def options(self) -> tuple[Option, ...]:
        """Offer the other workspaces."""
        return (Option("Another workspace", hint=f"We are in {PLACES[self._at.place]}", part="place", do=self._which),)

    def _which(self) -> AppAnswer:
        ways = tuple(Option(name, f"go to {name.casefold()}", FOR_SHORT[place]) for place, name in PLACES.items() if place != self._at.place)
        return AppAnswer(ResultStatus.COMPLETED, WHERE_TO, "options: place", Menu(WHERE_TO, ways, part="place"))

    def answer(self, text: str) -> AppAnswer | None:
        """Answer ``text``, or return ``None`` if it is about no place."""
        question, self._question = self._question, None
        if question is not None and self._clock() - question[1] < QUESTION_SECONDS:
            short = TO_EREN.sub("", " ".join(text.split())).strip(" .!?")
            if NO.fullmatch(short):
                return _said(NOT_OPENED, "declined")
            if YES.fullmatch(short):
                return _said(str(self._knowledge.open(question[0], True)["told"]), "opened")
        wish = place_wish(text)
        if wish is None or wish.what == "star" and knowledge.understand(text) is not None:  # "show my references" lists them, too
            return None
        if wish.what == "go":
            return self._go(wish.to)
        if wish.what == "star":
            return self._star(wish)
        if wish.what == "where":
            return _said(self._where(), "where")
        return self._open(wish) if wish.what == "open" else self._about()

    # -- the parts ---------------------------------------------------------------------------------------------------

    def _go(self, to: str) -> AppAnswer:
        if to == MISSIONS:
            self.go(to)
            return _said(MISSIONS_OPEN, "go")
        place, _, tab = to.partition("/")
        already = self._at.place == place and (not tab or self._at.tab == tab)
        self.go(to)  # also if we are there: another page may be somewhere else
        return _said((ALREADY if already else NOW_IN).format(name=TABS[tab] if tab else PLACES[place]), "go")

    def _star(self, wish: PlaceWish) -> AppAnswer | None:
        if not wish.named and (self._at.place, self._at.tab) != ("learn", "galaxy"):
            return None
        self._at = At("learn", "galaxy", f"References/{wish.to}" if f"References/{wish.to}" in INSIDE else wish.to)
        self._show_star(wish.to)
        return _said(f"Here is {wish.to} in the Knowledge Galaxy.", "star")

    def _look(self) -> dict[str, object]:
        """Return what the open folder holds; without ``names`` if none is open or it is no real one."""
        folder = self._at.folder
        return self._knowledge.look(*(("", int(folder)) if folder.isdigit() else (folder, 0))) if folder and (folder.isdigit() or folder in INSIDE) else {"names": ()}

    def _where(self) -> str:
        at = self._at
        if at.place != "learn":
            return f"We are in {PLACES[at.place]}. {FOR[at.place]}"
        if at.tab != "galaxy":
            return f"We are in Learn, at {TABS[at.tab]}. {TAB_FOR[at.tab]}"
        look = self._look()
        names = look["names"] or ([at.folder] if at.folder in STARS else [])
        return f"We are in Learn, in the Knowledge Galaxy. The folder {_way(names)} is open." if names else f"We are in Learn, in the Knowledge Galaxy. {FOR['learn']}"

    def _open(self, wish: PlaceWish) -> AppAnswer | None:
        at = self._at
        if at.place != "learn" or at.tab != "galaxy" or not wish.named and not at.item:
            return None  # "open it" can belong to a search or a talk
        key = at.item or self._look().get("key", 0)
        if not isinstance(key, int) or not key:
            return AppAnswer(ResultStatus.UNSUPPORTED, NOTHING_CHOSEN, "nothing chosen")
        done = self._knowledge.open(key, False)
        if not done["ask"]:
            return _said(str(done["told"]), "opened")
        self._question = (key, self._clock())
        return _said(ASK_PROGRAM.format(program=done["ask"]), "question: program")

    def _about(self) -> AppAnswer | None:
        at = self._at
        if at.place == "home":
            return None  # then it belongs to the conversation
        if at.place == "develop":
            return self.in_develop() or _said(FOR["develop"], "about")
        if at.place != "learn":
            return _said(FOR[at.place], "about")
        if at.tab != "galaxy":
            return (self.in_notes() if at.tab == "notes" else None) or _said(TAB_FOR[at.tab], "about")
        if at.item:
            file = self._knowledge.about(at.item)
            return _said(_file(file, file["names"]), "about a file") if file is not None else AppAnswer(ResultStatus.UNSUPPORTED, GONE, "gone")
        look = self._look()
        names, lines = look["names"], look.get("lines", ())
        if not names:
            return _said(f"This is {at.folder}. It is not connected yet." if at.folder in STARS and at.folder not in INSIDE else FOR["learn"], "about")
        folders = sum(bool(one["folder"]) for one in lines) if isinstance(lines, (list, tuple)) else 0
        total = look["total"] if isinstance(look["total"], int) else 0
        holds = " and ".join(part for part in (_amount(folders, "folder"), _amount(total - folders, "file")) if part)
        return _said(f"This is the folder {_way(names)}. " + (f"It holds {holds}." if holds else "It is empty."), "about a folder")


def _file(line: dict[str, object], names: object) -> str:
    kinds = {"Videos": "a video", "Images": "a picture", "Audio": "a sound file", "Documents": "a document"}
    size = float(line["size"]) if isinstance(line["size"], (int, float)) else 0.0
    unit = "bytes"
    for unit in ("bytes", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            break
        size /= 1024
    told = [f"This is \"{line['name']}\", {kinds.get(str(line['kind']), 'a file')} of {size:.0f} {unit} in {_way(names)}."]
    told += [f"You wrote: {line['own']}"] if line.get("own") else []
    told += [f"I see: {line['words']}"] if line.get("words") else []
    return "\n".join((*told, "Say \"open this\" to open it."))


def _way(names: object) -> str:
    return " \u203a ".join(str(one) for one in names) if isinstance(names, (list, tuple)) else ""


def _amount(number: int, what: str) -> str:
    return "" if number < 1 else f"one {what}" if number == 1 else f"{number} {what}s"


def _said(message: str, reason: str) -> AppAnswer:
    return AppAnswer(ResultStatus.COMPLETED, message, reason)
