"""ShutdownManager tests (RT-001 FR-013, SM-1 to SM-7; T-011 to T-013, T-022, T-024, T-034)."""

from __future__ import annotations

import io
import logging
from pathlib import Path

import pytest

from desktop.system.log_manager import LOG_FILE_NAME, LogManager
from desktop.system.runtime.exceptions import RuntimeStopError
from desktop.system.runtime.lifecycle import LifecycleManager, LifecycleState
from desktop.system.runtime.runtime import Runtime
from desktop.system.shutdown_manager import ShutdownInProgressError, ShutdownManager
from tests.desktop.system.runtime.support import ProbeMember


class FakeLogManager:
    """Records shutdown() calls."""

    def __init__(self, journal: list[str]) -> None:
        self.journal = journal

    def shutdown(self) -> None:
        self.journal.append("log.shutdown")


class FakeRuntime:
    """Records stop() calls; optionally raises."""

    def __init__(self, journal: list[str], error: Exception | None = None) -> None:
        self.journal = journal
        self.error = error

    def stop(self) -> None:
        self.journal.append("runtime.stop")
        if self.error is not None:
            raise self.error


class StartupFailure(Exception):
    """Stands in for an original startup failure."""


def _manager(journal: list[str]) -> ShutdownManager:
    return ShutdownManager(FakeLogManager(journal))  # type: ignore[arg-type]


# SM-2: Runtime stop -> application cleanup -> LogManager shutdown last.


def test_sequence_order() -> None:
    journal: list[str] = []
    manager = _manager(journal)
    manager.attach_runtime(FakeRuntime(journal))  # type: ignore[arg-type]
    manager.register_cleanup(lambda: journal.append("cleanup"))

    manager.shutdown()

    assert journal == ["runtime.stop", "cleanup", "log.shutdown"]


# SM-1: idempotent across every trigger.


def test_later_shutdown_calls_do_nothing() -> None:
    journal: list[str] = []
    manager = _manager(journal)
    manager.attach_runtime(FakeRuntime(journal))  # type: ignore[arg-type]
    manager.register_cleanup(lambda: journal.append("cleanup"))

    manager.shutdown()
    manager.shutdown()
    manager.shutdown()

    assert journal == ["runtime.stop", "cleanup", "log.shutdown"]


def test_shutdown_triggered_again_during_cleanup_does_nothing() -> None:
    journal: list[str] = []
    manager = _manager(journal)
    manager.attach_runtime(FakeRuntime(journal))  # type: ignore[arg-type]
    manager.register_cleanup(manager.shutdown)

    manager.shutdown()

    assert journal == ["runtime.stop", "log.shutdown"]


# SM-3: no Runtime constructed.


def test_without_runtime_stop_is_skipped_and_the_rest_runs() -> None:
    journal: list[str] = []
    manager = _manager(journal)
    manager.register_cleanup(lambda: journal.append("cleanup"))

    manager.shutdown()

    assert journal == ["cleanup", "log.shutdown"]


# SM-4: reverse registration order; continue after failures; failures logged.


def test_cleanup_runs_in_reverse_and_continues_after_failures(
    caplog: pytest.LogCaptureFixture,
) -> None:
    journal: list[str] = []
    manager = _manager(journal)
    failure = ValueError("cleanup two failed")

    def failing() -> None:
        journal.append("two")
        raise failure

    manager.register_cleanup(lambda: journal.append("one"))
    manager.register_cleanup(failing)
    manager.register_cleanup(lambda: journal.append("three"))

    with caplog.at_level(logging.ERROR, logger="desktop.system.shutdown_manager"):
        manager.shutdown()

    assert journal == ["three", "two", "one", "log.shutdown"]
    assert "cleanup two failed" in caplog.text
    assert manager.recorded_errors == (failure,)


# SM-6: Runtime.stop() errors are recorded and never replace a startup failure.


def test_runtime_stop_error_is_recorded_and_later_steps_run() -> None:
    journal: list[str] = []
    stop_error = RuntimeStopError([ValueError("member")])
    manager = _manager(journal)
    manager.attach_runtime(FakeRuntime(journal, stop_error))  # type: ignore[arg-type]
    manager.register_cleanup(lambda: journal.append("cleanup"))

    manager.shutdown()

    assert journal == ["runtime.stop", "cleanup", "log.shutdown"]
    assert manager.recorded_errors == (stop_error,)


