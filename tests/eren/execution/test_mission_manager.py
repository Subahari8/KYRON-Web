"""Mission Manager tests (ADR-011 D10 required tests 1-8, D15, and the M4 lifecycle).

Every executor is a fake; no application or process is touched.
"""

from __future__ import annotations

import ast
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

from eren.execution.history import MissionStore
from eren.execution.mission_manager import (
    CANCELLED_AT_SHUTDOWN,
    CANCELLED_BEFORE_START,
    CANCELLED_BY_USER,
    NOT_STARTED_AT_SHUTDOWN,
    WORKER_NAME,
    MissionManager,
    MissionUnavailableError,
    executor_error_message,
    no_executor_message,
)
from eren.execution.models import INTERRUPTED_NOTE, ActionStatus, MissionStatus
from eren.execution.registry import ExecutorRegistry
from tests.eren.execution.support import GateExecutor, ViewRecorder, manager_with, plan, wait_for

REPO_ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def managers() -> Iterator[list[MissionManager]]:
    created: list[MissionManager] = []
    yield created
    for manager in created:
        manager.stop()


def _started(managers: list[MissionManager], manager: MissionManager) -> MissionManager:
    managers.append(manager)
    manager.start()
    return manager


def _finished(manager: MissionManager, mission_id: str) -> object:
    for mission in manager.view(history=50).history:
        if mission.id == mission_id:
            return mission
    return None


def _status_of(manager: MissionManager, mission_id: str) -> MissionStatus | None:
    view = manager.view(history=50)
    for mission in (view.active, *view.queued, *view.history):
        if mission is not None and mission.id == mission_id:
            return mission.status
    return None


# -- lifecycle -----------------------------------------------------------------


def test_mission_runs_its_actions_in_order_and_completes(tmp_path: Path, managers: list[MissionManager]) -> None:
    a, b = GateExecutor("A"), GateExecutor("B")
    manager = _started(managers, manager_with(tmp_path, a, b))

    mission_id = manager.submit(plan("A", "B", "A"))

    assert wait_for(lambda: _status_of(manager, mission_id) is MissionStatus.COMPLETED)
    mission = _finished(manager, mission_id)
    assert [r.status for r in mission.actions] == [ActionStatus.COMPLETED] * 3  # type: ignore[attr-defined]
    assert len(a.calls) == 2 and len(b.calls) == 1
    assert mission.started_at is not None and mission.finished_at is not None  # type: ignore[attr-defined]


def test_missing_executor_fails_the_mission_with_a_clear_message(
    tmp_path: Path,
    managers: list[MissionManager],
) -> None:
    manager = _started(managers, manager_with(tmp_path))  # empty registry, as in production M4

    mission_id = manager.submit(plan("BLENDER"))

    assert wait_for(lambda: _status_of(manager, mission_id) is MissionStatus.FAILED)
    mission = _finished(manager, mission_id)
    assert mission.failure == no_executor_message("BLENDER")  # type: ignore[attr-defined]
    assert mission.failure == "No executor for BLENDER is available yet, so nothing was run."  # type: ignore[attr-defined]
    assert mission.actions[0].status is ActionStatus.FAILED  # type: ignore[attr-defined]
    assert mission.interrupted is False  # type: ignore[attr-defined]


def test_failed_action_stops_the_mission(tmp_path: Path, managers: list[MissionManager]) -> None:
    bad, good = GateExecutor("BAD", fail=True), GateExecutor("GOOD")
    manager = _started(managers, manager_with(tmp_path, bad, good))

    mission_id = manager.submit(plan("BAD", "GOOD"))

    assert wait_for(lambda: _status_of(manager, mission_id) is MissionStatus.FAILED)
    assert good.calls == []
    assert _finished(manager, mission_id).actions[1].status is ActionStatus.PENDING  # type: ignore[attr-defined]


