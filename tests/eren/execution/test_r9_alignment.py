"""M6 phase 2: the M4 registry and Mission Manager aligned with ADR-005 r9 (B-1, B-9, B-11, R-11, §4.4)."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path

import pytest

from eren.execution.history import MissionStore
from eren.execution.mission_manager import MissionManager
from eren.execution.models import ActionRecord, ActionStatus, MissionSnapshot, MissionStatus
from eren.execution.registry import (
    ActionOutcome,
    ActionResult,
    ExecutorRegistry,
    PartialChanges,
    not_capable_message,
)
from eren.planning.plan import Action, Plan, Step
from tests.eren.execution.support import GateExecutor, manager_with, plan, wait_for


@pytest.fixture
def managers() -> Iterator[list[MissionManager]]:
    started: list[MissionManager] = []
    yield started
    for manager in started:
        manager.stop()


def _run(managers: list[MissionManager], manager: MissionManager, mission_plan: Plan) -> MissionSnapshot:
    manager.start()
    managers.append(manager)
    mission_id = manager.submit(mission_plan)
    assert wait_for(lambda: any(m.id == mission_id for m in manager.view().history))
    return next(m for m in manager.view().history if m.id == mission_id)


class ResultExecutor(GateExecutor):
    def __init__(self, engine: str, result: object) -> None:
        super().__init__(engine)
        self.result = result

    def execute(self, action: Action) -> ActionResult:  # type: ignore[override]
        self.calls.append(action)
        return self.result  # type: ignore[return-value]


def test_action_outside_capabilities_is_refused_before_execute(tmp_path: Path, managers: list[MissionManager]) -> None:
    executor = GateExecutor("BLENDER", capabilities=frozenset({"CREATE"}))
    mission = _run(managers, manager_with(tmp_path, executor), plan("BLENDER"))  # plan() uses OPEN
    assert executor.calls == []
    assert mission.status is MissionStatus.FAILED
    assert mission.failure == not_capable_message("BLENDER", "OPEN")
    assert (mission.actions[0].outcome, mission.actions[0].partial) == ("refused", "no")


@pytest.mark.parametrize("bad", [
    ActionResult(ActionOutcome.COMPLETED, "x", PartialChanges.YES),
    ActionResult(ActionOutcome.REFUSED, "x", PartialChanges.UNKNOWN),
    ActionResult(ActionOutcome.OUTCOME_UNKNOWN, "x", PartialChanges.NO),
    "not a result",
])
def test_disallowed_result_becomes_outcome_unknown(tmp_path: Path, managers: list[MissionManager], bad: object) -> None:
    mission = _run(managers, manager_with(tmp_path, ResultExecutor("A", bad)), plan("A"))
    assert mission.status is MissionStatus.FAILED
    assert (mission.actions[0].outcome, mission.actions[0].partial) == ("outcome_unknown", "unknown")
    assert "outcome unknown" in (mission.failure or "")


@pytest.mark.parametrize("result, status", [
    (ActionResult(ActionOutcome.COMPLETED, "ok", PartialChanges.NO, ("KYRON Cube",)), MissionStatus.COMPLETED),
    (ActionResult(ActionOutcome.FAILED, "Blender reported an error.", PartialChanges.YES, ("KYRON Cube",)), MissionStatus.FAILED),
    (ActionResult(ActionOutcome.REFUSED, "nothing was changed", PartialChanges.NO), MissionStatus.FAILED),
])
def test_outcome_partial_and_applied_are_recorded(tmp_path: Path, managers: list[MissionManager],
                                                  result: ActionResult, status: MissionStatus) -> None:
    mission = _run(managers, manager_with(tmp_path, ResultExecutor("A", result)), plan("A"))
    record = mission.actions[0]
    assert mission.status is status
    assert (record.outcome, record.partial, record.applied) == (result.outcome.value, result.partial.value, result.applied)


def test_executors_are_shut_down_once_after_the_manager_stops(tmp_path: Path) -> None:
    executor = GateExecutor("A")
    manager = manager_with(tmp_path, executor)
    manager.start()
    manager.stop()
    manager.stop()
    assert executor.shutdowns == 1


def test_shutdown_failure_never_raises() -> None:
    class Boom(GateExecutor):
        def shutdown(self) -> None:
            raise RuntimeError("boom")

    registry = ExecutorRegistry()
    registry.add(Boom("A"))
    registry.shutdown_all()


def test_store_keeps_outcome_fields_and_reads_older_records(tmp_path: Path) -> None:
    now = datetime(2026, 12, 11, tzinfo=timezone.utc)
    record = ActionRecord(Action("BLENDER", "CREATE"), ActionStatus.COMPLETED, "ok", "completed", "no", ("KYRON Cube",))
    snapshot = MissionSnapshot(id="m", title="t", status=MissionStatus.COMPLETED, created_at=now, actions=(record,),
                               finished_at=now)
    store = MissionStore(tmp_path / "missions.json")
    store.save([], [snapshot])
    assert store.load().history == (snapshot,)

    data = json.loads((tmp_path / "missions.json").read_text(encoding="utf-8"))
    for action in data["history"][0]["actions"]:
        for key in ("outcome", "partial", "applied"):
            action.pop(key)
    (tmp_path / "missions.json").write_text(json.dumps(data), encoding="utf-8")
    legacy = store.load().history[0].actions[0]
    assert (legacy.outcome, legacy.partial, legacy.applied) == (None, None, ())


def test_mission_completes_only_when_every_action_completes(tmp_path: Path, managers: list[MissionManager]) -> None:
    good = ResultExecutor("A", ActionResult(ActionOutcome.COMPLETED, "ok", PartialChanges.NO))
    mission = _run(managers, manager_with(tmp_path, good),
                   Plan(goal="g", steps=(Step(title="g", actions=(Action("A", "OPEN"), Action("A", "OPEN"))),)))
    assert mission.status is MissionStatus.COMPLETED
    assert all(r.outcome == "completed" for r in mission.actions)
