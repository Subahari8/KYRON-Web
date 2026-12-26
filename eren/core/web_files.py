"""Find and open files in the conversation (Web M5-B3): search, show a numbered list, ask if needed, hand one mission over.

EREN never chooses between several files. A document or a program that is not expected needs a clear yes, and the
question names the program. What is never opened can be shown in its folder.

A question, and the numbers of the last list, belong to the next two minutes; a newer list of windows ends them. Names
of files are only in EREN's answer; the mission says "a file", and no name is logged.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from eren.conversation import windows
from eren.conversation.files import FileWish, understand
from eren.conversation.windows import number_in
from eren.core.contracts import ResultStatus
from eren.core.web_apps import NO, TO_EREN, YES, AppAnswer
from eren.core.web_missions import result_of
from eren.engines.files import ENGINE, OPEN_FILE, OPEN_FOLDER, THE_FILE, THE_FOLDER, FoundFile, SearchView, SystemFiles
from eren.execution.mission_manager import MissionManager, MissionUnavailableError
from eren.execution.registry import ActionOutcome
from eren.planning.plan import Action, Plan, Step

QUESTION_SECONDS = 120.0
MISSION_SECONDS = 40.0  # longer than any action takes

NONE_FOUND = "I found nothing like that in your workspaces."
EMPTY = ("There are no files in {where} yet, so I have nothing to show. Put a file there, for example with File Explorer: say "
         "\"open my C workspace\".")
NOTHING_SHOWN = ("I have not shown you a list of files just now, so nothing was opened. Say \"show recent files\", or "
                 "\"find\" and a name, and then the number.")
NO_LIST = "That number is not in the last list of files, so nothing was opened. Please search again."
WHICH = "Which one do you mean? Please answer with its number."
ASK_PROGRAM = "Windows would open {name} with {program}. Shall I open it there? Please answer yes or no."
NEVER = "{name} is of a kind that I never open. Shall I show its folder instead? Please answer yes or no."
NO_PROGRAM = "Windows has no program for {name}. Shall I show its folder instead? Please answer yes or no."
GONE = "{name} is not there any more, or has changed since I showed it, so nothing was opened. Please search again."
NOT_WINDOWS = ("The last list shows files, not windows, so nothing was done. Say \"show my windows\" for a list of the "
               "windows.")
NO_WORKSPACE = "The {letter} workspace is not there now, so nothing was opened."
DECLINED = "All right, nothing was opened."
SEARCH_STOPPED = "You stopped the search."
NO_MISSIONS = "Missions are not available right now, so nothing was opened."
STOPPED = "You stopped me before anything was opened."
STILL_WAITING = "I have not heard yet whether it was opened. Please have a look."


@dataclass(frozen=True)
class _Question:
    """``files``: choose one of them. With ``program``: yes or no to it; with ``folder``: yes or no to its folder."""

    files: tuple[FoundFile, ...]
    asked: float
    program: str = ""
    folder: bool = False


class FileControl:
    """Answers requests about files. ``answer`` is called on EREN's request worker only."""

    def __init__(self, files: SystemFiles, missions: MissionManager, *,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._files, self._missions, self._clock = files, missions, clock
        self._question: _Question | None = None
        self._shown: tuple[float, tuple[FoundFile, ...]] = (0.0, ())
        self._closing = threading.Event()
        self._guard = threading.Lock()
        self._stop: threading.Event | None = None

    def cancel(self) -> bool:
        """End the present search or action at once, from any thread; return whether there was one."""
        with self._guard:
            if self._stop is None:
                return False
            self._stop.set()
            return True

    def close(self) -> None:
        """KYRON stops: wait for nothing any more, and forget all files."""
        self._closing.set()
        self._files.close()

    def drop_question(self, *, numbers: bool = False) -> None:
        """Another part of EREN has taken the message, so it was no answer. ``numbers``: and it showed its own list."""
        self._question = None
        if numbers:
            self._shown = (0.0, ())

    def answer(self, text: str) -> AppAnswer | None:
        """Answer ``text``, or return ``None`` if it has nothing to do with files."""
        question, self._question = self._question, None
        if question is not None and self._clock() - question.asked < QUESTION_SECONDS:
            answer = self._reply(question, TO_EREN.sub("", " ".join(text.split())).strip(" .!?"))
            if answer is not None:
                return answer
        wish = understand(text)
        if wish is None:
            return self._number_of_a_window(text)
        if wish.what in ("number", "folder of"):
            return self._numbered(wish)
        if wish.what == "workspace":
            return self._workspace(wish.workspace)
        return self._search(wish)

    # -- finding -------------------------------------------------------------------------------------------------

    def _search(self, wish: FileWish) -> AppAnswer | None:
        stop = self._files.next_stop()
        with self._guard:
            self._stop = stop
        try:
            view = self._files.search(wish.name, extensions=wish.extensions, workspace=wish.workspace,
                                      folders=wish.folders and wish.what != "recent", files=wish.files,
                                      whole_name=wish.what == "open")
        finally:
            with self._guard:
                self._stop = None
        if view.stopped:
            return AppAnswer(ResultStatus.COMPLETED, SEARCH_STOPPED, "stopped")
        note = _note(view)
        if not view.files:
            if wish.what == "perhaps" and not note:
                return None
            if wish.what == "recent" and not wish.extensions and not note:
                where = f"your {wish.workspace} workspace" if wish.workspace else "your workspaces"
                return _no("empty", EMPTY.format(where=where))
            return _no("none found", NONE_FOUND + note)
        if wish.what == "open":
            if view.total == 1 and not note:  # otherwise there may be another one with this name
                return self._open(view.files[0])
            return self._ask_which(view.files, _more(view) + note)
        self._remember(view.files)
        title = "Changed last:" if wish.what == "recent" else f"Found: {view.total}"
        return AppAnswer(ResultStatus.COMPLETED, f"{title}\n{_lines(view.files)}"
                         + ("" if wish.what == "recent" else _more(view)) + note
                         + "\nSay for example \"open 1\" or \"open the folder of 1\".", "list")

    def _workspace(self, letter: str) -> AppAnswer:
        found = tuple(one for one in map(self._files.workspace, letter or "CE") if one is not None)
        if not found:
            return _no("no workspace", NO_WORKSPACE.format(letter=letter) if letter else
                       "Your workspaces are not there now, so nothing was opened.")
        return self._open(found[0]) if letter else self._ask_which(found, "")

    def _numbered(self, wish: FileWish) -> AppAnswer:
        when, shown = self._shown
        if not shown or self._clock() - when >= QUESTION_SECONDS:
            return _no("no list", NOTHING_SHOWN)  # the model could only say that it cannot open anything
        if wish.number > len(shown):
            return _no("no such number", NO_LIST)
        file = shown[wish.number - 1]
        return self._open(file) if wish.what == "number" else self._folder_of(file)

    def _number_of_a_window(self, text: str) -> AppAnswer | None:
        """"Close 2" after a list of files must not close a window of an older list."""
        when, shown = self._shown
        if not shown or self._clock() - when >= QUESTION_SECONDS:
            return None
        wish = windows.understand(text)
        if wish is None or wish.target is not windows.Target.NUMBER or wish.says_window:
            return None
        return _no("a list of files", NOT_WINDOWS)

    def _ask_which(self, files: tuple[FoundFile, ...], more: str) -> AppAnswer:
        self._remember(files)
        self._question = _Question(files, self._clock())
        return AppAnswer(ResultStatus.COMPLETED, f"{WHICH}\n{_lines(files)}{more}", "question: which")

    def remember(self, files: tuple[FoundFile, ...]) -> None:
        """Another part of EREN has shown a list of files; its numbers count now."""
        self._question = None
        self._remember(files)

    def last_shown(self) -> tuple[FoundFile, ...]:
        """Return the files of the last list, as long as its numbers count."""
        when, shown = self._shown
        return shown if self._clock() - when < QUESTION_SECONDS else ()

    def _remember(self, files: tuple[FoundFile, ...]) -> None:
        self._shown = (self._clock(), files)

    def _reply(self, question: _Question, text: str) -> AppAnswer | None:
        """Return what follows from ``text`` as the answer to ``question``, or ``None`` if it is something else."""
        if NO.fullmatch(text):
            return AppAnswer(ResultStatus.COMPLETED, DECLINED, "declined")
        yes = YES.fullmatch(text) is not None
        if question.folder:
            return self._folder_of(question.files[0]) if yes else None
        if question.program:
            if not yes:
                return None
            self._files.agree(question.files[0].key, question.program)
            return self._mission(question.files[0])
        number = number_in(text)
        if number > len(question.files):
            self._question = question
            return _no("no such number", NO_LIST)
        if number:
            return self._open(question.files[number - 1])
        if yes:
            self._question = question
            return AppAnswer(ResultStatus.COMPLETED, "Please answer with the number. Nothing was opened yet.",
                             "question again")
        return None

    # -- opening -------------------------------------------------------------------------------------------------

    def _open(self, file: FoundFile) -> AppAnswer:
        verdict = self._files.may_open(file.key)
        name = f"\"{file.name}\""
        if verdict.what == "open":
            return self._mission(file)
        if verdict.what == "gone":
            return _no("gone", GONE.format(name=name))
        if verdict.what == "ask":
            self._question = _Question((file,), self._clock(), program=verdict.program)
            return AppAnswer(ResultStatus.COMPLETED, ASK_PROGRAM.format(name=name, program=verdict.program),
                             "question: program")
        self._question = _Question((file,), self._clock(), folder=True)
        text = NEVER if verdict.what == "never" else NO_PROGRAM
        return AppAnswer(ResultStatus.COMPLETED, text.format(name=name), "question: folder")

    def _folder_of(self, file: FoundFile) -> AppAnswer:
        folder = self._files.folder_of(file.key)
        return self._mission(folder) if folder is not None else _no("gone", GONE.format(name=f"\"{file.name}\""))

    def _mission(self, file: FoundFile) -> AppAnswer:
        """Hand one action over. The mission is saved to disk, so it holds the key and no name."""
        goal, what = ("Open a folder", OPEN_FOLDER) if file.is_folder else ("Open a file", OPEN_FILE)
        stop = self._files.next_stop()
        with self._guard:
            self._stop = stop
        try:
            number = self._missions.submit(Plan(goal, (Step(goal, (Action(ENGINE, what, (("item", file.key),)),)),)))
            mission = result_of(self._missions, number, stop, self._closing, self._clock, MISSION_SECONDS)
        except MissionUnavailableError:
            return AppAnswer(ResultStatus.ERROR, NO_MISSIONS, "no missions")
        finally:
            with self._guard:
                self._stop = None
        done = mission.actions[0] if mission is not None else None
        if stop.is_set() and mission is not None and not done.message:
            return AppAnswer(ResultStatus.COMPLETED, STOPPED, "stopped")  # it never began
        if done is None or not done.message:
            return AppAnswer(ResultStatus.ERROR, STILL_WAITING, "still waiting")
        status = {ActionOutcome.COMPLETED.value: ResultStatus.COMPLETED,
                  ActionOutcome.REFUSED.value: ResultStatus.UNSUPPORTED}.get(done.outcome or "", ResultStatus.ERROR)
        text = done.message.replace(THE_FOLDER if file.is_folder else THE_FILE, f"\"{file.name}\"", 1)
        return AppAnswer(status, text, done.outcome or "unknown")


def _lines(files: tuple[FoundFile, ...]) -> str:
    return "\n".join(f"{number}. {_line(file)}" for number, file in enumerate(files, 1))


def _line(file: FoundFile) -> str:
    if file.is_folder:
        return f"{file.name} (folder, {file.place})"
    try:
        changed = f"{datetime.fromtimestamp(file.changed):%Y-%m-%d %H:%M}"
    except (OSError, OverflowError, ValueError):
        changed = "date unknown"
    return f"{file.name} ({file.place}, {changed}, {_size(file.size)})"


def _size(size: float) -> str:
    if size < 1024:
        return f"{size:.0f} bytes"
    for unit in ("KB", "MB", "GB"):
        size /= 1024
        if size < 1024:
            break
    return f"{size:.1f} {unit}"


def _more(view: SearchView) -> str:
    more = view.total - len(view.files)
    return f"\nand {more} more. Please search for a longer name to see fewer." if more > 0 else ""


def _note(view: SearchView) -> str:
    missing = "".join(f"\nThe {letter} workspace is not there now, so I could not search it." for letter in view.missing)
    return missing + ("\nThe search was not complete: there are more files than I could look at, or a folder could not be "
                      "read." if view.incomplete else "")


def _no(reason: str, message: str) -> AppAnswer:
    return AppAnswer(ResultStatus.UNSUPPORTED, message, reason)
