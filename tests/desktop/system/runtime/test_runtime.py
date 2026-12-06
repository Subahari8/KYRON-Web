"""Runtime tests (FR-007 to FR-011, FR-016, FR-022; T-007 to T-031, T-039 to T-043)."""

from __future__ import annotations

import io
import logging
from pathlib import Path

import pytest

from desktop.system.log_manager import LogManager
from desktop.system.runtime.exceptions import (
    RuntimeDependencyError,
    RuntimeLifecycleError,
    RuntimeStopError,
)
from desktop.system.runtime.lifecycle import LifecycleManager, LifecycleState
from desktop.system.runtime.runtime import Runtime
from desktop.system.service_container import ServiceContainer
from tests.desktop.system.runtime.support import EqualProbeMember, ProbeMember

S = LifecycleState


def _runtime(*members: ProbeMember) -> tuple[Runtime, LifecycleManager]:
    lifecycle = LifecycleManager()
    return Runtime(lifecycle, list(members)), lifecycle


# Membership (FR-007, NA-11; T-019).


def test_empty_member_list_is_valid() -> None:
    runtime, lifecycle = _runtime()

    runtime.start()

    assert lifecycle.state is S.RUNNING
    assert runtime.state().accepting_work is True


def test_the_same_member_twice_is_rejected() -> None:
    member = ProbeMember("a", [])

    with pytest.raises(RuntimeDependencyError):
        Runtime(LifecycleManager(), [member, member])


def test_equal_but_distinct_members_are_accepted() -> None:
    journal: list[tuple[str, str]] = []
    first = EqualProbeMember("a", journal)
    second = EqualProbeMember("b", journal)
    assert first == second

    runtime = Runtime(LifecycleManager(), [first, second])
    runtime.start()

    assert journal == [("initialize", "a"), ("initialize", "b")]


# Start (FR-008, FR-022, L-3; T-030, T-039).


def test_start_initializes_members_in_order_while_starting() -> None:
    journal: list[tuple[str, str]] = []
    states: list[LifecycleState] = []
    lifecycle = LifecycleManager()
    members = [
        ProbeMember(name, journal, on_initialize=lambda: states.append(lifecycle.state))
        for name in ("a", "b", "c")
    ]
    runtime = Runtime(lifecycle, members)

    runtime.start()

    assert journal == [("initialize", "a"), ("initialize", "b"), ("initialize", "c")]
    assert states == [S.STARTING, S.STARTING, S.STARTING]
    assert lifecycle.state is S.RUNNING


def test_initializing_rechecks_member_conformance() -> None:
    journal: list[tuple[str, str]] = []
    member = ProbeMember("a", journal)
    runtime, lifecycle = _runtime(member)
    member.initialize = None  # type: ignore[assignment, method-assign]

    with pytest.raises(RuntimeDependencyError):
        runtime.start()

    assert lifecycle.state is S.FAILED
    assert journal == []


@pytest.mark.parametrize("final", ["running", "stopped", "failed"])
def test_start_outside_created_raises(final: str) -> None:
    member = ProbeMember("a", [], fail_initialize=final == "failed")
    runtime, _ = _runtime(member)
    try:
        runtime.start()
    except Exception:
        pass
    if final == "stopped":
        runtime.stop()

    with pytest.raises(RuntimeLifecycleError):
        runtime.start()


def test_start_while_starting_raises() -> None:
    errors: list[Exception] = []
    runtime_holder: list[Runtime] = []

    def start_again() -> None:
        try:
            runtime_holder[0].start()
        except RuntimeLifecycleError as error:
            errors.append(error)

    runtime, _ = _runtime(ProbeMember("a", [], on_initialize=start_again))
    runtime_holder.append(runtime)

    runtime.start()

    assert len(errors) == 1


# Startup failure (FR-009, NA-4; T-014).


def test_startup_failure_cleans_initialized_members_in_reverse() -> None:
    journal: list[tuple[str, str]] = []
    a = ProbeMember("a", journal)
    b = ProbeMember("b", journal)
    c = ProbeMember("c", journal, fail_initialize=True)
    d = ProbeMember("d", journal)
    runtime, lifecycle = _runtime(a, b, c, d)

    with pytest.raises(type(c.initialize_error)) as raised:
        runtime.start()

    assert raised.value is c.initialize_error
    assert raised.value.cleanup_errors == ()  # type: ignore[attr-defined]
    assert journal == [
        ("initialize", "a"),
        ("initialize", "b"),
        ("initialize", "c"),
        ("shutdown", "b"),
        ("shutdown", "a"),
    ]
    assert lifecycle.state is S.FAILED