def test_executor_exception_fails_the_mission_and_the_worker_continues(
    tmp_path: Path,
    managers: list[MissionManager],
) -> None:
    crashing, fine = GateExecutor("CRASH", raises=True), GateExecutor("FINE")
    manager = _started(managers, manager_with(tmp_path, crashing, fine))

    first = manager.submit(plan("CRASH"))
    second = manager.submit(plan("FINE"))

    assert wait_for(lambda: _status_of(manager, second) is MissionStatus.COMPLETED)
    crashed = _finished(manager, first)
    # r9 R-8 / row B-9: an escaping exception is OUTCOME_UNKNOWN, never FAILED.
    assert crashed.failure == executor_error_message("CRASH", RuntimeError()) + f" ({INTERRUPTED_NOTE})"  # type: ignore[attr-defined]
    assert (crashed.actions[0].outcome, crashed.actions[0].partial) == ("outcome_unknown", "unknown")  # type: ignore[attr-defined]


def test_one_active_mission_and_fifo_queue(tmp_path: Path, managers: list[MissionManager]) -> None:
    gate = GateExecutor("A")
    gate.release.clear()
    manager = _started(managers, manager_with(tmp_path, gate))

    first, second, third = (manager.submit(plan("A", goal=f"M{i}")) for i in range(3))
    assert gate.entered.wait(5)
    view = manager.view()

    assert view.active is not None and view.active.id == first
    assert [m.id for m in view.queued] == [second, third]
    assert all(m.status is MissionStatus.QUEUED for m in view.queued)
    gate.release.set()
    assert wait_for(lambda: _status_of(manager, third) is MissionStatus.COMPLETED)
    assert [m.title for m in manager.view().history] == ["M2", "M1", "M0"]


def test_submit_and_commands_need_a_running_manager(tmp_path: Path) -> None:
    manager = manager_with(tmp_path)

    with pytest.raises(MissionUnavailableError):
        manager.submit(plan("A"))
    assert manager.pause("x") is False and manager.resume("x") is False and manager.cancel("x") is False
    with pytest.raises(ValueError):
        MissionManager(ExecutorRegistry(), MissionStore(tmp_path / "m.json"), stop_timeout=0)


def test_cannot_start_twice_or_after_stop(tmp_path: Path) -> None:
    manager = manager_with(tmp_path)
    manager.start()
    with pytest.raises(RuntimeError):
        manager.start()
    manager.stop()
    with pytest.raises(RuntimeError):
        manager.start()
    with pytest.raises(MissionUnavailableError):
        manager.submit(plan("A"))


def test_empty_plan_is_rejected(tmp_path: Path, managers: list[MissionManager]) -> None:
    manager = _started(managers, manager_with(tmp_path))

    with pytest.raises(ValueError):
        manager.submit(plan())


def test_cancel_a_queued_mission(tmp_path: Path, managers: list[MissionManager]) -> None:
    gate = GateExecutor("A")
    gate.release.clear()
    manager = _started(managers, manager_with(tmp_path, gate))
    manager.submit(plan("A"))
    assert gate.entered.wait(5)
    queued = manager.submit(plan("A"))

    assert manager.cancel(queued) is True
    gate.release.set()

    assert wait_for(lambda: manager.view().active is None)
    mission = _finished(manager, queued)
    assert mission.status is MissionStatus.CANCELLED  # type: ignore[attr-defined]
    assert mission.failure == CANCELLED_BEFORE_START  # type: ignore[attr-defined]
    assert len(gate.calls) == 1


# -- ADR-011 D10 required tests ---------------------------------------------------------


def test_d10_1_cancel_between_actions_skips_the_rest(tmp_path: Path, managers: list[MissionManager]) -> None:
    gate = GateExecutor("A")
    gate.release.clear()
    manager = _started(managers, manager_with(tmp_path, gate))
    mission_id = manager.submit(plan("A", "A", "A"))
    assert gate.entered.wait(5)

    assert manager.cancel(mission_id) is True
    gate.release.set()

    assert wait_for(lambda: _status_of(manager, mission_id) is MissionStatus.CANCELLED)
    mission = _finished(manager, mission_id)
    assert len(gate.calls) == 1
    assert [r.status for r in mission.actions] == [  # type: ignore[attr-defined]
        ActionStatus.COMPLETED, ActionStatus.PENDING, ActionStatus.PENDING,
    ]
    assert mission.failure == CANCELLED_BY_USER  # type: ignore[attr-defined]


