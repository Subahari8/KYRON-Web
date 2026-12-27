"""Storage, startup apps and the network in the conversation and on the page (Web SY-1 to SY-4).

EREN deletes nothing: for cleaning up it opens Windows' own page. A startup app of the user is switched only after a yes, by the Mission Manager, and the answer
says how to switch it back. Those that belong to all users or come from the Store are switched on Windows' page. Names are in the answers only.
"""

from __future__ import annotations

import re
import threading
import time
from collections.abc import Callable
from dataclasses import asdict

from eren.conversation.computer import ComputerWish, understand
from eren.core.contracts import ResultStatus
from eren.core.web_apps import NO, TO_EREN, YES, AppAnswer
from eren.core.web_missions import result_of
from eren.engines.computer import ENGINE, SWITCH, App, Computer, nearly_full
from eren.execution.mission_manager import MissionManager, MissionUnavailableError
from eren.execution.models import ActionStatus
from eren.planning.plan import Action, Plan, Step

QUESTION_SECONDS = 300.0
MISSION_SECONDS = 30.0
GOAL = "Switch a startup app"
MOST_NAMED = 10
_GB = 2 ** 30

NOT_KNOWN = "Windows does not tell me this now."
FULL = "Drive {letter} is nearly full. To make room, say \"clean up my drive\", and I open the page of Windows for that."
NO_DRIVE = "There is no built-in drive {letter}."
MEASURING = "I am measuring the folders now. That can take a minute or two. You see the sizes in System, and you can ask me again: \"what takes up so much space\"."
SIZES = "These folders I know:\n{names}\nEverything else on the drives I do not look at."
CLEAN = "I delete nothing here myself. The page of Windows for cleaning up is open now."
PAGE = "The page of Windows is open now."
NO_PAGE = "Windows did not open its page. You find it in the Windows settings."
STARTUP = "These start with Windows:\n{on}\n{off}Say for example \"turn off {first} at startup\"."
STARTUP_NONE = "Of your own programs, none starts with Windows now.\n{off}"
OFF_NOW = "Switched off: {names}.\n"
NO_SUCH = "I find no startup app with the name \"{name}\". Say \"show my startup apps\" for the list."
WHICH = "Which one do you mean? {names}."
ASK_OFF = "Shall I switch off \"{name}\" at startup? It is not removed, and you can still open it yourself. Please answer yes or no."
ASK_ON = "Shall I let \"{name}\" start with Windows? Please answer yes or no."
ALREADY = "\"{name}\" is {state} already."
IS_OFF = "\"{name}\" does not start with Windows any more. To change it back, say \"turn on {name} at startup\"."
IS_ON = "\"{name}\" starts with Windows from now on. To change it back, say \"turn off {name} at startup\"."
NOT_YOURS = "\"{name}\" cannot be switched by me: it belongs to all users of this PC or comes from the Store. The page of Windows for it is open now."
KEPT = "All right, it stays as it is."
NOT_NOW = "This is not possible now, because KYRON is starting or stopping."
LEVELS = {"internet": "This computer is connected to the internet", "limited": "The connection to the internet is limited, for example because you must sign in first",
          "local": "There is a network, but no internet", "none": "This computer is not connected to a network"}


