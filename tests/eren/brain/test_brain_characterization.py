"""Characterization tests: the reconstructed Brain behaves exactly like the ErenAI source.

``source_brain_golden.json`` was produced by running the ORIGINAL ErenAI Brain
(``Engines/Brain/brain_engine.think``, extracted read-only from commit
``3509a41`` with ``git archive``) over the corpus it contains, on 2026-12-10.
Each case pins the normalized tokens, ``success``, ``reason`` and every
Thought field. The source quirks below are pinned on purpose; M3 does not
change inherited behaviour without evidence.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from eren.brain.brain import Brain
from eren.brain.knowledge import KnowledgeBase
from eren.brain.text import normalize, tokenize

GOLDEN = json.loads((Path(__file__).parent / "source_brain_golden.json").read_text(encoding="utf-8"))
KNOWLEDGE = KnowledgeBase()
BRAIN = Brain(KNOWLEDGE)


def test_golden_corpus_is_present() -> None:
    assert len(GOLDEN) == 38


@pytest.mark.parametrize("case", GOLDEN, ids=[repr(case["input"]) for case in GOLDEN])
def test_matches_the_source_brain(case: dict[str, object]) -> None:
    sentence = str(case["input"])

    result = BRAIN.think(sentence)

    assert list(normalize(tokenize(sentence), KNOWLEDGE.ignore_words)) == case["tokens"]
    assert result.success is case["success"]
    assert result.reason == case["reason"]
    assert result.thought.as_dict() == case["thought"]


def _golden(sentence: str) -> dict[str, object]:
    return next(case for case in GOLDEN if case["input"] == sentence)


# Source quirks, pinned (see the M3 provenance record).


def test_quirk_multi_word_entries_never_match() -> None:
    assert _golden("look for my files")["thought"]["action"] is None  # "look for" is in SEARCH
    assert BRAIN.think("look for my files").thought.action is None


def test_quirk_eren_is_an_ignore_word_so_project_type_eren_is_unreachable() -> None:
    assert BRAIN.think("open my eren project").thought.project_type is None


def test_quirk_first_category_wins_not_first_word() -> None:
    # OPEN is listed before CLOSE in brain_commands.json.
    assert BRAIN.think("close blender and open godot").thought.action == "OPEN"


def test_quirk_negation_is_ignored() -> None:
    # "don't" is just another token: the source understands this as CLOSE BLENDER.
    # Harmless while EREN runs nothing (M3); a known issue for any module that executes.
    assert _golden("don't close blender")["thought"]["action"] == "CLOSE"
    result = BRAIN.think("don't close blender")
    assert (result.thought.action, result.thought.target, result.success) == ("CLOSE", "BLENDER", True)


def test_think_is_deterministic_and_stateless() -> None:
    first = BRAIN.think("Create 10 red metal cubes in Blender")
    BRAIN.think("hello there")

    assert BRAIN.think("Create 10 red metal cubes in Blender") == first
