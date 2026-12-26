"""The open windows for EREN: which ones there are, the one used before KYRON, and the executor (Web M5-B1).

The second and last engine file that uses ``integrations.windows``. The core gets ``OpenWindow`` values with a plain
number (``key``); what stands behind a key, the complete identity of a window, stays here and in memory.

**Privacy.** Titles of windows can be private. They go into EREN's answer and nowhere else: a mission holds only the key,
its texts say "the window", and nothing here logs a title or the name of a program. A key means nothing after a restart.

**KYRON's own windows.** Its console is never offered. The browser window that shows KYRON's page is an ordinary window
but marked, it is never "this window", and the executor closes it, like every Brave window, only after a clear yes.

**ON and OFF** (M5-A) say whether EREN may open an application or work inside it. They do not matter here, are not asked
and never changed: a window can be moved out of the way although its application is OFF (Owner decision).
"""

from __future__ import annotations

import itertools
import logging
import re
import threading
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass

from eren.engines.apps import APPS
from eren.execution.registry import (
    ActionOutcome,
    ActionResult,
    ExecutorMetadata,
    PartialChanges,
    completed,
    outcome_unknown,
    refused,
)
from eren.learning.operations import Operation, Step
from eren.planning.plan import Action
from integrations.windows.desk import Desk, Did, Facts, Identity

_LOGGER = logging.getLogger(__name__)

ENGINE = "DESK"
MINIMISE, MAXIMISE, RESTORE, SWITCH, CLOSE = "MINIMISE", "MAXIMISE", "RESTORE", "SWITCH_TO", "CLOSE_WINDOW"
WATCH_SECONDS = 0.25
WATCH_NAME = "eren-window-watch"
MAX_KEYS = 300
THE_WINDOW = "The window"  # how every text of a mission begins; the core puts the name in its place, in the answer only

_BROWSERS = frozenset({"brave.exe", "msedge.exe", "chrome.exe", "firefox.exe", "opera.exe", "vivaldi.exe"})
_KYRONS_PAGE = re.compile(r"KYRON(?: [-\u2013\u2014] .+)?")  # the title of the page, and then the browser's name
_UNSEEN = re.compile(r"[\x00-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]+")


@dataclass(frozen=True)
class OpenWindow:
    """One open window, as the core may know it. ``title`` is private: for the answer only."""

    key: int
    name: str
    title: str
    app: str  # the approved application, or an empty text
    minimised: bool
    in_use: bool  # the one the user worked with before KYRON
    shows_kyron: bool
    is_brave: bool
    elsewhere: bool  # on another virtual desktop


@dataclass(frozen=True)
class _Known:
    identity: Identity
    title: str


class WindowExecutor:
    """Changes one window, on the mission worker. It knows only the keys that this run has given out."""

    def __init__(self, desk: Desk, known: Callable[[int], _Known | None], ask_first: Callable[[Identity], bool]) -> None:
        self._desk, self._known, self._ask_first = desk, known, ask_first
        self._agreed: set[int] = set()
        self._stop = threading.Event()
        self._closing = threading.Event()

    @property
    def metadata(self) -> ExecutorMetadata:
        return ExecutorMetadata(engine=ENGINE, name="Open windows", contract_version="1", action_timeout=10.0)

    @property
    def capabilities(self) -> frozenset[str]:
        return frozenset({MINIMISE, MAXIMISE, RESTORE, SWITCH, CLOSE})

    def next_stop(self) -> threading.Event:
        """Return the sign that ends the next action; each has its own."""
        self._stop = threading.Event()
        return self._stop

    def agree(self, key: int) -> None:
        """The user has said yes to closing exactly this window; it counts once."""
        self._agreed.add(key)

    def close(self) -> None:
        """KYRON stops: wait for nothing any more."""
        self._closing.set()

    def execute(self, action: Action) -> ActionResult:
        """Do one action with the window behind the key in it."""
        stop = self._stop
        key = dict(action.details).get("window")
        known = self._known(key) if type(key) is int else None
        if action.action not in self.capabilities or known is None or type(key) is not int:
            return refused(f"{THE_WINDOW} is not known any more, so nothing was done.")
        agreed = key in self._agreed
        self._agreed.discard(key)

        def stopped() -> bool:
            return stop.is_set() or self._closing.is_set()
        window, desk = known.identity, self._desk
        if action.action == CLOSE:
            if self._ask_first(window) and not agreed:
                return refused(f"{THE_WINDOW} is closed only after a clear yes, so nothing was done.")
            did = desk.close(window, known.title, stopped)
        else:
            did = {MINIMISE: desk.minimise, MAXIMISE: desk.maximise, RESTORE: desk.restore, SWITCH: desk.switch}[
                action.action](window, stopped)
        _LOGGER.info("Window action %s: %s.", action.action, did.value)
        return told(action.action, did)

    def operation(self, action: Action) -> Operation | None:
        """Describe ``action``, so that EREN can learn from it. Which window it is stays unknown there. Closing is never repeated."""
        if action.action not in _ACTS:
            return None
        what = _ACTS[action.action]
        again = Step("once more", "ask Windows once more", lambda _: self.execute(action), lasting=False)
        return Operation("", "", "Windows", {NOT_FRONT: "A window does not come to the front", UNCHANGED: f"A window is not {what}, although Windows took the request"},
                         {NOT_FRONT: (again,), UNCHANGED: (again,)})

    def shutdown(self) -> None:
        """Nothing to stop."""


