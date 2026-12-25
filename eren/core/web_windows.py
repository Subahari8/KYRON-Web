"""Manage open windows in the conversation (Web M5-B1): find the window, ask if it is not clear, hand one mission over.

EREN never chooses between several windows. "This window" is the one used before KYRON; if it is gone, EREN asks. A
window that is only found by its title is offered, not taken. Closing a Brave window needs a clear yes.

A question, and the numbers of the last list, belong to the next two minutes. Any message that is no answer drops the
question. Titles of windows are only in EREN's answer; the mission says "a window", and no title is logged.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from eren.conversation.apps import named
from eren.conversation.windows import Target, WindowWish, number_in, understand
from eren.core.contracts import ResultStatus
from eren.core.web_apps import NO, TO_EREN, YES, AppAnswer
from eren.core.web_missions import result_of
from eren.engines.apps import APPS
from eren.engines.windows import CLOSE, ENGINE, MAXIMISE, MINIMISE, RESTORE, SWITCH, THE_WINDOW, OpenWindow, OpenWindows
from eren.execution.mission_manager import MissionManager, MissionUnavailableError
from eren.execution.registry import ActionOutcome
from eren.planning.plan import Action, Plan, Step

QUESTION_SECONDS = 120.0
MISSION_SECONDS = 30.0  # longer than any action takes
MOST_LISTED = 25
LONGEST_TITLE = 90

_LOGGER = logging.getLogger(__name__)
_ACTIONS = {"minimise": MINIMISE, "maximise": MAXIMISE, "restore": RESTORE, "switch": SWITCH, "close": CLOSE}
_GOALS = {MINIMISE: "Minimise a window", MAXIMISE: "Maximise a window", RESTORE: "Restore a window",
          SWITCH: "Switch to a window", CLOSE: "Close a window"}

NONE_OPEN = "I see no open window that I may manage."
NONE_OF = "I see no open window of {name}. I opened nothing."
NONE_SUCH = "I see no open window like that, so nothing was done. Say \"show my windows\" for a list."
NO_BEFORE = ("I cannot tell which window you used before KYRON, or it is gone. Please name it, or say \"show my windows\". "
             "Nothing was done.")
ONE_ONLY = "I manage one window at a time, so nothing was done. Please name one, or say \"show my windows\"."
NO_NUMBER = "That number is not in the last list, so nothing was done. Say \"show my windows\" for a new one."
DECLINED = "All right, nothing was done."
CLOSE_HOST = ("That is the {name} window that shows KYRON. Closing it closes this page and all its other tabs; KYRON itself "
              "goes on running. Shall I really close it? Please answer yes or no.")
CLOSE_BROWSER = "Closing this Brave window closes all its tabs: {window}. Shall I close it? Please answer yes or no."
NO_MISSIONS = "Missions are not available right now, so nothing was done."
STOPPED = "You stopped me before anything was done with the window."
STILL_WAITING = "I have not heard yet what happened to the window. Please have a look."


@dataclass(frozen=True)
class _Question:
    """``windows``: choose one of them. Exactly one and ``sure``: yes or no."""

    action: str
    windows: tuple[OpenWindow, ...]
    asked: float
    sure: bool = False


class WindowControl:
    """Answers requests about open windows. ``answer`` is called on EREN's request worker only."""

    def __init__(self, windows: OpenWindows, missions: MissionManager, *,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._windows, self._missions, self._clock = windows, missions, clock
        self._question: _Question | None = None
        self._shown: tuple[float, tuple[OpenWindow, ...]] = (0.0, ())
        self._closing = threading.Event()
        self._guard = threading.Lock()
        self._stop: threading.Event | None = None

    def begin(self) -> None:
        """KYRON starts."""
        self._windows.begin()

    def cancel(self) -> bool:
        """End the present action at once, from any thread; return whether there was one."""
        with self._guard:
            if self._stop is None:
                return False
            self._stop.set()
            return True

    def close(self) -> None:
        """KYRON stops: wait for nothing any more, and forget all windows."""
        self._closing.set()
        self._windows.close()

    def drop_question(self) -> None:
        """Another part of EREN has taken the message, so it was no answer."""
        self._question = None

    def answer(self, text: str) -> AppAnswer | None:
        """Answer ``text``, or return ``None`` if it has nothing to do with open windows."""
        question, self._question = self._question, None
        if question is not None and self._clock() - question.asked < QUESTION_SECONDS:
            answer = self._reply(question, TO_EREN.sub("", " ".join(text.split())).strip(" .!?"))
            if answer is not None:
                return answer
        wish = understand(text)
        if wish is None:
            return None
        if wish.what == "list":
            return self._list(wish)
        if wish.target is Target.THIS:
            return self._this(wish)
        if wish.target in (Target.ALL, Target.SEVERAL):
            return _no("several", ONE_ONLY)
        if wish.target is Target.NUMBER:
            return self._numbered(wish)
        return self._named(wish)

    # -- which window ------------------------------------------------------------------------------------------

    def _list(self, wish: WindowWish) -> AppAnswer | None:
        everything = self._windows.all()
        if not wish.text:
            return self._show(everything) if everything else _no("none open", NONE_OPEN)
        apps = named(wish.text)
        found = _of(everything, wish.text, apps)
        if found:
            return self._show(found)
        return _no("none of it", NONE_OF.format(name=_either(apps) or "that application"))

    def _show(self, windows: tuple[OpenWindow, ...]) -> AppAnswer:
        shown = self._remember(windows)
        more = len(windows) - len(shown)
        text = "Open windows:\n" + _numbered(shown) + (f"\nand {more} more" if more else "")
        return AppAnswer(ResultStatus.COMPLETED, text, "list")

    def _this(self, wish: WindowWish) -> AppAnswer:
        window = self._windows.before_kyron()
        if window is None:
            return _no("no window before", NO_BEFORE)
        if wish.what == "active":
            return AppAnswer(ResultStatus.COMPLETED, f"Before KYRON you used: {_line(window)}", "active")
        return self._do(_ACTIONS[wish.what], window)

    def _numbered(self, wish: WindowWish) -> AppAnswer | None:
        when, shown = self._shown
        if not shown or self._clock() - when >= QUESTION_SECONDS:
            return _no("no list", NO_NUMBER) if wish.says_window else None
        if wish.number > len(shown):
            return _no("no such number", NO_NUMBER)
        return self._do(_ACTIONS[wish.what], shown[wish.number - 1])

    def _named(self, wish: WindowWish) -> AppAnswer | None:
        action, apps, everything = _ACTIONS[wish.what], named(wish.text), self._windows.all()
        found = _of(everything, wish.text, apps)
        if len(found) == 1:
            return self._do(action, found[0])
        if found:
            return self._ask_which(action, found)
        if apps:
            return _no("none of it", NONE_OF.format(name=_either(apps)))
        if not wish.says_window:
            return None  # "minimise the risk"
        by_title = tuple(window for window in everything if wish.text.casefold() in window.title.casefold())
        if by_title and len(wish.text) > 2:  # a title can say anything, so the user decides
            return self._ask_which(action, by_title)
        return _no("none such", NONE_SUCH)

    def _ask_which(self, action: str, windows: tuple[OpenWindow, ...]) -> AppAnswer:
        shown = self._remember(windows)
        self._question = _Question(action, shown, self._clock())
        return AppAnswer(ResultStatus.COMPLETED,
                         "Which window do you mean? Please answer with its number.\n" + _numbered(shown), "question: which")

    def _remember(self, windows: tuple[OpenWindow, ...]) -> tuple[OpenWindow, ...]:
        shown = windows[:MOST_LISTED]
        self._shown = (self._clock(), shown)
        return shown

    def _reply(self, question: _Question, text: str) -> AppAnswer | None:
        """Return what follows from ``text`` as the answer to ``question``, or ``None`` if it is something else."""
        if NO.fullmatch(text):
            return AppAnswer(ResultStatus.COMPLETED, DECLINED, "declined")
        if question.sure:
            if YES.fullmatch(text) is None:
                return None
            self._windows.agree_to_close(question.windows[0].key)
            return self._mission(question.action, question.windows[0])
        number = number_in(text)
        if number:
            if number > len(question.windows):
                self._question = question
                return _no("no such number", NO_NUMBER)
            return self._do(question.action, question.windows[number - 1])
        if YES.fullmatch(text):
            self._question = question
            return AppAnswer(ResultStatus.COMPLETED, "Please answer with the number of the window. Nothing was done yet.",
                             "question again")
        return None

    # -- acting --------------------------------------------------------------------------------------------------

    def _do(self, action: str, window: OpenWindow) -> AppAnswer:
        if action == CLOSE and (window.shows_kyron or window.is_brave):
            self._question = _Question(action, (window,), self._clock(), sure=True)
            text = CLOSE_HOST.format(name=window.name) if window.shows_kyron else CLOSE_BROWSER.format(window=_line(window))
            return AppAnswer(ResultStatus.COMPLETED, text, "question: close")
        return self._mission(action, window)

    def _mission(self, what: str, window: OpenWindow) -> AppAnswer:
        """Hand one action over. The mission is saved to disk, so it holds the key and no name or title."""
        goal, stop = _GOALS[what], self._windows.next_stop()
        action = Action(ENGINE, what, (("window", window.key),))
        with self._guard:
            self._stop = stop
        try:
            number = self._missions.submit(Plan(goal, (Step(goal, (action,)),)))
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
        return AppAnswer(status, done.message.replace(THE_WINDOW, window.name, 1), done.outcome or "unknown")


def _of(windows: tuple[OpenWindow, ...], text: str, apps: tuple[str, ...]) -> tuple[OpenWindow, ...]:
    """The windows of the application that ``text`` names: an approved one, or any other by its own name."""
    if apps:
        return tuple(window for window in windows if window.app in apps)
    wanted = text.casefold().split()
    if not wanted:
        return ()
    exact = tuple(window for window in windows if window.name.casefold().split() == wanted)
    return exact or tuple(window for window in windows if not window.app and len(text) > 2 and (
        set(wanted) <= set(window.name.casefold().split())))


def _line(window: OpenWindow) -> str:
    title = window.title
    for ending in (f" - {window.name}", f" \u2013 {window.name}", f" \u2014 {window.name}"):
        title = title.removesuffix(ending)
    if len(title) > LONGEST_TITLE:
        title = title[:LONGEST_TITLE].rstrip() + "..."
    marks = [words for words, so in (("shows KYRON", window.shows_kyron), ("minimised", window.minimised),
                                     ("used before KYRON", window.in_use), ("on another desktop", window.elsewhere)) if so]
    return window.name + (f": {title}" if title and title.casefold() != window.name.casefold() else "") + (
        f" ({', '.join(marks)})" if marks else "")


def _numbered(windows: tuple[OpenWindow, ...]) -> str:
    return "\n".join(f"{number}. {_line(window)}" for number, window in enumerate(windows, 1))


def _either(apps: tuple[str, ...]) -> str:
    return " or ".join(APPS[app] for app in apps)


def _no(reason: str, message: str) -> AppAnswer:
    return AppAnswer(ResultStatus.UNSUPPORTED, message, reason)
