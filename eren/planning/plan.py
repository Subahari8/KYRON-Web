"""Minimal mission plan model: Plan -> Steps -> Actions (M4, Owner decision D-3 on B-2).

Frozen values only. ``plan_from_thought`` turns one understood command into
one Plan with one Step holding one Action. There is no decomposition and no
autonomous planning.
"""

from __future__ import annotations

from dataclasses import dataclass

from eren.brain.thought import Thought

# Host applications whose commands become missions (ADR-011 D10, AA-04).
# Brain targets only; Premiere is not in the Brain's knowledge yet.
MISSION_TARGETS = frozenset({"BLENDER", "GODOT", "OBS"})


@dataclass(frozen=True)
class Action:
    """One thing to do with one host application.

    ``engine`` is the routing key for the executor registry (the target
    application, for example ``BLENDER``). ``details`` holds the other fields
    the Brain found, as ``(field, value)`` pairs in Thought order.
    """

    engine: str
    action: str
    details: tuple[tuple[str, str | int], ...] = ()

    def describe(self) -> str:
        """Return a short title such as ``OPEN BLENDER`` or ``CREATE 10 RED CUBE in BLENDER``."""
        values = dict(self.details)
        if "name" in values:  # M8: "SCENE Gameplay in OBS", "RECORD_START Minecraft in OBS"
            return f"{self.action} {values['name']} in {self.engine}"
        parts = [self.action] + [
            str(values[key]) for key in ("quantity", "color", "material", "object") if key in values
        ]
        if "object" in values:
            return f"{' '.join(parts)} in {self.engine}"
        return f"{self.action} {self.engine}"


@dataclass(frozen=True)
class Step:
    """An ordered group of actions."""

    title: str
    actions: tuple[Action, ...]


@dataclass(frozen=True)
class Plan:
    """What a mission will do, in order."""

    goal: str
    steps: tuple[Step, ...]

    def actions(self) -> tuple[Action, ...]:
        """Return every action of every step, in order."""
        return tuple(action for step in self.steps for action in step.actions)


def is_mission_request(thought: Thought) -> bool:
    """Return whether ``thought`` acts on a host application (a mission, D10)."""
    return thought.action is not None and thought.target in MISSION_TARGETS


def plan_from_thought(thought: Thought) -> Plan:
    """Build the one-step, one-action plan for an understood host-application command.

    Raises:
        ValueError: If ``thought`` is not a mission request.
    """
    if not is_mission_request(thought) or thought.action is None or thought.target is None:
        raise ValueError("Only an understood host-application command becomes a plan.")
    details = tuple(
        (field, value) for field, value in thought.found() if field not in ("action", "target")
    )
    action = Action(engine=thought.target, action=thought.action, details=details)
    title = action.describe()
    return Plan(goal=title, steps=(Step(title=title, actions=(action,)),))
