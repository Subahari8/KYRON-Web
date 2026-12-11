"""Missions panel tests (M4, decision D-6): display and user commands only."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from desktop.mission_manager.mission_view import HISTORY_ROWS, NO_HISTORY, NO_MISSION, MissionPanel, status_text
from eren.core.contracts import ActionRecord, ActionStatus, MissionSnapshot, MissionStatus, MissionsView
from eren.planning.plan import Action
from tests.qt_app import APPLICATION

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)


def _mission(
    mission_id: str,
    status: MissionStatus,
    *,
    failure: str | None = None,
    interrupted: bool = False,
    action_status: ActionStatus = ActionStatus.PENDING,
) -> MissionSnapshot:
    return MissionSnapshot(
        id=mission_id,
        title=f"OPEN BLENDER {mission_id}",
        status=status,
        created_at=NOW,
        actions=(ActionRecord(Action("BLENDER", "OPEN"), action_status),),
        finished_at=NOW if status.terminal else None,
        failure=failure,
        interrupted=interrupted,
    )


def _texts(panel: MissionPanel) -> list[str]:
    return [title.text() for title, _ in panel.history_rows if title.text()]


def test_empty_panel() -> None:
    panel = MissionPanel()

    assert panel.current_title.text() == NO_MISSION
    assert _texts(panel) == [NO_HISTORY]
    assert not panel.pause_button.isEnabled()
    assert not panel.resume_button.isEnabled()
    assert not panel.cancel_button.isEnabled()
    assert panel.active_mission_id() is None
    assert APPLICATION is not None


def test_running_mission_enables_pause_and_cancel() -> None:
    panel = MissionPanel()

    panel.show_view(MissionsView(active=_mission("a", MissionStatus.RUNNING, action_status=ActionStatus.RUNNING),
                                 queued=(_mission("b", MissionStatus.QUEUED),)))

    assert panel.current_title.text() == "OPEN BLENDER a"
    assert panel.current_status.text() == "Running · OPEN BLENDER: running"
    assert panel.pause_button.isEnabled() and panel.cancel_button.isEnabled()
    assert not panel.resume_button.isEnabled()
    assert panel.queued.text() == "Queued: 1"


def test_paused_mission_enables_resume_and_cancel() -> None:
    panel = MissionPanel()

    panel.show_view(MissionsView(active=_mission("a", MissionStatus.PAUSED)))

    assert panel.resume_button.isEnabled() and panel.cancel_button.isEnabled()
    assert not panel.pause_button.isEnabled()
    assert panel.current_status.text().startswith("Paused")


def test_history_shows_the_last_five_with_reasons() -> None:
    panel = MissionPanel()
    history = tuple(
        _mission(str(i), MissionStatus.FAILED, failure=f"reason {i}") for i in range(7)
    )

    panel.show_view(MissionsView(history=history))

    assert len(_texts(panel)) == HISTORY_ROWS
    assert _texts(panel)[0].startswith("OPEN BLENDER 0 — Failed")
    assert panel.history_rows[0][1].text() == "reason 0"


def test_interrupted_missions_are_marked() -> None:
    mission = _mission("x", MissionStatus.FAILED, interrupted=True)

    assert status_text(mission) == "Failed (interrupted)"


@pytest.mark.parametrize(
    ("button", "signal"),
    [("pause_button", "pause_requested"), ("resume_button", "resume_requested"), ("cancel_button", "cancel_requested")],
)
def test_buttons_emit_the_active_mission_id(button: str, signal: str) -> None:
    panel = MissionPanel()
    status = MissionStatus.PAUSED if button == "resume_button" else MissionStatus.RUNNING
    panel.show_view(MissionsView(active=_mission("abc", status)))
    seen: list[str] = []
    getattr(panel, signal).connect(seen.append)

    getattr(panel, button).click()

    assert seen == ["abc"]


def test_panel_holds_no_mission_state_beyond_the_shown_view() -> None:
    panel = MissionPanel()
    panel.show_view(MissionsView(active=_mission("a", MissionStatus.RUNNING)))

    panel.show_view(MissionsView())

    assert panel.active_mission_id() is None
    assert panel.current_title.text() == NO_MISSION
