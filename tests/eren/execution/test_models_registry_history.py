"""Mission models, executor registry and mission file tests (M4)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from eren.execution.history import (
    FORMAT,
    MissionStore,
    MissionStoreError,
    default_store_path,
)
from eren.execution.mission_manager import CRASH_NOTE, interrupt
from eren.execution.models import ActionRecord, ActionStatus, MissionSnapshot, MissionStatus, MissionsView
from eren.execution.registry import ExecutorRegistry
from eren.planning.plan import Action
from tests.eren.execution.support import GateExecutor

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)


def _mission(mission_id: str = "m1", status: MissionStatus = MissionStatus.QUEUED) -> MissionSnapshot:
    return MissionSnapshot(
        id=mission_id,
        title="OPEN BLENDER",
        status=status,
        created_at=NOW,
        actions=(ActionRecord(Action("BLENDER", "OPEN", (("engine", "BLENDER"), ("quantity", 2)))),),
    )


# models (KYRON test_mission_model / test_execution_models intent)


def test_statuses_and_terminal_states() -> None:
    assert [s.value for s in MissionStatus] == [
        "created", "queued", "running", "paused", "completed", "failed", "cancelled",
    ]
    assert {s for s in MissionStatus if s.terminal} == {
        MissionStatus.COMPLETED, MissionStatus.FAILED, MissionStatus.CANCELLED,
    }


def test_new_mission_defaults() -> None:
    mission = _mission()

    assert mission.started_at is None and mission.finished_at is None
    assert mission.failure is None and mission.interrupted is False
    assert mission.current_action() is mission.actions[0]
    assert MissionsView() == MissionsView(None, (), ())


def test_interrupt_marks_failed_and_keeps_pending_actions() -> None:
    running = MissionSnapshot(
        id="m", title="T", status=MissionStatus.RUNNING, created_at=NOW,
        actions=(ActionRecord(Action("A", "OPEN"), ActionStatus.RUNNING), ActionRecord(Action("A", "OPEN"))),
    )

    result = interrupt(running, NOW, CRASH_NOTE)

    assert result.status is MissionStatus.FAILED and result.interrupted is True
    assert [r.status for r in result.actions] == [ActionStatus.FAILED, ActionStatus.PENDING]
    assert result.failure == f"{CRASH_NOTE}; outcome unknown."


# registry (KYRON test_executor_registry intent)


def test_registry_routes_by_engine_and_rejects_duplicates() -> None:
    registry = ExecutorRegistry()
    executor = GateExecutor("BLENDER")

    registry.add(executor)

    assert registry.executor_for("BLENDER") is executor
    assert registry.executor_for("OBS") is None
    assert registry.engines() == ("BLENDER",)
    with pytest.raises(ValueError):
        registry.add(GateExecutor("BLENDER"))


def test_production_registry_is_empty() -> None:
    assert ExecutorRegistry().engines() == ()


# mission file


def test_store_round_trip(tmp_path: Path) -> None:
    store = MissionStore(tmp_path / "missions.json")
    finished = MissionSnapshot(
        id="h1", title="OPEN OBS", status=MissionStatus.FAILED, created_at=NOW,
        actions=(ActionRecord(Action("OBS", "OPEN"), ActionStatus.FAILED, "No executor"),),
        started_at=NOW, finished_at=NOW, failure="No executor", interrupted=True,
    )

    store.save([_mission()], [finished])
    loaded = store.load()

    assert loaded.unfinished == (_mission(),)
    assert loaded.history == (finished,)
    assert json.loads((tmp_path / "missions.json").read_text(encoding="utf-8"))["format"] == FORMAT
    assert not (tmp_path / "missions.tmp").exists()


def test_missing_file_is_empty_and_nothing_is_written(tmp_path: Path) -> None:
    store = MissionStore(tmp_path / "missing" / "missions.json")

    assert store.load().unfinished == () and store.load().history == ()
    assert not (tmp_path / "missing").exists()


@pytest.mark.parametrize("content", ["{ broken", "[]", '{"format": "other"}', '{"format": "kyron-missions", "history": [1]}'])
def test_unreadable_file_is_moved_aside_not_overwritten(tmp_path: Path, content: str) -> None:
    path = tmp_path / "missions.json"
    path.write_text(content, encoding="utf-8")

    loaded = MissionStore(path).load()

    assert loaded.history == () and loaded.unfinished == ()
    assert not path.exists()
    assert (tmp_path / "missions.corrupt").read_text(encoding="utf-8") == content


def test_history_is_capped(tmp_path: Path) -> None:
    store = MissionStore(tmp_path / "missions.json", history_limit=3)

    store.save([], [_mission(f"m{i}", MissionStatus.COMPLETED) for i in range(5)])

    assert [m.id for m in store.load().history] == ["m0", "m1", "m2"]


def test_write_failure_raises_a_store_error(tmp_path: Path) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("x", encoding="utf-8")

    with pytest.raises(MissionStoreError):
        MissionStore(blocker / "missions.json").save([], [])


def test_default_path_is_the_per_user_data_folder(isolated_local_app_data: Path) -> None:
    assert default_store_path() == isolated_local_app_data / "KYRON" / "missions" / "missions.json"
