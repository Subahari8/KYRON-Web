"""Facade + Mission Manager (M4): classification, mission API, start recovery and stop order."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

from eren.core.contracts import ErenRequest, MissionStatus, MissionsView, ResultStatus
from eren.core.facade import MISSION_CREATED, MISSIONS_UNAVAILABLE, ErenFacade, create_default_facade
from eren.execution.history import MissionStore
from eren.execution.mission_manager import WORKER_NAME as MISSION_WORKER
from tests.eren.core.test_facade import WAIT, Recorder
from tests.eren.execution.support import GateExecutor, ViewRecorder, manager_with, plan, wait_for


@pytest.fixture
def facades() -> Iterator[list[ErenFacade]]:
    created: list[ErenFacade] = []
    yield created
    for facade in created:
        facade.stop()


def _default(facades: list[ErenFacade], tmp_path: Path) -> ErenFacade:
    facade = create_default_facade(mission_store=MissionStore(tmp_path / "missions.json"))
    facades.append(facade)
    facade.start()
    return facade


def _ask(facade: ErenFacade, text: str) -> object:
    recorder = Recorder()
    facade.add_observer(recorder)
    facade.submit(ErenRequest(text))
    assert recorder.done.wait(WAIT)
    facade.remove_observer(recorder)
    return recorder.results[0]


def test_host_application_command_creates_a_mission_that_fails_without_an_executor(
    facades: list[ErenFacade],
    tmp_path: Path,
) -> None:
    facade = _default(facades, tmp_path)

    result = _ask(facade, "Open Blender")

    assert result.status is ResultStatus.COMPLETED  # type: ignore[attr-defined]
    assert result.kind == "mission_created"  # type: ignore[attr-defined]
    assert result.message == MISSION_CREATED.format(title="OPEN BLENDER")  # type: ignore[attr-defined]
    mission_id = result.mission_id  # type: ignore[attr-defined]
    assert wait_for(lambda: bool(facade.missions().history))
    mission = facade.missions().history[0]
    assert mission.id == mission_id and mission.status is MissionStatus.FAILED
    assert mission.failure == "BLENDER cannot OPEN yet, so nothing was run."  # M6: CREATE only (OD-4)


@pytest.mark.parametrize("text", ["Search Google", "Update files", "Open", "hello there", "close blender and open godot"])
def test_other_requests_stay_direct_requests(facades: list[ErenFacade], tmp_path: Path, text: str) -> None:
    facade = _default(facades, tmp_path)

    result = _ask(facade, text)

    assert result.kind != "mission_created"  # type: ignore[attr-defined]
    assert result.mission_id is None  # type: ignore[attr-defined]
    assert facade.missions() == MissionsView()


def test_facade_without_missions_keeps_m3_behaviour() -> None:
    facade = ErenFacade(lambda: None)  # type: ignore[arg-type]

    assert facade.missions() == MissionsView()
    assert facade.pause_mission("x") is False
    assert facade.resume_mission("x") is False
    assert facade.cancel_mission("x") is False
    facade.add_mission_observer(ViewRecorder())  # ignored


def test_mission_commands_pass_through(facades: list[ErenFacade], tmp_path: Path) -> None:
    gate = GateExecutor("A")
    gate.release.clear()
    missions = manager_with(tmp_path, gate)
    facade = ErenFacade(lambda: None, missions=missions)  # type: ignore[arg-type]
    facades.append(facade)
    recorder = ViewRecorder()
    facade.add_mission_observer(recorder)
    facade.start()
    mission_id = missions.submit(plan("A", "A"))
    assert gate.entered.wait(WAIT)

    assert facade.pause_mission(mission_id) is True
    gate.release.set()
    assert wait_for(lambda: facade.missions().active is not None
                    and facade.missions().active.status is MissionStatus.PAUSED)
    assert facade.resume_mission(mission_id) is True
    assert wait_for(lambda: bool(facade.missions().history))
    assert facade.cancel_mission("unknown") is False
    assert recorder.views


def test_start_records_crash_left_missions_before_accepting_requests(
    facades: list[ErenFacade],
    tmp_path: Path,
) -> None:
    store = MissionStore(tmp_path / "missions.json")
    gate = GateExecutor("A")
    gate.release.clear()
    crashed = manager_with(tmp_path, gate)
    crashed.start()
    left = crashed.submit(plan("A"))
    assert gate.entered.wait(WAIT)

    facade = create_default_facade(mission_store=store)
    facades.append(facade)
    facade.start()
    try:
        history = facade.missions().history
        assert history[0].id == left and history[0].interrupted is True
        assert history[0].status is MissionStatus.FAILED
    finally:
        gate.release.set()
        crashed.stop()


def test_stop_ends_both_workers_and_refuses_new_missions(tmp_path: Path) -> None:
    facade = create_default_facade(mission_store=MissionStore(tmp_path / "missions.json"))
    facade.start()

    facade.stop()

    assert not any(t.name == MISSION_WORKER and t.is_alive() for t in threading.enumerate())
    assert facade.missions().active is None


def test_mission_manager_stopped_while_facade_runs_gives_an_error_result(
    facades: list[ErenFacade],
    tmp_path: Path,
) -> None:
    facade = _default(facades, tmp_path)
    facade._missions.stop()  # noqa: SLF001 - simulate a stopped Mission Manager

    result = _ask(facade, "open godot")

    assert result.status is ResultStatus.ERROR  # type: ignore[attr-defined]
    assert result.message == MISSIONS_UNAVAILABLE  # type: ignore[attr-defined]
