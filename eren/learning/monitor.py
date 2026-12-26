"""EREN's closed loop (Web L2): it watches every action, examines a failure, tries at most two safe steps, and learns.

``Monitor.watch`` is put around every executor, so nothing is done past it. For one action:

1. What does the memory know? What the action needs and what was missing before is checked and provided first.
2. The action is done and measured.
3. After a problem the needs are checked, then the safe steps for this problem are tried, a proven one first. A step that did not help
   twice in a row with this version of the program is left out.
4. Only the measured result of the executor says whether it worked. Then the memory keeps what helped, or that nothing did.

The user's stop and the end of KYRON end everything at once, and nothing is learned from them. An error in here never changes what the
action has done: its result is returned as it is.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, replace

from eren.execution.registry import ActionResult, Executor, ExecutorMetadata
from eren.learning.extract import Learner
from eren.learning.operations import NO_CAUSE, Operation, Step
from eren.planning.plan import Action

_LOGGER = logging.getLogger(__name__)
MOST_STEPS = 2  # that EREN tries by itself


@dataclass(frozen=True)
class _Try:
    step: Step
    result: ActionResult


class Monitor:
    """Puts the loop around executors."""

    def __init__(self, learner: Learner, *, clock: Callable[[], float] = time.monotonic) -> None:
        """``learner`` keeps what is learned."""
        self._learner, self._clock = learner, clock

    def watch(self, executor: Executor) -> Executor:
        """Return ``executor`` with the loop around it."""
        return _Watched(executor, self._learner, self._clock)


class _Watched:
    """One executor, as the registry sees it. Used on the mission worker only."""

    def __init__(self, executor: Executor, learner: Learner, clock: Callable[[], float]) -> None:
        self._executor, self._learner, self._clock = executor, learner, clock

    @property
    def metadata(self) -> ExecutorMetadata:
        return self._executor.metadata

    @property
    def capabilities(self) -> frozenset[str]:
        return self._executor.capabilities

    def shutdown(self) -> None:
        self._executor.shutdown()

    def execute(self, action: Action) -> ActionResult:
        """Do ``action`` with the loop around it."""
        describe = getattr(self._executor, "operation", None)
        try:
            about: Operation | None = describe(action) if describe is not None and self._learner.ready else None
        except Exception as error:  # noqa: BLE001 - what is only for learning must not prevent the action
            _LOGGER.error("An action could not be described: %s.", type(error).__name__)
            about = None
        if about is None:
            return self._executor.execute(action)
        case = self._learner.case(self.metadata.engine, action.action, about)
        began = self._clock()
        first = [Step(need.name, need.words, lambda _, need=need: need.provide()) for need in about.needs if case.is_known(need.name) and not need.is_there()]
        for step in first:
            step.do(0.0)  # whether that was enough, the action itself shows
        result = self._executor.execute(action)
        if result.completed or not result.problem:
            return self._ended(case, result, first, self._clock() - began)
        return self._solve(case, about, action, result, began)

    # -- the parts ---------------------------------------------------------------------------------------------

    def _ended(self, case, result: ActionResult, first: list[Step], seconds: float) -> ActionResult:
        """No problem, or one that nothing can be learned from, such as the user's stop."""
        try:
            return replace(result, message=result.message + case.went_well(first, seconds)) if result.completed else result
        except Exception as error:  # noqa: BLE001 - the action has been done, whatever happens here
            _LOGGER.error("Nothing could be learned: %s.", type(error).__name__)
            return result

    def _solve(self, case, about: Operation, action: Action, result: ActionResult, began: float) -> ActionResult:
        problem, tried = result.problem, []
        steps = [Step(need.name, need.words, lambda _, need=need: self._provided(need, action), cause=need.missing)
                 for need in about.needs if not need.is_there()]
        for step in case.in_order(problem, (*steps, *about.steps.get(problem, ())))[:MOST_STEPS]:
            _LOGGER.info("After the problem %s: %s.", problem, step.name)
            result = step.do(case.seconds(problem, step.name))
            if not result.completed and not result.problem:
                return result  # stopped, or KYRON ends: nothing is learned
            tried.append(_Try(step, result))
            if result.completed:
                break
        try:
            if result.completed:
                last = tried[-1].step
                note = case.solved(problem, last, tuple(one.step for one in tried[:-1]), self._clock() - began)
            else:
                note = case.unresolved(problem, tuple(one.step for one in tried), self._clock() - began)
        except Exception as error:  # noqa: BLE001 - as above
            _LOGGER.error("Nothing could be learned: %s.", type(error).__name__)
            note = ""
        return replace(result, message=result.message + note)

    def _provided(self, need, action: Action) -> ActionResult:
        """Provide what was missing; only then the action is done once more, because it could not have worked before."""
        provided = need.provide()
        return self._executor.execute(action) if provided.completed else provided


__all__ = ["MOST_STEPS", "NO_CAUSE", "Monitor"]
