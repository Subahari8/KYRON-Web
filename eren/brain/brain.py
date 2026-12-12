"""The EREN Brain: deterministic, rule-based intent understanding.

Reconstructed from ErenAI ``Engines/Brain/brain_engine.py`` (commit
``3509a41``). ``think`` runs the same pipeline in the same order: tokenize,
normalize, classify the action, extract the target and engine, extract the
nine details, build the Thought, validate it. It performs no action, calls no
model and keeps no state between calls.
"""

from __future__ import annotations

from dataclasses import dataclass

from eren.brain.extraction import all_matches, extract_quantity, first_match
from eren.brain.knowledge import KnowledgeBase
from eren.brain.phrases import match_phrase
from eren.brain.text import normalize, tokenize
from eren.brain.thought import Thought
from eren.brain.validation import validate_thought


@dataclass(frozen=True)
class BrainResult:
    """What the Brain understood from one sentence.

    ``success`` and ``reason`` are the source's validation result.
    ``actions_found`` and ``targets_found`` list every matching action and
    target category; the source kept only the first of each.
    """

    success: bool
    reason: str
    thought: Thought
    actions_found: tuple[str, ...] = ()
    targets_found: tuple[str, ...] = ()


class Brain:
    """Turn a sentence into a validated Thought using the knowledge tables."""

    def __init__(self, knowledge: KnowledgeBase) -> None:
        """Use ``knowledge`` for every word table."""
        self._knowledge = knowledge

    def think(self, sentence: str) -> BrainResult:
        """Understand ``sentence``; never raises for ordinary text."""
        phrase = match_phrase(sentence)  # M8 (M8-D4): OBS recording and scene phrases come first
        if phrase is not None:
            thought = Thought(engine="OBS", action=phrase.action, target="OBS", name=phrase.name)
            validation = validate_thought(thought)
            return BrainResult(success=validation.valid, reason=validation.reason, thought=thought,
                               actions_found=(phrase.action,), targets_found=("OBS",))
        knowledge = self._knowledge
        tokens = normalize(tokenize(sentence), knowledge.ignore_words)
        category = knowledge.category
        thought = Thought(
            engine=first_match(category("engines"), tokens),
            action=first_match(knowledge.actions, tokens),
            target=first_match(knowledge.targets, tokens),
            obj=first_match(category("objects"), tokens),
            quantity=extract_quantity(category("numbers"), tokens),
            color=first_match(category("colors"), tokens),
            material=first_match(category("materials"), tokens),
            modifier=first_match(category("modifiers"), tokens),
            direction=first_match(category("directions"), tokens),
            unit=first_match(category("units"), tokens),
            file_type=first_match(category("file_types"), tokens),
            project_type=first_match(category("project_types"), tokens),
        )
        validation = validate_thought(thought)
        return BrainResult(
            success=validation.valid,
            reason=validation.reason,
            thought=thought,
            actions_found=all_matches(knowledge.actions, tokens),
            targets_found=all_matches(knowledge.targets, tokens),
        )