def test_d10_2_cancel_while_an_action_runs_lets_it_finish(tmp_path: Path, managers: list[MissionManager]) -> None:
    gate = GateExecutor("A")
    gate.release.clear()
    manager = _started(managers, manager_with(tmp_path, gate))
    mission_id = manager.submit(plan("A"))
    assert gate.entered.wait(5)

    manager.cancel(mission_id)
    assert manager.view().active is not None  # still running: the action is not interrupted
    gate.release.set()

    assert wait_for(lambda: _status_of(manager, mission_id) is MissionStatus.CANCELLED)
    assert _finished(manager, mission_id).actions[0].status is ActionStatus.COMPLETED  # type: ignore[attr-defined]


def test_d10_3_pause_and_resume_take_effect_between_actions(tmp_path: Path, managers: list[MissionManager]) -> None:
    gate = GateExecutor("A")
    gate.release.clear()
    manager = _started(managers, manager_with(tmp_path, gate))
    mission_id = manager.submit(plan("A", "A"))
    assert gate.entered.wait(5)

    assert manager.pause(mission_id) is True
    assert manager.view().active.status is MissionStatus.RUNNING  # type: ignore[union-attr]
    gate.release.set()
    assert wait_for(lambda: _status_of(manager, mission_id) is MissionStatus.PAUSED)
    assert len(gate.calls) == 1  # the second action has not started
    assert manager.view().active.current_action().status is ActionStatus.PENDING  # type: ignore[union-attr]

    assert manager.resume(mission_id) is True
    assert wait_for(lambda: _status_of(manager, mission_id) is MissionStatus.COMPLETED)
    assert len(gate.calls) == 2


def test_cancel_a_paused_mission(tmp_path: Path, managers: list[MissionManager]) -> None:
    gate = GateExecutor("A")
    manager = _started(managers, manager_with(tmp_path, gate))
    gate.release.clear()
    mission_id = manager.submit(plan("A", "A"))
    assert gate.entered.wait(5)
    manager.pause(mission_id)
    gate.release.set()
    assert wait_for(lambda: _status_of(manager, mission_id) is MissionStatus.PAUSED)

    manager.cancel(mission_id)

    assert wait_for(lambda: _status_of(manager, mission_id) is MissionStatus.CANCELLED)
    assert len(gate.calls) == 1


def test_d10_4_shutdown_cancels_starts_no_new_action_and_lets_the_current_return(
    tmp_path: Path,
) -> None:
    gate = GateExecutor("A")
    gate.release.clear()
    manager = manager_with(tmp_path, gate)
    manager.start()
    active = manager.submit(plan("A", "A"))
    assert gate.entered.wait(5)
    queued = manager.submit(plan("A"))

    threading.Timer(0.2, gate.release.set).start()  # the current action returns within the bound
    manager.stop()

    assert len(gate.calls) == 1
    history = {m.id: m for m in manager.view(history=50).history}
    assert history[active].status is MissionStatus.CANCELLED
    assert history[active].failure == CANCELLED_AT_SHUTDOWN
    assert history[active].actions[0].status is ActionStatus.COMPLETED
    assert history[queued].status is MissionStatus.CANCELLED
    assert history[queued].failure == NOT_STARTED_AT_SHUTDOWN


