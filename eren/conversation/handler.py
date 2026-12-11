"""Bounded request handling for M3: text -> Brain thought -> outcome.

This is the only conversation/command seam in M3. It understands a typed
request with the Brain and says what it understood. It runs nothing: there is
no AI model, no action execution, no mission, no memory and no planning.

Outcomes:

* ``UNDERSTOOD`` — one command with everything it needs (the Brain validated it).
* ``INCOMPLETE`` — a command was recognised but a required part is missing.
* ``AMBIGUOUS`` — more than one command or more than one target was named.
* ``NOT_UNDERSTOOD`` — no command was recognised (free conversation is a
  later module).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Protocol

from eren.brain.brain import BrainResult
from eren.brain.thought import Thought

NOTHING_RUN = "Running commands is not available yet, so nothing was run."
NOT_UNDERSTOOD_MESSAGE = (
    "I could not find a command in that. Free conversation with EREN is not available yet."
)
AMBIGUOUS_MESSAGE = "That names more than one {what} ({names}). Please ask for one thing at a time."


class _Thinker(Protocol):
    def think(self, sentence: str) -> BrainResult: ...


class OutcomeKind(str, Enum):
    """How a request was understood."""

    UNDERSTOOD = "understood"
    INCOMPLETE = "incomplete"
    AMBIGUOUS = "ambiguous"
    NOT_UNDERSTOOD = "not_understood"


@dataclass(frozen=True)
class Outcome:
    """The handler's answer for one request."""

    kind: OutcomeKind
    message: str
    reason: str
    thought: Thought


def describe(thought: Thought) -> str:
    """Return a compact ``FIELD value`` summary of what the Brain found."""
    return ", ".join(f"{field} {value}" for field, value in thought.found())


class RequestHandler:
    """Classify one request with the Brain and produce an Outcome."""

    def __init__(self, brain: _Thinker) -> None:
        """Use ``brain`` to understand requests."""
        self._brain = brain

    def handle(self, text: str) -> Outcome:
        """Understand ``text`` and return what was understood; runs nothing.

        Raises:
            Exception: Whatever the Brain raises (for example a knowledge
                error); the facade turns it into an error result.
        """
        result = self._brain.think(text)
        thought = result.thought
        if len(result.actions_found) > 1:
            names = ", ".join(result.actions_found)
            return Outcome(OutcomeKind.AMBIGUOUS, AMBIGUOUS_MESSAGE.format(what="command", names=names),
                           "Multiple actions.", thought)
        if len(result.targets_found) > 1:
            names = ", ".join(result.targets_found)
            return Outcome(OutcomeKind.AMBIGUOUS, AMBIGUOUS_MESSAGE.format(what="target", names=names),
                           "Multiple targets.", thought)
        if thought.action is None:
            return Outcome(OutcomeKind.NOT_UNDERSTOOD, NOT_UNDERSTOOD_MESSAGE, result.reason, thought)
        if not result.success:
            message = (
                f"I recognised the command {thought.action}, but the request is incomplete: "
                f"{result.reason[:-1].lower()}."
            )
            return Outcome(OutcomeKind.INCOMPLETE, message, result.reason, thought)
        return Outcome(OutcomeKind.UNDERSTOOD, f"Understood: {describe(thought)}. {NOTHING_RUN}",
                       result.reason, thought)
