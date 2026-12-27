"""EREN writes programs (Web V3; Owner decision CD-9): from a wish in everyday words to a program that the user can try.

1. A wish. EREN tells its plan in plain words, and **only a yes begins**.
2. The local coding model writes, EREN reads the code, tries it in a throw-away copy inside the lock, and lets the model repair what goes wrong,
   at most ``TRIES`` times.
3. The program is started, and the user is asked to try it. That it runs without an error does not show that it does the right thing,
   and EREN says so.
4. Every change keeps the version before, and "go back" brings it back.

``answer`` is called on EREN's request worker and never waits for the AI: what takes long is a ``Job`` for the thread of the AI's answers, so
that commands go on meanwhile. Wishes, names and code are in no log and in no mission.
"""

from __future__ import annotations

import logging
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
from eren.conversation.control import divide
from eren.conversation.programs import about_existing, more_about_it, perhaps_a_change, understand
from eren.core.contracts import ResultStatus
from eren.core.web_apps import NO, TO_EREN, YES, AppAnswer
from eren.core.web_code import CodeControl
from eren.core.web_steps import is_step, judge
from eren.engines.code import CodeProblem
from eren.engines.code_runs import RUN, TRY, CodeRuns
from eren.engines.programs import Programs

_LOGGER = logging.getLogger(__name__)

TRIES = 4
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
NOT_MINE = "I can change only programs that I have written myself, and this file belongs to a project of your own. If you want a program like it, tell me what it shall do."
NO_AI = "The local AI that writes code cannot be used now, so nothing was written. Please check my health in System."
TOO_LONG = "The program became too long for the free AI on this computer, so nothing was kept. Please ask for something smaller."
STOPPED = "I stopped. Nothing was changed."
GAMING = "Gaming Mode is on, and writing a program needs the graphics card. Say \"normal mode\" first."
BUSY = "I am still writing a program. Please wait until it is ready, or say stop."
FOREIGN_RUNS = "A program of yours is still running. Please stop it first, then I can write."
WHICH = "Which program do you mean? Please say \"show my programs\", and then for example: start the program {name}."
NONE_YET = "I have not written a program yet. Tell me for example: make a countdown timer with a window."
LISTED = "I have written these programs:\n{names}\nSay for example: start the program {first}."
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
    """What a yes begins: a new program (``plan``), or a change of ``name``."""

    asked: float
    wish: str
    plan: ProgramPlan | None = None
    name: str = ""


