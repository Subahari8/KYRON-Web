"""ApplicationContext tests (RT-001 FR-018, AC-1 to AC-7, C-1; T-027, T-032, T-041)."""

from __future__ import annotations

import io
import json
import logging
import threading
from pathlib import Path

import pytest
from PyQt6.QtCore import QCoreApplication

from desktop.system.application_context import (
    ApplicationContext,
    ApplicationMetadata,
    StartupStatus,
)
from shared.configuration.config_manager import ConfigManager
from desktop.system.log_manager import LogManager
from desktop.system.runtime.exceptions import RuntimeLifecycleError
from desktop.system.runtime.lifecycle import LifecycleManager, LifecycleState
from desktop.system.service_container import ServiceContainer, ServiceNotFoundError
from desktop.system.shutdown_manager import ShutdownManager
from tests.qt_app import APPLICATION


class FakeRuntime:
    """Records report_fault() calls and the thread they ran on."""

    def __init__(self, error: Exception | None = None) -> None:
        self.reports: list[tuple[Exception, int]] = []
        self.error = error

    def report_fault(self, error: Exception) -> None:
        self.reports.append((error, threading.get_ident()))
        if self.error is not None:
            raise self.error


@pytest.fixture
def config_manager(tmp_path: Path) -> ConfigManager:
    settings = tmp_path / "settings.json"
    settings.write_text(
        json.dumps(
            {
                "application_name": "KYRON Test",
                "organization_name": "KYRON Org",
                "version": "9.8.7",
            },
        ),
        encoding="utf-8",
    )
    manager = ConfigManager(settings)
    manager.load()
    return manager


@pytest.fixture
def context(config_manager: ConfigManager, tmp_path: Path) -> ApplicationContext:
    return ApplicationContext(
        APPLICATION,
        config_manager=config_manager,
        log_manager=LogManager(
            log_directory=tmp_path / "logs",
            logger_name="kyron_test.application_context",
            stream=io.StringIO(),
        ),
    )


def _deliver_queued_events() -> None:
    for _ in range(5):
        QCoreApplication.processEvents()


# AC-1, AC-2: ownership.


def test_owns_the_application_and_shared_collaborators(
    context: ApplicationContext,
    config_manager: ConfigManager,
) -> None:
    assert context.app is APPLICATION
    assert context.config_manager is config_manager
    assert isinstance(context.log_manager, LogManager)
    assert isinstance(context.lifecycle_manager, LifecycleManager)
    assert context.lifecycle_manager.state is LifecycleState.CREATED
    assert isinstance(context.services, ServiceContainer)
    assert isinstance(context.shutdown_manager, ShutdownManager)


def test_exposes_one_stable_container_and_shutdown_manager(
    context: ApplicationContext,
) -> None:
    assert context.services is context.services
    assert context.shutdown_manager is context.shutdown_manager


def test_receives_supplied_collaborators(tmp_path: Path) -> None:
    config = ConfigManager(tmp_path / "missing.json")
    log = LogManager(log_directory=tmp_path / "logs")
    lifecycle = LifecycleManager()

    context = ApplicationContext(
        APPLICATION,
        config_manager=config,
        log_manager=log,
        lifecycle_manager=lifecycle,
    )

    assert context.config_manager is config
    assert context.log_manager is log
    assert context.lifecycle_manager is lifecycle


def test_creates_collaborators_when_not_supplied() -> None:
    context = ApplicationContext(APPLICATION)

    assert isinstance(context.config_manager, ConfigManager)
    assert isinstance(context.log_manager, LogManager)
    assert isinstance(context.lifecycle_manager, LifecycleManager)


def test_shutdown_manager_shuts_down_the_shared_log_manager(
    context: ApplicationContext,
) -> None:
    context.log_manager.configure()

    context.shutdown_manager.shutdown()

    assert context.log_manager.logger.handlers == []


