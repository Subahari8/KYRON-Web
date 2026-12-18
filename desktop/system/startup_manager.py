"""
====================================================
Startup Manager

Developer : Hari & Maki
====================================================

KYRON startup orchestration (RT-001 FR-020, ST-1 to ST-5).

Order (ADR-009 Startup Sequence steps 3-7): one-time logging and
configuration initialization -> RuntimeBootstrap with the injected
dependencies and member list -> ``Runtime.start()`` reaches ``Running`` ->
ApplicationContext's metadata application -> theme loaded -> main window
created and shown. On any failure: record it, log it (L-4), run the
ShutdownManager, then raise ``ApplicationStartupError`` chaining the original.

M3: the EREN facade is composed here (default ``create_default_facade()``)
and handed to the window manager, so the shell can submit to it. After
startup has completed, its stop operation is registered as EREN's one
ShutdownManager cleanup and its worker is started (ADR-011 D15 rules 1, 8).
An EREN start failure is logged and leaves the desktop running without EREN.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any, Protocol

from desktop.system.application_context import ApplicationContext
from desktop.system.tray import TrayController
from shared.configuration.config_manager import ConfigManager
from desktop.ui.eren_bridge import AssistantPort
from desktop.ui.theme_manager import ThemeManager
from desktop.ui.window_manager import WindowManager
from desktop.system.runtime.bootstrap import RuntimeBootstrap
from desktop.system.runtime.runtime import Runtime
from eren.core.facade import create_default_facade


class ApplicationStartupError(RuntimeError):
    """KYRON failed to start, or ``start()`` was called a second time (ST-1, ST-3)."""


class _Theme(Protocol):
    def load(self, config_manager: ConfigManager | None = None) -> None: ...


class _Windows(Protocol):
    def create_main_window(self, config: ConfigManager, theme: object) -> None: ...


class _Assistant(AssistantPort, Protocol):
    def start(self) -> None: ...

    def stop(self) -> None: ...


class StartupManager:
    """Run KYRON's one-time startup sequence."""

    def __init__(
        self,
        context: ApplicationContext,
        *,
        theme_manager: _Theme | None = None,
        window_manager: _Windows | None = None,
        assistant: _Assistant | None = None,
        tray_factory: Callable[..., Any] = TrayController,
    ) -> None:
        """Prepare startup for ``context``; nothing runs until ``start()``.

        Constructing the default EREN facade performs no I/O and starts no
        thread.
        """
        self._context = context
        self._theme_manager: _Theme = theme_manager or ThemeManager(
            context.config_manager,
        )
        self._assistant: _Assistant = assistant or create_default_facade()
        self._window_manager: _Windows = window_manager or WindowManager(self._assistant)
        self._runtime: Runtime | None = None
        self._start_called = False
        self._tray_factory = tray_factory
        self._tray: Any = None  # M14: kept alive for the application's lifetime

    @property
    def runtime(self) -> Runtime | None:
        """Return the Runtime once RuntimeBootstrap has constructed it."""
        return self._runtime

    @property
    def assistant(self) -> _Assistant:
        """Return the EREN facade composed for this launch."""
        return self._assistant

    def start(self) -> None:
        """Run the startup sequence once (ST-1, ST-2).

        Raises:
            ApplicationStartupError: On a second call, or when any startup
                step fails (chaining the original exception, ST-3).
        """
        if self._start_called:
            raise ApplicationStartupError("StartupManager.start() runs only once.")
        self._start_called = True

        context = self._context
        shutdown_manager = context.shutdown_manager
        context.app.aboutToQuit.connect(shutdown_manager.shutdown)

        stage = "configuring logging"
        try:
            context.record_startup_status(stage=stage)
            context.log_manager.configure()

            stage = "loading configuration"
            context.record_startup_status(stage=stage)
            config = context.config_manager
            config.load()
            context.log_manager.apply_settings(config.get("logging", {}))

            stage = "bootstrapping runtime"
            context.record_startup_status(stage=stage)
            runtime = RuntimeBootstrap(
                config_manager=config,
                log_manager=context.log_manager,
                service_container=context.services,
                lifecycle_manager=context.lifecycle_manager,
                members=context.runtime_members(),
            ).build()
            self._runtime = runtime
            shutdown_manager.attach_runtime(runtime)
            context.attach_runtime(runtime)

            stage = "starting runtime"
            context.record_startup_status(stage=stage)
            runtime.start()

            stage = "applying application metadata"
            context.record_startup_status(stage=stage)
            context.apply_application_metadata()

            stage = "loading theme"
            context.record_startup_status(stage=stage)
            self._theme_manager.load(config)

            stage = "creating main window"
            context.record_startup_status(stage=stage)
            self._window_manager.create_main_window(config, self._theme_manager)
        except Exception as error:
            context.record_startup_status(stage="failed", error=error)
            context.log_manager.logger.error(
                "KYRON startup failed while %s: %r",
                stage,
                error,
                exc_info=error,
            )
            shutdown_manager.shutdown()
            raise ApplicationStartupError(
                f"KYRON startup failed while {stage}.",
            ) from error

        context.record_startup_status(stage="running", started=True)
        context.log_manager.logger.info("KYRON startup complete.")
        self._start_tray()
        self._start_assistant()

    def show_window(self) -> None:
        """Show the main window again (M14 FR-ST-04, FR-ST-10)."""
        self._window_manager.show_window()  # type: ignore[attr-defined]

    def show_briefing(self, now: datetime | None = None) -> None:
        """Show EREN's start-up briefing, if EREN is running (M14 FR-ST-14)."""
        text = self._assistant.start_briefing(now)  # type: ignore[attr-defined]
        if text is not None:
            self._window_manager.show_briefing(text)  # type: ignore[attr-defined]

    def _start_tray(self) -> None:
        """Create the tray after the window (M14 FR-ST-01); a failure never stops KYRON (FR-ST-13)."""
        context = self._context
        try:
            self._tray = self._tray_factory(self._window_manager, self._assistant, context.app.aboutToQuit)
            self._tray.start()
        except Exception as error:  # noqa: BLE001 - the tray must not take the desktop down
            context.log_manager.logger.error("Tray not available: %s.", type(error).__name__)

    def _start_assistant(self) -> None:
        """Register EREN's one stop cleanup, then start its worker (D15 rules 1, 8)."""
        context = self._context
        try:
            context.shutdown_manager.register_cleanup(self._assistant.stop)
            self._assistant.start()
        except Exception as error:  # noqa: BLE001 - EREN must not take the desktop down
            context.log_manager.logger.error(
                "EREN could not start: %s.",
                type(error).__name__,
                exc_info=error,
            )
