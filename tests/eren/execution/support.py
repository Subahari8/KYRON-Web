"""Test stand-ins for M4: fake executors, a recording observer, plan builders and a wait helper.

No real executor, application or process is involved anywhere.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from pathlib import Path

from eren.execution.history import MissionStore
from eren.execution.mission_manager import MissionManager
from eren.execution.models import MissionsView
from eren.execution.registry import (
    ActionOutcome,
    ActionResult,
    ExecutorMetadata,
    ExecutorRegistry,
    PartialChanges,
)
from eren.planning.plan import Action, Plan, Step

WAIT = 5.0


def wait_for(condition: Callable[[], bool], timeout: float = WAIT) -> bool:
    """Poll ``condition`` until true or ``timeout`` seconds pass."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        threading.Event().wait(0.005)
    return condition()


def plan(*engines: str, goal: str = "TEST MISSION") -> Plan:
    """A plan with one step and one OPEN action per engine."""
    actions = tuple(Action(engine=engine, action="OPEN") for engine in engines)
    return Plan(goal=goal, steps=(Step(title=goal, actions=actions),))


class GateExecutor:
    """Fake executor (r9 interface): blocks each action until released; records calls and threads."""

    def __init__(self, engine: str = "FAKE", *, fail: bool = False, raises: bool = False,
                 capabilities: frozenset[str] = frozenset({"OPEN"})) -> None:
        self._engine = engine
        self._capabilities = capabilities
        self.shutdowns = 0
        self.fail = fail
        self.raises = raises
        self.calls: list[Action] = []
        self.threads: list[threading.Thread] = []
        self.entered = threading.Event()
        self.release = threading.Event()
        self.release.set()

    @property
    def metadata(self) -> ExecutorMetadata:
        return ExecutorMetadata(engine=self._engine, name=self._engine.title(), contract_version="1", action_timeout=1.0)

    @property
    def capabilities(self) -> frozenset[str]:
        return self._capabilities

    def shutdown(self) -> None:
        self.shutdowns += 1

    def execute(self, action: Action) -> ActionResult:
        self.calls.append(action)
        self.threads.append(threading.current_thread())
        self.entered.set()
        self.release.wait(60)
        if self.raises:
            raise RuntimeError("executor crashed")
        if self.fail:
            return ActionResult(ActionOutcome.FAILED, "failed on purpose", PartialChanges.NO)
        return ActionResult(ActionOutcome.COMPLETED, "done", PartialChanges.NO)


class ViewRecorder:
    """Mission observer that records every view and the thread it arrived on."""

    def __init__(self) -> None:
        self.views: list[MissionsView] = []
        self.threads: set[str] = set()

    def on_missions(self, view: MissionsView) -> None:
        self.views.append(view)
        self.threads.add(threading.current_thread().name)


def manager_with(
    tmp_path: Path,
    *executors: GateExecutor,
    stop_timeout: float = 5.0,
) -> MissionManager:
    """A Mission Manager with the given fake executors and a temporary mission file."""
    registry = ExecutorRegistry()
    for executor in executors:
        registry.add(executor)
    return MissionManager(registry, MissionStore(tmp_path / "missions.json"), stop_timeout=stop_timeout)
