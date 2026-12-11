"""StartupManager tests (RT-001 FR-020, ST-1 to ST-5, L-4; T-005, T-013, T-035)."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from desktop.system.application_context import ApplicationContext
from desktop.system.runtime.lifecycle import LifecycleState
from desktop.system.startup_manager import ApplicationStartupError, StartupManager
from tests.desktop.system.startup_support import (
    FakeApp,
    RecordingTheme,
    RecordingWindows,
    make_context,
    write_settings,
)


def _startup(
    context: ApplicationContext,
    journal: list[str],
) -> tuple[StartupManager, RecordingTheme]:
    theme = RecordingTheme(journal, lambda: context.lifecycle_manager.state)
    manager = StartupManager(
        context,
        theme_manager=theme,
        window_manager=RecordingWindows(journal),
    )
    return manager, theme


def _instrument(context: ApplicationContext, journal: list[str]) -> dict[str, object]:
    """Record the order of the one-time initialization steps."""
    seen: dict[str, object] = {}
    config, log = context.config_manager, context.log_manager
    original_configure, original_apply = log.configure, log.apply_settings
    original_load, original_metadata = config.load, context.apply_application_metadata

    def configure() -> None:
        journal.append("log.configure")
        original_configure()

    def load() -> object:
        journal.append("config.load")
        return original_load()

    def apply_settings(settings: object) -> None:
        journal.append("log.apply_settings")
        original_apply(settings)  # type: ignore[arg-type]

    def apply_metadata() -> object:
        journal.append("metadata.apply")
        seen["state_at_metadata"] = context.lifecycle_manager.state
        return original_metadata()

    log.configure = configure  # type: ignore[method-assign]
    config.load = load  # type: ignore[method-assign]
    log.apply_settings = apply_settings  # type: ignore[method-assign]
    context.apply_application_metadata = apply_metadata  # type: ignore[method-assign]
    return seen


# ST-2: ADR-009 order; Runtime Running before metadata and theme (T-005, T-035).


def test_startup_order(tmp_path: Path) -> None:
    journal: list[str] = []
    app = FakeApp()
    context = make_context(
        tmp_path,
        app,
        write_settings(tmp_path, application_name="KYRON T", version="1.2.3"),
    )
    seen = _instrument(context, journal)
    manager, theme = _startup(context, journal)

    try:
        manager.start()
    finally:
        context.shutdown_manager.shutdown()

    assert journal == [
        "log.configure",
        "config.load",
        "log.apply_settings",
        "metadata.apply",
        "theme.load",
        "window.create",
    ]
    assert seen["state_at_metadata"] is LifecycleState.RUNNING
    assert theme.observed == [LifecycleState.RUNNING]
    assert theme.loaded_with == [context.config_manager]
    assert app.metadata == {"name": "KYRON T", "organization": "KYRON", "version": "1.2.3"}


def test_successful_start_records_status_and_runtime(tmp_path: Path) -> None:
    app = FakeApp()
    context = make_context(tmp_path, app)
    manager, _ = _startup(context, [])

    try:
        manager.start()
        status = context.startup_status()
        assert status.started is True
        assert status.error is None
        assert manager.runtime is not None
        assert manager.runtime.state().state == "Running"
    finally:
        context.shutdown_manager.shutdown()

    assert context.lifecycle_manager.state is LifecycleState.STOPPED


# ST-1: start() runs once.


def test_second_start_raises(tmp_path: Path) -> None:
    context = make_context(tmp_path, FakeApp())
    manager, _ = _startup(context, [])

    try:
        manager.start()
        with pytest.raises(ApplicationStartupError):
            manager.start()
    finally:
        context.shutdown_manager.shutdown()


def test_start_after_failure_also_raises(tmp_path: Path) -> None:
    settings = tmp_path / "broken.json"
    settings.write_text("{ not json", encoding="utf-8")
    context = make_context(tmp_path, FakeApp(), settings)
    manager, _ = _startup(context, [])

    with pytest.raises(ApplicationStartupError):
        manager.start()
    with pytest.raises(ApplicationStartupError):
        manager.start()


# ST-3, L-4, SM-3: failure before a Runtime exists (T-013).


def test_configuration_failure_is_recorded_logged_shut_down_and_chained(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    settings = tmp_path / "broken.json"
    settings.write_text("{ not json", encoding="utf-8")
    journal: list[str] = []
    context = make_context(tmp_path, FakeApp(), settings)
    _instrument(context, journal)
    cleanup_states: list[bool] = []
    context.shutdown_manager.register_cleanup(
        lambda: cleanup_states.append(bool(context.log_manager.logger.handlers)),
    )
    manager, _ = _startup(context, journal)

    with caplog.at_level(logging.ERROR, logger="desktop.system.startup_manager"):
        with pytest.raises(ApplicationStartupError) as raised:
            manager.start()

    original = raised.value.__cause__
    assert original is not None
    assert context.startup_status().error is original
    assert context.startup_status().started is False
    assert "log.apply_settings" not in journal
    assert "theme.load" not in journal
    assert cleanup_states == [True]
    assert context.log_manager.logger.handlers == []
    assert "startup failed" in caplog.text.lower()
    log_text = (tmp_path / "logs" / "kyron.log").read_text(encoding="utf-8")
    assert "startup failed" in log_text.lower()


def test_failure_after_runtime_start_stops_runtime(tmp_path: Path) -> None:
    context = make_context(tmp_path, FakeApp())

    class FailingTheme(RecordingTheme):
        def load(self, config_manager: object = None) -> None:
            raise ValueError("theme failed")

    manager = StartupManager(
        context,
        theme_manager=FailingTheme([], lambda: None),
        window_manager=RecordingWindows([]),
    )

    with pytest.raises(ApplicationStartupError) as raised:
        manager.start()

    assert isinstance(raised.value.__cause__, ValueError)
    assert context.lifecycle_manager.state is LifecycleState.STOPPED
    assert context.log_manager.logger.handlers == []


# ST-4: aboutToQuit connected to ShutdownManager.shutdown() once.


def test_about_to_quit_runs_shutdown_once(tmp_path: Path) -> None:
    app = FakeApp()
    context = make_context(tmp_path, app)
    manager, _ = _startup(context, [])

    manager.start()

    assert app.aboutToQuit.slots == [context.shutdown_manager.shutdown]
    app.aboutToQuit.emit()
    assert context.lifecycle_manager.state is LifecycleState.STOPPED
    assert context.log_manager.logger.handlers == []


# ST-5: the context-composed member list reaches RuntimeBootstrap.


def test_context_member_list_is_passed_to_bootstrap(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import desktop.system.startup_manager as module

    captured: dict[str, object] = {}
    real_bootstrap = module.RuntimeBootstrap

    def recording_bootstrap(**kwargs: object) -> object:
        captured.update(kwargs)
        return real_bootstrap(**kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(module, "RuntimeBootstrap", recording_bootstrap)
    context = make_context(tmp_path, FakeApp())
    manager, _ = _startup(context, [])

    try:
        manager.start()
    finally:
        context.shutdown_manager.shutdown()

    assert captured["members"] is context.runtime_members()
    assert captured["members"] == ()
    assert captured["config_manager"] is context.config_manager
    assert captured["log_manager"] is context.log_manager
    assert captured["service_container"] is context.services
    assert captured["lifecycle_manager"] is context.lifecycle_manager


def test_error_is_defined_beside_the_startup_manager() -> None:
    assert ApplicationStartupError.__module__ == "desktop.system.startup_manager"
    assert ApplicationStartupError.__name__ != "RuntimeError"
