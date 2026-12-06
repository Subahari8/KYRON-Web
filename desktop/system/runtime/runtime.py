"""The KYRON Runtime (RT-001 FR-007 to FR-012, FR-016, FR-017, FR-022, FR-023).

Runtime drives the shared LifecycleManager, initializes its explicit member
list in order, cleans up initialized members in reverse order, handles
reported faults and reports health. It runs on its owner thread, takes no
locks, imports no Qt and never shuts down LogManager. It has no ``restart()``
and no ``version()`` (AD-OI-8).
"""

from __future__ import annotations

import logging
from collections.abc import Sequence

from desktop.system.runtime.exceptions import (
    RuntimeDependencyError,
    RuntimeLifecycleError,
    RuntimeStopError,
)
from desktop.system.runtime.health import HealthService
from desktop.system.runtime.interfaces import RuntimeMember
from desktop.system.runtime.lifecycle import LifecycleManager, LifecycleState
from desktop.system.runtime.models import HealthReport, MemberStatus, RuntimeStateSnapshot

_LOGGER = logging.getLogger(__name__)

_NO_OP_STOP_STATES = frozenset(
    {
        LifecycleState.CREATED,
        LifecycleState.STOPPING,
        LifecycleState.STOPPED,
        LifecycleState.FAILED,
    },
)
_STARTUP_STATES = frozenset(
    {
        LifecycleState.CREATED,
        LifecycleState.INITIALIZING,
        LifecycleState.STARTING,
    },
)


