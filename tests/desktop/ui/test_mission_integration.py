"""M4 desktop integration: typed command -> mission -> Missions panel, and panel commands -> facade."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

from desktop.mission_manager.mission_view import MissionPanel
from desktop.ui.main_window import MainWindow
from desktop.ui.unified_input import InputState
from eren.core.contracts import MissionStatus, MissionsView
from eren.core.facade import MISSION_CREATED, ErenFacade, create_default_facade
from eren.execution.history import MissionStore
from tests.desktop.ui.test_eren_integration import GateHandler, _wait_for
from tests.eren.execution.support import GateExecutor, manager_with, plan
from tests.qt_app import APPLICATION


@pytest.fixture
def cleanup() -> Iterator[list[object]]:
    items: list[object] = []
    yield items
    for item in items:
        if isinstance(item, ErenFacade):
            item.stop()
        elif isinstance(item, MainWindow):
            item.close()
            item.deleteLater()
    APPLICATION.processEvents()


def test_home_shows_the_missions_panel_only_with_eren(cleanup: list[object], tmp_path: Path) -> None:
    facade = create_default_facade(mission_store=MissionStore(tmp_path / "missions.json"))
    window = MainWindow(assistant=facade)
    cleanup.extend([facade, window])

    assert isinstance(window.mission_panel, MissionPanel)
    assert window.page("Home").mission_panel is window.mission_panel  # type: ignore[attr-defined]
    assert MainWindow().mission_panel is None


def test_typed_host_command_appears_as_a_failed_mission(cleanup: list[object], tmp_path: Path) -> None:
    facade = create_default_facade(mission_store=MissionStore(tmp_path / "missions.json"))
    window = MainWindow(assistant=facade)
    cleanup.extend([facade, window])
    facade.start()

    window.unified_input.field.setText("open blender")
    window.unified_input.submit()

    assert _wait_for(lambda: window.unified_input.state() is InputState.COMPLETED)
    assert window.unified_input.feedback.text() == MISSION_CREATED.format(title="OPEN BLENDER")
    panel = window.mission_panel
    assert panel is not None
    assert _wait_for(lambda: panel.history_rows[0][0].text().startswith("OPEN BLENDER — Failed"))
    assert panel.history_rows[0][1].text() == "BLENDER cannot OPEN yet, so nothing was run."  # M6: CREATE only (OD-4)
    assert panel.current_title.text() == "No active mission."


def test_mission_updates_reach_the_panel_on_the_main_thread(cleanup: list[object], tmp_path: Path) -> None:
    gate = GateExecutor("A")
    gate.release.clear()
    missions = manager_with(tmp_path, gate)
    facade = ErenFacade(GateHandler(), missions=missions)
    window = MainWindow(assistant=facade)
    cleanup.extend([facade, window])
    assert window.bridge is not None and window.mission_panel is not None
    threads: list[threading.Thread] = []
    window.bridge.missions_changed.connect(lambda _view: threads.append(threading.current_thread()))
    facade.start()

    missions.submit(plan("A", "A", goal="TWO STEPS"))

    assert _wait_for(lambda: window.mission_panel.current_title.text() == "TWO STEPS")  # type: ignore[union-attr]
    assert window.mission_panel.pause_button.isEnabled()  # type: ignore[union-attr]
    assert threads and all(t is threading.main_thread() for t in threads)
    assert all(t is not threading.main_thread() for t in gate.threads)
    gate.release.set()


def test_panel_pause_resume_and_cancel_reach_the_mission(cleanup: list[object], tmp_path: Path) -> None:
    gate = GateExecutor("A")
    gate.release.clear()
    missions = manager_with(tmp_path, gate)
    facade = ErenFacade(GateHandler(), missions=missions)
    window = MainWindow(assistant=facade)
    cleanup.extend([facade, window])
    facade.start()
    panel = window.mission_panel
    assert panel is not None
    mission_id = missions.submit(plan("A", "A", "A"))
    assert _wait_for(lambda: panel.active_mission_id() == mission_id)

    panel.pause_button.click()
    gate.release.set()
    assert _wait_for(lambda: panel.resume_button.isEnabled())
    assert panel.current_status.text().startswith("Paused")
    gate.release.clear()
    panel.resume_button.click()
    assert _wait_for(lambda: panel.pause_button.isEnabled() and len(gate.calls) == 2)
    panel.cancel_button.click()
    gate.release.set()

    assert _wait_for(lambda: panel.history_rows[0][0].text().startswith("TEST MISSION — Cancelled"))
    assert len(gate.calls) == 2
    view: MissionsView = facade.missions()
    assert view.history[0].status is MissionStatus.CANCELLED


def test_ui_stays_responsive_while_a_mission_action_is_blocked(cleanup: list[object], tmp_path: Path) -> None:
    gate = GateExecutor("A")
    gate.release.clear()
    missions = manager_with(tmp_path, gate)
    facade = ErenFacade(GateHandler(), missions=missions)
    window = MainWindow(assistant=facade)
    cleanup.extend([facade, window])
    facade.start()
    missions.submit(plan("A"))
    assert gate.entered.wait(5)

    for name in window.destinations():
        window.show_destination(name)
        APPLICATION.processEvents()
    window.unified_input.field.setText("hello")
    window.unified_input.submit()

    assert _wait_for(lambda: window.unified_input.state() is InputState.COMPLETED)  # direct request proceeds
    gate.release.set()
