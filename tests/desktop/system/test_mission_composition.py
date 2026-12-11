"""M4 composition: the default StartupManager composes missions; they start after startup and stop at shutdown."""

from __future__ import annotations

import threading
from datetime import datetime, timezone
from pathlib import Path

from desktop.system.startup_manager import StartupManager
from eren.core.contracts import MissionStatus
from eren.execution.history import MissionStore, default_store_path
from eren.execution.mission_manager import WORKER_NAME as MISSION_WORKER
from eren.execution.models import ActionRecord, ActionStatus, MissionSnapshot
from eren.planning.plan import Action
from tests.desktop.system.startup_support import FakeApp, RecordingTheme, RecordingWindows, make_context


def _mission_worker_alive() -> bool:
    return any(t.name == MISSION_WORKER and t.is_alive() for t in threading.enumerate())


def _manager(tmp_path: Path) -> tuple[StartupManager, FakeApp]:
    app = FakeApp()
    context = make_context(tmp_path, app)
    manager = StartupManager(context, theme_manager=RecordingTheme([], lambda: None),
                             window_manager=RecordingWindows([]))
    return manager, app


def test_mission_worker_starts_after_startup_and_stops_at_shutdown(tmp_path: Path) -> None:
    manager, app = _manager(tmp_path)
    assert not _mission_worker_alive()

    manager.start()
    assert _mission_worker_alive()
    app.aboutToQuit.emit()

    assert not _mission_worker_alive()


def test_crash_left_mission_is_recorded_before_eren_accepts_requests(
    tmp_path: Path,
    isolated_local_app_data: Path,
) -> None:
    left = MissionSnapshot(
        id="left",
        title="OPEN BLENDER",
        status=MissionStatus.RUNNING,
        created_at=datetime(2026, 12, 10, tzinfo=timezone.utc),
        actions=(ActionRecord(Action("BLENDER", "OPEN"), ActionStatus.RUNNING),),
    )
    MissionStore().save([left], [])
    assert default_store_path().is_relative_to(isolated_local_app_data)
    manager, app = _manager(tmp_path)

    manager.start()
    try:
        history = manager.assistant.missions().history  # type: ignore[attr-defined]
        assert history[0].id == "left"
        assert history[0].status is MissionStatus.FAILED and history[0].interrupted is True
    finally:
        app.aboutToQuit.emit()
    assert MissionStore().load().unfinished == ()
