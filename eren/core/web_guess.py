"""Ask the local AI which command a sentence in the user's own words could mean (Web QM-2). It only suggests one from a fixed list
(``eren.conversation.guess``); ``eren.core.web_steps`` asks the user, and only a yes does it. Nothing here logs a text.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Protocol

from eren.ai.web import Asked
from eren.conversation import guess
from eren.conversation.coding import is_follow_up

LIMIT_SECONDS = 20.0  # then the message is conversation; the model may have to be loaded first
TALK_SECONDS = 600.0  # so long "make it shorter" belongs to the talk with the AI


class Thinks(Protocol):
    """What is needed of the AI service."""

    def think(self, question: str, form: dict[str, object], coding: bool, may_ask: Callable[[], bool], limit: float) -> tuple[Asked, str]: ...

    def stop_check(self) -> None: ...


class Guesser:
    """Called on EREN's request worker; ``cancel`` from any thread."""

    def __init__(self, ai: Thinks | None, gaming: Callable[[], bool], *, clock: Callable[[], float] = time.monotonic) -> None:
        """``ai``: the local AI service, if there is one. In Gaming Mode it is never asked."""
        self._ai, self._gaming, self._clock = ai, gaming, clock
        self._talked: float | None = None
        self._thinking = False

    def talked(self) -> None:
        """The AI answers the user now."""
        self._talked = self._clock()

    def cancel(self) -> bool:
        """The user has said stop."""
        thinking = self._thinking
        if thinking and self._ai is not None:
            self._ai.stop_check()
        return thinking

    def command_for(self, text: str) -> str:
        """Return the command that ``text`` could mean, or an empty text."""
        return guess.command_in(self._ask(text, False))

    def commands_for(self, text: str) -> tuple[str, ...]:
        """Return up to three commands that ``text`` could mean, the most likely first."""
        return guess.commands_in(self._ask(text, True))

    def _ask(self, text: str, several: bool) -> str:
        in_talk = self._talked is not None and self._clock() - self._talked < TALK_SECONDS
        if self._ai is None or self._gaming() or not guess.worth_asking(text) or (in_talk and is_follow_up(text)):
            return ""
        self._thinking = True
        try:
            asked, answer = self._ai.think(guess.question(text, several), guess.SEVERAL if several else guess.FORM, False, lambda: not self._gaming(), LIMIT_SECONDS)
        finally:
            self._thinking = False
        return answer if asked is Asked.ANSWERED else ""
