"""EREN writes programs (Web V3; Owner decision CD-9): from a wish in everyday words to a program that the user can try.

1. A wish. EREN tells its plan in plain words, and **only a yes begins**.
2. The local coding model writes, EREN reads the code, tries it in a throw-away copy inside the lock, and lets the model repair what goes wrong,
   at most ``TRIES`` times.
3. The program is started, and the user is asked to try it. That it runs without an error does not show that it does the right thing,
   and EREN says so.
4. Every change keeps the version before, and "go back" brings it back.

Since Web V4 a change is about a whole folder: the program or the project to which the file belongs that is in front in Develop. The AI gets that file,
the others that belong to it and the names of the rest, and may write several. A project of the user is not locked in, so every change of it is asked
first, and it is never started by EREN itself. Files and programs are deleted only after a yes, and can be brought back.

``answer`` is called on EREN's request worker and never waits for the AI: what takes long is a ``Job`` for the thread of the AI's answers, so
that commands go on meanwhile. Wishes, names and code are in no log and in no mission.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Protocol

from eren.ai import programs as ai_words
from eren.ai.programs import ProgramPlan
from eren.ai.provider import Message
from eren.ai.web import Asked
from eren.conversation import apps, files
from eren.conversation.control import divide
from eren.conversation.programs import about_existing, more_about_it, named_things, opens, perhaps_a_change, understand
from eren.core.contracts import ResultStatus
from eren.core.web_apps import NO, TO_EREN, YES, AppAnswer
from eren.core.web_code import CodeControl
from eren.core.web_steps import is_step, judge
from eren.engines.code import CodeProblem
from eren.engines.code_runs import RUN, TRY, CodeRuns
from eren.engines.programs import Programs, Work

_LOGGER = logging.getLogger(__name__)

TRIES = 4
MOST_WRITTEN = 5  # files in one change
QUESTION_SECONDS = 1800.0  # the user may think about a plan
ABOUT_SECONDS = 3600.0  # so long "the snake is too fast" can mean the program written last
MOST_LINES = 8  # of what a program writes, in the conversation

PLAN = "This is my plan for \"{name}\":\n{does}\n{more}Shall I write it? Please answer yes or no, or tell me what should be different."
FILES = "It works with copies of your files. When it is ready, press \"Give it files\" in Develop and choose them. It cannot look into your folders by itself, and your originals stay untouched.\n"
LOCKED = "It cannot use the internet, other programs or settings of Windows, because my programs are locked in.\n"
DECLINED = "All right, I write nothing."
NOT_POSSIBLE = {
    "internet": "I cannot write this one: my programs are locked in and have no internet.",
    "other programs": "I cannot write this one: my programs are locked in and cannot use other programs.",
    "camera or microphone": "I cannot write this one: my programs are locked in and cannot use the camera or the microphone.",
    "settings of the computer": "I cannot write this one: my programs are locked in and cannot change Windows or run in the background.",
}
TOO_LARGE = "This is too large for the free AI on this computer. I can write small programs with about 300 lines. Tell me one small part of it, and I will try that."
OTHER_WISH = " If you want something similar without that, tell me."
NOW_READY = "\"{name}\" is ready{tries}.\n{seen}\nIt runs without an error, but only you can see whether it does what you want. Please try it.\nIf something is wrong, tell me: change it: ... To bring the version before back, say \"go back\"."
NOW_CHANGED = "I have changed \"{name}\"{tries}.\n{seen}\nPlease try whether it is right now. If it is worse, say \"go back\"."
GIVE = "\nIt has no files of yours yet. Press \"Give it files\" in Develop, at the right of the code, choose them, and then press Run."
WENT_WRONG = "I have written \"{name}\", and the trial went well, but now it has ended with an error: {why}.\nSay \"fix it\", and I look for the mistake."
WINDOW = "Its window is open now."
GOES_ON = "It is running now. What it writes is in Develop."
WROTE = "It has written:\n{lines}"
SILENT = "It ended without writing anything."
NOT_STARTED = "It is in Develop. Press Run there to start it."
FAILED_NEW = "I tried {tries} times, and it still ends with an error ({why}), so I kept nothing. Please describe it in a simpler way or in smaller steps."
FAILED_CHANGE = "I tried {tries} times, and it still ends with an error ({why}). \"{name}\" is as it was before."
ANOTHER = "You have \"{name}\" already, and this will be a second one. To change the first one, say no, and then for example: change {name}: ...\n"
CHANGE_OWN = "Shall I change your project \"{name}\" like this: {what}? I keep the versions before, so \"go back\" undoes it. Please answer yes or no."
OWN_CHANGED = "I have changed your project \"{name}\"{tries}: {files}.\n{seen}\nPlease press Run and try it. If it is worse, say \"go back\"."
OWN_TRIED = "In my trial it ran without an error."
OWN_ONLY_READ = "I could only check the writing, because the project needs something that my lock does not have."
NOT_SAVED = "\"{name}\" has changes in Develop that are not saved. Please press Save there first, and then tell me again."
NOTHING_OPEN = "No file is open in Develop. Please open the one that you mean."
OPEN_NOW = "Open in Develop:\n{tabs}\n{work} has {files}{given}"
DELETE_FILES = "Shall I delete {files} from \"{name}\"? \"Go back\" brings {them} back. Please answer yes or no."
NEEDED = "Careful: {users} uses this and will not run without it.\n"
DELETE_PROGRAM = "Shall I delete the program \"{name}\" with everything in it, also the {given} files you gave it? I keep it apart, so you can say \"bring back {name}\". Please answer yes or no."
DELETED_FILES = "I have deleted {files}. \"Go back\" brings {them} back."
DELETED_PROGRAM = "I have deleted \"{name}\". To have it again, say \"bring back {name}\"."
KEPT = "All right, nothing was deleted."
NOT_MAIN = "\"{name}\" cannot do without main.py. If you mean the whole program, say: delete the program {name}."
NOT_A_PROJECT = "I do not delete a whole project of yours. You can take it off the list in Develop, under the name of the project. Single files I can delete."
BROUGHT_BACK = "\"{name}\" is there again, and it is open in Develop."
OPENED = "\"{name}\" is open in Develop."
WHICH_ONE = "Which one do you mean? Say {names}."
IS_DELETED = "\"{name}\" was deleted. To have it again, say \"bring back {name}\"."
NOTHING_CHANGED = "There is nothing in \"{name}\" that I have changed, so there is nothing to bring back."
NO_AI = "The local AI that writes code cannot be used now, so nothing was written. Please check my health in System."
TOO_LONG = "The program became too long for the free AI on this computer, so nothing was kept. Please ask for something smaller."
STOPPED = "I stopped. Nothing was changed."
GAMING = "My AI model rests now, so that your game or editing program has the graphics card, and I need it for this. Say \"normal mode\" first."
BUSY = "I am still writing a program. Please wait until it is ready, or say stop."
FOREIGN_RUNS = "A program of yours is still running. Please stop it first, then I can write."
WHICH = "Which program do you mean? Please say \"show my programs\", and then for example \"open {name}\"."
NONE_YET = "I have not written a program yet. Tell me for example: make a countdown timer with a window."
LISTED = "I have written these programs:\n{names}\nSay for example \"open {first}\" or \"start the program {first}\"."
NOT_THERE = "I have no program with the name \"{name}\"."
FIRST_VERSION = "This is the first version of \"{name}\", so there is nothing before it."
IS_BACK = "\"{name}\" is again as it was before this change: {undone}. What the program has saved itself stays."
CHANGE = "Shall I change \"{name}\" like this: {what}? Please answer yes or no."
TOO_BIG_TO_CHANGE = "\"{name}\" is too long for the free AI on this computer to change it."
FIX = "It does not work as it should. Find the mistake and put it right."


class Writes(Protocol):
    """What is needed of the AI service."""

    def think(self, question: str, form: dict[str, object], coding: bool, may_ask: Callable[[], bool], limit: float) -> tuple[Asked, str]: ...

    def write(self, messages: list[Message], may_ask: Callable[[], bool]) -> tuple[Asked, str]: ...


Job = Callable[[], AppAnswer]


@dataclass(frozen=True)
class _Question:
    """What a yes begins: a new program (``plan``), a change of ``work``, or deleting its ``files`` or, without them, the whole program."""

    asked: float
    wish: str = ""
    plan: ProgramPlan | None = None
    work: Work | None = None
    delete: bool = False
    files: tuple[str, ...] = ()


class ProgramControl:
    """Writes, changes, starts and brings back programs."""

    def __init__(self, programs: Programs, runs: CodeRuns, code: CodeControl, ai: Writes | None, gaming: Callable[[], bool], *,
                 explorer: Callable[[Path], object] = lambda folder: False, clock: Callable[[], float] = time.monotonic) -> None:
        """``code`` starts programs by the Mission Manager. ``explorer`` shows a folder in Windows."""
        self._store, self._runs, self._code, self._ai = programs, runs, code, ai
        self._gaming, self._explorer, self._clock = gaming, explorer, clock
        self._guard = threading.Lock()
        self._question: _Question | None = None
        self._last: tuple[Work, float] | None = None  # what was written, changed or looked at last, and when
        self._front = ""  # the file of it that was in front then
        self._stop = threading.Event()
        self._working = False
        self.step = ""  # for the page: "Trying it (2 of 4)"
        self._plan: ProgramPlan | None = None  # that is being written now
        self.changed: Callable[[], None] = lambda: None
        self.done: Callable[[Work, str], None] = lambda work, what: None  # a program was written, or changed (``what``)
        self.unfinished: Callable[[str, str], None] = lambda name, wish: None  # what is being written, or empty texts: finished, or no longer wanted
        self._news = 0

    # -- for the facade --------------------------------------------------------------------------------------------

    @property
    def news(self) -> int:
        """A number that changes with everything that the page should show."""
        return self._news

    def cancel(self) -> bool:
        """The user has said stop, from any thread."""
        if not self._working:
            return False
        self._stop.set()
        return True

    def drop_question(self) -> None:
        """Another part of EREN has taken the message."""
        with self._guard:
            self._question = None

    def answer(self, text: str) -> AppAnswer | Job | None:
        """Answer ``text``, return what has to be done for it beside everything else, or ``None`` if it is about no program."""
        with self._guard:
            question, self._question = self._question, None
        if question is not None and self._clock() - question.asked < QUESTION_SECONDS:
            short = TO_EREN.sub("", " ".join(text.split())).strip(" .!?")
            if NO.fullmatch(short):
                return _said(KEPT if question.delete else DECLINED, "declined")
            if YES.fullmatch(short):
                try:
                    return self._agreed(question)
                except CodeProblem as problem:
                    return _no(str(problem), "problem")
            if not question.delete and (more := more_about_it(text)):
                if question.plan is not None:
                    return self._begin(lambda: self._planned(f"{question.wish}. {more}"))
                work = question.work
                assert work is not None
                return self._begin(lambda: self._change(work, more))
        wish = understand(text)
        try:
            if wish is None and (shown := self._open(text)) is not None:
                return shown
            if wish is not None and wish.what in ("delete this", "delete", "restore", "which"):
                found = self._about_files(wish.what, wish.text)
                if found is not None or wish.what != "delete":
                    return found
                wish = None  # "remove the pause button"
            if wish is None or wish.what in ("new", "change") and wish.text:
                existing = self._existing(text)
                if existing is not None and self._is_command(text, named=existing[0] is not None):
                    existing = None
                if existing is not None and (existing[0] or wish is None):
                    return self._change_existing(*existing)
            if wish is None:
                return None
            if wish.what == "new":
                return self._begin(lambda: self._planned(wish.text))
            if wish.what == "list":
                return self._list()
            if wish.what == "start":
                return self._start_named(wish.text)
            work = self._meant()
            if work is None:
                names = self._store.names()
                return _no(WHICH.format(name=names[0]), "which program") if names and wish.what != "back" else None
            if wish.what == "back":
                return self._back(work)
            return self._ask_or_change(work, wish.text or FIX)
        except CodeProblem as problem:
            return _no(str(problem), "problem")

    def perhaps(self, text: str) -> AppAnswer | None:
        """Ask whether ``text``, which nobody understood, is about the program written last."""
        with self._guard:
            last = self._last
        if last is None or self._clock() - last[1] > ABOUT_SECONDS or self._working or self._gaming() or self._ai is None or not perhaps_a_change(text):
            return None
        what = " ".join(text.split()).strip(" .!")
        return self._ask(last[0], what)

    def looked(self) -> None:
        """The user has a file in front in Develop: "add a button" can mean its program or project from now on."""
        try:
            here = self._store.here()
        except CodeProblem:
            return
        if here is not None:
            with self._guard:
                other = self._last is None or self._last[0] != here or self._front != self._store.open_file(here)
                self._last, self._front = (here, self._clock()), self._store.open_file(here)
            if other:
                self._tell(self.step)  # the panel of EREN follows the tab

    def start_key(self) -> int:
        """Return the number of the file that starts what is in front, or 0."""
        here = self._store.here()
        way = self._store.start_file(here, self._store.open_file(here)) if here is not None else ""
        return self._store.number(here, way) if here is not None and way else 0

    # -- the parts, on the request worker --------------------------------------------------------------------------

    def _meant(self) -> Work | None:
        """What "it" and "this" mean: the program or project in front in Develop, otherwise the one written last."""
        with self._guard:
            last = self._last
        if name := self._store.adopt():
            return self._store.work(name)
        here = self._store.here()
        if here is not None:
            return here
        return last[0] if last is not None and (not last[0].ours or last[0].name in self._store.names()) else None

    @staticmethod
    def _is_command(text: str, *, named: bool) -> bool:
        """Whether ``text`` is a command of another part, such as "delete the file" or "mute and show my windows".

        "Show the points in snake game" sounds like a search for files, but it names a program.
        """
        if judge(text):
            return not named or files.understand(text) is None
        return not divide(text, is_step)[1]

    def _existing(self, text: str) -> tuple[Work | None, str] | None:
        """Return which program or project ``text`` wants to be changed, ``None`` in it for "this one"; or ``None``."""
        here = self._store.here()
        own = {here.name: here} if here is not None and not here.ours else {}
        found = about_existing(text, (*self._store.names(), *own))
        if found is not None:
            return (own.get(found[0]) or self._store.work(found[0]) if found[0] else None), found[1]
        if here is not None and any(re.search(rf"(?<![\\w.-]){re.escape(way.rpartition(chr(92))[2])}(?![\\w-])", text, re.IGNORECASE) for way in self._store.files(here)):
            named = about_existing(f"{text.rstrip(' .!')} in this file", ())
            return (None, " ".join(text.split())) if named is not None else None
        return None

    def _change_existing(self, work: Work | None, what: str) -> AppAnswer | Job | None:
        """The user speaks of something that is there already."""
        work = work or self._meant()
        return self._ask_or_change(work, what) if work is not None else None

    def _ask_or_change(self, work: Work, what: str) -> AppAnswer | Job:
        """A program of EREN is changed at once, because it is locked in; a project of the user only after a yes."""
        return self._begin(lambda: self._change(work, what)) if work.ours else self._ask(work, what)

    def _ask(self, work: Work, what: str) -> AppAnswer:
        with self._guard:
            self._question = _Question(self._clock(), what, work=work)
        return _said((CHANGE if work.ours else CHANGE_OWN).format(name=work.name, what=" ".join(what.split()).rstrip(" .!")), "question: change")

    def _agreed(self, question: _Question) -> AppAnswer | Job:
        if question.plan is not None:
            return self._begin(lambda: self._build(question))
        work = question.work
        assert work is not None
        return self._deleted(work, question.files) if question.delete else self._begin(lambda: self._change(work, question.wish))

    # -- files -----------------------------------------------------------------------------------------------------

    def _about_files(self, what: str, text: str) -> AppAnswer | None:
        """Say which files are open, or ask before something is deleted. ``None``: what was named is nothing of Develop."""
        if what == "which":
            return self._which()
        if what == "restore":
            name = next((one for one in self._store.removed() if one.casefold() == text.casefold()), None)
            if name is None:
                return None
            work = self._store.work(self._store.bring_back(name))
            self._code.touched([self._store.number(work, "main.py")])  # the list of programs on the page is another one now
            self._use(work, "main.py")
            return _said(BROUGHT_BACK.format(name=work.name), "brought back")
        here = self._store.here()
        if what == "delete this":
            with self._guard:
                recent = self._last is not None and self._clock() - self._last[1] < ABOUT_SECONDS
            if here is None or not recent:
                return None
            if text in ("project", "folder", "program", "game", "app", "tool"):
                return self._ask_delete(here, ())
            way = self._store.open_file(here)
            return self._ask_delete(here, (way,)) if way else _no(NOTHING_OPEN, "nothing open")
        names = named_things(text)
        if len(names) == 1 and (program := next((one for one in self._store.names() if one.casefold() == names[0].casefold()), None)):
            return self._ask_delete(self._store.work(program), ())
        if here is None or not names:
            return None
        files = {way.casefold(): way for way in self._store.all_files(here)}
        last_parts: dict[str, list[str]] = {}
        for way in files.values():
            last_parts.setdefault(way.rpartition("\\")[2].casefold(), []).append(way)
        found = []
        for name in names:
            name = name.casefold().replace("/", "\\")
            ways = [files[name]] if name in files else last_parts.get(name, [])
            if len(ways) != 1:
                return None
            found.append(ways[0])
        return self._ask_delete(here, tuple(dict.fromkeys(found)))

    def _open(self, text: str) -> AppAnswer | None:
        """Show a program or a file of the present project in Develop. ``None``: nothing there has this name, so another part may open it."""
        wanted = opens(text)
        if wanted is None:
            return None
        name, there = wanted
        here_too = there or self._code.place == "develop"
        if not here_too and apps.understand(text) is not None:  # "open the calculator" outside of Develop is the one of Windows
            return None
        names, wanted_name = self._store.names(), name.casefold()
        if exact := next((one for one in names if one.casefold() == wanted_name), None):
            return self._opened(self._store.work(exact), "main.py", exact)
        here = self._store.here()
        ways = [way for way in self._store.files(here) if wanted_name.replace("/", "\\") in (way.casefold(), way.rpartition("\\")[2].casefold())] if here is not None and here_too else []
        if len(ways) == 1 and here is not None:
            return self._opened(here, ways[0], ways[0])
        if gone := next((one for one in self._store.removed() if one.casefold() == wanted_name), None):
            return _no(IS_DELETED.format(name=gone), "deleted before")
        words = set(re.findall(r"\w+", wanted_name)) - _LOOSE
        near = [one for one in names if words and words <= set(re.findall(r"\w+", one.casefold()))] if here_too and apps.understand(text) is None else []
        if len(near) == 1:
            return self._opened(self._store.work(near[0]), "main.py", near[0])
        if near:
            return _said(WHICH_ONE.format(names=" or ".join(f"\"open {one}\"" for one in near[:4])), "which program")
        return None

    def _opened(self, work: Work, way: str, name: str) -> AppAnswer:
        self._use(work, way)
        return _said(OPENED.format(name=name), "opened")

    def which(self) -> AppAnswer | None:
        """Say which files are open in Develop."""
        try:
            return self._which()
        except CodeProblem as problem:
            return _no(str(problem), "problem")

    def _which(self) -> AppAnswer:
        here = self._store.here()
        if here is None:
            return _said(NOTHING_OPEN, "nothing open")
        front, everything = self._store.open_file(here), self._store.all_files(here)
        files = [way for way in everything if not here.ours or way.partition("\\")[0].casefold() not in _NOT_ITS_OWN]  # its code, not what you gave it
        given = self._store.given(here.name) if here.ours else 0
        in_front = self._store.number(here, front) if front else 0
        tabs = dict(self._code.tabs) or ({in_front: False} if in_front else {})
        lines = [f"• {name}{', in front' if key == in_front else ''}{', not saved' if dirty else ''}" for key, dirty in tabs.items() if (name := self._name_of(key))]
        shown = ", ".join(files[:20]) + (f" and {len(files) - 20} more" if len(files) > 20 else "")
        return _said(OPEN_NOW.format(tabs="\n".join(lines) or "• no file", work=f"\"{here.name}\"" if here.ours else f"Your project \"{here.name}\"",
                                     given=f" You gave it {given} {'file' if given == 1 else 'files'}." if given else "",
                                     files=f"{'one file' if len(files) == 1 else f'{len(files)} files'}: {shown}." if files else "no files yet."), "which files")

    def _name_of(self, key: int) -> str:
        try:
            return self._store.shown_name(key)
        except CodeProblem:
            return ""

    def _ask_delete(self, work: Work, files: tuple[str, ...]) -> AppAnswer:
        if self._working:
            return _no(BUSY, "busy")
        if not files and not work.ours:
            return _no(NOT_A_PROJECT, "whole project")
        if work.ours and "main.py" in files:
            if len(self._store.all_files(work)) > len(files):
                return _no(NOT_MAIN.format(name=work.name), "main file")
            files = ()  # it is all there is
        with self._guard:
            self._question = _Question(self._clock(), work=work, delete=True, files=files)
        if not files:
            return _said(DELETE_PROGRAM.format(name=work.name, given=self._store.given(work.name)).replace(", also the 0 files you gave it", ""), "question: delete")
        python = [way for way in self._store.files(work) if way.lower().endswith((".py", ".pyw")) and way not in files]
        users = tuple(way for way in python if any(one.lower().endswith((".py", ".pyw")) and re.search(rf"^\s*(?:import|from)\b.*\b{re.escape(_module(one))}\b", self._store.text(work, way), re.MULTILINE)
                                                   for one in files))
        needed = NEEDED.format(users=_listed(users)) if users else ""
        return _said(needed + DELETE_FILES.format(files=_listed(files), name=work.name, them="them" if len(files) > 1 else "it"), "question: delete")

    def _deleted(self, work: Work, files: tuple[str, ...]) -> AppAnswer:
        """The user has said yes."""
        if self._working:
            return _no(BUSY, "busy")
        if not self._runs.stop_locked() and not work.ours:
            return _no(FOREIGN_RUNS, "running")
        if files:
            keys = [self._store.number(work, way) for way in files]
            self._store.change(work, dict.fromkeys(files), f"Deleted {_listed(files)}")
            self._code.touched(keys)
            told = DELETED_FILES.format(files=_listed(files), them="them" if len(files) > 1 else "it")
        else:
            keys = [self._store.number(work, way) for way in self._store.all_files(work)]
            self._store.remove(work.name)
            with self._guard:
                self._last = None
            self._code.touched(keys)
            told = DELETED_PROGRAM.format(name=work.name)
        _LOGGER.info("Deleted after a yes: %s.", f"{len(files)} files" if files else "a program")
        self._tell("")
        return _said(told, "deleted")

    def _begin(self, job: Job) -> AppAnswer | Job:
        if self._gaming():
            return _no(GAMING, "gaming mode")
        if self._ai is None:
            return _no(NO_AI, "no ai")
        if self._working:
            return _no(BUSY, "busy")
        self._stop = self._runs.no_trial = threading.Event()  # it also ends a trial that begins only then
        self._working = True

        def work() -> AppAnswer:
            try:
                return AppAnswer(ResultStatus.UNSUPPORTED, STOPPED, "stopped") if self._stop.is_set() else job()
            except CodeProblem as problem:
                return _no(str(problem), "problem")
            finally:
                self._working, self._plan = False, None
                self._tell("")
        return work

    def forget_job(self) -> None:
        """A job that was given is not done any more, because EREN stops."""
        self._working = False

    def _list(self) -> AppAnswer:
        names = self._store.names()
        return _said(LISTED.format(names="\n".join(names[:20]), first=names[0]), "list") if names else _said(NONE_YET, "none")

    def _start_named(self, wanted: str) -> AppAnswer | None:
        names = self._store.names()
        name = next((one for one in names if one.casefold() == wanted.casefold()), None) or next((one for one in names if wanted.casefold() in one.casefold()), None)
        if name is None:
            return _no(NOT_THERE.format(name=wanted), "no such program") if names else None
        self._use(self._store.work(name), "main.py")
        self._runs.stop_locked()
        return self._code.start(RUN, self._store.key(name), wait=True)

    def _back(self, work: Work) -> AppAnswer:
        if self._working:
            return _no(BUSY, "busy")
        if (dirty := self._not_saved(work)) is not None:
            return dirty
        if work.ours:
            self._runs.stop_locked()
        done = self._store.undo(work)
        if done is None:
            return _said((FIRST_VERSION if work.ours else NOTHING_CHANGED).format(name=work.name), "first version")
        self._code.touched(self._store.number(work, way) for way in done[1])
        self._use(work, next((way for way, content in done[1].items() if content is not None), ""))
        return _said(IS_BACK.format(name=work.name, undone=done[0].rstrip(".")), "back")

    def _not_saved(self, work: Work) -> AppAnswer | None:
        """What is typed in Develop and not saved would be lost, or would write over what EREN changes."""
        name = next((way for key, dirty in self._code.tabs if dirty and (way := self._store.way_of(work, key))), "")
        return _no(NOT_SAVED.format(name=name), "not saved") if name else None

    def _use(self, work: Work, way: str) -> None:
        """Show a file of the work in Develop; "it" means this work from now on."""
        with self._guard:
            self._last = work, self._clock()
        if way:
            self._code.show(self._store.number(work, way))
        self._news += 1
        self.changed()

    # -- the jobs, on the thread of the AI's answers -----------------------------------------------------------------

    def _tell(self, step: str) -> None:
        self.step = step
        self._news += 1
        self.changed()

    def _planned(self, wish: str) -> AppAnswer:
        """Make a plan for the user, and ask."""
        assert self._ai is not None
        self._tell("Making a plan")
        asked, answer = self._ai.think(ai_words.plan_question(wish), ai_words.PLAN, False, lambda: not self._gaming(), 120.0)
        if asked is Asked.STOPPED or self._stop.is_set():
            return AppAnswer(ResultStatus.UNSUPPORTED, STOPPED, "stopped")
        if asked is Asked.NOT_ASKED:
            return _no(NO_AI, "no ai")
        plan = ai_words.plan_in(answer, wish)
        if plan.needs in NOT_POSSIBLE and plan.sure:
            return _no(NOT_POSSIBLE[plan.needs] + OTHER_WISH, "not possible")
        if plan.large:
            return _no(TOO_LARGE, "too large")
        with self._guard:
            self._question = _Question(self._clock(), wish, plan)
        return _said(PLAN.format(name=plan.name, does="\n".join(f"• {one}" for one in plan.does), more=(ANOTHER.format(name=plan.name) if plan.name.casefold() in (one.casefold() for one in self._store.names()) else "") + (FILES if plan.needs == "files of the user" else LOCKED if plan.needs in NOT_POSSIBLE else "")), "question: plan")

    def _build(self, question: _Question) -> AppAnswer:
        plan = question.plan
        assert plan is not None
        self._plan = plan
        name = self._store.free_name(plan.name)
        self.unfinished(name, question.wish)
        written, tries, failed = self._written(None, name, question.wish, ai_words.first(question.wish, plan.does), FAILED_NEW, "main.py", ("main.py",), "main.py")
        if failed is not None:
            if failed.reason == "stopped":
                self.unfinished("", "")
            return failed
        self._store.keep(name, written["main.py"], "The first version", wish=question.wish, does=plan.does)
        self.unfinished("", "")
        self.done(self._store.work(name), "")
        self._code.touched([self._store.number(self._store.work(name), "main.py")])  # the list of programs on the page is another one now
        return self._ready(self._store.work(name), "main.py", tries, NOW_READY)

    def _change(self, work: Work, what: str) -> AppAnswer:
        if (dirty := self._not_saved(work)) is not None:
            return dirty
        record, files = self._store.record_of(work), self._store.files(work)
        front = self._store.open_file(work)
        start = self._store.start_file(work, front)
        front = front if front in files else start or (files[0] if files else "")
        if not front:
            return _no(NOTHING_OPEN, "nothing open")
        shown = self._shown_to_the_ai(work, files, front, start, what)
        if not shown:
            return _no(TOO_BIG_TO_CHANGE.format(name=work.name), "too large")
        self._plan = ProgramPlan(work.name, record.does)
        trouble = self._runs.trouble(self._store.number(work, start)) if start else ""
        python = [way for way in files if way.lower().endswith((".py", ".pyw"))]
        if work.ours and list(shown) == ["main.py"] and len(python) == 1 and not re.search(r"\bfiles?\b|\.py\b", what, re.IGNORECASE):
            messages = ai_words.change(shown["main.py"], record.wish, record.does, what, trouble)
        else:
            messages = ai_words.change_files(shown, tuple(way for way in files if way not in shown), front, record.wish, what, locked=work.ours, start=start, trouble=trouble)
        written, tries, failed = self._written(work, work.name, record.wish, messages, FAILED_CHANGE, start, files, front)
        if failed is not None:
            return failed
        if (dirty := self._not_saved(work)) is not None:  # typed while the AI was writing
            return dirty
        self._store.change(work, self._store.as_bytes(work, written), what)
        self.done(work, what)
        self._code.touched(self._store.number(work, way) for way in written)
        if work.ours:
            return self._ready(work, start if start in written else next(iter(written)), tries, NOW_CHANGED)
        self._use(work, next(iter(written)))
        return _said(OWN_CHANGED.format(name=work.name, tries=f" after {tries} tries" if tries > 1 else "", files=_listed(tuple(written)), seen=OWN_TRIED if self._runs.tried.good else OWN_ONLY_READ), "ready")

    def _shown_to_the_ai(self, work: Work, files: tuple[str, ...], front: str, start: str, what: str) -> dict[str, str]:
        """Return the files that the AI sees whole: the one in front, what it uses and what uses it, other tabs, then the rest, as far as they fit."""
        texts = {way: self._store.text(work, way) for way in files if way.lower().endswith((".py", ".pyw")) or way == front or way.rpartition("\\")[2].casefold() in what.casefold()}
        if len(texts.get(front, "")) > ai_words.MOST_CODE:
            return {}
        name = _module(front)
        tabs = {self._store.way_of(work, key) for key, _ in self._code.tabs}
        def far(way: str) -> tuple[bool, ...]:
            return (way != front, way.rpartition("\\")[2].casefold() not in what.casefold(), way != start,
                    not (re.search(rf"\b{re.escape(_module(way))}\b", texts[front]) or re.search(rf"\b{re.escape(name)}\b", texts[way])), way not in tabs)
        shown, left = {}, ai_words.MOST_CODE
        for way in sorted(texts, key=far):
            if len(texts[way]) <= left:
                shown[way] = texts[way]
                left -= len(texts[way])
        return shown

    def _written(self, work: Work | None, name: str, wish: str, messages: list[Message], failed: str, start: str, files: tuple[str, ...],
                 front: str) -> tuple[dict[str, str], int, AppAnswer | None]:
        """Let the AI write until a trial goes well; return the files and how many tries it took, or why there are none. ``start`` starts the program."""
        assert self._ai is not None
        locked = work is None or work.ours
        self._runs.forget_trial()
        if locked and not self._runs.stop_locked():
            return {}, 0, _no(FOREIGN_RUNS, "running")
        why, good = "", None  # a version that runs, but could be better: it is asked for once, and kept if nothing better comes
        for number in range(1, TRIES + 1):
            self._tell("Writing the code" if number == 1 else f"Repairing a mistake, try {number} of at most {TRIES}")
            asked, answer = self._ai.write(messages, lambda: not self._gaming())
            if self._stop.is_set() or asked is Asked.STOPPED:
                return {}, number, AppAnswer(ResultStatus.UNSUPPORTED, STOPPED, "stopped")
            if asked is Asked.LATE:
                return {}, number, _no(TOO_LONG, "too long")
            if asked is not Asked.ANSWERED:
                return {}, number, _no(GAMING if self._gaming() else NO_AI, "no ai")
            written = {"main.py": code} if work is None and (code := ai_words.code_in(answer)) else ai_words.files_in(answer, files, front)
            before = {way: self._store.text(work, way) for way in written if work is not None and way in files}
            written = {way: text for way, text in written.items() if before.get(way, "").rstrip() != text.rstrip()}
            wrong = self._mistakes(work, wish, written, files, start, locked)
            said = answer if work is not None and (len(files) > 1 or list(written) != ["main.py"]) else written.get("main.py", answer)
            if said is answer and "FILE: " in answer:
                said = answer[answer.index("FILE: "):]
            if not wrong and not (locked or self._can_be_tried(work, written, files, start)):
                return written, number, None
            if not wrong:
                self._tell("Trying it out in the lock")
                self._runs.forget_trial()
                try:
                    done = self._code.start(TRY, self._store.prepare_trial(work, self._store.as_bytes(work, written), start), wait=True)
                finally:
                    self._store.end_trial()
                tried = self._runs.tried
                if self._stop.is_set():
                    return {}, number, AppAnswer(ResultStatus.UNSUPPORTED, STOPPED, "stopped")
                if tried.good and done.status is ResultStatus.COMPLETED and good is None and number < TRIES and locked and (wrong := ai_words.doubtful(written.get(start, ""))):
                    good = written, number, tried
                    messages = ai_words.repair(messages, said, wrong)
                    continue
                if tried.good and done.status is ResultStatus.COMPLETED:
                    _LOGGER.info("A program was written after %d tries.", number)
                    return written, number, None
                if not tried.wrong:  # it could not be tried at all
                    return {}, number, replace(done, status=ResultStatus.ERROR)
                wrong = tried.wrong
            why = _kind(wrong)
            messages = ai_words.repair(messages, said, wrong)
        if good is not None:
            self._runs.tried = good[2]
            return good[0], good[1], None
        _LOGGER.info("A program was given up after %d tries.", TRIES)
        return {}, TRIES, AppAnswer(ResultStatus.ERROR, failed.format(tries=TRIES, why=why, name=name), "given up")

    def _mistakes(self, work: Work | None, wish: str, written: dict[str, str], files: tuple[str, ...], start: str, locked: bool) -> str:
        """Return what reading the written files shows to be wrong, in words for the AI."""
        if not written:
            return "There was no program in your answer, or nothing in it has changed."
        if len(written) > MOST_WRITTEN:
            return f"Change at most {MOST_WRITTEN} files."
        if wrong := ai_words.not_usable(written):
            return wrong
        own = frozenset(_module(way) for way in (*files, *written)) | frozenset(way.partition("\\")[0] for way in (*files, *written) if "\\" in way)
        for way, text in written.items():
            if way.lower().endswith((".py", ".pyw")):
                wrong = ai_words.mistakes_in(text, own, locked=locked, part=way != start)
            elif way.lower().endswith(".json"):
                wrong = ai_words.json_mistake(text)
            if wrong:
                return f"In {way}: {wrong}" if len(files) > 1 else wrong
        texts = {**{way: self._store.text(work, way) for way in files if work is not None and way.lower().endswith((".py", ".pyw"))}, **written}
        for way in written:
            if way not in files and way != start and way.lower().endswith((".py", ".pyw")) and not any(
                    re.search(rf"\b{re.escape(_module(way))}\b", text) for other, text in texts.items() if other != way):
                return f"Nothing uses the new file {way}, so nothing has changed for the person. The program starts with {start or files[0]}: change that one, and import {_module(way)} there if it is needed."
        if locked and start in written:
            whole = "\n".join((*written.values(), *(self._store.text(work, way) for way in files if work is not None and way not in written and way.endswith(".py"))))
            return ai_words.misses_files(wish, whole)
        return ""

    def _can_be_tried(self, work: Work | None, written: dict[str, str], files: tuple[str, ...], start: str) -> bool:
        """Whether a project of the user can be tried in the lock: only if it needs nothing that is not there."""
        if work is None or not start:
            return False
        own = frozenset(_module(way) for way in (*files, *written)) | frozenset(way.partition("\\")[0] for way in (*files, *written) if "\\" in way)
        texts = [written.get(way) or self._store.text(work, way) for way in {*files, *written} if way.lower().endswith((".py", ".pyw"))]
        return not ai_words.foreign_parts(texts, own)

    def _ready(self, work: Work, front: str, tries: int, words: str) -> AppAnswer:
        """Start the program for the user, and tell what is to be seen."""
        window, goes_on = self._runs.tried.window, self._runs.tried.goes_on
        name, start = work.name, self._store.start_file(work, front) or "main.py"
        self._use(work, front)
        self._tell("Starting it")
        started = self._code.start(RUN, self._store.number(work, start), wait=not (window or goes_on))
        state = self._runs.state()
        if started.status is not ResultStatus.COMPLETED:
            if state.problems and not window and not goes_on:
                return AppAnswer(ResultStatus.ERROR, WENT_WRONG.format(name=name, why=_kind(state.problems[0].text)), "went wrong")
            _LOGGER.warning("A program that went well in its trial was not started (%s).", started.reason)
            seen = NOT_STARTED
        elif window or goes_on:
            seen = WINDOW if window else GOES_ON
        else:
            lines = [one for one in state.output.strip().splitlines() if one.strip()]
            seen = WROTE.format(lines="\n".join(one[:200] for one in lines[:MOST_LINES]) + ("\n..." if len(lines) > MOST_LINES else "")) if lines else SILENT
        if ai_words.reads_files(self._store.read(name)) and not self._store.given(name):
            seen += GIVE
        return _said(words.format(name=name, tries=f" after {tries} tries" if tries > 1 else "", seen=seen), "ready")

    # -- for the page ----------------------------------------------------------------------------------------------

    def view(self) -> dict[str, object]:
        """Return what Develop shows about the present program."""
        base: dict[str, object] = {"name": "", "does": [], "step": self.step, "working": self._working, "version": 0, "versions": 0, "files": 0, "key": 0, "ours": True, "front": ""}
        if self._plan is not None:
            return {**base, "name": self._plan.name, "does": list(self._plan.does)}
        try:
            here = self._store.here()
            if here is None:
                return base
            record, front = self._store.record_of(here), self._store.open_file(here)
            return {**base, "name": here.name, "does": list(record.does), "version": record.now or 1, "versions": max(1, len(record.versions)), "ours": here.ours, "front": front,
                    "files": self._store.given(here.name) if here.ours else 0, "key": self._store.key(here.name) if here.ours else self._store.number(here, "")}
        except CodeProblem:
            return base

    def do(self, word: str) -> dict[str, object]:
        """Do what a button for the present program says: ``back`` or ``folder``. Raises ``CodeProblem``, or ``ValueError`` for another word."""
        if word not in ("back", "folder"):
            raise ValueError("not understood")
        here = self._store.here()
        if here is None:
            raise CodeProblem("No program is open.")
        if word == "back":
            return {"told": self._back(here).message}
        if not self._explorer(self._store.root(here)):
            raise CodeProblem("Windows did not show the folder.")
        return {}

    def give(self, key: int, file: str, content: bytes) -> dict[str, object]:
        """Copy a file that the user has chosen into the program ``key``."""
        try:
            name = self._store.present()
            if not name or self._store.key(name) != key:
                raise CodeProblem("Another program is open now. Please try it again.")
            given = self._store.give(name, file, content)
        except CodeProblem as problem:
            return {"problem": str(problem)}
        self._tell(self.step)
        return {"name": given}


_LOOSE = frozenset("the my a file files program project folder tab game app tool in".split())
_NOT_ITS_OWN = frozenset(("files", "appdata"))


def _listed(files: tuple[str, ...]) -> str:
    return " and ".join(filter(None, (", ".join(files[:-1]), files[-1])))


def _module(way: str) -> str:
    """Return the name with which other files use this one."""
    return way.rpartition("\\")[2].rpartition(".")[0]


def _kind(wrong: str) -> str:
    """Return the kind of a mistake in a few words, without anything of the code."""
    last = next((line for line in reversed(wrong.strip().splitlines()) if line.strip()), "")
    if "has changed" in last:
        return "the AI changed nothing"
    kind = last.partition(":")[0].strip()
    return kind if kind.isidentifier() else "it could not be read" if "module" not in last else "it needs something that is not there"


def _said(message: str, reason: str) -> AppAnswer:
    return AppAnswer(ResultStatus.COMPLETED, message, reason)


def _no(message: str, reason: str) -> AppAnswer:
    return AppAnswer(ResultStatus.UNSUPPORTED, message, reason)