def test_d10_5_blocked_action_is_recorded_interrupted_and_shutdown_completes(tmp_path: Path) -> None:
    gate = GateExecutor("A")
    gate.release.clear()
    manager = manager_with(tmp_path, gate, stop_timeout=0.2)
    manager.start()
    mission_id = manager.submit(plan("A", "A"))
    assert gate.entered.wait(5)

    manager.stop()  # returns after the bound even though the action is blocked

    mission = _finished(manager, mission_id)
    assert mission.status is MissionStatus.FAILED  # type: ignore[attr-defined]
    assert mission.interrupted is True  # type: ignore[attr-defined]
    assert INTERRUPTED_NOTE in mission.failure  # type: ignore[attr-defined]
    assert "may still run there" in mission.failure  # type: ignore[attr-defined]
    assert mission.actions[0].status is ActionStatus.FAILED  # type: ignore[attr-defined]
    assert mission.actions[0].message == INTERRUPTED_NOTE  # type: ignore[attr-defined]
    stored = MissionStore(tmp_path / "missions.json").load()
    assert stored.unfinished == () and stored.history[0].interrupted is True

    gate.release.set()  # the late return must not change the record
    assert wait_for(lambda: not any(t.name == WORKER_NAME and t.is_alive() for t in threading.enumerate()))
    assert _finished(manager, mission_id).status is MissionStatus.FAILED  # type: ignore[attr-defined]
    assert MissionStore(tmp_path / "missions.json").load().history[0].status is MissionStatus.FAILED


def test_d10_6_no_shutdown_path_records_an_interrupted_mission_as_completed(tmp_path: Path) -> None:
    for timeout, release_after in ((0.2, None), (2.0, 0.1)):
        gate = GateExecutor("A")
        gate.release.clear()
        folder = tmp_path / str(timeout)
        manager = manager_with(folder, gate, stop_timeout=timeout)
        manager.start()
        mission_id = manager.submit(plan("A"))  # a single action: the last one
        assert gate.entered.wait(5)
        if release_after is not None:
            threading.Timer(release_after, gate.release.set).start()
        manager.stop()
        gate.release.set()
        assert _finished(manager, mission_id).status is not MissionStatus.COMPLETED  # type: ignore[attr-defined]


def test_d10_7_no_process_termination_calls_exist_in_eren_execution() -> None:
    forbidden_modules = {"subprocess", "signal", "psutil", "multiprocessing", "ctypes"}
    forbidden_calls = {"kill", "killpg", "terminate", "TerminateProcess", "_exit", "abort", "system", "startfile"}
    for path in sorted((REPO_ROOT / "eren" / "execution").rglob("*.py")) + [REPO_ROOT / "eren" / "core" / "facade.py"]:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        imports = [
            alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names
        ] + [node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module]
        calls = [
            node.func.attr for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        ]
        assert forbidden_modules.isdisjoint(imports), path
        assert forbidden_calls.isdisjoint(calls), path


def test_d10_7_shutdown_only_talks_to_executors_through_execute(tmp_path: Path) -> None:
    class RecordingExecutor(GateExecutor):
        def __getattr__(self, name: str) -> object:
            raise AssertionError(f"Shutdown touched executor attribute {name!r}")

    gate = RecordingExecutor("A")
    gate.release.clear()
    manager = manager_with(tmp_path, gate, stop_timeout=0.2)
    manager.start()
    manager.submit(plan("A"))
    assert gate.entered.wait(5)

    manager.stop()
    gate.release.set()

    assert len(gate.calls) == 1


def test_d10_8_mission_left_running_by_a_crash_is_failed_interrupted_on_next_start(tmp_path: Path) -> None:
    gate = GateExecutor("A")
    gate.release.clear()
    crashed = manager_with(tmp_path, gate)
    crashed.start()
    running = crashed.submit(plan("A", goal="RUNNING"))
    assert gate.entered.wait(5)
    waiting = crashed.submit(plan("A", goal="WAITING"))
    assert wait_for(lambda: len(MissionStore(tmp_path / "missions.json").load().unfinished) == 2)
    # Simulated crash: the process ends without stop(); the worker thread is abandoned.

    restarted = manager_with(tmp_path, GateExecutor("A"))
    recorder = ViewRecorder()
    restarted.add_observer(recorder)
    restarted.start()
    try:
        history = {m.id: m for m in restarted.view(history=50).history}
        for mission_id in (running, waiting):
            assert history[mission_id].status is MissionStatus.FAILED
            assert history[mission_id].interrupted is True
            assert INTERRUPTED_NOTE in history[mission_id].failure  # type: ignore[operator]
        assert history[running].actions[0].message == INTERRUPTED_NOTE
        assert restarted.view().active is None and restarted.view().queued == ()
        assert recorder.views  # the desktop is told at start
        assert MissionStore(tmp_path / "missions.json").load().unfinished == ()
    finally:
        restarted.stop()
        gate.release.set()
        crashed.stop()  # end the abandoned worker so no thread outlives the test


