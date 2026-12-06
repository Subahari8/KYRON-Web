"""LifecycleManager tests (FR-022, L-1 and L-2; T-038, T-027)."""

from __future__ import annotations

import itertools

import pytest

from desktop.system.runtime.exceptions import RuntimeLifecycleError
from desktop.system.runtime.lifecycle import LifecycleManager, LifecycleState

S = LifecycleState

LEGAL = {
    (S.CREATED, S.INITIALIZING),
    (S.INITIALIZING, S.STARTING),
    (S.INITIALIZING, S.FAILED),
    (S.STARTING, S.RUNNING),
    (S.STARTING, S.FAILED),
    (S.RUNNING, S.STOPPING),
    (S.STOPPING, S.STOPPED),
    (S.STOPPING, S.FAILED),
}

PATHS_TO = {
    S.CREATED: [],
    S.INITIALIZING: [S.INITIALIZING],
    S.STARTING: [S.INITIALIZING, S.STARTING],
    S.RUNNING: [S.INITIALIZING, S.STARTING, S.RUNNING],
    S.STOPPING: [S.INITIALIZING, S.STARTING, S.RUNNING, S.STOPPING],
    S.STOPPED: [S.INITIALIZING, S.STARTING, S.RUNNING, S.STOPPING, S.STOPPED],
    S.FAILED: [S.INITIALIZING, S.FAILED],
}


def _manager_in(state: LifecycleState) -> LifecycleManager:
    manager = LifecycleManager()
    for step in PATHS_TO[state]:
        manager.transition_to(step)
    assert manager.state is state
    return manager


def test_the_seven_states() -> None:
    assert [state.value for state in LifecycleState] == [
        "Created",
        "Initializing",
        "Starting",
        "Running",
        "Stopping",
        "Stopped",
        "Failed",
    ]


def test_starts_in_created() -> None:
    assert LifecycleManager().state is S.CREATED


@pytest.mark.parametrize(("source", "target"), sorted(LEGAL))
def test_legal_transitions_are_accepted(
    source: LifecycleState,
    target: LifecycleState,
) -> None:
    manager = _manager_in(source)

    manager.transition_to(target)

    assert manager.state is target


@pytest.mark.parametrize(
    ("source", "target"),
    sorted(
        pair
        for pair in itertools.product(LifecycleState, LifecycleState)
        if pair not in LEGAL
    ),
)
def test_every_other_transition_raises(
    source: LifecycleState,
    target: LifecycleState,
) -> None:
    manager = _manager_in(source)

    with pytest.raises(RuntimeLifecycleError):
        manager.transition_to(target)

    assert manager.state is source


def test_fault_path_running_stopping_failed() -> None:
    manager = _manager_in(S.RUNNING)

    manager.transition_to(S.STOPPING)
    manager.transition_to(S.FAILED)

    assert manager.state is S.FAILED


def test_lifecycle_interface_has_no_version() -> None:
    assert not hasattr(LifecycleManager, "version")
