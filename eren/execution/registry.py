"""Executor registry: routes a mission action to the executor for its engine (ADR-011 D10).

**Provisional contract.** Implemented under the Project Owner's experimental
M4 decisions D-1 and D-2: the ADR-002 addendum (request routing) remains
PROPOSED and the ADR-005 executor-contract review has not happened. This
contract must be reviewed before any real execution capability is added.

Reworked from KYRON ``services/execution/executor_registry.py``,
``base_executor.py`` and ``execution_result.py`` (``7485b60``). In M4 the
production registry is empty: no executor exists until a later module.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from eren.planning.plan import Action


@dataclass(frozen=True)
class ActionResult:
    """What an executor reports for one action."""

    success: bool
    message: str


class Executor(Protocol):
    """Runs actions for one engine. Called only on the mission worker thread."""

    @property
    def engine(self) -> str: ...

    def execute(self, action: Action) -> ActionResult: ...


class ExecutorRegistry:
    """Map engine names to executors; one executor per engine."""

    def __init__(self) -> None:
        """Create an empty registry."""
        self._executors: dict[str, Executor] = {}

    def add(self, executor: Executor) -> None:
        """Add ``executor`` under its engine name.

        Raises:
            ValueError: If the engine already has an executor.
        """
        engine = executor.engine
        if engine in self._executors:
            raise ValueError(f"Engine '{engine}' already has an executor.")
        self._executors[engine] = executor

    def executor_for(self, engine: str) -> Executor | None:
        """Return the executor for ``engine``, or ``None``."""
        return self._executors.get(engine)

    def engines(self) -> tuple[str, ...]:
        """Return the engines that have an executor, in insertion order."""
        return tuple(self._executors)
