"""Web IX-6: the types of plans and their steps."""

from __future__ import annotations

import itertools

import pytest

from eren.conversation.plan_types import BOTH, CODING, EDITING, KINDS, NAMES, OTHER, QUESTIONS, RECORDING, kind_in, steps_for
from shared.storage.plans import LONGEST_STEP, MOST_STEPS, STATES, WHERE

SAID = {"text": "count " + "many zebrafinches " * 30, "program": "joke box", "files": tuple(f"clip {number}.mkv" for number in range(40))}


@pytest.mark.parametrize("kind", [CODING, RECORDING, EDITING, BOTH])
def test_every_way_leads_to_a_plan_that_can_be_kept(kind):
    questions = [one for one in QUESTIONS[kind] if one.answers]
    for words in itertools.product(*([answer.word for answer in one.answers] for one in questions)):
        steps = steps_for(kind, dict(zip((one.key for one in questions), words)), **SAID)
        assert 0 < len(steps) <= MOST_STEPS and all(0 < len(one.what) <= LONGEST_STEP and one.where in WHERE and one.state in STATES for one in steps)


def test_the_types_differ():
    where = {kind: [one.where for one in steps_for(kind, {"work": "new", "what": "gameplay", "many": "one", "length": "short"}, text="a quiz")] for kind in (CODING, RECORDING, EDITING, BOTH)}
    assert where == {CODING: ["develop"] * 2, RECORDING: ["record"] * 3, EDITING: ["create"] * 4, BOTH: ["record"] * 2 + ["create"] * 4}
    assert not any("last recording" in one.what for kind in where for one in steps_for(kind, {"work": "new", "what": "screen", "many": "several", "length": "long"}, text="x"))
    assert [one.word for one in KINDS] == list(NAMES) == [CODING, RECORDING, EDITING, BOTH, OTHER]


@pytest.mark.parametrize("words, kind", [("a recording", RECORDING), ("record the gameplay and edit a short", BOTH), ("edit my trip", EDITING), ("make a small snake game", CODING), ("coding", CODING), ("sort my photos", ""), ("", "")])
def test_a_type_that_was_named_is_not_asked_again(words, kind):
    assert kind_in(words) == kind
