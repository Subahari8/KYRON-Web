"""EREN's facade for KYRON Web: the same one, and four things that only a page with a local model needs (M4).

* what names no application is conversation, also if it contains a word like "make" or "open": "make it shorter" is
  no unfinished command. A coding question is conversation too, unless it is a real command for an application
* a running answer can be stopped, by the user or because KYRON Web stops
* what the user tells EREN to forget also leaves the conversation of this session, which the model reads
* everything else is ``ErenFacade``, unchanged

Remembered facts are not given to the model (Owner decision M10-D2).
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from eren.ai.web import WebAIService
from eren.conversation.coding import is_coding_request
from eren.conversation.handler import NOT_UNDERSTOOD_MESSAGE, Outcome, OutcomeKind
from eren.core.contracts import ErenResult
from eren.core.facade import ErenFacade
from eren.memory.commands import CommandKind, MemoryCommand
from eren.planning.plan import is_mission_request


class _Conversation:
    """Passes on what the handler understood, but gives to the conversation what is no command."""

    def __init__(self, handler: Any) -> None:
        self._handler = handler

    def handle(self, text: str) -> Outcome:
        outcome = self._handler.handle(text)
        thought = outcome.thought
        if outcome.kind is OutcomeKind.UNDERSTOOD:
            talk = not is_mission_request(thought) and is_coding_request(text)
        else:
            talk = (thought.engine is None and thought.target is None) or is_coding_request(text)
        if not talk:
            return outcome
        return replace(outcome, kind=OutcomeKind.NOT_UNDERSTOOD, message=NOT_UNDERSTOOD_MESSAGE)


class WebFacade(ErenFacade):
    """The one entry of ``webui`` to EREN."""

    def __init__(self, handler: Any, *, chat: WebAIService | None = None, **parts: Any) -> None:
        """Take the parts of ``ErenFacade``; ``chat`` can be stopped. Without it nothing is different."""
        super().__init__(handler if chat is None else _Conversation(handler), chat=chat, **parts)
        self._answers = chat

    def cancel_answer(self, request_id: int) -> bool:
        """Stop the model's answer to ``request_id`` if it is being made now; never waits."""
        with self._lock:
            now = self._current == request_id
        return now and self._answers is not None and self._answers.cancel()

    def stop(self) -> None:
        """Stop a running answer first: nobody will read it, and it must not hold up the stop."""
        if self._answers is not None:
            self._answers.close()
        super().stop()

    def _answer_memory(self, request_id: int, command: MemoryCommand, outcome: Outcome) -> ErenResult:
        result = super()._answer_memory(request_id, command, outcome)
        if command.kind is CommandKind.FORGET and self._session is not None:
            self._session.clear()
        return result
