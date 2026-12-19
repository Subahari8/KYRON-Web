"""Production composition and main.py tests (RT-001 FR-001, FR-021, MP-1 to MP-4; T-001, T-011, T-036)."""

from __future__ import annotations

from pathlib import Path

import pytest

import main as main_module
from desktop.system.application_context import ApplicationContext
from desktop.ui.theme_manager import ThemeManager
from desktop.ui.window_manager import WindowManager
from desktop.system.runtime.lifecycle import LifecycleState
from desktop.system.startup_manager import ApplicationStartupError, StartupManager
from tests.qt_app import APPLICATION
from tests.desktop.system.startup_support import FakeApp, make_context


class _Recorded:
    """Shared record of what main() created and called."""

    def __init__(self) -> None:
        self.order: list[str] = []
        self.contexts: list[ApplicationContext] = []
        self.shutdown_calls = 0


def _patch_main(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    *,
    exit_code: int = 0,
    fail_startup: bool = False,
    fail_construction: bool = False,
) -> tuple[_Recorded, FakeApp]:
    recorded = _Recorded()
    app = FakeApp(exit_code=exit_code)

    def application_factory(argv: list[str]) -> FakeApp:
        recorded.order.append("QApplication")
        return app

    def context_factory(application: object) -> ApplicationContext:
        recorded.order.append("ApplicationContext")
        context = make_context(tmp_path, application)
        original = context.shutdown_manager.shutdown

        def counting_shutdown() -> None:
            recorded.shutdown_calls += 1
            original()

        context.shutdown_manager.shutdown = counting_shutdown  # type: ignore[method-assign]
        recorded.contexts.append(context)
        return context

    class FakeStartup:
        def __init__(self, context: ApplicationContext) -> None:
            recorded.order.append("StartupManager")
            if fail_construction:
                raise ValueError("StartupManager construction failed")
            self.context = context

        def start(self) -> None:
            recorded.order.append("start")
            if fail_startup:
                raise ApplicationStartupError("startup failed") from ValueError("root")

        def show_briefing(self) -> None:
            """Accept the start-up report (SY-004)."""

    monkeypatch.setattr(main_module, "QApplication", application_factory)
    monkeypatch.setattr(main_module, "ApplicationContext", context_factory)
    monkeypatch.setattr(main_module, "StartupManager", FakeStartup)
    return recorded, app


# MP-1, MP-2, MP-4.


def test_main_creation_order_event_loop_and_shutdown(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    recorded, app = _patch_main(monkeypatch, tmp_path, exit_code=7)

    result = main_module.main([])

    assert recorded.order == ["QApplication", "ApplicationContext", "StartupManager", "start"]
    assert app.exec_calls == 1
    assert result == 7
    assert recorded.shutdown_calls == 1


# MP-3, MP-4.


def test_main_returns_one_on_startup_error_and_still_shuts_down(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    recorded, app = _patch_main(monkeypatch, tmp_path, fail_startup=True)

    result = main_module.main([])

    assert result == 1
    assert app.exec_calls == 0
    assert recorded.shutdown_calls == 1


def test_main_shuts_down_when_startup_manager_construction_fails(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """MP-4: shutdown runs even if StartupManager's constructor raises."""
    recorded, app = _patch_main(monkeypatch, tmp_path, fail_construction=True)

    with pytest.raises(ValueError, match="construction failed"):
        main_module.main([])

    assert recorded.order == ["QApplication", "ApplicationContext", "StartupManager"]
    assert app.exec_calls == 0
    assert recorded.shutdown_calls == 1


def test_main_shuts_down_when_the_event_loop_raises(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    recorded, app = _patch_main(monkeypatch, tmp_path)

    def failing_exec() -> int:
        raise KeyError("event loop failure")

    app.exec = failing_exec  # type: ignore[method-assign]

    with pytest.raises(KeyError):
        main_module.main([])

    assert recorded.shutdown_calls == 1


# T-001, T-011: production composition with the real theme and window managers.


def test_production_composition_runs_and_shuts_down_once(tmp_path: Path) -> None:
    app = FakeApp()
    context = make_context(tmp_path, app, logger_name="kyron_test.composition")
    windows = WindowManager()
    manager = StartupManager(
        context,
        theme_manager=ThemeManager(context.config_manager),
        window_manager=windows,
    )

    try:
        manager.start()
        runtime = manager.runtime
        assert runtime is not None
        assert runtime.state().state == "Running"
        assert context.lifecycle_manager.state is LifecycleState.RUNNING
        assert windows.window is not None and windows.window.isVisible()
    finally:
        if windows.window is not None:
            windows.window.close()
        app.aboutToQuit.emit()
        context.shutdown_manager.shutdown()

    assert context.lifecycle_manager.state is LifecycleState.STOPPED
    assert context.log_manager.logger.handlers == []
    assert APPLICATION is not None
