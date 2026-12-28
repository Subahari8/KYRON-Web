"""Open applications in the conversation (Web M5-A): ask what must be asked, then hand one mission over.

The way is always the same: the application must be in the list, be installed and be ON. If it is OFF, EREN asks for the
permission; if it is open already, EREN asks whether to switch or to open another window. Only then a mission with one
fixed action goes to the Mission Manager, and the answer is what its executor has really seen.

The user can end the waiting at any moment (``cancel``). That closes nothing: once Windows has been asked, the
application may still open, and the answer says so.

This module sees no launcher: it gets ``Applications`` from ``eren.engines.apps`` and the Mission Manager.

A question belongs to the next message only and is forgotten after two minutes. Any other message drops it: silence or
an unclear answer is never a yes. Nothing of this reaches the AI model, and no answer of the model comes here.

Web addresses are no missions (ADR-011 D10), so that what was searched for is not saved in the mission history.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from enum import Enum
from pathlib import Path

from eren.conversation.apps import WishKind, named, understand
from eren.core.contracts import ResultStatus
from eren.core.web_choices import Menu
from eren.core.web_missions import result_of
from eren.engines.apps import (
    APPS,
    ENGINE,
    OPEN,
    OPEN_ANOTHER,
    OPEN_HIDDEN,
    SWITCH,
    Applications,
    AppsView,
    Now,
    SettingsProblem,
)
from eren.engines.web import WebCommands, WebStatus
from eren.execution.mission_manager import MissionManager, MissionUnavailableError
from eren.execution.models import MissionSnapshot
from eren.execution.registry import ActionOutcome, ActionResult
from eren.planning.plan import Action, Plan, Step

_LOGGER = logging.getLogger(__name__)

QUESTION_SECONDS = 120.0
MISSION_SECONDS = 240.0  # longer than any start waits for its window, also if EREN looks longer (Web L2)

RECORDING = (" In OpenShot choose View, then Recording View, and press Record when you are ready. I cannot press it for "
             "you, so nothing is being recorded yet.")
CLEAR_RECORDING = ("Do you mean a video or sound recording? Then I open OpenShot for you. Please answer yes or no. Nothing was "
                   "opened yet.")
UNKNOWN = "That is not one of the applications I may open, so nothing was opened. You find them in System, under Applications."
SEVERAL = "I can do only one thing at a time so far, so nothing was opened. Say for example: open {name}."
DECLINED = "All right, nothing was opened."
UNCLEAR = "Please answer with {words}. Nothing was done yet."
NOT_CHANGED = "{problem} So nothing was opened. You can see it in System, under Applications."
STOPPED = "I stopped waiting for {name}. It may still open, or be open already. I closed nothing."
NO_MISSIONS = "Missions are not available right now, so nothing was opened."
STILL_WAITING = "I have not heard yet whether {name} opened. Please have a look."

TO_EREN = re.compile(r"^(?:hey )?eren[ ,:]+", re.IGNORECASE)
YES = re.compile(r"(?:yes|yeah|yep|yup|sure|ok|okay|of course|go ahead|do it|please do|enable it|turn it on|allow it)"
                 r"(?:[ ,]+(?:please|eren|do it|go ahead|open it|enable it))*", re.IGNORECASE)
NO = re.compile(r"(?:no|nope|nah|cancel|stop|never ?mind|leave it|forget it|don'?t|do not|neither|nothing)"
                r"(?:[ ,]+(?:thanks|thank you|please|eren|open it|do it|enable it|that))*", re.IGNORECASE)
_SWITCH = re.compile(r"(?:please )?(?:switch|switch (?:to )?(?:it|that|the (?:existing|open|old) (?:one|window))|"
                     r"(?:the |use the )?(?:existing|open|old)(?: one| window)?)(?: please)?", re.IGNORECASE)
_ANOTHER = re.compile(r"(?:please )?(?:open )?(?:a |an )?(?:new|another|second)(?: one| window)?(?: please)?", re.IGNORECASE)


@dataclass(frozen=True)
class AppNow:
    """One application now, for another part of EREN."""

    on: bool
    closed: bool
    obstacle: str = ""


@dataclass(frozen=True)
class AppAnswer:
    """EREN's answer; ``reason`` is a fixed word for the log."""

    status: ResultStatus
    message: str
    reason: str
    menu: Menu | None = None  # the options that belong to it


