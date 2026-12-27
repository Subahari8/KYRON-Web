"""The code projects for the page (Web V1), and for the conversation (Web V2).

``do`` is called on the threads of the page's server. It understands a few fixed words with numbers that the page was given. What the
user types is only ever a folder to choose, a name for something new, or the text of a file.

``answer`` is called on EREN's request worker. Running and testing goes through the Mission Manager. The first time in a project needs
a clear yes, on the page as in the conversation. Names of files are only in EREN's answer, never in a mission or a log.
"""

from __future__ import annotations

import re
import threading
import time
from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import asdict
from typing import Protocol

from eren.conversation.code import CodeWish, understand
from eren.conversation.control import is_stop
from eren.core.contracts import ResultStatus
from eren.core.web_apps import NO, TO_EREN, YES, AppAnswer
from eren.core.web_missions import result_of
from eren.engines.code import CodeProblem, CodeProjects
from eren.engines.code_runs import ENGINE, RUN, TEST, TEST_SECONDS, TRY, CodeRuns, Problem
from eren.execution.mission_manager import MissionManager, MissionUnavailableError
from eren.execution.registry import ActionOutcome
from eren.planning.plan import Action, Plan, Step

_NUMBER = r"([1-9][0-9]{0,8})"
_SAVE = re.compile(_NUMBER + r" ([0-9a-f]{64})\n(.*)", re.DOTALL)
_WROTE = re.compile(r"([^\n]{0,200})\n([a-z0-9+#.-]{0,20})\n(.+)", re.DOTALL)
_NAMED = re.compile(_NUMBER + r" (.{1,200})")
_LINE = re.compile(_NUMBER + r" ([0-9]{1,7})")
_AGREED = re.compile(_NUMBER + r"( yes)?")
_PLAIN = re.compile(_NUMBER)
_TABS = re.compile(rf"(?:{_NUMBER}\*?(?: |$)){{0,60}}")
NOT_NOW: dict[str, object] = {"problem": "This is not possible now.", "projects": [], "recent": []}


QUESTION_SECONDS = 120.0
MOST_TOLD = 8  # problems or changes in one answer
ASK = "This program has not been allowed to run yet. It would run with your rights on this computer, and KYRON cannot lock it in yet. Shall I run it?"
ASK_ANSWER = ASK + " Please answer yes or no."
NO_PROJECT = "No code project is open. Please choose one in Develop first."
NO_FILE = "I do not know which file to run. Please open it in Develop, or say \"run\" and its name."
NOT_FOUND = "There is no file \"{name}\" in this project."
SEVERAL = "There are several files with that name. Please say it with its folder:\n{names}"
NO_MISSIONS = "Missions are not available right now, so nothing was started."
STILL = "I have not heard yet how it ended. Please look in Develop."
NO_GIT = "This project has no Git repository, so I cannot say what has changed."
GOALS = {RUN: "Run your program", TEST: "Run your tests", TRY: "Try a new program"}


class ProgramView(Protocol):
    """What is needed of ``eren.core.web_programs``."""

    def view(self) -> dict[str, object]: ...

    def do(self, word: str) -> dict[str, object]: ...

    def looked(self) -> None: ...

    def start_key(self) -> int: ...


