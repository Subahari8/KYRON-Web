"""What this computer is and how it is looked after, in the conversation and on the page (Web SY-6 to SY-11).

EREN tells only what Windows tells, and says when it does not know. The one thing that it changes is the active power plan, after a yes, by the Mission
Manager. Windows' own windows are opened and left to the user; KYRON never works as administrator.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import asdict
from datetime import date
from typing import TYPE_CHECKING

from eren.conversation import apps
from eren.conversation.details import DetailWish, understand
from eren.core.contracts import ResultStatus
from eren.core.web_apps import NO, TO_EREN, YES, AppAnswer
from eren.core.web_missions import result_of
from eren.engines.details import ENGINE, USE, WINDOWS_TOOLS, ComputerDetails
from eren.execution.mission_manager import MissionManager, MissionUnavailableError
from eren.execution.models import ActionStatus
from eren.planning.plan import Action, Plan, Step

if TYPE_CHECKING:  # only for the reader: the core holds nothing of the layer to Windows
    from eren.engines.details import Details, Power, PowerPlan

QUESTION_SECONDS = 300.0
MISSION_SECONDS = 30.0
GOAL = "Change the power plan"

NOT_KNOWN = "Windows does not tell me this."
RUNNING = "This computer has been running for {time}."
PROBLEMS = {0: "No device reports a problem.", 1: "One device reports a problem. Say \"open device manager\" to see it."}
MANY_PROBLEMS = "{number} devices report a problem. Say \"open device manager\" to see them."
NOT_THE_NEWEST = "Whether there are newer ones I cannot see, because I have no internet."
UPDATED = "The last update was installed {day}."
RESTART = "An update waits for a restart of your computer."
NO_RESTART = "No restart is needed."
UPDATES_PAGE = "To look for new ones, say \"open update settings\"."
HEALTH = {"good": "is on and all right", "poor": "needs your attention", "off": "is switched off", "": "is not known to me"}
BACKUP = "The last backup of KYRON on drive E is from {day}."
NO_BACKUP = "I find no backup of KYRON on drive E."
POWER = "The power plan is \"{active}\". {times}\nThere are also: {others}. Say for example \"use the power plan {first}\"."
POWER_ONLY = "The power plan is \"{active}\". {times}"
ASK = "Shall I change the power plan from \"{old}\" to \"{new}\"? Please answer yes or no."
CHANGED = "The power plan is \"{new}\" now. To change it back, say \"use the power plan {old}\"."
IS_ON = "\"{name}\" is on already."
NO_PLAN = "There is no power plan \"{name}\". There are: {names}."
KEPT = "All right, it stays as it is."
OPENED = "{name} is open now. What you do there is up to you."
NOT_OPENED = "Windows did not open it."
NOT_NOW = "This is not possible now, because KYRON is starting or stopping."
_TOOL_NAMES = {"settings": "The Windows settings", "power": "The page for power", "updates": "The page for updates"}


class DetailControl:
    """``answer`` is called on EREN's request worker, ``do`` on the threads of the page's server."""

    def __init__(self, computer: ComputerDetails, missions: MissionManager, *, clock: Callable[[], float] = time.monotonic, today: Callable[[], date] = date.today) -> None:
        self._computer, self._missions, self._clock, self._today = computer, missions, clock, today
        self._question: tuple[PowerPlan, str, float] | None = None  # the new plan, the name of the old one, and when it was asked
        self._closing = threading.Event()
        self._one = threading.Lock()

    @property
    def news(self) -> int:
        """A number that changes with every change of the power plan."""
        return self._computer.news

    def begin(self, changed: Callable[[], None]) -> None:
        """KYRON starts; ``changed`` is called after every change."""
        self._computer.changed = changed

    def close(self) -> None:
        """KYRON stops."""
        self._closing.set()

    def drop_question(self) -> None:
        """Another part of EREN has taken the message."""
        self._question = None

    # -- the conversation ----------------------------------------------------------------------------------------------

    def answer(self, text: str) -> AppAnswer | None:
        """Answer ``text``, or return ``None`` if it is about none of this."""
        question, self._question = self._question, None
        if question is not None and self._clock() - question[2] < QUESTION_SECONDS:
            short = TO_EREN.sub("", " ".join(text.split())).strip(" .!?")
            if NO.fullmatch(short):
                return _said(KEPT, "declined")
            if YES.fullmatch(short):
                new, old, _ = question
                told = self._use(new.code)
                return _no(told, "not changed") if told else _said(CHANGED.format(new=new.name, old=old), "changed")
        wish = understand(text)
        if wish is None:
            return None
        if wish.what == "tool":
            if (app := apps.understand(text)) is not None and app.kind is not apps.WishKind.UNKNOWN:
                return None  # an application with a switch of its own in System
            return self._tool(wish.name)
        found = self._computer.details()
        if wish.what == "use":
            return self._ask(wish, found.power)
        told = {"all": self._all, "running": self._running, "drivers": self._drivers, "updates": self._updates, "security": self._security, "power": self._power}
        if wish.what == "part":
            value = {"windows": found.windows, "processor": found.processor, "graphics": found.graphics, "board": found.board, "display": found.display, "memory": _memory(found)}[wish.name]
            return _said(f"{'You have ' if wish.name != 'display' else 'The screen shows '}{value}.", "part") if value else _no(NOT_KNOWN, "not known")
        if wish.what == "backup":
            day = self._computer.last_backup()
            return _said(BACKUP.format(day=self._day(day)), "backup") if day else _no(NO_BACKUP, "no backup")
        words = told[wish.what](found)
        return _said(words, wish.what) if words else _no(NOT_KNOWN, "not known")

    def _all(self, found: Details) -> str:
        lines = [("Windows", found.windows), ("Processor", found.processor), ("Graphics card", found.graphics), ("Memory", _memory(found)), ("Board", found.board), ("Screen", found.display)]
        return "\n".join(filter(None, (*(f"{name}: {value}" for name, value in lines if value), self._running(found))))

    @staticmethod
    def _running(found: Details) -> str:
        return RUNNING.format(time=_long(found.running)) if found.running is not None else ""

    def _drivers(self, found: Details) -> str:
        if not found.drivers:
            return ""
        lines = [f"{one.kind}: {one.name}, version {one.version}{f' from {self._day(one.made)}' if one.made else ''}" for one in found.drivers]
        problems = [] if found.problems is None else [PROBLEMS.get(found.problems) or MANY_PROBLEMS.format(number=found.problems)]
        return "\n".join((*lines, *problems, NOT_THE_NEWEST))

    def _updates(self, found: Details) -> str:
        parts = [UPDATED.format(day=self._on(found.updated)) if found.updated else "", "" if found.restart is None else RESTART if found.restart else NO_RESTART]
        return " ".join((*filter(None, parts), UPDATES_PAGE)) if any(parts) else ""

    @staticmethod
    def _security(found: Details) -> str:
        return f"The firewall {HEALTH[found.firewall]}. The virus protection {HEALTH[found.antivirus]}." if found.firewall or found.antivirus else ""

    def _power(self, found: Details) -> str:
        active = next((one.name for one in found.power.plans if one.active), "")
        if not active:
            return ""
        others = [one.name for one in found.power.plans if not one.active]
        return POWER.format(active=active, times=_times(found.power), others=", ".join(others), first=others[0]) if others else POWER_ONLY.format(active=active, times=_times(found.power))

    def _ask(self, wish: DetailWish, power: Power) -> AppAnswer | None:
        wanted = wish.name.casefold()
        found = [one for one in power.plans if one.name.casefold() == wanted] or [one for one in power.plans if wish.sure and wanted in one.name.casefold()]
        if len(found) != 1:
            return _no(NO_PLAN.format(name=wish.name, names=", ".join(one.name for one in power.plans)) if power.plans else NOT_KNOWN, "no such plan") if wish.sure else None  # "switch to brave"
        new, old = found[0], next((one.name for one in power.plans if one.active), "")
        if new.active:
            return _said(IS_ON.format(name=new.name), "already")
        self._question = (new, old, self._clock())
        return _said(ASK.format(old=old, new=new.name), "question: power plan")

    def _tool(self, name: str) -> AppAnswer:
        return _said(OPENED.format(name=_TOOL_NAMES.get(name) or f"The {name}"), "tool") if self._computer.open_tool(name) else _no(NOT_OPENED, "not opened")

    def _use(self, code: str) -> str:
        """Change the power plan after a yes, as a mission; return why it did not work, or an empty text."""
        with self._one:
            if self._closing.is_set():
                return NOT_NOW
            if not self._computer.agree(code):
                return NOT_KNOWN
            try:
                number = self._missions.submit(Plan(GOAL, (Step(GOAL, (Action(ENGINE, USE),)),)))
            except MissionUnavailableError:
                return NOT_NOW
            mission = result_of(self._missions, number, threading.Event(), self._closing, self._clock, MISSION_SECONDS)
        self._computer.plan_changed()
        done = mission.actions[0] if mission is not None else None
        return "" if done is not None and done.status is ActionStatus.COMPLETED else done.message if done is not None and done.message else NOT_KNOWN

    def _on(self, day: str) -> str:
        told = self._day(day)
        return told if told in ("today", "yesterday") else f"on {told}"

    def _day(self, day: str) -> str:
        found = date.fromisoformat(day)
        days = (self._today() - found).days
        return "today" if days == 0 else "yesterday" if days == 1 else f"{found.day} {found:%B %Y}"

    # -- the page ------------------------------------------------------------------------------------------------------

    def do(self, what: str) -> dict[str, object]:
        """``show`` everything, ``use`` and the number of a power plan in the list (the page has asked), or ``open`` and one of Windows' windows.

        Raises:
            ValueError: If ``what`` is nothing of that.
        """
        word, _, rest = what.partition(" ")
        told = ""
        if word == "use" and rest.isascii() and rest.isdigit() and len(rest) < 3:
            plans = self._computer.details().power.plans
            told = self._use(plans[int(rest)].code) if int(rest) < len(plans) else NOT_KNOWN
        elif word == "open" and rest in WINDOWS_TOOLS:
            told = OPENED.format(name=_TOOL_NAMES.get(rest) or f"The {rest}") if self._computer.open_tool(rest) else NOT_OPENED
        elif what != "show":
            raise ValueError("not understood")
        found = self._computer.details()
        view = asdict(found)
        view["power"]["plans"] = [{"name": one.name, "active": one.active} for one in found.power.plans]
        return {"told": told, **view, "logs": self._computer.logs_size(), "backup": self._computer.last_backup()}


def _memory(found: Details) -> str:
    return f"{round(found.memory / 2 ** 30)} GB" if found.memory else ""


def _long(seconds: int) -> str:
    days, hours, minutes = seconds // 86400, seconds % 86400 // 3600, seconds % 3600 // 60
    parts = [f"{number} {what}{'s' if number != 1 else ''}" for number, what in ((days, "day"), (hours, "hour"), (minutes, "minute")) if number]
    return " and ".join(parts[:2]) or "less than a minute"


def _times(power: Power) -> str:
    def said(what: str, never: str, minutes: int | None) -> str:
        return "" if minutes is None else never if minutes == 0 else f"{what} after {minutes} minute{'s' if minutes != 1 else ''}."
    return " ".join(filter(None, (said("The screen goes off", "The screen never goes off by itself.", power.screen), said("The computer sleeps", "The computer never sleeps by itself.", power.sleep))))


def _said(message: str, reason: str) -> AppAnswer:
    return AppAnswer(ResultStatus.COMPLETED, message, reason)


def _no(message: str, reason: str) -> AppAnswer:
    return AppAnswer(ResultStatus.UNSUPPORTED, message, reason)
