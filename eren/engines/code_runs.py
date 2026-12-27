"""Run and test the user's code projects, and say what went wrong (Web V2): the executor and what the page shows.

* **Only fixed recipes**: one Python file of a chosen project, or its tests. The first time in a project needs a clear yes of the
  user, because it carries out the project's code.
* **A program that EREN has written** runs only in the lock, so it needs no yes to run. ``TRY`` tries a new version in a throw-away copy.
* A program that goes on, such as a game, does not hold up EREN: after a short look it runs on beside, until it ends or is stopped.
* What it writes, and names of files, are shown to the user only. They are never logged, and a mission holds a number.
* EREN learns only from the fixed names of Python's own errors.
"""

from __future__ import annotations

import ast
import builtins
import logging
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path

from eren.engines.code import CodeProblem, CodeProjects
from eren.execution.registry import ActionOutcome, ActionResult, ExecutorMetadata, PartialChanges, completed, refused
from eren.learning.operations import Operation
from eren.planning.plan import Action
from integrations.code.runner import Program, RunError, Runner

_LOGGER = logging.getLogger(__name__)

ENGINE = "CODE"
RUN, TEST, TRY = "RUN", "TEST", "TRY"
LOOK_SECONDS, TEST_SECONDS = 8.0, 180.0  # how long a mission looks at a program, and how long tests may take
TRY_SECONDS = 12.0  # a program that then still runs without an error, such as a clock, is good
OUTPUT_SECONDS = 0.4  # between two looks of the page at a running program
MOST_SHOWN = 20_000  # characters of output for the page
MOST_PROBLEMS = 50
MOST_FILES = 400  # that are checked
_NO_ERRORS = {"SystemExit", "KeyboardInterrupt", "GeneratorExit", "BaseException", "BaseExceptionGroup"}
ERRORS = frozenset(name for name, one in vars(builtins).items()
                   if isinstance(one, type) and issubclass(one, BaseException) and not issubclass(one, Warning) and name not in _NO_ERRORS)
OTHER = "another error"
_FRAME = re.compile(r'^\s*File "(.+?)", line (\d+)', re.MULTILINE)
_LAST = re.compile(r"^((?:[A-Za-z_]\w*\.)*([A-Za-z_]\w*))(?::[ ]?(.*))?$", re.MULTILINE)
AGREE = "needs a clear yes"
_TRACEBACK, _WINDOW = "Traceback (most recent call last)", "KYRON-WINDOW"


@dataclass(frozen=True)
class Problem:
    """One thing that is wrong, and where."""

    key: int  # of the file, or 0
    name: str  # of the file
    line: int
    text: str


@dataclass(frozen=True)
class State:
    """What the user may see about the last run and the last tests."""

    what: str = ""  # RUN or TEST
    name: str = ""
    ended: str = ""  # empty while it runs, then "well", "error", "stopped" or "too long"
    seconds: float = 0.0
    output: str = ""
    problems: tuple[Problem, ...] = ()
    checked: bool = False  # whether ``problems`` tells about anything at all
    tests: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class Tried:
    """What came of a trial. ``wrong``: the last words of the program, if it did not end well."""

    good: bool = False
    window: bool = False
    goes_on: bool = False  # without a window, until somebody ends it
    output: str = ""
    wrong: str = ""