def test_startup_cleanup_failures_are_attached_to_the_original_error() -> None:
    journal: list[tuple[str, str]] = []
    a = ProbeMember("a", journal, fail_shutdown=True)
    b = ProbeMember("b", journal, fail_initialize=True)
    runtime, lifecycle = _runtime(a, b)

    with pytest.raises(type(b.initialize_error)) as raised:
        runtime.start()

    assert raised.value is b.initialize_error
    assert raised.value.cleanup_errors == (a.shutdown_error,)  # type: ignore[attr-defined]
    assert lifecycle.state is S.FAILED


# stop() by state (FR-010, FR-011, NA-1, E-3; T-017, T-028, T-040).


def test_stop_in_created_does_nothing() -> None:
    journal: list[tuple[str, str]] = []
    runtime, lifecycle = _runtime(ProbeMember("a", journal))

    runtime.stop()

    assert lifecycle.state is S.CREATED
    assert journal == []


def test_stop_from_running_shuts_down_in_reverse_and_ends_stopped() -> None:
    journal: list[tuple[str, str]] = []
    runtime, lifecycle = _runtime(
        ProbeMember("a", journal),
        ProbeMember("b", journal),
        ProbeMember("c", journal),
    )
    runtime.start()
    journal.clear()

    runtime.stop()

    assert journal == [("shutdown", "c"), ("shutdown", "b"), ("shutdown", "a")]
    assert lifecycle.state is S.STOPPED
    assert runtime.state().state == "Stopped"


def test_stop_after_stopped_does_nothing() -> None:
    journal: list[tuple[str, str]] = []
    runtime, lifecycle = _runtime(ProbeMember("a", journal))
    runtime.start()
    runtime.stop()
    journal.clear()

    runtime.stop()

    assert journal == []
    assert lifecycle.state is S.STOPPED


def test_stop_failure_completes_cleanup_then_raises_one_stop_error() -> None:
    journal: list[tuple[str, str]] = []
    a = ProbeMember("a", journal)
    b = ProbeMember("b", journal, fail_shutdown=True)
    c = ProbeMember("c", journal, fail_shutdown=True)
    runtime, lifecycle = _runtime(a, b, c)
    runtime.start()
    journal.clear()

    with pytest.raises(RuntimeStopError) as raised:
        runtime.stop()

    assert journal == [("shutdown", "c"), ("shutdown", "b"), ("shutdown", "a")]
    assert raised.value.cleanup_errors == (c.shutdown_error, b.shutdown_error)
    assert lifecycle.state is S.FAILED

    journal.clear()
    runtime.stop()
    assert journal == []


def test_stop_while_starting_raises() -> None:
    errors: list[Exception] = []
    holder: list[Runtime] = []

    def stop_now() -> None:
        try:
            holder[0].stop()
        except RuntimeLifecycleError as error:
            errors.append(error)

    runtime, lifecycle = _runtime(ProbeMember("a", [], on_initialize=stop_now))
    holder.append(runtime)

    runtime.start()

    assert len(errors) == 1
    assert lifecycle.state is S.RUNNING


def test_stop_while_stopping_does_nothing() -> None:
    journal: list[tuple[str, str]] = []
    holder: list[Runtime] = []
    a = ProbeMember("a", journal, on_shutdown=lambda: holder[0].stop())
    runtime, lifecycle = _runtime(a)
    holder.append(runtime)
    runtime.start()

    runtime.stop()

    assert journal.count(("shutdown", "a")) == 1
    assert lifecycle.state is S.STOPPED


# accepting_work (FR-011; T-018).


def test_accepting_work_is_true_only_while_running() -> None:
    seen: list[bool] = []
    holder: list[Runtime] = []
    member = ProbeMember(
        "a",
        [],
        on_initialize=lambda: seen.append(holder[0].state().accepting_work),
        on_shutdown=lambda: seen.append(holder[0].state().accepting_work),
    )
    runtime, _ = _runtime(member)
    holder.append(runtime)

    created = runtime.state().accepting_work
    runtime.start()
    running = runtime.state().accepting_work
    runtime.stop()
    stopped = runtime.state().accepting_work

    assert (created, running, stopped) == (False, True, False)
    assert seen == [False, False]


# Operational fault (FR-016, NA-2, B2; T-026, T-031).


