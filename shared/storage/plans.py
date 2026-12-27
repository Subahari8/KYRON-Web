"""The user's present plan and what is unfinished (Web EH-2): one small file of private data, replaced as a whole.

Nothing of it is logged. A file that cannot be used never stops KYRON: it is kept beside the new one.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from shared.storage.safe_file import write_safely

FORMAT = 1
MOST_STEPS = 6
LONGEST_STEP, LONGEST_NAME, LONGEST_GOAL = 160, 60, 4000  # characters
WHERE = ("home", "create", "develop", "record", "learn", "projects", "system", "outside")  # a workspace, or outside of KYRON
STATES = ("open", "done", "skipped")


@dataclass(frozen=True)
class PlanStep:
    """One step: ``what`` is to be done, and in which workspace."""

    what: str
    where: str
    state: str = "open"


@dataclass(frozen=True)
class UserPlan:
    """What the user wants to do."""

    name: str
    goal: str  # in the user's own words
    steps: tuple[PlanStep, ...]


@dataclass(frozen=True)
class Kept:
    """All that is kept: the plan, a program that could not be finished (its name and the wish), and when the last briefing was."""

    plan: UserPlan | None = None
    program: tuple[str, str] | None = None
    told: float = 0.0


class PlanStore:
    """Loads and saves them."""

    def __init__(self, path: Path) -> None:
        """Use ``path``; nothing is read or written yet."""
        self._path = path

    def load(self) -> Kept:
        """Return what is kept; an unusable file is set aside.

        Raises:
            OSError: If the file exists but cannot be read or set aside now.
        """
        try:
            content = self._path.read_bytes()
        except FileNotFoundError:
            return Kept()
        try:
            data = json.loads(content.decode("utf-8"))
            if data["format"] != FORMAT:
                raise ValueError("another format")
            plan, program, told = data["plan"], data["program"], data["told"]
            if program is not None and not (isinstance(program, list) and len(program) == 2 and all(isinstance(one, str) for one in program)):
                raise ValueError("no program")
            if type(told) not in (int, float):
                raise ValueError("no time")
            return Kept(_plan(plan) if plan is not None else None, (program[0], program[1]) if program is not None else None, float(told))
        except (ValueError, KeyError, TypeError, RecursionError):
            os.rename(self._path, self._free_name())  # on Windows this never replaces a file
            return Kept()

    def save(self, kept: Kept) -> None:
        """Replace the file. Raises ``OSError`` if that fails; the file is then as it was."""
        write_safely(self._path, json.dumps({"format": FORMAT, **asdict(kept)}, ensure_ascii=False, indent=1).encode("utf-8"))

    def _free_name(self) -> Path:
        number = 1
        while (path := self._path.with_name(f"{self._path.stem}.unusable-{number}.json")).exists():
            number += 1
        return path


def _plan(data: dict[str, object]) -> UserPlan:
    steps = data["steps"]
    if not isinstance(steps, list) or not 0 < len(steps) <= MOST_STEPS:
        raise ValueError("no steps")
    found = tuple(PlanStep(**one) for one in steps)
    name, goal = data["name"], data["goal"]
    if not isinstance(name, str) or not isinstance(goal, str) or len(name) > LONGEST_NAME or len(goal) > LONGEST_GOAL:
        raise ValueError("no name")
    if any(not isinstance(one.what, str) or not one.what or len(one.what) > LONGEST_STEP or one.where not in WHERE or one.state not in STATES for one in found):
        raise ValueError("no step")
    return UserPlan(name, goal, found)