class ProgramControl:
    """Writes, changes, starts and brings back programs."""

    def __init__(self, programs: Programs, runs: CodeRuns, code: CodeControl, ai: Writes | None, gaming: Callable[[], bool], *,
                 explorer: Callable[[Path], bool] = lambda folder: False, clock: Callable[[], float] = time.monotonic) -> None:
        """``code`` starts programs by the Mission Manager. ``explorer`` shows a folder in Windows."""
        self._store, self._runs, self._code, self._ai = programs, runs, code, ai
        self._gaming, self._explorer, self._clock = gaming, explorer, clock
        self._guard = threading.Lock()
        self._question: _Question | None = None
        self._last: tuple[str, float] | None = None  # the program written or changed last, and when
        self._stop = threading.Event()
        self._working = False
        self.step = ""  # for the page: "Trying it (2 of 4)"
        self._plan: ProgramPlan | None = None  # that is being written now
        self.changed: Callable[[], None] = lambda: None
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
                return _said(DECLINED, "declined")
            if YES.fullmatch(short):
                return self._begin(lambda: self._build(question)) if question.plan is not None else self._begin(lambda: self._change(question.name, question.wish))
            if more := more_about_it(text):
                if question.plan is not None:
                    return self._begin(lambda: self._planned(f"{question.wish}. {more}"))
                return self._begin(lambda: self._change(question.name, more))
        wish = understand(text)
        try:
            if not judge(text) and divide(text, is_step)[1] and (wish is None or wish.what in ("new", "change") and wish.text):  # not "delete the file" or other commands
                existing = about_existing(text, self._store.names())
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
            name = self._meant()
            if not name and wish.what != "back" and self._store.foreign_file():
                return _no(NOT_MINE, "not mine")
            if not name:
                names = self._store.names()
                return _no(WHICH.format(name=names[0]), "which program") if names and wish.what != "back" else None
            if wish.what == "back":
                return self._back(name)
            return self._begin(lambda: self._change(name, wish.text or FIX))
        except CodeProblem as problem:
            return _no(str(problem), "problem")

    def perhaps(self, text: str) -> AppAnswer | None:
        """Ask whether ``text``, which nobody understood, is about the program written last."""
        with self._guard:
            last = self._last
        if last is None or self._clock() - last[1] > ABOUT_SECONDS or self._working or self._gaming() or self._ai is None or not perhaps_a_change(text):
            return None
        what = " ".join(text.split()).strip(" .!")
        with self._guard:
            self._question = _Question(self._clock(), what, name=last[0])
        return _said(CHANGE.format(name=last[0], what=what), "question: change")

    def looked(self) -> None:
        """The user has opened a file in Develop: if it is a program of EREN, "add a button" can mean it from now on."""
        try:
            name = self._store.present()
        except CodeProblem:
            return
        if name:
            with self._guard:
                self._last = name, self._clock()

    # -- the parts, on the request worker --------------------------------------------------------------------------

    def _meant(self) -> str:
        """The program that "it" means: the one in Develop, otherwise the one written last."""
        with self._guard:
            last = self._last
        now = self._store.adopt() or self._store.present()
        return now or (last[0] if last is not None and last[0] in self._store.names() else "")

    def _change_existing(self, name: str, what: str) -> AppAnswer | Job | None:
        """The user speaks of a program that is there already."""
        name = name or self._meant()
        if name:
            return self._begin(lambda: self._change(name, what))
        return _no(NOT_MINE, "not mine") if self._store.foreign_file() else None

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
        self._use(name)
        self._runs.stop_locked()
        return self._code.start(RUN, self._store.key(name), wait=True)

    def _back(self, name: str) -> AppAnswer:
        if self._working:
            return _no(BUSY, "busy")
        self._runs.stop_locked()
        undone = self._store.back(name)
        if not undone:
            return _said(FIRST_VERSION.format(name=name), "first version")
        self._use(name)
        return _said(IS_BACK.format(name=name, undone=undone.rstrip(".")), "back")

    def _use(self, name: str) -> None:
        with self._guard:
            self._last = name, self._clock()
        self._code.show(self._store.key(name))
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
        code, tries, failed = self._written("", question.wish, ai_words.first(question.wish, plan.does), FAILED_NEW)
        if failed is not None:
            return failed
        self._store.keep(name, code, "The first version", wish=question.wish, does=plan.does)
        return self._ready(name, tries, NOW_READY)

    def _change(self, name: str, what: str) -> AppAnswer:
        code, record = self._store.read(name), self._store.record(name)
        if len(code) > ai_words.MOST_CODE:
            return _no(TOO_BIG_TO_CHANGE.format(name=name), "too large")
        self._plan = ProgramPlan(name, record.does)
        trouble = self._runs.trouble(self._store.key(name))
        code, tries, failed = self._written(name, record.wish, ai_words.change(code, record.wish, record.does, what, trouble), FAILED_CHANGE)
        if failed is not None:
            return failed
        self._store.keep(name, code, what)
        return self._ready(name, tries, NOW_CHANGED)

    def _written(self, name: str, wish: str, messages: list[Message], failed: str) -> tuple[str, int, AppAnswer | None]:
        """Let the AI write until a trial goes well; return the code and how many tries it took, or why there is none."""
        assert self._ai is not None
        if not self._runs.stop_locked():
            return "", 0, _no(FOREIGN_RUNS, "running")
        why, good = "", None  # a version that runs, but could be better: it is asked for once, and kept if nothing better comes
        for number in range(1, TRIES + 1):
            self._tell(f"Writing it ({number} of {TRIES})" if number == 1 else f"Repairing it ({number} of {TRIES})")
            asked, answer = self._ai.write(messages, lambda: not self._gaming())
            if self._stop.is_set() or asked is Asked.STOPPED:
                return "", number, AppAnswer(ResultStatus.UNSUPPORTED, STOPPED, "stopped")
            if asked is Asked.LATE:
                return "", number, _no(TOO_LONG, "too long")
            if asked is not Asked.ANSWERED:
                return "", number, _no(GAMING if self._gaming() else NO_AI, "no ai")
            code = ai_words.code_in(answer)
            wrong = (ai_words.mistakes_in(code) or ai_words.misses_files(wish, code)) if code else "There was no program in your answer."
            if not wrong:
                self._tell(f"Trying it ({number} of {TRIES})")
                self._runs.forget_trial()
                try:
                    done = self._code.start(TRY, self._store.prepare_trial(name, code), wait=True)
                finally:
                    self._store.end_trial()
                tried = self._runs.tried
                if self._stop.is_set():
                    return "", number, AppAnswer(ResultStatus.UNSUPPORTED, STOPPED, "stopped")
                if tried.good and done.status is ResultStatus.COMPLETED and good is None and number < TRIES and (wrong := ai_words.doubtful(code)):
                    good = code, number, tried
                    messages = ai_words.repair(messages, code, wrong)
                    continue
                if tried.good and done.status is ResultStatus.COMPLETED:
                    _LOGGER.info("A program was written after %d tries.", number)
                    return code, number, None
                if not tried.wrong:  # it could not be tried at all
                    return "", number, replace(done, status=ResultStatus.ERROR)
                wrong = tried.wrong
            why = _kind(wrong)
            messages = ai_words.repair(messages, code, wrong)
        if good is not None:
            self._runs.tried = good[2]
            return good[0], good[1], None
        _LOGGER.info("A program was given up after %d tries.", TRIES)
        return "", TRIES, AppAnswer(ResultStatus.ERROR, failed.format(tries=TRIES, why=why, name=name), "given up")

    def _ready(self, name: str, tries: int, words: str) -> AppAnswer:
        """Start the program for the user, and tell what is to be seen."""
        window, goes_on = self._runs.tried.window, self._runs.tried.goes_on
        self._use(name)
        self._tell("Starting it")
        started = self._code.start(RUN, self._store.key(name), wait=not (window or goes_on))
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
        name = self._store.present()
        base: dict[str, object] = {"name": "", "does": [], "step": self.step, "working": self._working, "version": 0, "versions": 0, "files": 0, "key": 0}
        if self._plan is not None:
            return {**base, "name": self._plan.name, "does": list(self._plan.does)}
        if not name:
            return base
        record = self._store.record(name)
        return {**base, "name": name, "does": list(record.does), "version": record.now or 1, "versions": max(1, len(record.why)), "files": self._store.given(name),
                "key": self._store.key(name)}

    def do(self, word: str) -> dict[str, object]:
        """Do what a button for the present program says: ``back`` or ``folder``. Raises ``CodeProblem``, or ``ValueError`` for another word."""
        if word not in ("back", "folder"):
            raise ValueError("not understood")
        name = self._store.present()
        if not name:
            raise CodeProblem("No program of mine is open.")
        if word == "back":
            return {"told": self._back(name).message}
        if not self._explorer(self._store.folder(name)):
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


def _kind(wrong: str) -> str:
    """Return the kind of a mistake in a few words, without anything of the code."""
    last = next((line for line in reversed(wrong.strip().splitlines()) if line.strip()), "")
    kind = last.partition(":")[0].strip()
    return kind if kind.isidentifier() else "it could not be read" if "module" not in last else "it needs something that is not there"


def _said(message: str, reason: str) -> AppAnswer:
    return AppAnswer(ResultStatus.COMPLETED, message, reason)


def _no(message: str, reason: str) -> AppAnswer:
    return AppAnswer(ResultStatus.UNSUPPORTED, message, reason)