class Runtime:
    """Own the lifecycle of an explicit, ordered list of Runtime members."""

    def __init__(
        self,
        lifecycle: LifecycleManager,
        members: Sequence[RuntimeMember],
    ) -> None:
        """Create a Runtime in ``Created``.

        Args:
            lifecycle: The shared LifecycleManager, which Runtime alone drives.
            members: The ordered member list; empty is valid. It is never
                derived from the service container.

        Raises:
            RuntimeDependencyError: If the same member object appears twice
                (NA-11). Equal but distinct objects are accepted.
        """
        member_tuple = tuple(members)
        if len({id(member) for member in member_tuple}) != len(member_tuple):
            raise RuntimeDependencyError(
                "The same member object appears more than once in the member list.",
            )
        self._lifecycle = lifecycle
        self._members = member_tuple
        self._health = HealthService(member_tuple)
        self._primary_fault: BaseException | None = None
        self._secondary_faults: list[BaseException] = []

    def start(self) -> None:
        """Run ``Created → Initializing → Starting → Running`` (FR-008, L-3).

        Raises:
            RuntimeLifecycleError: If Runtime is not in ``Created``.
            RuntimeDependencyError: If a precondition rechecked in
                ``Initializing`` no longer holds; Runtime ends ``Failed``.
            Exception: The original exception of a member whose
                ``initialize()`` failed, re-raised as the same object with
                the cleanup failures attached as ``cleanup_errors`` (NA-4);
                Runtime ends ``Failed``.
        """
        if self._lifecycle.state is not LifecycleState.CREATED:
            raise RuntimeLifecycleError(
                f"start() is allowed only in Created; state is {self._lifecycle.state}.",
            )
        self._lifecycle.transition_to(LifecycleState.INITIALIZING)
        try:
            self._recheck_members()
        except RuntimeDependencyError as error:
            error.cleanup_errors = ()  # type: ignore[attr-defined]
            self._lifecycle.transition_to(LifecycleState.FAILED)
            raise

        self._lifecycle.transition_to(LifecycleState.STARTING)
        for index, member in enumerate(self._members):
            try:
                member.initialize()
            except Exception as error:
                self._health.mark(index, MemberStatus.INIT_FAILED)
                error.cleanup_errors = tuple(  # type: ignore[attr-defined]
                    self._shut_down_initialized_members(),
                )
                self._lifecycle.transition_to(LifecycleState.FAILED)
                raise
            self._health.mark(index, MemberStatus.INITIALIZED)
        self._lifecycle.transition_to(LifecycleState.RUNNING)

    def stop(self) -> None:
        """Stop Runtime according to its state (FR-010, FR-011, NA-1, E-3).

        ``Created``, ``Stopping``, ``Stopped`` and ``Failed``: no-op.
        ``Running``: shut down initialized members once each in reverse
        order, continuing after failures; end ``Stopped`` if all succeeded,
        otherwise end ``Failed`` and raise one ``RuntimeStopError``.

        Raises:
            RuntimeLifecycleError: In ``Initializing`` or ``Starting``.
            RuntimeStopError: If any member shutdown failed.
        """
        state = self._lifecycle.state
        if state in _NO_OP_STOP_STATES:
            return
        if state is not LifecycleState.RUNNING:
            raise RuntimeLifecycleError(f"stop() is not allowed in {state}.")

        self._lifecycle.transition_to(LifecycleState.STOPPING)
        failures = self._shut_down_initialized_members()
        if failures:
            self._lifecycle.transition_to(LifecycleState.FAILED)
            raise RuntimeStopError(failures)
        self._lifecycle.transition_to(LifecycleState.STOPPED)

    def report_fault(self, error: Exception) -> None:
        """Receive an operational fault (FR-016, NA-2, B2).

        While ``Running``: stop accepting work at once, shut down initialized
        members in reverse order, keep ``error`` primary with any cleanup
        failures attached as ``cleanup_errors``, log the fault and its cleanup
        failures, and end ``Failed``. Cleanup failures never make this call
        raise. In ``Stopping``, ``Stopped`` and ``Failed`` the fault is
        recorded as a secondary error and logged, with no new cleanup.

        Raises:
            RuntimeLifecycleError: In ``Created``, ``Initializing`` or
                ``Starting``.
        """
        state = self._lifecycle.state
        if state in _STARTUP_STATES:
            raise RuntimeLifecycleError(f"report_fault() is not allowed in {state}.")
        if state is not LifecycleState.RUNNING:
            self._secondary_faults.append(error)
            _LOGGER.warning(
                "Fault reported in state %s recorded as a secondary error: %r",
                state,
                error,
            )
            return

        self._primary_fault = error
        self._lifecycle.transition_to(LifecycleState.STOPPING)
        _LOGGER.error("Runtime fault: %r", error, exc_info=error)
        failures = self._shut_down_initialized_members()
        error.cleanup_errors = tuple(failures)  # type: ignore[attr-defined]
        for failure in failures:
            _LOGGER.error(
                "Member cleanup failed after fault: %r",
                failure,
                exc_info=failure,
            )
        self._lifecycle.transition_to(LifecycleState.FAILED)

    def state(self) -> RuntimeStateSnapshot:
        """Return the lifecycle state name and ``accepting_work``."""
        state = self._lifecycle.state
        return RuntimeStateSnapshot(
            state=state.value,
            accepting_work=state is LifecycleState.RUNNING,
        )

    def health(self) -> HealthReport:
        """Return the lifecycle state, overall status and member statuses."""
        state = self._lifecycle.state
        return self._health.report(
            lifecycle_state=state.value,
            running=state is LifecycleState.RUNNING,
        )

    def _recheck_members(self) -> None:
        """Recheck the member preconditions that can change after construction."""
        for index, member in enumerate(self._members):
            for operation in ("initialize", "shutdown"):
                if not callable(getattr(member, operation, None)):
                    raise RuntimeDependencyError(
                        f"Member {index} ({type(member).__name__}) has no "
                        f"callable {operation}().",
                    )

    def _shut_down_initialized_members(self) -> list[BaseException]:
        """Shut down initialized members once each, in reverse order."""
        failures: list[BaseException] = []
        for index in reversed(range(len(self._members))):
            if self._health.status_of(index) is not MemberStatus.INITIALIZED:
                continue
            try:
                self._members[index].shutdown()
            except Exception as failure:
                self._health.mark(index, MemberStatus.STOP_FAILED)
                failures.append(failure)
            else:
                self._health.mark(index, MemberStatus.STOPPED)
        return failures