class CodeRuns:
    """The executor for the Mission Manager, and the state for the page. Safe to use from several threads."""

    def __init__(self, projects: CodeProjects, runner: Runner | None = None, *, changed: Callable[[], None] = lambda: None) -> None:
        """``changed`` is called whenever the page should look again."""
        self._projects, self._runner, self.changed = projects, runner or Runner(), changed
        self._guard = threading.Lock()
        self._state = State()
        self._program: Program | None = None
        self._trial: Program | None = None
        self.no_trial = threading.Event()  # the user has said stop while a program is written; it belongs to that one program
        self.tried = Tried()
        self._ours, self._ran = False, 0  # whether the program is one of EREN, and the number of its file
        self._stop = threading.Event()
        self._closing = False
        self.news, self._told = 0, 0.0

    # -- for the Mission Manager ---------------------------------------------------------------------------------

    @property
    def metadata(self) -> ExecutorMetadata:
        return ExecutorMetadata(engine=ENGINE, name="Your code", contract_version="1", action_timeout=TEST_SECONDS + 20)

    @property
    def capabilities(self) -> frozenset[str]:
        return frozenset({RUN, TEST, TRY})

    def shutdown(self) -> None:
        """End what is running."""
        self.close()

    def operation(self, action: Action) -> Operation | None:
        """Describe ``action``, so that EREN can learn from it. There is no safe step: the same code would only fail again."""
        if action.action != RUN:
            return None  # a failed test is no problem of KYRON or Python, but the purpose of a test
        problems = {name: f"A Python program ends with the error {name}" for name in (*ERRORS, OTHER)}
        return Operation("python", "Python", "Coding", problems)

    def execute(self, action: Action) -> ActionResult:
        """Run a file or the tests, on the mission worker."""
        stop, details = self._stop, dict(action.details)
        key = details.get("item")
        if action.action not in (RUN, TEST, TRY) or set(details) != {"item"} or type(key) is not int:
            return refused("That is nothing I can do with code, so nothing was started.")
        try:
            folder, file = self._projects.behind(key)
            alone = self._projects.lock_folder(key)
            if action.action == TRY and alone is None or action.action == TEST and self._projects.is_ours(key):
                return refused("I try only programs that I have written myself, and I test them in no other way, so nothing was started.")
            if not self._projects.may_run(key):
                return refused(f"Running this project {AGREE}, so nothing was started.")
        except CodeProblem as problem:
            return refused(str(problem))
        if alone is not None:
            self.stop_locked()  # an earlier start of a program of EREN makes room for the next one
        if self.running:
            return refused("A program of yours is still running, so nothing was started. Please stop it first.")
        if stop.is_set() or self._closing:
            return refused("You stopped me before anything was started.")
        if action.action == TRY:
            assert alone is not None
            result = self._try(alone, stop, str(file.relative_to(alone)) if file is not None else "main.py")
        else:
            if action.action == RUN:
                self._ours, self._ran = alone is not None, key
            result = self._run(folder, file, alone) if action.action == RUN else self._test(folder, stop)
        _LOGGER.info("Code action %s: %s.", action.action, result.problem or result.outcome.value)
        return result

    def next_stop(self) -> threading.Event:
        """Return the sign that ends the next action."""
        self._stop = threading.Event()
        return self._stop

    # -- for the user ----------------------------------------------------------------------------------------------

    @property
    def running(self) -> bool:
        """Whether a program or tests are running now."""
        program = self._program
        return program is not None and program.code is None

    def stop(self) -> bool:
        """End the running program with all that it has started; return whether there was one."""
        trial = self._trial
        if trial is not None:
            trial.stop()
            return True
        program = self._program
        if program is None or program.code is not None:
            return False
        program.stop()
        return True

    def stop_locked(self) -> bool:
        """End a running program of EREN, whose folder is needed now; return ``False`` if a program of the user runs instead."""
        program = self._program
        if program is None or program.code is not None:
            return True
        if not self._ours:
            return False
        program.stop()
        return program.wait(5)

    def forget_trial(self) -> None:
        """The next trial must not be taken for the last one if it cannot even begin."""
        self.tried = Tried()

    def trouble(self, key: int) -> str:
        """Return the last words of a program of EREN if its last run has ended with an error, or an error was written while it ran."""
        state = self.state()
        return state.output[-2000:] if self._ran == key and _TRACEBACK in state.output else ""

    def close(self) -> None:
        """KYRON stops."""
        self._closing = True
        self.stop()

    def state(self) -> State:
        """Return what is known now."""
        with self._guard:
            now, program = self._state, self._program
            if program is not None and not now.ended:
                return State(now.what, now.name, "", program.seconds, _shown(program))
            return now

    def check(self, key: int, below: str = "") -> tuple[Problem, ...]:
        """Look for mistakes in the writing of all Python files of a project. This carries out nothing."""
        found: list[Problem] = []
        for number, name, text in self._projects.python_files(key, MOST_FILES, below):
            try:
                ast.parse(text)
            except SyntaxError as error:
                found.append(Problem(number, name, error.lineno or 0, f"{type(error).__name__}: {error.msg}"))
            except (ValueError, RecursionError, MemoryError) as error:
                found.append(Problem(number, name, 0, f"This file cannot be checked ({type(error).__name__})."))
        with self._guard:
            self._state = replace(self._state, problems=tuple(found[:MOST_PROBLEMS]), checked=True)
        self._tell()
        return tuple(found[:MOST_PROBLEMS])

    def clear(self) -> None:
        """Another project is open now: what was found in the last one says nothing about it."""
        with self._guard:
            if self._program is None or self._program.code is not None:
                self._state, self._program = State(), None

    def restore(self, state: State) -> None:
        """Show ``state`` again."""
        with self._guard:
            self._state = state
        self._tell()

    def git(self, key: int) -> dict[str, object]:
        """Return the Git state of a project: whether there is one, the branch, what has changed, and the last commits."""
        folder, _ = self._projects.behind(key)
        told = self._runner.git(folder, "status", "--porcelain=v1", "--branch", "-z")
        if told is None:
            return {"there": False}
        head, *rest = told.split("\0")
        changes, skip = [], False
        for one in rest:
            if skip or len(one) < 4:  # the old name behind a renamed file
                skip = False
                continue
            skip = one[0] in "RC"
            changes.append({"how": _how(one[:2]), "way": one[3:].replace("/", "\\")})
        commits = self._runner.git(folder, "log", "-5", "--format=%s") or ""
        branch = head.removeprefix("## ").removeprefix("No commits yet on ").split("...")[0]
        return {"there": True, "branch": branch, "changes": changes[:100], "count": len(changes), "commits": commits.splitlines()}

    # -- inside ----------------------------------------------------------------------------------------------------

    def _tell(self) -> None:
        self.news += 1
        self.changed()

    def _written(self) -> None:
        """The program has written something; a busy one must not keep the page busy."""
        now = time.monotonic()
        if now - self._told >= OUTPUT_SECONDS:
            self._told = now
            self._tell()

    def _begin(self, what: str, name: str, start: Callable[[], Program]) -> Program | ActionResult:
        try:
            program = start()
        except RunError as error:
            return ActionResult(ActionOutcome.FAILED, _not_started(error), PartialChanges.NO)
        with self._guard:
            self._state, self._program = State(what, name), program
        self._tell()
        return program

    def _run(self, folder: Path, file: Path | None, alone: Path | None = None) -> ActionResult:
        if file is None or file.suffix.lower() not in (".py", ".pyw"):
            return refused("I can only run Python files, so nothing was started.")
        program = self._begin(RUN, file.name, lambda: self._runner.locked(alone, file, self._written) if alone is not None else self._runner.run(folder, file, self._written))
        if isinstance(program, ActionResult):
            return program
        if not program.wait(LOOK_SECONDS):
            threading.Thread(target=self._when_over, args=(program, folder), name="code-end", daemon=True).start()
            return completed("Your program is running. Say \"stop the program\" to end it.")
        return self._over(program, folder)

    def _try(self, folder: Path, stop: threading.Event, start: str = "main.py") -> ActionResult:
        """Try a program in its throw-away folder. The page shows nothing of it."""
        self.tried = Tried()
        try:
            program = self._trial = self._runner.tried(folder, lambda: None, start)
        except RunError as error:
            return ActionResult(ActionOutcome.FAILED, _not_started(error), PartialChanges.NO)
        try:
            end = time.monotonic() + TRY_SECONDS
            while not program.wait(0.1) and time.monotonic() < end and _TRACEBACK not in program.output():
                if stop.is_set() or self.no_trial.is_set() or self._closing:
                    program.stop()
            over, stopped = program.code is not None, program.stopped
            program.stop()
            program.wait(5)
        finally:
            self._trial = None
        if stopped:
            return ActionResult(ActionOutcome.FAILED, "I stopped the trial.", PartialChanges.NO)
        output = program.output()
        good = _TRACEBACK not in output and (not over or program.code == 0)
        shown = output.replace(f"{_WINDOW}\n", "")
        self.tried = Tried(good, _WINDOW in output, not over, shown[-MOST_SHOWN:], "" if good else shown[-2000:] or f"The program ended with the number {program.code}.")
        if good:
            return completed("The trial went well.")
        name = next((one[2] for one in reversed(list(_LAST.finditer(output))) if one[2] in ERRORS), "")
        return ActionResult(ActionOutcome.FAILED, "The trial found a mistake" + (f": {name}." if name else "."), PartialChanges.NO)

    def _when_over(self, program: Program, folder: Path) -> None:
        program.wait(threading.TIMEOUT_MAX)
        self._over(program, folder)

    def _over(self, program: Program, folder: Path) -> ActionResult:
        """Keep and tell how a program has ended."""
        output, seconds = _shown(program), max(0.1, round(program.seconds, 1))
        if program.stopped:
            self._keep(program, "stopped")
            return ActionResult(ActionOutcome.FAILED, f"I stopped your program after {seconds} seconds.", PartialChanges.UNKNOWN)
        if program.code == 0:
            self._keep(program, "well")
            return completed(f"Your program ended well after {seconds} seconds.")
        name, words, place = self._error_in(output, folder)
        self._keep(program, "error", (Problem(*place, words),) if words else ())
        if not name:
            return ActionResult(ActionOutcome.FAILED, f"Your program ended with the number {program.code} after {seconds} seconds.", PartialChanges.UNKNOWN)
        return ActionResult(ActionOutcome.FAILED, f"Your program ended with an error after {seconds} seconds: {name}.", PartialChanges.UNKNOWN, problem=name)

    def _test(self, folder: Path, stop: threading.Event) -> ActionResult:
        results: list[Callable[[], dict[str, object] | None]] = []

        def start() -> Program:
            program, read = self._runner.test(folder, self._written)
            results.append(read)
            return program
        program = self._begin(TEST, "the tests", start)
        if isinstance(program, ActionResult):
            return program
        left = TEST_SECONDS
        while not program.wait(0.2) and left > 0:
            left -= 0.2
            if stop.is_set():
                program.stop()
        late = program.code is None
        if late:
            program.stop()
            program.wait(5)
        found = results[0]()
        if program.stopped or found is None:
            self._keep(program, "too long" if late else "stopped" if program.stopped else "error")
            return ActionResult(ActionOutcome.FAILED, f"The tests took longer than {TEST_SECONDS / 60:.0f} minutes, so I stopped them." if late
                                else "I stopped the tests." if program.stopped else "The tests ended without a result. The output shows why.", PartialChanges.UNKNOWN)
        numbers = {name: _number(found.get(name)) for name in ("passed", "failed", "skipped")}
        failures = found.get("failures")
        problems = tuple(self._failure(one, folder) for one in (failures if isinstance(failures, list) else [])[:MOST_PROBLEMS] if isinstance(one, dict))
        self._keep(program, "error" if numbers["failed"] else "well", problems, {**numbers, "tool": str(found.get("tool"))})
        if not any(numbers.values()):
            return refused("I found no tests. Tests are functions with a name like test_add, in files with a name like test_sums.py.")
        told = f"{numbers['passed']} passed, {numbers['failed']} failed" + (f", {numbers['skipped']} left out" if numbers["skipped"] else "")
        if numbers["failed"]:
            return ActionResult(ActionOutcome.FAILED, f"The tests found something: {told}.", PartialChanges.UNKNOWN)
        return completed(f"The tests are good: {told}.")

    def _failure(self, one: dict[str, object], folder: Path) -> Problem:
        key, name = self._projects.number_of(folder, folder / str(one.get("file") or "")) if one.get("file") else (0, "")
        title = str(one.get("name"))[:120].removeprefix(f"{name}: ")
        words = str(one.get("text"))[:300]
        return Problem(key, name or title, _number(one.get("line")), words if title == name or not name else f"{title}: {words}")

    def _error_in(self, output: str, folder: Path) -> tuple[str, str, tuple[int, str, int]]:
        """Return the fixed name of the error at the end of ``output``, its words, and its place in the project."""
        begin = max(output.rfind("Traceback (most recent call last)"), 0)
        frames = list(_FRAME.finditer(output, begin))
        lasts = [one for one in _LAST.finditer(output, frames[-1].end()) if one[3] is not None or one[2] in ERRORS] if frames else []
        if not lasts:
            return "", "", (0, "", 0)
        place = (0, "", 0)
        for frame in reversed(frames):
            key, name = self._projects.number_of(folder, Path(frame[1]))
            if key:
                place = (key, name, int(frame[2]))
                break
        name = lasts[0][2]
        return name if name in ERRORS else OTHER, lasts[0][0][:400], place

    def _keep(self, program: Program, ended: str, problems: tuple[Problem, ...] = (), tests: dict[str, object] | None = None) -> None:
        with self._guard:
            if self._program is program:
                before = self._state
                self._state = State(before.what, before.name, ended, program.seconds, _shown(program), problems, True, tests or {})
        self._tell()


def _not_started(error: RunError) -> str:
    why = str(error)
    if why == "no python":
        return "There is no Python on this computer that I can use, so nothing was started."
    if why == "lock: missing":
        return "The Python for my programs is missing in C:\\KYRON_WEB\\python, so nothing was started."
    if why == "lock: changed":
        return "The Python for my programs is not the known one any more, so nothing was started."
    if why.startswith("lock: "):
        return "Windows did not let me lock the program in, so nothing was started."
    return "Windows did not let me start Python, so nothing was started."


def _shown(program: Program) -> str:
    output = program.output()
    return output if len(output) <= MOST_SHOWN else "[...]\n" + output[-MOST_SHOWN:]


def _number(value: object) -> int:
    return value if type(value) is int and value >= 0 else 0


def _how(signs: str) -> str:
    if signs == "??":
        return "new"
    for sign, word in (("U", "conflict"), ("D", "deleted"), ("R", "renamed"), ("A", "new"), ("C", "new")):
        if sign in signs:
            return word
    return "changed"


__all__ = ["ENGINE", "RUN", "TEST", "TRY", "CodeRuns", "Problem", "State", "Tried"]