class ComputerControl:
    """``answer`` is called on EREN's request worker, ``do`` on the threads of the page's server."""

    def __init__(self, computer: Computer, missions: MissionManager, *, clock: Callable[[], float] = time.monotonic) -> None:
        self._computer, self._missions, self._clock = computer, missions, clock
        self._question: tuple[App, bool, float] | None = None
        self._closing = threading.Event()
        self._one = threading.Lock()  # one entry is switched at a time

    @property
    def news(self) -> int:
        """A number that changes with everything that the page should show."""
        return self._computer.news

    def begin(self, changed: Callable[[], None]) -> None:
        """KYRON starts; ``changed`` is called after every change."""
        self._computer.changed = changed

    def close(self) -> None:
        """KYRON stops."""
        self._closing.set()
        self._computer.close()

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
                app, on, _ = question
                told = self._switch(app.key, on)
                return _no(told, "not switched") if told else _said((IS_ON if on else IS_OFF).format(name=app.name), "switched")
        wish = understand(text)
        if wish is None:
            return None
        if wish.what == "storage":
            return self._storage(wish.name)
        if wish.what == "large":
            return self._large()
        if wish.what == "startup":
            return self._startup()
        if wish.what in ("on", "off"):
            return self._ask(wish)
        if wish.what == "network":
            return self._network()
        worked = self._computer.show("storage" if wish.what == "clean" else wish.name)
        return _said(CLEAN if wish.what == "clean" else PAGE, "page") if worked else _no(NO_PAGE, "no page")

    def _storage(self, letter: str) -> AppAnswer:
        drives = self._computer.drives()
        if letter:
            drives = tuple(one for one in drives if one.letter == letter)
            if not drives:
                return _no(NO_DRIVE.format(letter=letter), "no such drive")
        if not drives:
            return _no(NOT_KNOWN, "not known")
        lines = [f"Drive {one.letter}: {_amount(one.free)} of {_amount(one.total)} are free ({100 * one.free // one.total}%)." for one in drives]
        return _said("\n".join((*lines, *(FULL.format(letter=one.letter) for one in drives if nearly_full(one)))), "storage")

    def _large(self) -> AppAnswer:
        known = sorted((one for one in self._computer.places() if one.size is not None), key=lambda one: -(one.size or 0))
        if not known or self._computer.measuring:
            self._computer.measure()
            return _said(MEASURING, "measuring")
        return _said(SIZES.format(names="\n".join(f"{at}. {one.name}: {'' if one.whole else 'more than '}{_amount(one.size or 0)}" for at, one in enumerate(known, 1))), "sizes")

    def _startup(self) -> AppAnswer:
        apps = self._computer.apps()
        if not apps:
            return _no(NOT_KNOWN, "not known")
        on, off = [one for one in apps if one.on], [one.name for one in apps if not one.on and one.own]
        rest = OFF_NOW.format(names=", ".join(off[:MOST_NAMED])) if off else ""
        own = [one for one in on if one.own]
        if not on:
            return _said(STARTUP_NONE.format(off=rest).strip(), "startup")
        lines = [f"{at}. {one.name}{'' if one.own else ' (for all users or from the Store)'}" for at, one in enumerate(on[:MOST_NAMED], 1)] + ([f"and {len(on) - MOST_NAMED} more"] if len(on) > MOST_NAMED else [])
        told = STARTUP.format(on="\n".join(lines), off=rest, first=own[0].name) if own else "These start with Windows:\n" + "\n".join(lines) + f"\n{rest}".rstrip()
        return _said(told, "startup")

    def _ask(self, wish: ComputerWish) -> AppAnswer:
        apps, wanted = self._computer.apps(), wish.name.casefold()
        words = set(re.findall(r"\w+", wanted))
        found = [one for one in apps if one.name.casefold() == wanted] or [one for one in apps if words and words <= set(re.findall(r"\w+", one.name.casefold()))] or [
            one for one in apps if len(wanted) > 2 and wanted.replace(" ", "") in one.name.casefold().replace(" ", "")]
        if not found:
            return _no(NO_SUCH.format(name=wish.name), "no such app")
        if len(found) > 1:
            return _no(WHICH.format(names=", or ".join(f"\"{one.name}\"" for one in found[:MOST_NAMED])), "which app")
        app, on = found[0], wish.what == "on"
        if app.on is on:
            return _said(ALREADY.format(name=app.name, state="switched on" if on else "switched off"), "already")
        if not app.own:
            self._computer.show("startup")
            return _no(NOT_YOURS.format(name=app.name), "not the user's")
        self._question = (app, on, self._clock())
        return _said((ASK_ON if on else ASK_OFF).format(name=app.name), "question: startup")

    def _network(self) -> AppAnswer:
        now = self._computer.network()
        if not now.level:
            return _no(NOT_KNOWN, "not known")
        how = f" by {'Wi-Fi' if now.kind == 'wi-fi' else 'cable'}" if now.kind and now.level != "none" else ""
        speed = f" The line to your router or switch has {_speed(now.speed)}." if now.speed and now.level != "none" else ""
        return _said(f"{LEVELS[now.level]}{how}.{speed}", "network")

    def _switch(self, key: int, on: bool) -> str:
        """Switch an entry after a yes, as a mission; return why it did not work, or an empty text."""
        with self._one:
            if self._closing.is_set():
                return NOT_NOW
            if not self._computer.agree(key, on):
                return NO_SUCH.format(name="this")
            try:
                number = self._missions.submit(Plan(GOAL, (Step(GOAL, (Action(ENGINE, SWITCH),)),)))
            except MissionUnavailableError:
                return NOT_NOW
            mission = result_of(self._missions, number, threading.Event(), self._closing, self._clock, MISSION_SECONDS)
        self._computer.switched()
        done = mission.actions[0] if mission is not None else None
        return "" if done is not None and done.status is ActionStatus.COMPLETED else done.message if done is not None and done.message else NOT_KNOWN

    # -- the page ------------------------------------------------------------------------------------------------------

    def do(self, what: str) -> dict[str, object]:
        """``show`` everything, ``network`` only the network, ``measure`` the folders, ``page`` and which one of Windows' pages, ``on`` or ``off`` and the number of a startup app (the page has asked).

        Raises:
            ValueError: If ``what`` is nothing of that.
        """
        word, _, rest = what.partition(" ")
        if what == "network":
            return {"network": asdict(self._computer.network()), "told": ""}
        told = ""
        if what == "measure":
            self._computer.measure()
        elif word == "page":
            told = PAGE if self._computer.show(rest) else NO_PAGE
        elif word in ("on", "off") and re.fullmatch(r"\d{1,15}", rest):
            told = self._switch(int(rest), word == "on")
        elif what != "show":
            raise ValueError("not understood")
        return {"told": told, "network": asdict(self._computer.network()), "measuring": self._computer.measuring, "apps": [asdict(one) for one in self._computer.apps()],
                "drives": [{**asdict(one), "low": nearly_full(one)} for one in self._computer.drives()], "places": [asdict(one) for one in self._computer.places()]}


def _amount(size: int) -> str:
    return f"{size / _GB:.0f} GB" if size >= 10 * _GB else f"{size / _GB:.1f} GB" if size >= _GB else f"{size / 2 ** 20:.0f} MB"


def _speed(bits: int) -> str:
    return f"{bits / 1e9:g} Gbit a second" if bits >= 1e9 else f"{bits / 1e6:.0f} Mbit a second"


def _said(message: str, reason: str) -> AppAnswer:
    return AppAnswer(ResultStatus.COMPLETED, message, reason)


def _no(message: str, reason: str) -> AppAnswer:
    return AppAnswer(ResultStatus.UNSUPPORTED, message, reason)
