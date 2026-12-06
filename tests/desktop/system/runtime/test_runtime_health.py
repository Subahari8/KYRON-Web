"""Runtime health tests (FR-012, AD-OI-3; T-015, T-025, T-029)."""

from __future__ import annotations

import dataclasses

import pytest

from desktop.system.runtime.lifecycle import LifecycleManager
from desktop.system.runtime.models import HealthReport, MemberStatus, OverallStatus
from desktop.system.runtime.runtime import Runtime
from desktop.system.service_container import ServiceContainer
from tests.desktop.system.runtime.support import ProbeMember


def _statuses(report: HealthReport) -> list[MemberStatus]:
    return [member.status for member in report.members]


def test_constructed_members_are_not_started_and_unhealthy() -> None:
    runtime = Runtime(LifecycleManager(), [ProbeMember("a", []), ProbeMember("b", [])])

    report = runtime.health()

    assert report.lifecycle_state == "Created"
    assert report.status is OverallStatus.UNHEALTHY
    assert _statuses(report) == [MemberStatus.NOT_STARTED, MemberStatus.NOT_STARTED]


def test_healthy_only_while_running_with_every_member_initialized() -> None:
    runtime = Runtime(LifecycleManager(), [ProbeMember("a", []), ProbeMember("b", [])])

    runtime.start()
    running = runtime.health()
    runtime.stop()
    stopped = runtime.health()

    assert running.status is OverallStatus.HEALTHY
    assert _statuses(running) == [MemberStatus.INITIALIZED, MemberStatus.INITIALIZED]
    assert stopped.status is OverallStatus.UNHEALTHY
    assert _statuses(stopped) == [MemberStatus.STOPPED, MemberStatus.STOPPED]


def test_empty_member_list_is_healthy_while_running() -> None:
    runtime = Runtime(LifecycleManager(), [])

    runtime.start()

    assert runtime.health().status is OverallStatus.HEALTHY
    assert runtime.health().members == ()


def test_startup_failure_statuses() -> None:
    journal: list[tuple[str, str]] = []
    runtime = Runtime(
        LifecycleManager(),
        [
            ProbeMember("a", journal),
            ProbeMember("b", journal, fail_shutdown=True),
            ProbeMember("c", journal, fail_initialize=True),
            ProbeMember("d", journal),
        ],
    )

    with pytest.raises(Exception):
        runtime.start()

    report = runtime.health()
    assert report.lifecycle_state == "Failed"
    assert report.status is OverallStatus.UNHEALTHY
    assert _statuses(report) == [
        MemberStatus.STOPPED,
        MemberStatus.STOP_FAILED,
        MemberStatus.INIT_FAILED,
        MemberStatus.NOT_STARTED,
    ]
    assert ("shutdown", "c") not in journal


def test_stop_failure_status() -> None:
    runtime = Runtime(
        LifecycleManager(),
        [ProbeMember("a", []), ProbeMember("b", [], fail_shutdown=True)],
    )
    runtime.start()

    with pytest.raises(Exception):
        runtime.stop()

    assert _statuses(runtime.health()) == [MemberStatus.STOPPED, MemberStatus.STOP_FAILED]


def test_member_entries_identify_members_in_order() -> None:
    runtime = Runtime(LifecycleManager(), [ProbeMember("a", []), ProbeMember("b", [])])

    report = runtime.health()

    assert [member.index for member in report.members] == [0, 1]
    assert [member.name for member in report.members] == ["ProbeMember", "ProbeMember"]


def test_report_holds_no_registrations_and_no_version() -> None:
    container = ServiceContainer()
    container.register("unrelated", object())
    runtime = Runtime(LifecycleManager(), [ProbeMember("a", [])])
    runtime.start()

    report = runtime.health()

    assert {field.name for field in dataclasses.fields(report)} == {
        "lifecycle_state",
        "status",
        "members",
    }
    assert len(report.members) == 1


def test_status_values() -> None:
    assert [status.value for status in MemberStatus] == [
        "not_started",
        "initialized",
        "init_failed",
        "stopped",
        "stop_failed",
    ]
    assert [status.value for status in OverallStatus] == ["healthy", "unhealthy"]
