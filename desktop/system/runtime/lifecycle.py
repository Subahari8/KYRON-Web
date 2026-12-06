"""The shared LifecycleManager (RT-001 FR-006, FR-022; L-1, L-2).

ApplicationContext creates or owns the LifecycleManager; Runtime alone drives
its transitions.
"""

from __future__ import annotations

from enum import StrEnum

from desktop.system.runtime.exceptions import RuntimeLifecycleError


class LifecycleState(StrEnum):
    """The seven Runtime lifecycle states."""

    CREATED = "Created"
    INITIALIZING = "Initializing"
    STARTING = "Starting"
    RUNNING = "Running"
    STOPPING = "Stopping"
    STOPPED = "Stopped"
    FAILED = "Failed"


_LEGAL_TRANSITIONS: dict[LifecycleState, frozenset[LifecycleState]] = {
    LifecycleState.CREATED: frozenset({LifecycleState.INITIALIZING}),
    LifecycleState.INITIALIZING: frozenset(
        {LifecycleState.STARTING, LifecycleState.FAILED},
    ),
    LifecycleState.STARTING: frozenset(
        {LifecycleState.RUNNING, LifecycleState.FAILED},
    ),
    LifecycleState.RUNNING: frozenset({LifecycleState.STOPPING}),
    LifecycleState.STOPPING: frozenset(
        {LifecycleState.STOPPED, LifecycleState.FAILED},
    ),
    LifecycleState.STOPPED: frozenset(),
    LifecycleState.FAILED: frozenset(),
}


class LifecycleManager:
    """Hold the lifecycle state and allow only the legal transitions."""

    def __init__(self) -> None:
        """Start in ``Created``."""
        self._state = LifecycleState.CREATED

    @property
    def state(self) -> LifecycleState:
        """Return the current lifecycle state."""
        return self._state

    def transition_to(self, target: LifecycleState) -> None:
        """Move to ``target`` if the transition is legal (L-1).

        Raises:
            RuntimeLifecycleError: If the transition is not legal (L-2).
        """
        if target not in _LEGAL_TRANSITIONS[self._state]:
            raise RuntimeLifecycleError(
                f"Illegal lifecycle transition: {self._state} -> {target}.",
            )
        self._state = target