def test_fault_while_running_cleans_up_and_ends_failed(
    caplog: pytest.LogCaptureFixture,
) -> None:
    journal: list[tuple[str, str]] = []
    seen: list[bool] = []
    holder: list[Runtime] = []
    a = ProbeMember("a", journal)
    b = ProbeMember(
        "b",
        journal,
        fail_shutdown=True,
        on_shutdown=lambda: seen.append(holder[0].state().accepting_work),
    )
    c = ProbeMember("c", journal)
    runtime, lifecycle = _runtime(a, b, c)
    holder.append(runtime)
    runtime.start()
    journal.clear()
    fault = ValueError("member fault")

    with caplog.at_level(logging.ERROR, logger="desktop.system.runtime"):
        result = runtime.report_fault(fault)

    assert result is None
    assert journal == [("shutdown", "c"), ("shutdown", "b"), ("shutdown", "a")]
    assert seen == [False]
    assert fault.cleanup_errors == (b.shutdown_error,)  # type: ignore[attr-defined]
    assert lifecycle.state is S.FAILED
    assert "member fault" in caplog.text
    assert "ShutdownFailure" in caplog.text


def test_stop_after_fault_does_no_second_cleanup() -> None:
    journal: list[tuple[str, str]] = []
    runtime, lifecycle = _runtime(ProbeMember("a", journal))
    runtime.start()
    runtime.report_fault(ValueError("fault"))
    journal.clear()

    runtime.stop()

    assert journal == []
    assert lifecycle.state is S.FAILED


def test_fault_in_created_raises() -> None:
    runtime, _ = _runtime()

    with pytest.raises(RuntimeLifecycleError):
        runtime.report_fault(ValueError("too early"))


def test_fault_while_starting_raises() -> None:
    errors: list[Exception] = []
    holder: list[Runtime] = []

    def report() -> None:
        try:
            holder[0].report_fault(ValueError("during start"))
        except RuntimeLifecycleError as error:
            errors.append(error)

    runtime, lifecycle = _runtime(ProbeMember("a", [], on_initialize=report))
    holder.append(runtime)

    runtime.start()

    assert len(errors) == 1
    assert lifecycle.state is S.RUNNING


@pytest.mark.parametrize("final", ["stopped", "failed"])
def test_fault_after_shutdown_is_recorded_without_cleanup(
    final: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    journal: list[tuple[str, str]] = []
    runtime, lifecycle = _runtime(ProbeMember("a", journal))
    runtime.start()
    if final == "stopped":
        runtime.stop()
    else:
        runtime.report_fault(ValueError("first fault"))
    journal.clear()

    with caplog.at_level(logging.WARNING, logger="desktop.system.runtime"):
        runtime.report_fault(ValueError("late fault"))

    assert journal == []
    assert lifecycle.state.value == final.capitalize()
    assert "late fault" in caplog.text


def test_fault_while_stopping_is_recorded_without_new_cleanup() -> None:
    journal: list[tuple[str, str]] = []
    holder: list[Runtime] = []
    a = ProbeMember("a", journal)
    b = ProbeMember(
        "b",
        journal,
        on_shutdown=lambda: holder[0].report_fault(ValueError("while stopping")),
    )
    runtime, lifecycle = _runtime(a, b)
    holder.append(runtime)
    runtime.start()
    journal.clear()

    runtime.stop()

    assert journal == [("shutdown", "b"), ("shutdown", "a")]
    assert lifecycle.state is S.STOPPED


# Ownership boundaries (FR-010, T-010; Addendum A §8 item 7, T-043; FR-017, T-027).


def test_runtime_never_shuts_down_log_manager(tmp_path: Path) -> None:
    log_manager = LogManager(
        log_directory=tmp_path / "logs",
        logger_name="core.runtime.test_t010",
        stream=io.StringIO(),
    )
    log_manager.configure()
    member_logger = logging.getLogger("core.runtime.test_t010.member")
    member = ProbeMember(
        "a",
        [],
        on_shutdown=lambda: member_logger.warning("member cleanup logged"),
    )
    runtime, _ = _runtime(member)
    try:
        runtime.start()
        runtime.stop()

        assert log_manager.logger.handlers != []
        log_manager.logger.warning("still usable after Runtime stop")
    finally:
        log_manager.shutdown()

    text = (tmp_path / "logs" / "kyron.log").read_text(encoding="utf-8")
    assert "member cleanup logged" in text
    assert "still usable after Runtime stop" in text


def test_stopping_runtime_leaves_container_registrations_untouched() -> None:
    container = ServiceContainer()
    unrelated = ProbeMember("unrelated", [])
    container.register("unrelated", unrelated)
    runtime, _ = _runtime(ProbeMember("member", unrelated.journal))

    runtime.start()
    runtime.stop()

    assert ("shutdown", "unrelated") not in unrelated.journal
    assert container.resolve("unrelated") is unrelated


def test_runtime_interface_scope() -> None:
    assert not hasattr(Runtime, "restart")
    assert not hasattr(Runtime, "version")
    for name in ("start", "stop", "state", "health", "report_fault"):
        assert callable(getattr(Runtime, name))