class CodeControl:
    """What the page and the conversation may do with the user's code projects."""

    def __init__(self, projects: CodeProjects, runs: CodeRuns | None = None, missions: MissionManager | None = None, *,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._projects, self._runs, self._missions, self._clock = projects, runs, missions, clock
        self._question: tuple[float, CodeWish] | None = None
        self._closing = threading.Event()
        self._guard = threading.Lock()
        self._stop: threading.Event | None = None
        self._shown, self._show, self._wishes = 0, (0, 0), 0
        self._last_folder = ""
        self.place = ""  # the workspace that the page shows, as far as it matters here
        self.tabs: tuple[tuple[int, bool], ...] = ()  # the files that are open in Develop, and whether something in them is not saved
        self._touches = 0  # how often EREN has changed files
        self._touched: deque[int] = deque(maxlen=60)  # and which ones last: a page may miss one of two quick changes
        self.programs: ProgramView | None = None  # what the page shows about a program of EREN (Web V3)
        self._last_git: tuple[int, dict[str, object]] = (0, {"there": False})

    # -- for the facade --------------------------------------------------------------------------------------------

    def begin(self, changed: Callable[[], None]) -> None:
        """``changed`` tells the page to look again."""
        if self._runs is not None:
            self._runs.changed = changed

    @property
    def news(self) -> int:
        """A number that changes with everything that the page should show."""
        return (self._runs.news if self._runs is not None else 0) + self._shown

    def cancel(self) -> bool:
        """The user has said stop: end what EREN is waiting for here."""
        with self._guard:
            if self._stop is None:
                return False
            self._stop.set()
        if self._runs is not None:
            self._runs.stop()
        return True

    def close(self) -> None:
        """KYRON stops, and with it the user's program that it has started."""
        self._closing.set()
        if self._runs is not None:
            self._runs.close()

    def drop_question(self) -> None:
        """Another part of EREN has taken the message."""
        self._question = None

    # -- for the conversation --------------------------------------------------------------------------------------

    def answer(self, text: str) -> AppAnswer | None:
        """Answer ``text``, or return ``None`` if it has nothing to do with a code project."""
        question, self._question = self._question, None
        if self._runs is None:
            return None
        if is_stop(text) and self._runs.running:
            return self._stopped()
        if question is not None and self._clock() - question[0] < QUESTION_SECONDS:
            short = TO_EREN.sub("", " ".join(text.split())).strip(" .!?")
            if NO.fullmatch(short):
                return _said("All right, nothing was started.", "declined")
            if YES.fullmatch(short):
                try:
                    self._projects.agree(self._projects.present()[0])
                    return self._wanted(question[1])
                except CodeProblem as problem:
                    return _no(str(problem), "problem")
        wish = understand(text)
        if wish is None:
            return None
        try:
            return self._wanted(wish)
        except CodeProblem as problem:
            return _no(str(problem), "problem")

    def _wanted(self, wish: CodeWish) -> AppAnswer | None:
        assert self._runs is not None
        if wish.what == "stop":
            return self._stopped() if self._runs.running else None  # perhaps it means something else
        project, file = self._projects.present()
        if not project:
            return _no(NO_PROJECT, "no project")
        if wish.what == "open":
            return self._open(project, file, wish)
        if wish.what == "changes":
            return self._changes(project)
        if wish.what == "check":
            return self._check(project)
        if wish.what == "run":
            chosen = self._file(project, wish.name) if wish.name else self._to_run(project, file)
            if isinstance(chosen, AppAnswer):
                return chosen
            project = chosen
        if not self._projects.may_run(project):
            self._question = (self._clock(), wish)
            return _said(ASK_ANSWER, "question: run")
        return self._mission(RUN if wish.what == "run" else TEST, project)

    def _below(self) -> str:
        """The program of EREN that is in front: only its files belong together, not all programs."""
        project, file = self._projects.present()
        parts = self._projects.way(file).split("\\") if file and self._projects.is_ours(project) else []
        return parts[0] if len(parts) > 1 else ""

    def _to_run(self, project: int, file: int) -> int | AppAnswer:
        """The file the user looks at, if it is a Python file; otherwise the project's main.py."""
        if self.programs is not None and (start := self.programs.start_key()):  # a part of a project that only helps others is not started
            return start
        if file:
            path = self._projects.behind(file)[1]
            if path is not None and path.suffix.lower() in (".py", ".pyw"):
                return file
        found = self._projects.find(project, "main.py")
        return found[0] if found else _no(NO_FILE, "no file")

    def _file(self, project: int, name: str) -> int | AppAnswer:
        found = self._projects.find(project, name)
        if not found:
            return _no(NOT_FOUND.format(name=name), "no such file")
        if len(found) > 1:
            return _no(SEVERAL.format(names="\n".join(self._projects.way(one) for one in found[:MOST_TOLD])), "several files")
        return found[0]

    def _open(self, project: int, file: int, wish: CodeWish) -> AppAnswer | None:
        if not wish.name and not file:
            return None
        chosen = self._file(project, wish.name) if wish.name else file
        if isinstance(chosen, AppAnswer):
            return chosen
        self._projects.shown(chosen)
        self._shown, self._show, self._wishes = self._shown + 1, (chosen, wish.line), self._wishes + 1
        assert self._runs is not None
        self._runs.changed()
        line = f", line {wish.line}" if wish.line else ""
        return _said(f"{self._projects.way(chosen)}{line} is open in Develop.", "open")

    def _check(self, project: int) -> AppAnswer:
        assert self._runs is not None
        state = self._runs.state()
        problems = self._runs.check(project, self._below())
        if not problems and state.problems and state.what:  # the writing is right, so what the last run has found still counts
            self._runs.restore(state)
            return _said("The writing of your Python files is right, but the last " + ("run" if state.what == RUN else "tests") + " found this:\n"
                         + _lines(state.problems), "problems")
        if not problems:
            return _said("I found no mistake in the writing of your Python files. Whether they do the right thing, only running and testing shows.", "no problems")
        return _said(f"I found {len(problems)} {'mistake' if len(problems) == 1 else 'mistakes'}:\n{_lines(problems)}", "problems")

    def _changes(self, project: int) -> AppAnswer:
        assert self._runs is not None
        state = self._runs.git(project)
        if not state["there"]:
            return _no(NO_GIT, "no git")
        changes = state["changes"]
        assert isinstance(changes, list)
        if not changes:
            return _said(f"Nothing has changed since the last commit. You are on the branch {state['branch']}.", "no changes")
        more = f"\nand {len(changes) - MOST_TOLD} more" if len(changes) > MOST_TOLD else ""
        return _said(f"Since the last commit, on the branch {state['branch']}:\n" + "\n".join(f"{one['way']} ({one['how']})" for one in changes[:MOST_TOLD]) + more, "changes")

    def show(self, key: int) -> None:
        """Let Develop show a file."""
        self._projects.shown(key)
        self._shown, self._show, self._wishes = self._shown + 1, (key, 0), self._wishes + 1
        if self._runs is not None:
            self._runs.changed()

    def touched(self, keys: Iterable[int]) -> None:
        """EREN has changed, made or deleted these files: open tabs must show it."""
        self._touches += 1
        self._touched.extend(keys)
        self._shown += 1
        if self._runs is not None:
            self._runs.changed()

    def start(self, what: str, key: int, *, wait: bool) -> AppAnswer:
        """Start or try a program of EREN (``eren.core.web_programs``). Without ``wait``, only that it begins."""
        if self._runs is None or self._missions is None:
            return _no(NO_MISSIONS, "no missions")
        if wait:
            return self._mission(what, key)
        try:
            self._start(what, key, False)
        except CodeProblem as problem:
            return _no(str(problem), "problem")
        return _said("It is starting.", "starting")

    def _stopped(self) -> AppAnswer:
        assert self._runs is not None
        self._runs.stop()
        return _said("I stopped your program.", "stopped")

    def _mission(self, what: str, key: int) -> AppAnswer:
        """Hand one action over and wait for it."""
        assert self._runs is not None and self._missions is not None
        stop = self._runs.next_stop()
        with self._guard:
            self._stop = stop
        try:
            number = self._missions.submit(Plan(GOALS[what], (Step(GOALS[what], (Action(ENGINE, what, (("item", key),)),)),)))
            mission = result_of(self._missions, number, stop, self._closing, self._clock, TEST_SECONDS + 30)
        except MissionUnavailableError:
            return AppAnswer(ResultStatus.ERROR, NO_MISSIONS, "no missions")
        finally:
            with self._guard:
                self._stop = None
        done = mission.actions[0] if mission is not None else None
        if done is None or not done.message:
            return AppAnswer(ResultStatus.ERROR, STILL, "still waiting")
        status = {ActionOutcome.COMPLETED.value: ResultStatus.COMPLETED, ActionOutcome.REFUSED.value: ResultStatus.UNSUPPORTED}.get(done.outcome or "", ResultStatus.ERROR)
        problems = self._runs.state().problems if done.outcome == ActionOutcome.FAILED.value else ()
        return AppAnswer(status, done.message + (f"\n{_lines(problems)}" if problems else ""), done.outcome or "unknown")

    # -- for the page ----------------------------------------------------------------------------------------------

    def _start(self, what: str, key: int, agreed: bool) -> dict[str, object]:
        """The user has pressed Run or Test. The result comes with the news."""
        if self._runs is None or self._missions is None:
            raise CodeProblem("This is not possible now.")
        self._projects.behind(key)
        if self._projects.lock_folder(key) is not None:
            self._runs.stop_locked()
        if self._runs.running:
            raise CodeProblem("Your program is still running. Please stop it first.")
        if agreed:
            self._projects.agree(key)
        if not self._projects.may_run(key):
            return {"ask": ASK}
        self._runs.next_stop()
        try:
            self._missions.submit(Plan(GOALS[what], (Step(GOALS[what], (Action(ENGINE, what, (("item", key),)),)),)))
        except MissionUnavailableError:
            raise CodeProblem(NO_MISSIONS) from None
        return {}

    def _git(self, project: int) -> dict[str, object]:
        """Git is not asked again and again while a program is running."""
        assert self._runs is not None
        if not self._runs.running or self._last_git[0] != project:
            self._last_git = (project, self._runs.git(project) if project else {"there": False})
        return self._last_git[1]

    def _results(self) -> dict[str, object]:
        """Everything on the right side of Develop."""
        assert self._runs is not None
        state, project = self._runs.state(), self._projects.present()[0]
        key, line = self._show
        return {"run": {**asdict(state), "running": self._runs.running}, "git": self._git(project),
                "show": {"number": self._wishes, "key": key, "line": line}, "touched": {"number": self._touches, "keys": sorted(set(self._touched))}, "program": self.programs.view() if self.programs is not None else {"name": ""}}

    def do(self, what: str) -> dict[str, object]:
        """Do one thing and return its result, or a ``problem`` in words for the user.

        Raises:
            ValueError: If ``what`` is not understood.
        """
        word, _, rest = what.partition(" ")
        try:
            return self._do(word, rest)
        except CodeProblem as problem:
            return {"problem": str(problem)}

    def _do(self, word: str, rest: str) -> dict[str, object]:
        projects = self._projects
        if word == "results" and not rest and self._runs is not None:
            return self._results()
        if word == "stop" and not rest and self._runs is not None:
            return {"stopped": self._runs.stop()}
        if word in ("run", "test") and self._runs is not None and (match := _AGREED.fullmatch(rest)):
            return self._start(RUN if word == "run" else TEST, int(match[1]), match[2] is not None)
        if word == "place" and rest in ("develop", "other"):
            self.place = rest
            return {}
        if word == "tabs" and (match := _TABS.fullmatch(rest)):
            self.tabs = tuple((int(one.rstrip("*")), one.endswith("*")) for one in rest.split())
            return {}
        if word == "program" and self.programs is not None:
            return self.programs.do(rest)
        if word == "show" and not rest:
            return self._state()
        if word == "add" and rest:
            projects.add(rest)
            return self._state()
        if word == "new" and rest:
            projects.make(rest)
            return self._state()
        if word == "wrote" and (match := _WROTE.fullmatch(rest)):
            key = projects.wrote(match[1], match[2], match[3])
            return {**self._state(), "key": key, "name": projects.way(key)}
        if word == "save" and (match := _SAVE.fullmatch(rest)):
            return {"mark": projects.save(int(match[1]), match[2], match[3])}
        if word == "file" and (match := _NAMED.fullmatch(rest)):
            return {"key": projects.new_file(int(match[1]), match[2])}
        if word == "vscode" and (match := _LINE.fullmatch(rest)):
            projects.in_vscode(int(match[1]), int(match[2]))
            return {}
        if match := _PLAIN.fullmatch(rest):
            key = int(match[1])
            if word == "folder":
                lines, more = projects.look(key)
                return {"lines": [asdict(line) for line in lines], "more": more}
            if word in ("open", "look"):
                return asdict(projects.read(key, opened=word == "open"))
            if word == "now":
                projects.shown(key)
                if self.programs is not None:
                    self.programs.looked()
                return self._state()
            if word == "check" and self._runs is not None:
                self._runs.check(key, self._below())
                return {}
            if word == "project":
                projects.use(key)
                return self._state()
            if word == "forget":
                projects.forget(key)
                return self._state()
        raise ValueError("not understood")

    def _state(self) -> dict[str, object]:
        """The projects, the present one first, and its files opened last."""
        now = self._projects.projects()
        folder = now[0].folder if now else ""
        if self._runs is not None and folder != self._last_folder:
            self._runs.clear()
        self._last_folder = folder
        number = self._projects.number
        return {"projects": [{"key": number(one.folder), "name": one.folder.rpartition("\\")[2], "folder": one.folder} for one in now],
                "recent": [{"key": number(now[0].folder, way), "name": way.rpartition("\\")[2], "way": way} for way in now[0].recent] if now else []}


def _lines(problems: tuple[Problem, ...]) -> str:
    more = f"\nand {len(problems) - MOST_TOLD} more" if len(problems) > MOST_TOLD else ""
    return "\n".join((f"{one.name}, line {one.line}: " if one.name and one.line else f"{one.name}: " if one.name else "") + one.text for one in problems[:MOST_TOLD]) + more


def _said(message: str, reason: str) -> AppAnswer:
    return AppAnswer(ResultStatus.COMPLETED, message, reason)


def _no(message: str, reason: str) -> AppAnswer:
    return AppAnswer(ResultStatus.UNSUPPORTED, message, reason)