NOT_FRONT, UNCHANGED = "not in front", "unchanged"  # fixed names of problems, for EREN's memory
_ACTS = {MINIMISE: "minimised", MAXIMISE: "maximised", RESTORE: "restored", SWITCH: "in front"}
_NOW = {MINIMISE: "is minimised", MAXIMISE: "is maximised", RESTORE: "is restored", SWITCH: "is in front", CLOSE: "is closed"}
_SO = {**_NOW, RESTORE: "has its normal size"}


def told(what: str, did: Did) -> ActionResult:
    """Say what was seen, without a name or a title."""
    if did is Did.DONE:
        return completed(f"{THE_WINDOW} {_NOW[what]} now.")
    if did is Did.ALREADY:
        return completed(f"{THE_WINDOW} {_SO[what]} already.")
    unknown = {
        Did.ASKS: "is showing a dialog that needs your answer, for example about unsaved work. It is not closed, and I "
                  "answered nothing.",
        Did.STILL_OPEN: "is still open. I asked it to close as its X button does; it may be asking you something, for "
                        "example about unsaved work. Please have a look.",
        Did.STOPPED_LATER: "had been asked already when you stopped me, so it may still change. I did nothing more.",
    }
    if did in unknown:
        return outcome_unknown(f"{THE_WINDOW} {unknown[did]}")
    if did is Did.UNCHANGED:
        text = ("could not be brought to the front: Windows did not allow it. Please click its button in the taskbar."
                if what == SWITCH else "did not change, although Windows took the request.")
        return ActionResult(ActionOutcome.FAILED, f"{THE_WINDOW} {text}", PartialChanges.NO, problem=NOT_FRONT if what == SWITCH else UNCHANGED)
    return refused(f"{THE_WINDOW} " + {
        Did.UNSUPPORTED: "cannot be " + {MINIMISE: "minimised", MAXIMISE: "maximised"}.get(what, "changed so")
                         + ", so nothing was done.",
        Did.GONE: "is not there any more, or has changed, so nothing was done. Please choose again.",
        Did.PROTECTED: "is one that I never touch, so nothing was done.",
        Did.ELSEWHERE: "is on another virtual desktop, so nothing was done. Please go there first.",
        Did.DENIED: "belongs to a program with administrator rights, and Windows does not let me control it. Please do it "
                    "yourself.",
        Did.HANGS: "belongs to a program that does not answer at the moment, so nothing was done.",
        Did.STOPPED: "was not touched: you stopped me first.",
    }[did])