class _Ask(Enum):
    RECORDING = "recording"
    WHICH = "which"
    ENABLE = "enable"
    RUNNING = "running"


@dataclass(frozen=True)
class _Wanted:
    """What will be done once every question is answered."""

    app: str
    recording: bool = False
    address: str | None = None
    done: str = ""  # what to say about an address that was handed over


@dataclass(frozen=True)
class _Question:
    kind: _Ask
    asked: float
    wanted: _Wanted | None = None
    apps: tuple[str, ...] = ()


class AppControl:
    """Answers requests for applications. ``answer`` is called on EREN's request worker only."""

    def __init__(self, applications: Applications, missions: MissionManager, sites: Path | None = None, *,
                 clock: Callable[[], float] = time.monotonic) -> None:
        """``sites`` is the user's list of web sites; without it there are no web commands. Performs no I/O."""
        self._applications, self._missions = applications, missions
        self._address: str | None = None
        self._web = WebCommands(sites, opener=self._keep) if sites is not None else None
        self._clock = clock
        self._question: _Question | None = None
        self._closing = threading.Event()
        self._guard = threading.Lock()
        self._stop: threading.Event | None = None  # of the action that is being done now

    def begin(self) -> None:
        """KYRON starts: make the settings if there are none yet, with everything OFF."""
        self._applications.begin()

    def view(self) -> AppsView:
        """Return the approved applications for the page; from any thread."""
        return self._applications.view()

    def set_on(self, app: str, on: bool) -> None:
        """Turn one application ON or OFF for EREN; from any thread. Raises as ``AppSettings.set``."""
        self._applications.set_on(app, on)

    def reset(self) -> None:
        """Start again with everything OFF; from any thread. Raises as ``AppSettings.reset``."""
        self._applications.reset()

    def cancel(self) -> bool:
        """End the waiting for an application at once, from any thread; return whether there was one."""
        with self._guard:
            if self._stop is None:
                return False
            self._stop.set()
            return True

    def close(self) -> None:
        """KYRON stops: wait for nothing any more."""
        self._closing.set()
        self._applications.close()

    def state(self, app: str) -> AppNow:
        """Return whether an application may be opened, is open, and what stands in the way; from any thread."""
        obstacle = self._applications.obstacle(app) or self._applications.settings_problem()
        now, hidden = self._applications.now(app) if not obstacle else (Now.CLOSED, "")
        return AppNow(self._applications.is_on(app), now is Now.CLOSED, obstacle or (hidden if now is Now.NOT_VISIBLE else ""))

    def turn_on_and_start(self, app: str) -> str:
        """After a yes to exactly this: turn the application ON and, if it is closed, start it in the background; return why that did not work, or an empty text."""
        try:
            self._applications.set_on(app, True)
        except SettingsProblem as problem:
            return NOT_CHANGED.format(problem=problem)
        if not self.state(app).closed:
            return ""
        opened = self._mission(OPEN_HIDDEN, _Wanted(app))
        return "" if opened.reason == "completed" else opened.message

    def drop_question(self) -> None:
        """Another part of EREN has taken the message, so it was no answer."""
        self._question = None

    def answer(self, text: str) -> AppAnswer | None:
        """Answer ``text``, or return ``None`` if it has nothing to do with applications."""
        question, self._question = self._question, None
        if question is not None and self._clock() - question.asked < QUESTION_SECONDS:
            answer = self._reply(question, TO_EREN.sub("", " ".join(text.split())).strip(" .!?"))
            if answer is not None:
                return answer
        wish = understand(text)
        if wish is not None and wish.kind is not WishKind.UNKNOWN:
            if wish.kind is WishKind.SEVERAL:
                return _no("several", SEVERAL.format(name=APPS[wish.apps[0]]))
            if len(wish.apps) > 1:
                return self._ask_which(wish.apps)
            if wish.kind is WishKind.PERHAPS_RECORD:
                return self._ask(_Ask.RECORDING, CLEAR_RECORDING, _Wanted("openshot", recording=True))
            return self._open(_Wanted(wish.apps[0], recording=wish.kind is WishKind.RECORD))
        found = self._find_address(text)
        if found is not None:
            return found
        return _no("unknown", UNKNOWN) if wish is not None else None

    # -- questions -------------------------------------------------------------------------------------

    def _ask(self, kind: _Ask, message: str, wanted: _Wanted | None = None, apps: tuple[str, ...] = ()) -> AppAnswer:
        self._question = _Question(kind, self._clock(), wanted, apps)
        return AppAnswer(ResultStatus.COMPLETED, message, f"question: {kind.value}")

    def _ask_which(self, apps: tuple[str, ...]) -> AppAnswer:
        return self._ask(_Ask.WHICH, f"Which one: {_either([APPS[app] for app in apps])}?", apps=apps)

    def _reply(self, question: _Question, text: str) -> AppAnswer | None:
        """Return what follows from ``text`` as the answer to ``question``, or ``None`` if it is something else."""
        if NO.fullmatch(text):
            return AppAnswer(ResultStatus.COMPLETED, DECLINED, "declined")
        yes = YES.fullmatch(text) is not None
        if question.kind is _Ask.WHICH:
            chosen = tuple(app for app in named(text) if app in question.apps)
            if len(chosen) == 1:
                return self._open(_Wanted(chosen[0]))
            return self._again(question, _either([APPS[app] for app in question.apps])) if yes else None
        wanted = question.wanted
        if wanted is None:
            return None
        if question.kind is _Ask.RECORDING:
            return self._open(wanted) if yes else None
        if question.kind is _Ask.ENABLE:
            return self._enable(wanted) if yes else None
        if _SWITCH.fullmatch(text) or (yes and not self._applications.can_open_another(wanted.app)):
            return self._mission(SWITCH, wanted)
        if _ANOTHER.fullmatch(text) and self._applications.can_open_another(wanted.app):
            return self._mission(OPEN_ANOTHER, wanted)
        return self._again(question, "\"switch\", \"new window\" or \"no\"") if yes else None

    def _again(self, question: _Question, words: str) -> AppAnswer:
        self._question = replace(question, asked=self._clock())
        return AppAnswer(ResultStatus.COMPLETED, UNCLEAR.format(words=words), "question again")

    def _enable(self, wanted: _Wanted) -> AppAnswer:
        try:
            self._applications.set_on(wanted.app, True)
        except SettingsProblem as problem:
            return AppAnswer(ResultStatus.ERROR, NOT_CHANGED.format(problem=problem), "not saved")
        answer = self._open(wanted)
        return replace(answer, message=f"{APPS[wanted.app]} is ON for me now. {answer.message}")

    # -- opening ---------------------------------------------------------------------------------------

    def _open(self, wanted: _Wanted) -> AppAnswer:
        app, name = wanted.app, APPS[wanted.app]
        if obstacle := self._applications.obstacle(app):
            return _no("cannot be opened", obstacle)
        if problem := self._applications.settings_problem():
            return _no("settings", NOT_CHANGED.format(problem=problem))
        if not self._applications.is_on(app):
            return self._ask(_Ask.ENABLE, f"{name} is OFF for me. Shall I turn it ON and open it?", wanted)
        if wanted.address is not None:
            return self._open_address(wanted)
        now, hidden = self._applications.now(app)
        if now is Now.OPEN:
            if not self._applications.can_open_another(app):
                return self._ask(_Ask.RUNNING, f"{name} is open already. Shall I switch to it? I cannot reliably open a "
                                 "second one.", wanted)
            return self._ask(_Ask.RUNNING, f"{name} is open already. Shall I switch to it, or open a new window?", wanted)
        if now is Now.NOT_VISIBLE:
            return _no("no window", hidden)
        return self._mission(OPEN, wanted)

    def _mission(self, what: str, wanted: _Wanted) -> AppAnswer:
        """Hand one action over and wait for what the executor has seen."""
        name = APPS[wanted.app]
        title = {OPEN: f"Open {name}", OPEN_ANOTHER: f"Open another window of {name}", OPEN_HIDDEN: f"Start {name} in the background", SWITCH: f"Switch to {name}"}[what]
        action = Action(ENGINE, what, (("app", wanted.app),))
        with self._stoppable() as stop:
            try:
                number = self._missions.submit(Plan(title, (Step(title, (action,)),)))
            except MissionUnavailableError:
                return AppAnswer(ResultStatus.ERROR, NO_MISSIONS, "no missions")
            mission = self._result_of(number, stop)
        done = mission.actions[0] if mission is not None else None
        if stop.is_set() and (done is None or done.outcome == ActionOutcome.COMPLETED.value):
            return AppAnswer(ResultStatus.COMPLETED, STOPPED.format(name=name), "stopped")  # no success is claimed
        if mission is None or done is None:
            return AppAnswer(ResultStatus.ERROR, STILL_WAITING.format(name=name), "still waiting")
        if done.outcome == ActionOutcome.COMPLETED.value:
            return AppAnswer(ResultStatus.COMPLETED, done.message + (RECORDING if wanted.recording else ""), "completed")
        status = ResultStatus.UNSUPPORTED if done.outcome == ActionOutcome.REFUSED.value else ResultStatus.ERROR
        return AppAnswer(status, done.message or mission.failure or STILL_WAITING.format(name=name),
                         done.outcome or mission.status.value)

    @contextmanager
    def _stoppable(self) -> Iterator[threading.Event]:
        """While this lasts, ``cancel`` ends this action, and no other one."""
        stop = self._applications.next_stop()
        with self._guard:
            self._stop = stop
        try:
            yield stop
        finally:
            with self._guard:
                self._stop = None

    def _result_of(self, number: str, stop: threading.Event) -> MissionSnapshot | None:
        """Wait for the end of the mission, but only a moment once the user has stopped it."""
        return result_of(self._missions, number, stop, self._closing, self._clock, MISSION_SECONDS)

    def open_web(self, address: str, done: str) -> AppAnswer:
        """Open a fixed page or a search in Brave, with the same question as always if Brave is OFF (Web L2)."""
        return self._open(_Wanted("brave", address=address, done=done))

    # -- web addresses ---------------------------------------------------------------------------------

    def _find_address(self, text: str) -> AppAnswer | None:
        """Answer a listed site or a search for Google or YouTube, which Brave opens."""
        if self._web is None:
            return None
        self._address = None
        found = self._web.answer(text)
        address = self._address
        if found is None:
            return None
        if found.status is not WebStatus.COMPLETED or address is None:
            return _no(f"web: {found.reason}", found.message)
        return self._open(_Wanted("brave", address=address, done=found.message.replace("your browser", "Brave")))

    def _keep(self, address: str) -> bool:
        """Stand in for the browser: ``WebCommands`` only finds the address; opening it needs the permission."""
        self._address = address
        return True

    def _open_address(self, wanted: _Wanted) -> AppAnswer:
        result: ActionResult = self._applications.open_address(wanted.address or "")
        if result.completed:
            return AppAnswer(ResultStatus.COMPLETED, wanted.done, "address")
        return AppAnswer(ResultStatus.ERROR, result.message, "address not opened")


def _no(reason: str, message: str) -> AppAnswer:
    return AppAnswer(ResultStatus.UNSUPPORTED, message, reason)


def _either(names: list[str]) -> str:
    return " or ".join(filter(None, (", ".join(names[:-1]), names[-1])))
