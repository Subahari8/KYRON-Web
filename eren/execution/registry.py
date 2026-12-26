"""Executor registry and the V1 executor contract (ADR-005 r9 §4.2, §4.3; Decision Log 1.8.0).

The registry routes a mission action to the executor for its engine
(ADR-011 D10). It refuses, before ``execute`` is called, an engine without
an executor or an action that is not in the executor's capabilities (r9 R-3,
§4.8 row B-1). Executors return an :class:`ActionResult` whose outcome and
``partial`` pair must be one of the pairs r9 §4.8 allows (row B-11).

M6 is implemented under the Project Owner's experimental bypass (OD-8); the
registry is not production routing (r9 AQ-6: the ADR-002 addendum is still
pending).

Reworked from KYRON ``services/execution/executor_registry.py``,
``base_executor.py`` and ``execution_result.py`` (``7485b60``).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from typing import Protocol

from eren.planning.plan import Action

_LOGGER = logging.getLogger(__name__)


class ActionOutcome(str, Enum):
    """What the evidence establishes about one action (r9 §4.2, §4.6)."""

    COMPLETED = "completed"  # a valid application confirmation (§4.8 A-1)
    FAILED = "failed"  # only a valid application failure result (§4.8 A-3 to A-5; R-12)
    REFUSED = "refused"  # evidence that the action was not applied (§4.8 A-2, B-1 to B-5)
    OUTCOME_UNKNOWN = "outcome_unknown"  # the evidence cannot establish the outcome (§4.8 B-6 to B-12)


class PartialChanges(str, Enum):
    """Tri-state partial changes (r9 C-1). "Unknown" is never shown as "no"."""

    NO = "no"
    YES = "yes"
    UNKNOWN = "unknown"


ALLOWED_PAIRS = frozenset({
    (ActionOutcome.COMPLETED, PartialChanges.NO),
    (ActionOutcome.REFUSED, PartialChanges.NO),
    (ActionOutcome.FAILED, PartialChanges.NO),
    (ActionOutcome.FAILED, PartialChanges.YES),
    (ActionOutcome.FAILED, PartialChanges.UNKNOWN),
    (ActionOutcome.OUTCOME_UNKNOWN, PartialChanges.UNKNOWN),
})


@dataclass(frozen=True)
class ActionResult:
    """What an executor reports for one action (r9 §4.2)."""

    outcome: ActionOutcome
    message: str
    partial: PartialChanges
    applied: tuple[str, ...] = ()
    problem: str = ""  # a fixed name for what went wrong, if EREN can learn from it (Web L2); never a text of the user

    def is_allowed(self) -> bool:
        """Return whether the outcome/partial pair is allowed (r9 §4.8 B-11)."""
        return (self.outcome, self.partial) in ALLOWED_PAIRS

    @property
    def completed(self) -> bool:
        """Return whether the action is confirmed complete with no partial changes."""
        return self.outcome is ActionOutcome.COMPLETED and self.partial is PartialChanges.NO


def completed(message: str, applied: tuple[str, ...] = ()) -> ActionResult:
    """Return a COMPLETED result (only from a valid application confirmation, r9 A-1)."""
    return ActionResult(ActionOutcome.COMPLETED, message, PartialChanges.NO, applied)


def refused(message: str) -> ActionResult:
    """Return a REFUSED result: nothing was changed by this action."""
    return ActionResult(ActionOutcome.REFUSED, message, PartialChanges.NO)


def outcome_unknown(message: str) -> ActionResult:
    """Return an OUTCOME_UNKNOWN result: anything may have happened."""
    return ActionResult(ActionOutcome.OUTCOME_UNKNOWN, message, PartialChanges.UNKNOWN)


@dataclass(frozen=True)
class ExecutorMetadata:
    """Who an executor is (r9 §4.2)."""

    engine: str  # routing key, for example "BLENDER"
    name: str  # display name
    contract_version: str  # "1"
    action_timeout: float  # seconds: the wait deadline; the cutoff adds the executor's fixed margin (R-1)


class Executor(Protocol):
    """The reduced V1 executor interface (r9 §4.2; addendum part 2)."""

    @property
    def metadata(self) -> ExecutorMetadata: ...

    @property
    def capabilities(self) -> frozenset[str]: ...

    def execute(self, action: Action) -> ActionResult: ...

    def shutdown(self) -> None: ...


def no_executor_message(engine: str) -> str:
    """Return the refusal text for an engine without an executor."""
    return f"No executor for {engine} is available yet, so nothing was run."


def not_capable_message(engine: str, action: str) -> str:
    """Return the refusal text for an action the executor does not offer (r9 §4.4)."""
    return f"{engine} cannot {action} yet, so nothing was run."


class ExecutorRegistry:
    """Map engine names to executors; one executor per engine (r9 R-10)."""

    def __init__(self, watch: Callable[[Executor], Executor] | None = None) -> None:
        """Create an empty registry. ``watch`` puts something around every executor, so that nothing can be done past it (Web L2)."""
        self._executors: dict[str, Executor] = {}
        self._watch = watch

    def add(self, executor: Executor) -> None:
        """Add ``executor`` under its engine name.

        Raises:
            ValueError: If the engine already has an executor.
        """
        engine = executor.metadata.engine
        if engine in self._executors:
            raise ValueError(f"Engine '{engine}' already has an executor.")
        self._executors[engine] = executor if self._watch is None else self._watch(executor)

    def executor_for(self, engine: str) -> Executor | None:
        """Return the executor for ``engine``, or ``None``."""
        return self._executors.get(engine)

    def engines(self) -> tuple[str, ...]:
        """Return the engines that have an executor, in insertion order."""
        return tuple(self._executors)

    def refusal_for(self, action: Action) -> ActionResult | None:
        """Return the REFUSED result for ``action`` before ``execute`` (B-1), or ``None`` if it may run."""
        executor = self._executors.get(action.engine)
        if executor is None:
            return refused(no_executor_message(action.engine))
        if action.action not in executor.capabilities:
            return refused(not_capable_message(action.engine, action.action))
        return None

    def shutdown_all(self) -> None:
        """Call ``shutdown()`` once on every executor (r9 R-11); never raises."""
        for engine, executor in self._executors.items():
            try:
                executor.shutdown()
            except Exception:  # noqa: BLE001 - shutdown records failures, never raises (R-11)
                _LOGGER.exception("Executor shutdown failed for %s.", engine)