class OpenWindows:
    """The open windows for the core. It hands out no identity and nothing of the integrations."""

    def __init__(self, desk: Desk | None = None) -> None:
        """Nothing is read yet. A test hands over ``desk``."""
        self._desk = desk if desk is not None else Desk()
        self._lock = threading.Lock()
        self._keys = itertools.count(1)
        self._known: OrderedDict[int, _Known] = OrderedDict()
        self._before: Identity | None = None  # the window used before KYRON: in memory only
        self._hosts: set[Identity] = set()  # browser windows in which KYRON's page has been seen
        self._ended = threading.Event()
        self._watcher = threading.Thread(target=self._watch, name=WATCH_NAME, daemon=True)
        self._executor = WindowExecutor(self._desk, self._behind, self._ask_first)

    @property
    def executor(self) -> WindowExecutor:
        """For the registry of the Mission Manager."""
        return self._executor

    def begin(self) -> None:
        """KYRON starts: remember from now on which window was used last."""
        if not self._ended.is_set() and not self._watcher.is_alive():
            self._watcher.start()

    def close(self) -> None:
        """KYRON stops: forget everything."""
        self._ended.set()
        self._executor.close()
        if self._watcher.is_alive():
            self._watcher.join(1.0)
        with self._lock:
            self._before = None
            self._hosts.clear()
            self._known.clear()

    def next_stop(self) -> threading.Event:
        """Return the sign with which the user ends the next action."""
        return self._executor.next_stop()

    def agree_to_close(self, key: int) -> None:
        """The user has said yes to closing exactly this window."""
        self._executor.agree(key)

    def all(self) -> tuple[OpenWindow, ...]:
        """Return the open windows, the one used last first."""
        self.look()
        found = self._desk.open()
        for facts in found:
            self._notice_page(facts)
        places = self._desk.approved_places() if found else {}
        with self._lock:
            before = self._before
        return tuple(self._offer(facts, places, before) for facts in found)

    def before_kyron(self) -> OpenWindow | None:
        """Return the window that the user worked with before KYRON, or ``None`` if it is gone or unknown."""
        self.look()
        with self._lock:
            before = self._before
        facts = self._desk.again(before) if before is not None else None
        if facts is None or self._shows_kyron(facts.identity):
            return None
        return self._offer(facts, self._desk.approved_places(), before)

    def look(self) -> None:
        """Notice which window is in front now. KYRON's own page, the desktop and the like leave the last one as it is."""
        facts = self._desk.in_front()
        if facts is None:
            return
        self._notice_page(facts)
        if not self._shows_kyron(facts.identity):
            with self._lock:
                if not self._ended.is_set():
                    self._before = facts.identity

    # -- the parts --------------------------------------------------------------------------------------------

    def _watch(self) -> None:
        told_already = False
        while not self._ended.wait(WATCH_SECONDS):
            try:
                self.look()
            except Exception as error:  # noqa: BLE001 - without this look the next one tells
                if not told_already:
                    told_already = True
                    _LOGGER.warning("The window in front could not be read (%s).", type(error).__name__)

    def _notice_page(self, facts: Facts) -> None:
        """Remember the browser window of KYRON's page, also when it shows another tab later."""
        if facts.identity.program.name.lower() in _BROWSERS and _KYRONS_PAGE.fullmatch(facts.title.strip()):
            with self._lock:
                self._hosts.add(facts.identity)

    def _shows_kyron(self, identity: Identity) -> bool:
        with self._lock:
            return identity in self._hosts

    def _ask_first(self, identity: Identity) -> bool:
        return self._shows_kyron(identity) or identity.program.name.lower() == "brave.exe"

    def _behind(self, key: int) -> _Known | None:
        with self._lock:
            return self._known.get(key)

    def _offer(self, facts: Facts, places: dict, before: Identity | None) -> OpenWindow:
        identity = facts.identity
        app = self._desk.app_of(identity, places)
        title = _UNSEEN.sub(" ", facts.title).strip()
        if app:
            name = APPS[app]
        elif identity.store:
            name = title  # its program is only Windows' frame
        else:
            name = _UNSEEN.sub(" ", self._desk.description(identity.program)).strip() or identity.program.stem
        with self._lock:
            key = next(self._keys)
            self._known[key] = _Known(identity, facts.title)
            while len(self._known) > MAX_KEYS:
                self._known.popitem(last=False)
        return OpenWindow(key, name, title, app, facts.minimised, identity == before, self._shows_kyron(identity),
                          identity.program.name.lower() == "brave.exe", not self._desk.is_here(identity))
