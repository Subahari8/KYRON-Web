"""Minimal plan model tests (M4, decision D-3): one understood command -> one step -> one action."""

from __future__ import annotations

import dataclasses

import pytest

from eren.brain.brain import Brain
from eren.brain.knowledge import KnowledgeBase
from eren.planning.plan import MISSION_TARGETS, Action, Plan, Step, is_mission_request, plan_from_thought

BRAIN = Brain(KnowledgeBase())


@pytest.mark.parametrize(
    ("text", "mission"),
    [
        ("open blender", True),
        ("launch godot", True),
        ("close obs", True),
        ("create a red cube in blender", True),
        ("search google", False),
        ("update files", False),
        ("open", False),
        ("hello there", False),
    ],
)
def test_only_host_application_commands_are_missions(text: str, mission: bool) -> None:
    assert is_mission_request(BRAIN.think(text).thought) is mission


def test_plan_has_exactly_one_step_and_one_action() -> None:
    plan = plan_from_thought(BRAIN.think("Create 10 red metal cubes in Blender").thought)

    assert len(plan.steps) == 1 and len(plan.actions()) == 1
    action = plan.actions()[0]
    assert action.engine == "BLENDER" and action.action == "CREATE"
    assert dict(action.details) == {
        "engine": "BLENDER", "object": "CUBE", "quantity": 10, "color": "RED", "material": "METAL",
    }
    assert plan.goal == "CREATE 10 RED METAL CUBE in BLENDER"


def test_simple_command_title() -> None:
    assert plan_from_thought(BRAIN.think("open blender").thought).goal == "OPEN BLENDER"


def test_non_mission_thought_is_rejected() -> None:
    with pytest.raises(ValueError):
        plan_from_thought(BRAIN.think("search google").thought)


def test_plan_values_are_frozen() -> None:
    plan = Plan("G", (Step("S", (Action("BLENDER", "OPEN"),)),))

    with pytest.raises(dataclasses.FrozenInstanceError):
        plan.goal = "X"  # type: ignore[misc]
    assert MISSION_TARGETS == frozenset({"BLENDER", "GODOT", "OBS", "PREMIERE"})  # PREMIERE: M11 (PR-003)
