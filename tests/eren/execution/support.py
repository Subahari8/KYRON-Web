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
from eren.execution.registry import ActionResult, ExecutorRegistry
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
    """Fake executor: blocks each action until released; records calls and threads."""

    def __init__(self, engine: str = "FAKE", *, fail: bool = False, raises: bool = False) -> None:
        self._engine = engine
        self.fail = fail
        self.raises = raises
        self.calls: list[Action] = []
        self.threads: list[threading.Thread] = []
        self.entered = threading.Event()
        self.release = threading.Event()
        self.release.set()

    @property
    def engine(self) -> str:
        return self._engine

    def execute(self, action: Action) -> ActionResult:
        self.calls.append(action)
        self.threads.append(threading.current_thread())
        self.entered.set()
        self.release.wait(60)
        if self.raises:
            raise RuntimeError("executor crashed")
        return ActionResult(not self.fail, "failed on purpose" if self.fail else "done")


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
