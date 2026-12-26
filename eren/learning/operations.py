"""How a part of KYRON describes its actions, so that EREN can learn from them (Web L2).

An executor may have a method ``operation(action)``. It says what the action needs and how that is checked, and which safe step may
follow after which problem. These steps are built in: nobody can add one from outside, neither the user, nor a card, nor an AI model.

A step must be harmless when it is done without asking: it looks again, or sets the same state once more. What types, closes, moves,
removes or starts something a second time never belongs here.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from eren.execution.registry import ActionResult

NO_CAUSE = "Not proven"


@dataclass(frozen=True)
class Step:
    """A safe step after a problem."""

    name: str  # fixed, for the memory
    words: str  # for the user: "look longer for its window"
    do: Callable[[float], ActionResult]  # gets the seconds that it needed the last time, or 0; its result is the measured state
    lasting: bool = True  # whether one success proves something; "once more" does not
    cause: str = NO_CAUSE  # what is proven if it helps


@dataclass(frozen=True)
class Need:
    """Something that must be there before the action."""

    name: str
    words: str  # what provides it: "transcribe the clip first"
    missing: str  # the cause if it is not there: "The clip has no transcript"
    is_there: Callable[[], bool]  # only looks
    provide: Callable[[], ActionResult]


@dataclass(frozen=True)
class Operation:
    """What is known about one action."""

    subject: str  # the approved program, or an empty text; never a file or a window
    about: str  # the same, as the user knows it
    category: str
    problems: Mapping[str, str]  # for every fixed name of a problem: what the user reads
    steps: Mapping[str, tuple[Step, ...]] = field(default_factory=dict)
    needs: tuple[Need, ...] = ()
    version: Callable[[], str] = lambda: ""
    lasts: bool = False  # whether it is worth to compare how long it takes
