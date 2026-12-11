"""M3 composition: StartupManager composes the EREN facade, starts it after startup, stops it at shutdown."""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path

import pytest

from desktop.system.startup_manager import ApplicationStartupError, StartupManager
from desktop.ui.main_window import MainWindow
from desktop.ui.theme_manager import ThemeManager
from desktop.ui.window_manager import WindowManager
from eren.core.contracts import ErenObserver, ErenRequest, FacadeState, FacadeStatus
from eren.core.facade import WORKER_NAME, ErenFacade
from tests.desktop.system.startup_support import FakeApp, RecordingTheme, RecordingWindows, make_context


class FakeAssistant:
    """Records lifecycle calls and the startup stage seen when ``start`` runs."""

    def __init__(self, probe: Callable[[], object], *, fail_start: bool = False) -> None:
        self.calls: list[str] = []
        self.stage_at_start: object = None
        self._probe = probe
        self._fail_start = fail_start

    def add_observer(self, observer: ErenObserver) -> None:
        self.calls.append("add_observer")

    def submit(self, request: ErenRequest) -> int:
        return 1

    def status(self) -> FacadeStatus:
        return FacadeStatus(FacadeState.IDLE)

    def start(self) -> None:
        self.calls.append("start")
        self.stage_at_start = self._probe()
        if self._fail_start:
            raise RuntimeError("worker could not start")

    def stop(self) -> None:
        self.calls.append("stop")


def _worker_alive() -> bool:
    return any(t.name == WORKER_NAME and t.is_alive() for t in threading.enumerate())


def test_default_composition_starts_eren_after_startup_and_stops_it_at_shutdown(tmp_path: Path) -> None:
    app = FakeApp()
    context = make_context(tmp_path, app)
    manager = StartupManager(context, theme_manager=RecordingTheme([], lambda: None),
                             window_manager=RecordingWindows([]))
    assistant = manager.assistant
    assert isinstance(assistant, ErenFacade)
    assert assistant.status().state is FacadeState.NOT_STARTED

    manager.start()
    assert assistant.status().state is FacadeState.IDLE
    assert _worker_alive()

    app.aboutToQuit.emit()

    assert assistant.status().state is FacadeState.STOPPED
    assert not _worker_alive()
    assert context.log_manager.logger.handlers == []


def test_eren_starts_only_after_startup_is_running(tmp_path: Path) -> None:
    context = make_context(tmp_path, FakeApp())
    assistant = FakeAssistant(lambda: (context.startup_status().stage, context.startup_status().started))
    manager = StartupManager(context, theme_manager=RecordingTheme([], lambda: None),
                             window_manager=RecordingWindows([]), assistant=assistant)

    try:
        manager.start()
    finally:
        context.shutdown_manager.shutdown()

    assert assistant.stage_at_start == ("running", True)
    assert assistant.calls == ["start", "stop"]  # exactly one cleanup: EREN's stop


def test_eren_is_not_started_when_startup_fails(tmp_path: Path) -> None:
    settings = tmp_path / "broken.json"
    settings.write_text("{ not json", encoding="utf-8")
    context = make_context(tmp_path, FakeApp(), settings)
    assistant = FakeAssistant(lambda: None)
    manager = StartupManager(context, theme_manager=RecordingTheme([], lambda: None),
                             window_manager=RecordingWindows([]), assistant=assistant)

    with pytest.raises(ApplicationStartupError):
        manager.start()

    assert assistant.calls == []


def test_eren_start_failure_leaves_the_desktop_running(tmp_path: Path) -> None:
    context = make_context(tmp_path, FakeApp())
    assistant = FakeAssistant(lambda: None, fail_start=True)
    manager = StartupManager(context, theme_manager=RecordingTheme([], lambda: None),
                             window_manager=RecordingWindows([]), assistant=assistant)

    try:
        manager.start()
        assert context.startup_status().started is True
        assert context.startup_status().stage == "running"
    finally:
        context.shutdown_manager.shutdown()

    log_text = (tmp_path / "logs" / "kyron.log").read_text(encoding="utf-8")
    assert "EREN could not start: RuntimeError." in log_text
    assert assistant.calls == ["start", "stop"]


def test_the_shell_receives_the_composed_facade(tmp_path: Path) -> None:
    app = FakeApp()
    context = make_context(tmp_path, app, logger_name="kyron_test.eren_shell")
    manager = StartupManager(context, theme_manager=ThemeManager(context.config_manager))
    windows = manager._window_manager  # noqa: SLF001
    assert isinstance(windows, WindowManager)

    try:
        manager.start()
        assert windows.window is not None
        shell = windows.window.centralWidget()
        assert isinstance(shell, MainWindow)
        assert shell.bridge is not None
        assert shell.ai_core.state_text() == "Idle"
    finally:
        if windows.window is not None:
            windows.window.close()
        app.aboutToQuit.emit()

    assert manager.assistant.status().state is FacadeState.STOPPED
    assert not _worker_alive()
