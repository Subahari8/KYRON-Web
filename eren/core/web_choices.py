"""EREN's options (Web IX-1 to IX-10): the one place that knows what the user can click now.

No menu is written in here. Every part of EREN makes its own ``Option``s: a label, and either a sentence that EREN understands anyway or something that the part
does itself. An option goes the same way as a written command, with the same checks and questions, so it allows nothing new.

What is present is either a ``Menu`` that needs an answer (a question, a list, a name to write) or, when nothing is asked, the main menu of the workspace. Each has a
number: a click counts only for the options that are present. "Back" shows the menu before again and never undoes anything. Nothing here is logged or saved.
"""

from __future__ import annotations

import logging
import re
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from eren.core.contracts import ErenRequest, ErenResult

_LOGGER = logging.getLogger(__name__)
LONGEST_LABEL, LONGEST_HINT = 80, 140
MOST = 40  # the page shows eight at once
MOST_BACK = 20
BACK, CANCEL = -1, -2  # what the page sends for its two fixed buttons
_YES_OR_NO = re.compile(r"answer yes or no|\bShall I\b")  # in every question of EREN that takes a yes
_ASKED = re.compile(r"\s*Please answer yes or no(?:, or tell me what should be different)?\.")
_HARMLESS = frozenset(f"question: {one}" for one in ("hint", "guess", "go on", "switch", "begin", "done", "finish", "keep", "recording", "words", "program", "folder", "enable", "running", "ai"))  # nothing is lost by them; everything else is asked with "Confirm"


@dataclass(frozen=True)
class Option:
    """One button. ``says`` is what the user would have written; ``do`` belongs to ``part``, and returns what an answer of that part returns."""

    label: str
    says: str = ""
    hint: str = ""
    part: str = "own"
    do: Callable[[], Any] | None = field(default=None, compare=False, repr=False)
    said: str = ""  # the user's own words for which it was offered; EREN learns them if it works
    role: str = ""  # ``yes`` or ``no``: what "confirm" and "cancel" mean here


@dataclass(frozen=True)
class Menu:
    """What EREN asks. ``text`` is what EREN has said; with ``take`` the user writes something, and ``write`` says what."""

    text: str
    options: tuple[Option, ...] = ()
    write: str = ""
    part: str = "own"
    take: Callable[[str], Any] | None = field(default=None, compare=False, repr=False)
    any_text: bool = False  # also what would be a command alone is taken


@dataclass(frozen=True)
class Choice(ErenRequest):
    """A click: its text is the label, so that the conversation shows it."""

    number: int = 0  # of the options that were present
    at: int = 0
    option: Option | None = None


@dataclass(frozen=True)
class WebResult(ErenResult):
    """An answer that brings its own options."""

    menu: Menu | None = None


