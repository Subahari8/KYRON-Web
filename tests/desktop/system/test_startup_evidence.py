"""Focused StartupManager evidence tests (RT-004 M1-T-015 to M1-T-018).

They assert what the reused RT-001 startup tests leave implicit: the recorded
startup stage, Runtime ``accepting_work`` and health, the failing-stage log
text with a single cleanup run, and a repeated ``aboutToQuit`` emission.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from desktop.system.application_context import ApplicationContext
from desktop.system.runtime.lifecycle import LifecycleState
from desktop.system.runtime.models import OverallStatus
from desktop.system.startup_manager import ApplicationStartupError, StartupManager
from tests.desktop.system.startup_support import (
    FakeApp,
    RecordingTheme,
    RecordingWindows,
    make_context,
)


def _manager(context: ApplicationContext, theme: RecordingTheme | None = None) -> StartupManager:
    return StartupManager(
        context,
        theme_manager=theme or RecordingTheme([], lambda: None),
        window_manager=RecordingWindows([]),
    )


# M1-T-015 (AC-3, ST-2)


def test_successful_start_records_running_stage(tmp_path: Path) -> None:
    context = make_context(tmp_path, FakeApp())
    manager = _manager(context)

    try:
        manager.start()
        status = context.startup_status()
        assert status.stage == "running"
        assert status.started is True
        assert status.error is None
    finally:
        context.shutdown_manager.shutdown()


# M1-T-016 (AC-4, ST-2, ST-5)


def test_running_runtime_accepts_work_and_is_healthy(tmp_path: Path) -> None:
    context = make_context(tmp_path, FakeApp())
    manager = _manager(context)

    try:
        manager.start()
        runtime = manager.runtime
        assert runtime is not None
        state = runtime.state()
        assert state.state == "Running"
        assert state.accepting_work is True
        health = runtime.health()
        assert health.status is OverallStatus.HEALTHY
        assert health.members == ()
    finally:
        context.shutdown_manager.shutdown()


# M1-T-017 (AC-6, ST-3, SM-1)


def test_failure_after_runtime_start_records_stage_and_cleans_up_once(
    tmp_path: Path,
) -> None:
    context = make_context(tmp_path, FakeApp(), logger_name="kyron_test.evidence")
    cleanups: list[int] = []
    context.shutdown_manager.register_cleanup(lambda: cleanups.append(1))
    original = ValueError("theme failed")

    class FailingTheme(RecordingTheme):
        def load(self, config_manager: object = None) -> None:
            raise original

    manager = _manager(context, FailingTheme([], lambda: None))

    with pytest.raises(ApplicationStartupError) as raised:
        manager.start()

    assert raised.value.__cause__ is original
    status = context.startup_status()
    assert status.stage == "failed"
    assert status.started is False
    assert status.error is original
    assert cleanups == [1]
    assert context.lifecycle_manager.state is LifecycleState.STOPPED
    log_text = (tmp_path / "logs" / "kyron.log").read_text(encoding="utf-8")
    assert "startup failed while loading theme" in log_text.lower()


# M1-T-018 (AC-7, ST-4, SM-1)


def test_second_about_to_quit_emission_is_a_no_op(tmp_path: Path) -> None:
    app = FakeApp()
    context = make_context(tmp_path, app)
    manager = _manager(context)
    manager.start()

    cleanups: list[int] = []
    context.shutdown_manager.register_cleanup(lambda: cleanups.append(1))
    log_shutdowns: list[int] = []
    original_log_shutdown = context.log_manager.shutdown

    def counting_log_shutdown() -> None:
        log_shutdowns.append(1)
        original_log_shutdown()

    context.log_manager.shutdown = counting_log_shutdown  # type: ignore[method-assign]

    app.aboutToQuit.emit()
    app.aboutToQuit.emit()

    assert cleanups == [1]
    assert log_shutdowns == [1]
    assert context.lifecycle_manager.state is LifecycleState.STOPPED