def test_runtime_member_list_is_empty_in_v1(context: ApplicationContext) -> None:
    assert context.runtime_members() == ()


# AC-3, AC-4, SC-5: centralized registration; nothing registered without a consumer.


def test_no_service_is_registered_without_a_consumer(
    context: ApplicationContext,
) -> None:
    for name in (
        "config_manager",
        "log_manager",
        "lifecycle_manager",
        "shutdown_manager",
        "application_context",
        "service_container",
    ):
        with pytest.raises(ServiceNotFoundError):
            context.services.resolve(name)


# AC-5: metadata applied once, from configuration; version lives here.


def test_metadata_is_applied_once_from_configuration(
    context: ApplicationContext,
) -> None:
    metadata = context.apply_application_metadata()

    assert metadata == ApplicationMetadata("KYRON Test", "KYRON Org", "9.8.7")
    assert context.application_metadata() == metadata
    assert APPLICATION.applicationName() == "KYRON Test"
    assert APPLICATION.organizationName() == "KYRON Org"
    assert APPLICATION.applicationVersion() == "9.8.7"


def test_metadata_cannot_be_applied_twice(context: ApplicationContext) -> None:
    context.apply_application_metadata()

    with pytest.raises(RuntimeError):
        context.apply_application_metadata()


def test_metadata_is_absent_before_it_is_applied(context: ApplicationContext) -> None:
    assert context.application_metadata() is None


# AC-6: startup status, separate from Runtime health.


def test_startup_status_is_recorded(context: ApplicationContext) -> None:
    error = ValueError("boom")

    assert context.startup_status() == StartupStatus()
    context.record_startup_status(stage="loading configuration")
    context.record_startup_status(stage="failed", error=error)

    status = context.startup_status()
    assert status.stage == "failed"
    assert status.started is False
    assert status.error is error

    context.record_startup_status(stage="running", started=True)
    assert context.startup_status().started is True


# AC-7: no lifecycle behaviour of its own.


def test_has_no_lifecycle_behaviour() -> None:
    for name in ("start", "stop", "restart", "shutdown", "initialize"):
        assert not hasattr(ApplicationContext, name)


# C-1, T-041: owner-thread fault delivery through the private adapter.


def test_fault_from_worker_thread_reaches_runtime_on_owner_thread(
    context: ApplicationContext,
) -> None:
    runtime = FakeRuntime()
    context.attach_runtime(runtime)  # type: ignore[arg-type]
    fault = ValueError("worker fault")
    owner = threading.get_ident()

    worker = threading.Thread(target=context.report_fault, args=(fault,))
    worker.start()
    worker.join(timeout=5)
    assert runtime.reports == []

    _deliver_queued_events()

    assert len(runtime.reports) == 1
    reported, thread_id = runtime.reports[0]
    assert reported is fault
    assert thread_id == owner


def test_runtime_rejection_during_delivery_is_logged_not_raised(
    context: ApplicationContext,
    caplog: pytest.LogCaptureFixture,
) -> None:
    runtime = FakeRuntime(error=RuntimeLifecycleError("not running"))
    context.attach_runtime(runtime)  # type: ignore[arg-type]

    with caplog.at_level(logging.ERROR, logger="desktop.system.application_context"):
        context.report_fault(ValueError("early fault"))
        _deliver_queued_events()

    assert len(runtime.reports) == 1
    assert "early fault" in caplog.text


def test_fault_without_attached_runtime_is_logged(
    context: ApplicationContext,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.ERROR, logger="desktop.system.application_context"):
        context.report_fault(ValueError("no runtime yet"))
        _deliver_queued_events()

    assert "no runtime yet" in caplog.text


def test_runtime_can_be_attached_once(context: ApplicationContext) -> None:
    context.attach_runtime(FakeRuntime())  # type: ignore[arg-type]

    with pytest.raises(RuntimeError):
        context.attach_runtime(FakeRuntime())  # type: ignore[arg-type]
