"""Request handler tests: understood, incomplete, ambiguous, not understood, errors."""

from __future__ import annotations

import pytest

from eren.brain.brain import Brain, BrainResult
from eren.brain.knowledge import KnowledgeBase, KnowledgeError
from eren.conversation.handler import (
    NOT_UNDERSTOOD_MESSAGE,
    NOTHING_RUN,
    OutcomeKind,
    RequestHandler,
    describe,
)

HANDLER = RequestHandler(Brain(KnowledgeBase()))


@pytest.mark.parametrize(
    ("text", "summary"),
    [
        ("Open Blender", "engine BLENDER, action OPEN, target BLENDER"),
        ("Search Google", "engine WEB, action SEARCH, target GOOGLE"),
        (
            "make five blue glass spheres in blender",
            "engine BLENDER, action CREATE, target BLENDER, object SPHERE, quantity 5, color BLUE, material GLASS",
        ),
    ],
)
def test_understood_commands_say_what_was_understood_and_that_nothing_ran(text: str, summary: str) -> None:
    outcome = HANDLER.handle(text)

    assert outcome.kind is OutcomeKind.UNDERSTOOD
    assert outcome.message == f"Understood: {summary}. {NOTHING_RUN}"
    assert describe(outcome.thought) == summary
    assert outcome.reason == "Thought is valid."


@pytest.mark.parametrize(
    ("text", "missing"),
    [("Open", "missing target"), ("create blender", "missing object"), ("build a game", "missing target")],
)
def test_incomplete_commands_name_the_missing_part(text: str, missing: str) -> None:
    outcome = HANDLER.handle(text)

    assert outcome.kind is OutcomeKind.INCOMPLETE
    assert outcome.message.endswith(f"incomplete: {missing}.")


@pytest.mark.parametrize(
    ("text", "names"),
    [
        ("close blender and open godot", "command (OPEN, CLOSE)"),
        ("search google and youtube", "target (YOUTUBE, GOOGLE)"),
    ],
)
def test_ambiguous_requests_are_not_guessed(text: str, names: str) -> None:
    outcome = HANDLER.handle(text)

    assert outcome.kind is OutcomeKind.AMBIGUOUS
    assert f"more than one {names}" in outcome.message


@pytest.mark.parametrize("text", ["hello there", "what time is it", "look for my files"])
def test_text_without_a_command_is_not_understood(text: str) -> None:
    outcome = HANDLER.handle(text)

    assert outcome.kind is OutcomeKind.NOT_UNDERSTOOD
    assert outcome.message == NOT_UNDERSTOOD_MESSAGE
    assert "not available yet" in outcome.message


def test_brain_errors_propagate_to_the_facade() -> None:
    class BrokenBrain:
        def think(self, sentence: str) -> BrainResult:
            raise KnowledgeError("knowledge missing")

    with pytest.raises(KnowledgeError):
        RequestHandler(BrokenBrain()).handle("open blender")