def test_any_runtime_stop_exception_is_recorded() -> None:
    journal: list[str] = []
    other = KeyError("unexpected")
    manager = _manager(journal)
    manager.attach_runtime(FakeRuntime(journal, other))  # type: ignore[arg-type]

    manager.shutdown()

    assert manager.recorded_errors == (other,)
    assert journal[-1] == "log.shutdown"


def test_original_startup_failure_stays_primary() -> None:
    journal: list[str] = []
    manager = _manager(journal)
    manager.attach_runtime(
        FakeRuntime(journal, RuntimeStopError([ValueError("x")])),  # type: ignore[arg-type]
    )
    manager.register_cleanup(lambda: (_ for _ in ()).throw(ValueError("cleanup")))
    original = StartupFailure("root cause")

    with pytest.raises(StartupFailure) as raised:
        try:
            raise original
        finally:
            manager.shutdown()

    assert raised.value is original
    assert journal == ["runtime.stop", "log.shutdown"]


def test_log_manager_shutdown_failure_is_recorded_not_raised() -> None:
    class FailingLogManager:
        def shutdown(self) -> None:
            raise OSError("disk gone")

    manager = ShutdownManager(FailingLogManager())  # type: ignore[arg-type]

    manager.shutdown()

    assert len(manager.recorded_errors) == 1
    assert isinstance(manager.recorded_errors[0], OSError)


# SM-7: explicit Runtime attach; registration after shutdown has started raises.


def test_registering_cleanup_after_shutdown_raises() -> None:
    manager = _manager([])
    manager.shutdown()

    with pytest.raises(ShutdownInProgressError):
        manager.register_cleanup(lambda: None)


def test_registering_cleanup_during_shutdown_raises_inside_the_callback() -> None:
    journal: list[str] = []
    manager = _manager(journal)
    raised: list[Exception] = []

    def register_late() -> None:
        try:
            manager.register_cleanup(lambda: journal.append("late"))
        except ShutdownInProgressError as error:
            raised.append(error)

    manager.register_cleanup(register_late)

    manager.shutdown()

    assert len(raised) == 1
    assert "late" not in journal


def test_attaching_a_second_runtime_raises() -> None:
    journal: list[str] = []
    manager = _manager(journal)
    manager.attach_runtime(FakeRuntime(journal))  # type: ignore[arg-type]

    with pytest.raises(RuntimeError):
        manager.attach_runtime(FakeRuntime(journal))  # type: ignore[arg-type]


def test_attaching_runtime_after_shutdown_started_raises() -> None:
    manager = _manager([])
    manager.shutdown()

    with pytest.raises(ShutdownInProgressError):
        manager.attach_runtime(FakeRuntime([]))  # type: ignore[arg-type]


def test_error_is_defined_beside_the_shutdown_manager() -> None:
    assert ShutdownInProgressError.__module__ == "desktop.system.shutdown_manager"
    assert ShutdownInProgressError.__name__ != "RuntimeError"


# Integration with the real Runtime and LogManager (T-022, T-024, SM-5).


def test_real_runtime_and_log_manager_order_and_logging(tmp_path: Path) -> None:
    log_manager = LogManager(
        log_directory=tmp_path / "logs",
        logger_name="core.shutdown.test_t024",
        stream=io.StringIO(),
    )
    log_manager.configure()
    logger = logging.getLogger("core.shutdown.test_t024.cleanup")
    journal: list[tuple[str, str]] = []
    member = ProbeMember(
        "member",
        journal,
        on_shutdown=lambda: logger.warning("member cleanup message"),
    )
    lifecycle = LifecycleManager()
    runtime = Runtime(lifecycle, [member])
    runtime.start()
    manager = ShutdownManager(log_manager)
    manager.attach_runtime(runtime)
    manager.register_cleanup(lambda: logger.warning("application cleanup message"))

    manager.shutdown()
    manager.shutdown()

    assert lifecycle.state is LifecycleState.STOPPED
    assert journal.count(("shutdown", "member")) == 1
    assert log_manager.logger.handlers == []
    text = (tmp_path / "logs" / LOG_FILE_NAME).read_text(encoding="utf-8")
    assert text.index("member cleanup message") < text.index(
        "application cleanup message",
    )