# -- ADR-011 D15 -----------------------------------------------------------------------------


def test_missions_run_on_the_mission_worker_never_the_caller(tmp_path: Path, managers: list[MissionManager]) -> None:
    gate = GateExecutor("A")
    manager = manager_with(tmp_path, gate)
    recorder = ViewRecorder()
    manager.add_observer(recorder)
    _started(managers, manager)

    mission_id = manager.submit(plan("A"))

    assert wait_for(lambda: _status_of(manager, mission_id) is MissionStatus.COMPLETED)
    assert {t.name for t in gate.threads} == {WORKER_NAME}
    assert threading.main_thread() not in gate.threads
    assert WORKER_NAME in recorder.threads


def test_a_raising_observer_does_not_stop_the_worker(tmp_path: Path, managers: list[MissionManager]) -> None:
    class Raising:
        def on_missions(self, view: object) -> None:
            raise ValueError("listener bug")

    manager = manager_with(tmp_path, GateExecutor("A"))
    manager.add_observer(Raising())
    _started(managers, manager)

    first, second = manager.submit(plan("A")), manager.submit(plan("A"))

    assert wait_for(lambda: _status_of(manager, second) is MissionStatus.COMPLETED)
    assert _status_of(manager, first) is MissionStatus.COMPLETED


def test_removed_observer_receives_nothing(tmp_path: Path, managers: list[MissionManager]) -> None:
    manager = manager_with(tmp_path, GateExecutor("A"))
    recorder = ViewRecorder()
    manager.add_observer(recorder)
    manager.remove_observer(recorder)
    _started(managers, manager)

    mission_id = manager.submit(plan("A"))

    assert wait_for(lambda: _status_of(manager, mission_id) is MissionStatus.COMPLETED)
    assert recorder.views == []


def test_commands_return_immediately_while_an_action_is_blocked(
    tmp_path: Path,
    managers: list[MissionManager],
) -> None:
    gate = GateExecutor("A")
    gate.release.clear()
    manager = _started(managers, manager_with(tmp_path, gate))
    mission_id = manager.submit(plan("A", "A"))
    assert gate.entered.wait(5)

    done = threading.Event()

    def commands() -> None:
        manager.submit(plan("A"))
        manager.view()
        manager.pause(mission_id)
        manager.resume(mission_id)
        done.set()

    threading.Thread(target=commands).start()

    assert done.wait(1.0)
    gate.release.set()


def test_views_are_immutable_snapshots(tmp_path: Path, managers: list[MissionManager]) -> None:
    manager = _started(managers, manager_with(tmp_path, GateExecutor("A")))
    mission_id = manager.submit(plan("A"))
    assert wait_for(lambda: _status_of(manager, mission_id) is MissionStatus.COMPLETED)
    mission = manager.view().history[0]

    with pytest.raises(AttributeError):
        mission.status = MissionStatus.RUNNING  # type: ignore[misc]
    assert isinstance(manager.view().history, tuple)


def test_history_view_is_limited_and_newest_first(tmp_path: Path, managers: list[MissionManager]) -> None:
    manager = _started(managers, manager_with(tmp_path, GateExecutor("A")))
    ids = [manager.submit(plan("A", goal=f"M{i}")) for i in range(7)]

    assert wait_for(lambda: _status_of(manager, ids[-1]) is MissionStatus.COMPLETED)
    assert [m.title for m in manager.view().history] == ["M6", "M5", "M4", "M3", "M2"]
    assert len(manager.view(history=50).history) == 7


def test_stop_before_start_and_twice_is_safe(tmp_path: Path) -> None:
    manager = manager_with(tmp_path)
    manager.stop()
    manager.stop()
    assert manager.view().active is None
