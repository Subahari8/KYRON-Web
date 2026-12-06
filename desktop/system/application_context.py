"""ApplicationContext: KYRON's composition root (RT-001 FR-018, AC-1 to AC-7).

Constructed once per launch by ``main.py`` from the ``QApplication``. It owns
the single ServiceContainer, the shared ConfigManager, LogManager and
LifecycleManager, the ShutdownManager (G-1), the Runtime member list (empty
in V1, NA-5) and the private owner-thread fault adapter (C-1, C4). It holds
application metadata and startup status, and has no lifecycle behaviour of
its own. Runtime and RuntimeBootstrap never import this module.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Protocol

from PyQt6.QtCore import QObject, Qt, pyqtSignal, pyqtSlot
from PyQt6.QtWidgets import QApplication

from shared.configuration.config_manager import ConfigManager
from desktop.system.log_manager import LogManager
from desktop.system.runtime.interfaces import RuntimeMember
from desktop.system.runtime.lifecycle import LifecycleManager
from desktop.system.service_container import ServiceContainer
from desktop.system.shutdown_manager import ShutdownManager

_LOGGER = logging.getLogger(__name__)


class _FaultReceiver(Protocol):
    def report_fault(self, error: Exception) -> None: ...


@dataclass(frozen=True)
class ApplicationMetadata:
    """Application identity read from configuration (AC-5)."""

    name: str
    organization_name: str
    version: str


@dataclass(frozen=True)
class StartupStatus:
    """Application startup status, separate from Runtime health (AC-6)."""

    stage: str = "created"
    started: bool = False
    error: BaseException | None = None


class _OwnerThreadFaultAdapter(QObject):
    """Deliver faults from any thread to the owner thread by queued delivery.

    Created on the Runtime owner thread. This is not fault monitoring: it only
    carries explicitly reported faults (C-1).
    """

    _fault_posted = pyqtSignal(object)

    def __init__(self, deliver: Callable[[Exception], None]) -> None:
        super().__init__()
        self._deliver = deliver
        self._fault_posted.connect(
            self._on_fault_posted,
            Qt.ConnectionType.QueuedConnection,
        )

    def post(self, error: Exception) -> None:
        """Queue ``error`` for delivery on the owner thread; safe from any thread."""
        self._fault_posted.emit(error)

    @pyqtSlot(object)
    def _on_fault_posted(self, error: Exception) -> None:
        self._deliver(error)


class ApplicationContext:
    """Own KYRON's shared collaborators and application-level state."""

    def __init__(
        self,
        app: QApplication,
        *,
        config_manager: ConfigManager | None = None,
        log_manager: LogManager | None = None,
        lifecycle_manager: LifecycleManager | None = None,
    ) -> None:
        """Create or receive the shared collaborators (AC-1, AC-2).

        Construction performs no I/O: configuration is not loaded and logging
        is not configured here.
        """
        self._app = app
        self._config_manager = config_manager or ConfigManager()
        self._log_manager = log_manager or LogManager()
        self._lifecycle_manager = lifecycle_manager or LifecycleManager()
        self._services = ServiceContainer()
        self._shutdown_manager = ShutdownManager(self._log_manager)
        self._runtime_members: tuple[RuntimeMember, ...] = ()
        self._fault_adapter = _OwnerThreadFaultAdapter(self._deliver_fault)
        self._runtime: _FaultReceiver | None = None
        self._metadata: ApplicationMetadata | None = None
        self._startup_status = StartupStatus()

    @property
    def app(self) -> QApplication:
        """Return the QApplication this context was built from."""
        return self._app

    @property
    def config_manager(self) -> ConfigManager:
        """Return the shared ConfigManager."""
        return self._config_manager

    @property
    def log_manager(self) -> LogManager:
        """Return the shared LogManager."""
        return self._log_manager

    @property
    def lifecycle_manager(self) -> LifecycleManager:
        """Return the shared LifecycleManager, which only Runtime drives."""
        return self._lifecycle_manager

    @property
    def services(self) -> ServiceContainer:
        """Return the single ServiceContainer (SC-1).

        Registrations happen only here (AC-3), and only for a service an
        identified consumer resolves (AC-4); V1 has no such consumer yet.
        """
        return self._services

    @property
    def shutdown_manager(self) -> ShutdownManager:
        """Return the ShutdownManager this context created and owns (G-1)."""
        return self._shutdown_manager

    def runtime_members(self) -> tuple[RuntimeMember, ...]:
        """Return the composed Runtime member list; empty in V1 (NA-5)."""
        return self._runtime_members

    def attach_runtime(self, runtime: _FaultReceiver) -> None:
        """Connect the fault adapter to the constructed Runtime.

        Raises:
            RuntimeError: If a Runtime is already attached.
        """
        if self._runtime is not None:
            raise RuntimeError("A Runtime is already attached.")
        self._runtime = runtime

    def report_fault(self, error: Exception) -> None:
        """Report a fault from any thread; delivered to Runtime on the owner thread."""
        self._fault_adapter.post(error)

    def apply_application_metadata(self) -> ApplicationMetadata:
        """Apply name, organization and version from configuration, once (AC-5).

        Raises:
            RuntimeError: If metadata has already been applied.
        """
        if self._metadata is not None:
            raise RuntimeError("Application metadata has already been applied.")
        metadata = ApplicationMetadata(
            name=str(self._config_manager.get("application_name", "KYRON")),
            organization_name=str(
                self._config_manager.get("organization_name", "KYRON"),
            ),
            version=str(self._config_manager.get("version", "0.0.0")),
        )
        self._app.setApplicationName(metadata.name)
        self._app.setOrganizationName(metadata.organization_name)
        self._app.setApplicationVersion(metadata.version)
        self._metadata = metadata
        return metadata

    def application_metadata(self) -> ApplicationMetadata | None:
        """Return the applied metadata, or ``None`` before it is applied."""
        return self._metadata

    def startup_status(self) -> StartupStatus:
        """Return the current startup status (AC-6)."""
        return self._startup_status

    def record_startup_status(
        self,
        *,
        stage: str,
        started: bool | None = None,
        error: BaseException | None = None,
    ) -> None:
        """Record startup progress published by StartupManager."""
        changes: dict[str, object] = {"stage": stage}
        if started is not None:
            changes["started"] = started
        if error is not None:
            changes["error"] = error
        self._startup_status = replace(self._startup_status, **changes)

    def _deliver_fault(self, error: Exception) -> None:
        """Hand a fault to Runtime on the owner thread; never raise into Qt."""
        if self._runtime is None:
            _LOGGER.error(
                "Fault reported before a Runtime was attached: %r",
                error,
                exc_info=error,
            )
            return
        try:
            self._runtime.report_fault(error)
        except Exception as rejection:
            _LOGGER.error(
                "Runtime rejected reported fault %r: %r",
                error,
                rejection,
                exc_info=rejection,
            )
