"""The user's projects in the conversation and on the page (Web PR-1 to PR-6). ``eren.engines.projects`` keeps them; nothing here changes, moves or deletes a file.

Only a yes takes a project off the list, and only the user says that one is finished. Names are in the answers only, and in no log and no mission.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from collections.abc import Callable
from pathlib import Path

from eren.conversation.home import PLACES
from eren.conversation.programs import opens
from eren.conversation.projects import ProjectWish, understand
from eren.core.contracts import ResultStatus
from eren.core.web_apps import NO, TO_EREN, YES, AppAnswer
from eren.core.web_choices import Menu, Option
from eren.core.web_code import CodeControl
from eren.core.web_places import PlaceControl
from eren.engines.code import CodeProblem, CodeProjects
from eren.engines.files import SystemFiles
from eren.engines.programs import Programs, Work
from eren.engines.projects import TooMany, UserProjects, kind_of
from eren.files.finder import Found
from eren.files.kinds import category_of
from shared.storage.user_projects import MOST_CARDS, Card

_LOGGER = logging.getLogger(__name__)
QUESTION_SECONDS = 600.0
TALK_SECONDS = 600.0  # so long "show them" can mean the files of the project
MOST_NAMED = 8
MOST_SHOWN_EVENTS = 40

LISTED = "Your projects:\n{names}\nSay for example {ways}."
MOST_WAYS = 3  # buttons under a list
NONE_YET = "You have no project yet. Tell me what you want to do, for example: make a plan to record a video about my game."
OPENED = "\"{name}\" is your present project now. {state}"
WHICH = "Which project do you mean? Say for example {ways}."
NO_SUCH = "You have no project with the name \"{name}\". Say \"show my projects\" for a list."
NEARLY = "You have no project with the name \"{name}\". Did you mean another one? Say for example {ways}."
NO_PRESENT = "No project is open. Say \"show my projects\", and then for example \"open project ...\"."
NAME_IT = "How shall it be called? Say for example: new project holiday video."
MADE = "The project \"{name}\" is there now, and it is your present one. Tell me what you want to do in it, for example: make a plan to record a video."
MADE_NOW = "The project \"{name}\" is there now, and it is open."
TOO_MANY = f"There is no room for more. I keep at most {MOST_CARDS} projects with 100 files each."
NOTHING_CHOSEN = "No file is chosen now. Say \"go to learn\", press the three dots at a file, and then \"Add to project\". A program you can add when it is open in Develop."
TAKEN_OUT = "\"{what}\" is taken out of \"{name}\". The file itself is still there."
PUT_BACK = "\"{what}\" is in \"{name}\" again."
ADDED = "I have added \"{what}\" to \"{name}\". It stays where it is."
ADDED_ALREADY = "\"{what}\" is in \"{name}\" already."
STATES = {"done": "\"{name}\" is finished now. You find it under Completed in Projects.", "hold": "\"{name}\" is on hold now.", "active": "\"{name}\" is open again."}
REMOVE = "Shall I take \"{name}\" off the list? Its plan and history go. Your files and programs stay where they are. Please answer yes or no."
REMOVED = "\"{name}\" is off the list. Your files and programs are still there."
KEPT = "All right, it stays."
RENAMED = "The project is called \"{name}\" now."
NO_NAME = "This cannot be a name."
MARKED = "\"{name}\" is one of your favourites now."
UNMARKED = "\"{name}\" is no favourite any more."
NO_CODE = "\"{name}\" has no program that is there now."
IT_HAS = "\"{name}\" has:\n{things}\nYou can open them in the list on the page."
IT_HAS_NOTHING = "\"{name}\" has no programs and files yet. To add one, say \"go to learn\", press the three dots at a file, and then \"Add to project\"."
NO_FOLDER = "\"{name}\" has no folder of its own. Its files are in your workspaces."
IN_DEVELOP = "We are in Develop now, with the program of \"{name}\"."
FOLDER_OPEN = "The folder of \"{name}\" is open in File Explorer."
NOT_OPENED = "Windows did not open the folder."
NOT_SAVED = "I could not save this, so everything is as before."
GONE = "This project is not there any more."
WHICH_ONE = "Which project shall be open?"
NAME_NEW = "What is the name of the new project? Please write it."
THERE_ALREADY = "You have a project with the name \"{name}\" already. Please write another one."
WHICH_OFF = "Which project shall I take off the list? Its plan and history go and cannot come back. Your files, recordings and programs stay.\n{names}\nPlease write its exact name."
NOT_EXACT = "You have no project with exactly this name, so nothing was changed.\n{names}\nPlease write the exact name."
MOST_WRITTEN = 12
_NUMBER = re.compile(r"\d{1,9}")


class ProjectControl:
    """``answer`` is called on EREN's request worker, ``do`` on the threads of the page's server."""

    def __init__(self, projects: UserProjects, programs: Programs, chosen: CodeProjects, code: CodeControl, places: PlaceControl, files: SystemFiles,
                 gaming: Callable[[], bool] = lambda: False, *, explorer: Callable[[Path], object] = lambda folder: False, clock: Callable[[], float] = time.monotonic) -> None:
        """``chosen`` are the user's code folders, ``explorer`` shows a folder in Windows."""
        self._projects, self._written, self._chosen, self._code, self._places, self._files = projects, programs, chosen, code, places, files
        self._gaming, self._explorer, self._clock = gaming, explorer, clock
        self._guard = threading.Lock()
        self._question: tuple[int, float] | None = None  # the project that waits for a yes to be taken off the list
        self.recordings_of: Callable[[int], int] = lambda _: 0  # how many recordings a project has (CR-30)
        self._out: tuple[int, tuple[str, str]] | None = None  # the file that was taken out last, and from which project
        self._talked = -TALK_SECONDS  # when the talk was about a project
        self.open_note: Callable[[], Found | None] = lambda: None  # the file of the note that is open
        self.step_of: Callable[[], int] = lambda: 0  # the project whose step EREN is doing now

    @property
    def news(self) -> int:
        """A number that changes with everything that the page should show."""
        return self._projects.news

    def begin(self, changed: Callable[[], None]) -> None:
        """KYRON starts; ``changed`` is called after every change."""
        self._projects.changed = changed

    def close(self) -> None:
        """KYRON stops."""
        self._projects.close()

    def drop_question(self) -> None:
        """Another part of EREN has taken the message."""
        with self._guard:
            self._question = None

    def worked(self, work: Work, what: str) -> None:
        """EREN has written a program, or changed one or a project of the user."""
        try:
            self._projects.worked(program=work.name if work.ours else "", folder="" if work.ours else work.project, what=what, into=self.step_of() if work.ours and not what else 0)
        except (OSError, TooMany, CodeProblem) as error:
            _LOGGER.error("A project could not take over what was written (%s).", type(error).__name__)

    # -- the conversation ----------------------------------------------------------------------------------------------

    def answer(self, text: str) -> AppAnswer | None:
        """Answer ``text``, or return ``None`` if it is about no project."""
        with self._guard:
            question, self._question = self._question, None
        try:
            if question is not None and self._clock() - question[1] < QUESTION_SECONDS:
                short = TO_EREN.sub("", " ".join(text.split())).strip(" .!?")
                if NO.fullmatch(short):
                    return _said(KEPT, "declined")
                if YES.fullmatch(short):
                    card = self._projects.card(question[0])
                    return _said(REMOVED.format(name=card.name), "removed") if card is not None and self._projects.remove(card.number) else _no(GONE, "gone")
            wish = understand(text) or self._by_name(text)
            if wish is None or wish.only_after and self._clock() - self._talked > TALK_SECONDS and self._places.at.place != "projects":
                return None
            answer = self._wish(wish)
            if answer is not None:
                self._talked = self._clock()
            return answer
        except TooMany:
            return _no(TOO_MANY, "too many")
        except CodeProblem as problem:
            return _no(str(problem), "problem")
        except OSError as error:
            _LOGGER.error("The projects cannot be used (%s).", type(error).__name__)
            return _no(NOT_SAVED, "not saved")

    def _wish(self, wish: ProjectWish) -> AppAnswer | None:
        if wish.what == "list":
            self._places.go("projects")
            cards = self._projects.cards()
            lines = [f"{at}. {one.name} ({state_of(one)})" for at, one in enumerate(cards[:MOST_NAMED], 1)] + ([f"and {len(cards) - MOST_NAMED} more"] if len(cards) > MOST_NAMED else [])
            return _said(LISTED.format(names="\n".join(lines), ways=_ways(cards)) if cards else NONE_YET, "list")
        if wish.what == "new":
            if not wish.name:
                return _said(NAME_IT, "asks for a name")
            card = self._projects.add(wish.name)
            self._places.go("projects")
            return _said(MADE.format(name=card.name), "new")
        found = self._meant(wish)
        if not isinstance(found, Card):
            return found
        card = found
        if wish.what == "add":
            return self._add(card)
        if wish.what == "left":
            return _said(self._state(card), "left")
        if wish.what == "state":
            self._projects.set_state(card.number, wish.to)
            return _said(STATES[wish.to].format(name=card.name), "state")
        if wish.what == "remove":
            with self._guard:
                self._question = (card.number, self._clock())
            return _said(REMOVE.format(name=card.name), "question: remove")
        if wish.what == "rename":
            new = self._projects.rename(card.number, wish.to)
            return _said(RENAMED.format(name=new.name), "renamed") if new is not None else _no(NO_NAME, "no name")
        if wish.what == "favourite":
            self._projects.set_favourite(card.number, wish.to == "yes")
            return _said((MARKED if wish.to == "yes" else UNMARKED).format(name=card.name), "favourite")
        if wish.what == "files":
            return self._things(card)
        if wish.what in ("develop", "folder"):
            told, worked = self._develop(card) if wish.what == "develop" else self._folder(card)
            return _said(told, wish.what) if worked else _no(told, f"no {wish.what}")
        self._projects.use(card.number)
        self._places.go("projects")
        return _said(OPENED.format(name=card.name, state=self._state(card)), "opened")

    # -- with options --------------------------------------------------------------------------------------------------

    def options(self) -> tuple[Option, ...]:
        """Return what the user can do with the open project now."""
        card, others = self._projects.present(), self._projects.kept()
        ways = []
        if card is not None and card.state == "active":
            ways.append(self._option("Put it on hold", lambda: self._to(card.number, "hold"), card.name))
        elif card is not None:
            ways.append(self._option("Open it again", lambda: self._to(card.number, "active"), card.name))
        if others > (card is not None):
            ways.append(self._option("Another project" if card is not None else "Open a project", self._which))
        return tuple(ways)

    def more_options(self) -> tuple[Option, ...]:
        """Return what belongs to Projects itself."""
        card = self._projects.present()
        there = (Option("How far is it?", "show my plan" if card.steps else "what is left in my project", card.name),) if card is not None else ()
        return (*there, self._option("New project", lambda: self._name_new(NAME_NEW), "Without a plan"), *([self._option("Take a project off the list", self._which_off, "You write its name")] if self._projects.kept() else []))

    def named(self, name: str) -> Card | None:
        """Return the project with exactly this name."""
        return self._projects.named(name)

    def open_named(self, number: int) -> AppAnswer:
        """The user has chosen this project."""
        card = self._projects.use(number)
        if card is None:
            return _no(GONE, "gone")
        self._places.go("projects")
        return _said(OPENED.format(name=card.name, state=self._state(card)), "opened")

    def _to(self, number: int, state: str) -> AppAnswer:
        card = self._projects.set_state(number, state)
        return _said(STATES[state].format(name=card.name), "state") if card is not None else _no(GONE, "gone")

    def _which(self) -> AppAnswer:
        present = self._projects.present()
        ways = tuple(self._option(one.name, lambda number=one.number: self.open_named(number), state_of(one).capitalize()) for one in self._projects.cards() if present is None or one.number != present.number)
        return AppAnswer(ResultStatus.COMPLETED, WHICH_ONE, "options: project", Menu(WHICH_ONE, ways, part="project"))

    def _name_new(self, told: str) -> AppAnswer:
        return AppAnswer(ResultStatus.COMPLETED, told, "options: project", Menu(told, write="The name of the project", part="project", take=self._make))

    def _make(self, name: str) -> AppAnswer:
        name = " ".join(name.strip(" \"'").split())
        if self._projects.named(name) is not None:
            return self._name_new(THERE_ALREADY.format(name=name))
        card = self._projects.add(name)
        self._places.go("projects")
        return _said(MADE_NOW.format(name=card.name), "new")

    def _which_off(self, told: str = WHICH_OFF) -> AppAnswer:
        cards = self._projects.cards()
        names = "\n".join([*(f"\u2022 {one.name}" for one in cards[:MOST_WRITTEN]), *([f"\u2022 and {len(cards) - MOST_WRITTEN} more, as in Projects"] if len(cards) > MOST_WRITTEN else [])])
        text = told.format(names=names)
        return AppAnswer(ResultStatus.COMPLETED, text, "options: project", Menu(text, write="The exact name of the project", part="project", take=self._take_off, any_text=True))

    def _take_off(self, name: str) -> AppAnswer:
        """The exact name, written by the user after they have read what goes, is the yes (IX-5)."""
        card = next((one for one in self._projects.cards() if one.name == name.strip()), None)
        if card is None:
            return self._which_off(NOT_EXACT)
        return _said(REMOVED.format(name=card.name), "removed") if self._projects.remove(card.number) else _no(GONE, "gone")

    @staticmethod
    def _option(label: str, do: Callable[[], AppAnswer], hint: str = "") -> Option:
        return Option(label, hint=hint, part="project", do=do)

    def _meant(self, wish: ProjectWish) -> Card | AppAnswer | None:
        """Return the project that is meant, or what to say, or ``None`` if another part shall answer."""
        in_develop = self._places.at.place == "develop"
        if not wish.name:
            if wish.what == "open":  # which one is not said
                return None if in_develop else self._wish(ProjectWish("list"))
            if wish.what == "remove" and in_develop:
                return None  # there "this project" is the folder in front
            present = self._projects.present()
            return present if present is not None else None if wish.what == "remove" else _no(NO_PRESENT, "none open")  # "delete this project" can be the folder in Develop
        found = self._projects.find(wish.name)
        if len(found) == 1:
            return found[0]
        if found:
            return _no(WHICH.format(ways=_ways(found)), "which project")
        if wish.what == "state":
            return None  # "the science project is done" can be talk
        nearly = self._projects.nearly(wish.name)
        if len(nearly) == 1 and wish.what in ("open", "left", "files", "develop"):  # it changes nothing, and the answer names the project
            return nearly[0]
        return _no(NEARLY.format(name=wish.name, ways=_ways(nearly)) if nearly else NO_SUCH.format(name=wish.name), "no such project")

    def _by_name(self, text: str) -> ProjectWish | None:
        """"Open Record snake game": the whole name of a project says enough, unless a program has the same name."""
        wanted = opens(text)
        if wanted is None or wanted[1]:
            return None
        card = self._projects.named(wanted[0])
        if card is None or card.folders and not (card.steps or card.goal or card.files) or any(one.casefold() == card.name.casefold() for one in self._written.names()):
            return None
        return ProjectWish("open", card.name)

    def _add(self, card: Card) -> AppAnswer:
        at = self._places.at
        if at.place == "learn" and at.tab == "galaxy" and at.item:
            return self._add_file(card, at.item)
        if at.place == "learn" and at.tab == "notes" and (note := self.open_note()) is not None:
            new = self._projects.link_file(card.number, note)
            return _said((ADDED if new else ADDED_ALREADY).format(what=note.record.name, name=card.name), "added")
        here = self._written.here() if at.place == "develop" else None
        if here is None:
            return _no(NOTHING_CHOSEN, "nothing chosen")
        new = self._projects.link_work(card.number, program=here.name if here.ours else "", folder="" if here.ours else here.project)
        return _said((ADDED if new else ADDED_ALREADY).format(what=here.name, name=card.name), "added")

    def _add_file(self, card: Card, key: int) -> AppAnswer:
        """Connect the file with this number, which was shown on the page."""
        found = self._files.behind(key)
        if found is None or found.record.is_directory or not self._files.is_unchanged(found):
            return _no(NOTHING_CHOSEN, "nothing chosen")
        try:
            new = self._projects.link_file(card.number, found)
        except ValueError as error:
            if isinstance(error, TooMany):
                raise
            return _no(NOTHING_CHOSEN, "nothing chosen")
        return _said((ADDED if new else ADDED_ALREADY).format(what=found.record.name, name=card.name), "added")

    def _things(self, card: Card) -> AppAnswer:
        """Name what belongs to a project, and let the page show the list."""
        there = self._written.names()
        things = [f"{name} (program{'' if name in there else ', not there now'})" for name in card.programs] + [f"{Path(folder).name} (code folder)" for folder in card.folders]
        things += [way.rpartition("\\")[2] + ("" if found is not None else " (not there now)") for _, way, found in self._projects.found(card)]
        if not things:
            return _said(IT_HAS_NOTHING.format(name=card.name), "no files")
        self._projects.use(card.number)
        self._places.go("projects/files")
        more = [f"and {len(things) - MOST_NAMED} more"] if len(things) > MOST_NAMED else []
        return _said(IT_HAS.format(name=card.name, things="\n".join((*(f"{at}. {one}" for at, one in enumerate(things[:MOST_NAMED], 1)), *more))), "files")

    def _develop(self, card: Card) -> tuple[str, bool]:
        """Show the program or the code folder of a project in Develop."""
        for name in card.programs:
            if name in self._written.names():
                key = self._written.key(name)
                self._code.show(key)
                self._places.go(f"develop/{key}")  # with the file, because the page may hear of this first
                return IN_DEVELOP.format(name=card.name), True
        for one in self._chosen.projects():
            if one.folder in card.folders:
                self._chosen.use(self._chosen.number(one.folder))
                self._code.touched(())
                self._places.go("develop")
                return IN_DEVELOP.format(name=card.name), True
        return NO_CODE.format(name=card.name), False

    def _folder(self, card: Card) -> tuple[str, bool]:
        folders = self._projects.places(card)
        if not folders:
            return NO_FOLDER.format(name=card.name), False
        return (FOLDER_OPEN.format(name=card.name), True) if self._explorer(folders[0]) else (NOT_OPENED, False)

    def _state(self, card: Card) -> str:
        """Say how far a project is."""
        if card.state == "done":
            return "It is finished."
        open_ = [(at, one) for at, one in enumerate(card.steps, 1) if one.state == "open"]
        parts = [f"{len(card.steps) - len(open_)} of {len(card.steps)} steps are done." if card.steps else "It has no plan yet."]
        if open_:
            parts.append(f"Next is step {open_[0][0]}: {open_[0][1].what} ({PLACES.get(open_[0][1].where, 'outside of KYRON')})." + (" Say \"go on with my plan\"." if self._is_present(card) else ""))
        elif card.steps:
            parts.append("Say \"the project is finished\" when it is.")
        for count, what in ((len(card.programs) + len(card.folders), "program"), (len(card.files), "file")):
            if count:
                parts.append(f"It has {count} {what}{'s' if count > 1 else ''}.")
        return " ".join(parts)

    def _is_present(self, card: Card) -> bool:
        present = self._projects.present()
        return present is not None and present.number == card.number

    # -- the page ------------------------------------------------------------------------------------------------------

    def do(self, what: str) -> dict[str, object]:
        """Do what the user does on the page; return everything that it shows, and what to ``told``.

        ``show``, ``new`` and a name, or a word and the number of a project: ``use``, ``done``, ``hold``, ``active``, ``star``, ``unstar``, ``remove``, ``develop``, ``folder``, ``rename`` and a name,
        ``step`` with its number and state, ``unlink`` with the place of the file, ``back`` for the one taken out last, ``link`` with the number of a file in the galaxy.

        Raises:
            ValueError: If ``what`` is nothing of that.
        """
        word, _, rest = what.partition(" ")
        number, _, more = rest.partition(" ")
        if what != "show" and word != "new" and not _NUMBER.fullmatch(number):
            raise ValueError("not understood")
        try:
            told = "" if what == "show" else self._done(word, rest if word == "new" else more, int(number) if word != "new" else 0)
            return {**self._view(), "told": told}
        except TooMany:
            return {**self._view(), "told": TOO_MANY}
        except CodeProblem as problem:
            return {**self._view(), "told": str(problem)}
        except OSError as error:
            _LOGGER.error("The projects cannot be used (%s).", type(error).__name__)
            return {"projects": [], "present": 0, "chosen": None, "told": NOT_SAVED}

    def _done(self, word: str, more: str, number: int) -> str:
        projects = self._projects
        if word == "new":
            if not more.strip():
                raise ValueError("no name")
            projects.add(more)
            return ""
        card = projects.card(number)
        if card is None:
            return GONE
        if word == "rename" and more.strip():
            return "" if projects.rename(number, more) is not None else NO_NAME
        if word == "step" and (match := re.fullmatch(r"(\d) (open|done|skipped)", more)):
            projects.set_step(number, int(match[1]), match[2])
            return ""
        if word == "unlink" and re.fullmatch(r"\d{1,3}", more):
            at = int(more)
            if at >= len(card.files):
                return GONE
            projects.unlink_file(number, at)
            self._out = (number, card.files[at])
            return TAKEN_OUT.format(what=card.files[at][1].rpartition("\\")[2], name=card.name)
        if word == "link" and re.fullmatch(r"\d{1,15}", more):
            return self._add_file(card, int(more)).message
        if more:
            raise ValueError("not understood")
        if word == "use":
            projects.use(number)
        elif word in ("done", "hold", "active"):
            projects.set_state(number, word)
        elif word in ("star", "unstar"):
            projects.set_favourite(number, word == "star")
        elif word == "remove":  # the page has asked
            projects.remove(number)
            return REMOVED.format(name=card.name)
        elif word == "back":  # the file that was taken out last
            if self._out is None or self._out[0] != number:
                return GONE
            out, self._out = self._out[1], None
            projects.put_back(number, out)
            return PUT_BACK.format(what=out[1].rpartition("\\")[2], name=card.name)
        elif word in ("develop", "folder"):
            told, worked = self._develop(card) if word == "develop" else self._folder(card)
            return "" if worked else told
        else:
            raise ValueError("not understood")
        return ""

    def _view(self) -> dict[str, object]:
        if not self._gaming():
            self._projects.measure()
        cards, present = self._projects.cards(), self._projects.present()
        month = time.strftime("%Y-%m")
        lines = []
        for one in cards:
            size = self._projects.size(one.number)
            lines.append({"number": one.number, "name": one.name, "state": state_of(one), "kind": kind_of(one, (way for _, way in one.files)), "star": one.favourite, "used": one.used,
                          "done": sum(step.state != "open" for step in one.steps), "steps": len(one.steps),
                          "size": None if size is None else {"code": size.code, "videos": size.videos, "images": size.images, "other": size.other, "total": size.total, "complete": size.complete}})
        events = sorted(({"at": event.at, "text": event.text, "project": one.name, "number": one.number} for one in cards for event in one.history), key=lambda one: -float(str(one["at"])))
        return {"projects": lines, "present": present.number if present is not None else 0, "chosen": self._chosen_view(present) if present is not None else None,
                "out": self._out is not None and present is not None and self._out[0] == present.number, "events": events[:MOST_SHOWN_EVENTS], "month": sum(time.strftime("%Y-%m", time.localtime(float(str(one["at"])))) == month for one in events)}

    def _chosen_view(self, card: Card) -> dict[str, object]:
        files = []
        for letter, way, found in self._projects.found(card):
            name = way.rpartition("\\")[2]
            kind = category_of(Path(name).suffix.lower())
            files.append({"key": self._files.offer(found).key if found is not None else 0, "name": name, "kind": kind, "place": f"{letter} workspace"})
        there = self._written.names()
        return {"number": card.number, "goal": card.goal, "made": card.made, "steps": [{"what": one.what, "where": one.where, "state": one.state} for one in card.steps],
                "programs": [{"name": name, "there": name in there} for name in card.programs] + [{"name": Path(folder).name, "there": Path(folder).is_dir()} for folder in card.folders],
                "files": files, "places": len(self._projects.places(card)), "recordings": self.recordings_of(card.number)}


def state_of(card: Card) -> str:
    """Return ``completed``, ``on hold``, ``planning`` (nothing is done yet) or ``in progress``."""
    if card.state != "active":
        return {"done": "completed", "hold": "on hold"}[card.state]
    return "planning" if card.steps and all(one.state == "open" for one in card.steps) and not (card.programs or card.folders or card.files) or not (
        card.steps or card.programs or card.folders or card.files) else "in progress"


def _ways(cards: tuple[Card, ...]) -> str:
    """What the user can say to open one of them; the page makes a button of each."""
    return ", or ".join(f"\"open project {one.name}\"" for one in cards[:MOST_WAYS])


def _said(message: str, reason: str) -> AppAnswer:
    return AppAnswer(ResultStatus.COMPLETED, message, reason)


def _no(message: str, reason: str) -> AppAnswer:
    return AppAnswer(ResultStatus.UNSUPPORTED, message, reason)
