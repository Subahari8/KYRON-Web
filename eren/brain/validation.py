"""Checks whether a Thought is complete enough to describe a command.

Reconstructed from ErenAI ``Engines/Brain/thought_validator.py`` (commit
``3509a41``) with the same rules and reason texts: an action is required, and
each action requires the fields in ``REQUIRED_FIELDS``. A field counts as
present only if its value is truthy, as in the source.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType

from eren.brain.thought import Thought

REQUIRED_FIELDS = MappingProxyType(
    {
        "OPEN": ("target",),
        "RUN": ("target",),  # M7-D2: added for "run" / "play" (not in the source)
        "RECORD_START": ("target",),  # M8-D4: OBS phrases (eren/brain/phrases.py)
        "RECORD_STOP": ("target",),
        "SCENE": ("target",),
        "MARK": ("target",),  # M8-D17/D18: timestamp markers
        "CLOSE": ("target",),
        "CREATE": ("target", "object"),
        "DELETE": ("target",),
        "SEARCH": ("target",),
        "UPDATE": ("target",),
    },
)
MISSING_ACTION = "Missing action."
VALID = "Thought is valid."


@dataclass(frozen=True)
class ThoughtValidation:
    """Outcome of validating a Thought."""

    valid: bool
    reason: str
    missing: str | None = None


def validate_thought(thought: Thought) -> ThoughtValidation:
    """Validate ``thought`` against ``REQUIRED_FIELDS``."""
    if not thought.action:
        return ThoughtValidation(False, MISSING_ACTION)
    values = thought.as_dict()
    for field in REQUIRED_FIELDS.get(thought.action, ()):
        if not values.get(field):
            return ThoughtValidation(False, f"Missing {field}.", field)
    return ThoughtValidation(True, VALID)
