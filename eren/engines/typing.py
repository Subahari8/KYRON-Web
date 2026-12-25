"""Type the user's own words into a new tab of Notepad, and scroll Notepad: the executor (Web M5-B2).

The fifth engine file that uses ``integrations.windows`` (Owner decision of 2026-12-25, with the approved B2 plan).

* **Only the words of the user**, exactly as they are in the message. No text of the AI model, a file or a page comes here.
* **Only Notepad, and only if it is ON**: ON means that EREN may work inside the application (M5-A).
* **Privacy.** The text stays in memory until it is typed, and is forgotten then. A mission holds only a number (``key``),
  and nothing here logs a text. Only its length is told.
"""

from __future__ import annotations

import itertools
import logging
import threading
from collections.abc import Callable

from eren.execution.registry import (
    ActionOutcome,
    ActionResult,
    ExecutorMetadata,
    PartialChanges,
    completed,
    outcome_unknown,
    refused,
)
from eren.planning.plan import Action
from integrations.windows.typing import Did, Notepad

_LOGGER = logging.getLogger(__name__)

ENGINE = "TYPING"
TYPE_TEXT, SCROLL = "TYPE_TEXT", "SCROLL"
MOST_SIGNS = 5000  # as many as were tried; a message to EREN is shorter anyway
OFF = "Notepad is OFF for me, so nothing was done. You can turn it ON in System, under Applications."
_LINE_SIGNS = frozenset("\t\n\r")


class TypingExecutor:
    """Types or scrolls once, on the mission worker."""

    def __init__(self, notepad: Notepad, take: Callable[[int], str | None], allowed: Callable[[], bool]) -> None:
        self._notepad, self._take, self._allowed = notepad, take, allowed
        self._stop = threading.Event()
        self._closing = threading.Event()

    @property
    def metadata(self) -> ExecutorMetadata:
        return ExecutorMetadata(engine=ENGINE, name="Notepad", contract_version="1", action_timeout=45.0)

    @property
    def capabilities(self) -> frozenset[str]:
        return frozenset({TYPE_TEXT, SCROLL})

    def next_stop(self) -> threading.Event:
        """Return the sign that ends the next action; each has its own."""
        self._stop = threading.Event()
        return self._stop

    def close(self) -> None:
        """KYRON stops: wait for nothing any more."""
        self._closing.set()
        self._notepad.close()

    def execute(self, action: Action) -> ActionResult:
        """Do the one thing in ``action``, if Notepad is ON."""
        stop, details = self._stop, dict(action.details)

        def stopped() -> bool:
            return stop.is_set() or self._closing.is_set()
        if action.action == TYPE_TEXT and set(details) == {"text"} and type(details["text"]) is int:
            text = self._take(details["text"])
            if text is None:
                return refused("I do not have that text any more, so nothing was typed. Please ask again.")
            if not self._allowed():
                return refused(OFF)
            did = self._notepad.type(text, stop, stopped)
            result = _typed(did, len(text))
        elif action.action == SCROLL and set(details) == {"pages"} and type(details["pages"]) is int and (
                details["pages"] in (1, -1)):
            if not self._allowed():
                return refused(OFF)
            did = self._notepad.scroll(details["pages"] == 1, stopped)
            result = _scrolled(did, details["pages"] == 1)
        else:
            return refused("That is nothing I can do in Notepad, so nothing was done.")
        _LOGGER.info("Notepad action %s: %s.", action.action, did.value)
        return result

    def shutdown(self) -> None:
        """Nothing to stop."""


def _typed(did: Did, length: int) -> ActionResult:
    if did is Did.DONE:
        return completed(f"Typed into a new tab of Notepad and read back: {length} character{'s' if length != 1 else ''}. "
                         "I did not save it.")
    if did is Did.DIFFERENT:
        return outcome_unknown("I typed into a new tab of Notepad, but could not confirm that your text is there exactly. "
                               "Please have a look.")
    return refused({
        Did.NO_NOTEPAD: "Notepad did not open, so nothing was typed.",
        Did.UNCLEAR: "I could not be sure of a new and empty tab in Notepad, so I typed nothing. Your notes were not touched. "
                     "There may be a new empty tab.",
        Did.STOPPED: "You stopped me before anything was typed.",
        Did.STOPPED_LATER: "You stopped me before anything was typed. There may be a new empty tab in Notepad.",
    }[did])


def _scrolled(did: Did, down: bool) -> ActionResult:
    where = "down" if down else "up"
    if did is Did.DONE:
        return completed(f"Scrolled {where} by one page in Notepad.")
    if did is Did.UNCHANGED:
        return ActionResult(ActionOutcome.FAILED, f"Notepad did not scroll {where}. It is probably at the "
                            f"{'end' if down else 'beginning'} already.", PartialChanges.NO)
    return refused({
        Did.NO_NOTEPAD: "Notepad is not open, so nothing was scrolled.",
        Did.UNCLEAR: "Notepad does not look or answer as I expect, so nothing more was done.",
        Did.STOPPED: "You stopped me before anything was scrolled.",
    }[did])


class SystemTyping:
    """Typing for the core. It hands out nothing of the integrations."""

    def __init__(self, allowed: Callable[[], bool], notepad: Notepad | None = None) -> None:
        """``allowed``: whether Notepad is ON now. Nothing is read yet. A test hands over ``notepad``."""
        self._allowed = allowed
        self._lock = threading.Lock()
        self._keys = itertools.count(1)
        self._texts: dict[int, str] = {}
        self._executor = TypingExecutor(notepad if notepad is not None else Notepad(), self._take, allowed)

    @property
    def executor(self) -> TypingExecutor:
        """For the registry of the Mission Manager."""
        return self._executor

    def is_allowed(self) -> bool:
        """Whether Notepad is ON."""
        return self._allowed()

    def next_stop(self) -> threading.Event:
        """Return the sign with which the user ends the next action."""
        return self._executor.next_stop()

    def close(self) -> None:
        """KYRON stops: forget everything."""
        self._executor.close()
        self.forget()

    def keep(self, text: str) -> int:
        """Keep ``text`` for one action and return its number, or 0 if it cannot be typed."""
        if not 0 < len(text) <= MOST_SIGNS or any(ord(sign) < 32 and sign not in _LINE_SIGNS or ord(sign) == 127
                                                 or 0xD800 <= ord(sign) < 0xE000 for sign in text):
            return 0
        with self._lock:
            key = next(self._keys)
            self._texts = {key: text}  # never more than one
        return key

    def forget(self) -> None:
        """Forget a text that was not typed."""
        with self._lock:
            self._texts = {}

    def _take(self, key: int) -> str | None:
        with self._lock:
            return self._texts.pop(key, None)