class Choices:
    """Safe to use from several threads. Parts are asked for their options without holding a lock here, because they have their own."""

    def __init__(self) -> None:
        self.main: Callable[[], tuple[Option, ...]] = tuple  # the main menu of the present workspace
        self.changed: Callable[[], None] = lambda: None
        self.talking = False  # the user has chosen to talk with the AI model
        self._guard = threading.Lock()
        self._menu: Menu | None = None
        self._first: tuple[Option, ...] = ()  # what the last answer offers, before the main menu
        self._shown: tuple[Option, ...] = ()
        self._way: list[Menu] = []
        self._leaving: Menu | None = None  # the menu whose option is being done now
        self._going_back = False
        self._seen: object = None  # what the present number stands for
        self._number = 1
        self._ticket = 0
        self._wake, self._closing = threading.Event(), threading.Event()
        self._thread: threading.Thread | None = None

    # -- for the page --------------------------------------------------------------------------------------------------

    @property
    def number(self) -> int:
        """A number that changes with every change of the options."""
        return self._number

    @property
    def menu(self) -> Menu | None:
        """What needs an answer now."""
        return self._menu

    def view(self) -> dict[str, object]:
        """Return what the page shows."""
        with self._guard:
            asked = self._menu
            return {"number": self._number, "asks": asked is not None, "field": asked.write if asked is not None and asked.take is not None else "",
                    "options": [{"label": one.label[:LONGEST_LABEL], "hint": one.hint[:LONGEST_HINT]} for one in self._shown], "back": bool(self._way) and asked is not None,
                    "cancel": asked is not None and not any(one.role == "no" for one in asked.options)}

    def click(self, number: int, at: int) -> Choice | None:
        """Return the request for a click, or ``None`` if these options are not present any more."""
        with self._guard:
            if number != self._number or not (at in (BACK, CANCEL) or 0 <= at < len(self._shown)):
                return None
            option = self._shown[at] if at >= 0 else None
            return Choice(option.label if option is not None else "Back" if at == BACK else "Cancel", number=number, at=at, option=option)

    # -- for EREN ------------------------------------------------------------------------------------------------------

    def is_present(self, choice: Choice) -> bool:
        """Whether nothing else has come between a click and the moment when it is done."""
        return choice.number == self._number

    def named(self, text: str) -> Option | None:
        """Return the option whose label ``text`` is, or the one that a role stands for (``yes``, ``no``)."""
        wanted = " ".join(text.split()).strip(" .!").casefold()
        with self._guard:
            asked = self._menu.options if self._menu is not None else ()
            return next((one for one in asked if one.role == wanted), None) or next((one for one in self._shown if one.label.casefold() == wanted), None)

    def leave(self) -> None:
        """An option of the present menu is done now: this is where "back" leads."""
        with self._guard:
            self._leaving = self._menu

    def before(self) -> Menu | None:
        """Return the menu before the present one, for "back"."""
        with self._guard:
            self._leaving, self._going_back = None, bool(self._way)
            return self._way.pop() if self._way else None

    def present(self, menu: Menu | None, first: tuple[Option, ...] = (), *, beside: bool = False) -> None:
        """Show ``menu``, or without one the main menu with ``first`` before it. ``beside``: an answer that came beside everything else does not take a question away."""
        if menu is None:
            shown, first = self._with(first)
        else:
            shown = menu.options
        with self._guard:
            if beside and menu is None and self._menu is not None:
                return
            left, self._leaving = self._leaving, None
            back, self._going_back = self._going_back, False
            if menu is None or left is None and not back:
                self._way.clear()  # something new was begun
            elif left is not None and left != menu:
                self._way = [*self._way, left][-MOST_BACK:]
            self._menu, self._first = menu, first
            self._put(shown)

    def renew(self) -> None:
        """Something has changed: ask the parts again what the main menu is now."""
        with self._guard:
            if self._menu is not None:
                return
            self._ticket += 1
            ticket, first = self._ticket, self._first
        shown, _ = self._with(first)
        with self._guard:
            if self._menu is not None or ticket != self._ticket or self._first != first:
                return
            before = self._number
            self._put(shown)
            same = before == self._number
        if not same:
            self.changed()

    def _with(self, first: tuple[Option, ...]) -> tuple[tuple[Option, ...], tuple[Option, ...]]:
        """Return the main menu with ``first`` before it, and what of ``first`` it does not hold already."""
        main = self._made()
        there = {one.says.casefold() for one in main if one.says}
        new = tuple(one for one in first if one.says.casefold() not in there)
        return (*new, *main), new

    def _made(self) -> tuple[Option, ...]:
        try:
            return self.main()
        except Exception as error:  # noqa: BLE001 - without options everything can still be written
            _LOGGER.error("The options cannot be made (%s).", type(error).__name__)
            return ()

    def _put(self, options: tuple[Option, ...]) -> None:
        """With the lock. In the main menu each label stands once, because several parts make it; a list may hold two files with the same name. The number changes only
        if the user would see another set."""
        known: dict[object, Option] = {}
        for at, one in enumerate(options):
            known.setdefault(one.label.casefold() if self._menu is None else at, one)
        new = tuple(known.values())[:MOST]
        now = (new, self._menu)
        if now != self._seen:
            self._number, self._seen = self._number + 1, now
        self._shown = new

    # -- its thread: what changes without a message, such as a recording that was started with a key ----------------------

    def start(self) -> None:
        """Begin to follow changes."""
        self._thread = threading.Thread(target=self._follow, name="eren-options", daemon=True)
        self._thread.start()
        self.wake()

    def wake(self) -> None:
        """Something may have changed; from any thread, also one that holds a lock of a part."""
        self._wake.set()

    def close(self) -> None:
        """KYRON stops."""
        self._closing.set()
        self._wake.set()
        if self._thread is not None and self._thread is not threading.current_thread():
            self._thread.join(2.0)

    def _follow(self) -> None:
        while self._wake.wait() and not self._closing.is_set():
            self._wake.clear()
            self.renew()


def asks_yes_or_no(message: str) -> bool:
    """Whether ``message`` of EREN's own needs a yes or a no."""
    return _YES_OR_NO.search(message) is not None


def yes_or_no(message: str, reason: str) -> Menu:
    """Return the two answers to a question of a part. What could lose something is asked with "Confirm"."""
    yes, no = ("Yes", "No") if reason in _HARMLESS else ("Confirm", "Cancel")
    return Menu(message, (Option(yes, "yes", role="yes"), Option(no, "no", role="no")))


def without_the_words(message: str) -> str:
    """Return ``message`` without "Please answer yes or no", because there are buttons for it."""
    return _ASKED.sub("", message)
