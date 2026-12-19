"""The one KYRON Mission Manager (ADR-011 D10, D15).

Reworked from KYRON ``services/application/mission_service.py`` and
``services/execution/mission_executor.py`` (``7485b60``): the same lifecycle
and one-active-mission rule, now with a plan of actions run in sequence on
one standard-library mission worker thread.

Rules implemented:

* ``submit`` creates and queues a mission and returns its id immediately;
  missions run one at a time, in order.
* Pause, resume and cancel are requests. They take effect only **between**
  actions; a running action always finishes or returns.
* An action whose engine has no executor fails the mission with a clear
  message. In M4 the production registry is empty (Owner decision D-4).
* ``stop`` (EREN's shutdown step c) cancels queued missions, asks the active
  mission to cancel, starts no new action, and waits at most ``stop_timeout``.
  If an action is still running then, the mission is recorded **failed
  (interrupted)**, "outcome unknown", never completed; shutdown continues.
* Every change is persisted (``MissionStore``) from the mission worker.
  Unfinished missions found at ``start`` are recorded failed (interrupted);
  nothing is resumed.
* Observers get immutable ``MissionsView`` snapshots on the thread that made
  the change; their errors are logged and isolated.

Nothing here kills a process or calls an application. Logs carry mission ids
and outcomes only.
"""

from __future__ import annotations

import logging
import threading
import uuid
from collections import deque
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime, timezone
from typing import Protocol

from eren.execution.history import HistoryLoadStatus, MissionStore, MissionStoreError
from eren.execution.models import (
    INTERRUPTED_NOTE,
    ActionRecord,
    ActionStatus,
    MissionSnapshot,
    MissionStatus,
    MissionsView,
)
from eren.execution.registry import (
    ActionOutcome,
    ActionResult,
    ExecutorRegistry,
    PartialChanges,
    no_executor_message,
    outcome_unknown,
)
from eren.planning.plan import Plan

_LOGGER = logging.getLogger(__name__)

DEFAULT_STOP_TIMEOUT = 5.0  # Owner decision D-5 (B-7 default not yet fixed)
VISIBLE_HISTORY = 5
WORKER_NAME = "eren-mission-worker"

CANCELLED_BY_USER = "Cancelled by the user."
CANCELLED_BEFORE_START = "Cancelled before it started."
CANCELLED_AT_SHUTDOWN = "Cancelled because KYRON was closing."
NOT_STARTED_AT_SHUTDOWN = "KYRON closed before this mission started."
CRASH_NOTE = "KYRON closed before this mission finished"


class MissionUnavailableError(RuntimeError):
    """The Mission Manager is not running, so no mission was created."""


class MissionObserver(Protocol):
    """Receives mission snapshots. Must return quickly and not call back in."""

    def on_missions(self, view: MissionsView) -> None: ...


def executor_error_message(engine: str, error: BaseException) -> str:
    """Return the text for an exception escaping an executor (r9 R-8: outcome unknown, never FAILED)."""
    return (f"The {engine} executor stopped unexpectedly ({type(error).__name__}). The outcome is unknown: "
            f"some changes may remain in {engine}. Please check it.")


def contract_violation_message(engine: str) -> str:
    """Return the text for a result whose outcome/partial pair is not allowed (r9 §4.8 B-11)."""
    return f"The {engine} executor reported an invalid result. The outcome is unknown: please check {engine}."


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _with_action(mission: MissionSnapshot, index: int, record: ActionRecord) -> MissionSnapshot:
    actions = list(mission.actions)
    actions[index] = record
    return replace(mission, actions=tuple(actions))


def interrupt(mission: MissionSnapshot, when: datetime, note: str) -> MissionSnapshot:
    """Return ``mission`` recorded failed (interrupted); a running action becomes failed, outcome unknown."""
    actions = tuple(
        replace(r, status=ActionStatus.FAILED, message=INTERRUPTED_NOTE, outcome=ActionOutcome.OUTCOME_UNKNOWN.value,
                partial=PartialChanges.UNKNOWN.value)
        if r.status is ActionStatus.RUNNING else r
        for r in mission.actions
    )
    return replace(
        mission,
        status=MissionStatus.FAILED,
        actions=actions,
        finished_at=when,
        failure=f"{note}; {INTERRUPTED_NOTE}.",
        interrupted=True,
    )


class MissionManager:
    """Queue and run missions sequentially on one worker thread."""

    def __init__(
        self,
        registry: ExecutorRegistry,
        store: MissionStore,
        *,
        stop_timeout: float = DEFAULT_STOP_TIMEOUT,
        clock: Callable[[], datetime] = _utc_now,
        id_factory: Callable[[], str] = lambda: uuid.uuid4().hex,
    ) -> None:
        """Prepare the manager; nothing is read and no thread starts until ``start``.

        Raises:
            ValueError: If ``stop_timeout`` is not positive.
        """
        if stop_timeout <= 0:
            raise ValueError("stop_timeout must be positive.")
        self._registry = registry
        self._store = store
        self._stop_timeout = stop_timeout
        self._clock = clock
        self._new_id = id_factory
        self._lock = threading.Lock()
        self._wake = threading.Condition(self._lock)
        self._store_lock = threading.Lock()
        self._missions: dict[str, MissionSnapshot] = {}
        self._queue: deque[str] = deque()
        self._active: str | None = None
        self._history: list[MissionSnapshot] = []
        self._history_load_status: HistoryLoadStatus | None = None
        self._pause: set[str] = set()
        self._cancel: set[str] = set()
        self._dirty = False
        self._state = "not_started"
        self._abandoned = False
        self._observers: list[MissionObserver] = []
        self._thread: threading.Thread | None = None

    # -- calls from any thread; none of them waits for an action or touches the file --

    def add_observer(self, observer: MissionObserver) -> None:
        """Register ``observer`` for mission updates."""
        with self._lock:
            if observer not in self._observers:
                self._observers.append(observer)

    def remove_observer(self, observer: MissionObserver) -> None:
        """Unregister ``observer``; unknown observers are ignored."""
        with self._lock:
            if observer in self._observers:
                self._observers.remove(observer)

    def view(self, history: int = VISIBLE_HISTORY) -> MissionsView:
        """Return the active mission, the queue and the ``history`` newest finished missions."""
        with self._lock:
            return self._view_locked(history)

    @property
    def history_load_status(self) -> HistoryLoadStatus | None:
        """How ``start`` found the mission file; ``None`` before it, unchanged after it (SY-004 DS-15)."""
        with self._lock:
            return self._history_load_status

    def submit(self, plan: Plan) -> str:
        """Create a mission for ``plan``, queue it, and return its id.

        Raises:
            MissionUnavailableError: If the manager is not running.
            ValueError: If ``plan`` has no actions.
        """
        actions = plan.actions()
        if not actions:
            raise ValueError("A mission needs at least one action.")
        with self._lock:
            if self._state != "running":
                raise MissionUnavailableError("The Mission Manager is not running.")
            mission_id = self._new_id()
            self._missions[mission_id] = MissionSnapshot(
                id=mission_id,
                title=plan.goal,
                status=MissionStatus.QUEUED,
                created_at=self._clock(),
                actions=tuple(ActionRecord(action) for action in actions),
            )
            self._queue.append(mission_id)
            self._dirty = True
            self._wake.notify_all()
        # Persist now, on the caller's thread (the facade's request worker in production),
        # so a queued mission is on disk even while the mission worker is blocked in an action.
        self._commit()
        _LOGGER.info("Mission %s queued.", mission_id)
        return mission_id

    def pause(self, mission_id: str) -> bool:
        """Request a pause of the active mission at its next checkpoint."""
        with self._lock:
            if mission_id != self._active or mission_id in self._cancel:
                return False
            self._pause.add(mission_id)
            self._wake.notify_all()
            return True

    def resume(self, mission_id: str) -> bool:
        """Withdraw a pause request or resume a paused mission."""
        with self._lock:
            if mission_id not in self._pause:
                return False
            self._pause.discard(mission_id)
            self._wake.notify_all()
            return True

    def cancel(self, mission_id: str) -> bool:
        """Cancel a queued mission now, or the active one at its next checkpoint."""
        with self._lock:
            queued = mission_id in self._queue
            if queued:
                self._queue.remove(mission_id)
                self._finish_locked(mission_id, MissionStatus.CANCELLED, CANCELLED_BEFORE_START)
                self._wake.notify_all()
            elif mission_id == self._active:
                self._cancel.add(mission_id)
                self._pause.discard(mission_id)
                self._wake.notify_all()
                return True
            else:
                return False
        # M6 (Owner decision OD-6, former H-8): persist the cancellation now, as submit() does,
        # so it is on disk even while the mission worker is blocked in an action. One small
        # atomic write of the mission file; the store lock serialises it with the worker.
        self._commit()  # also notifies observers
        return True

    # -- lifecycle ----------------------------------------------------------------

    def start(self) -> None:
        """Record unfinished missions from the last run as interrupted, then start the worker.

        Raises:
            RuntimeError: If the manager was already started or stopped.
        """
        with self._lock:
            if self._state != "not_started":
                raise RuntimeError(f"Mission Manager cannot start from state {self._state}.")
        stored = self._store.load()
        now = self._clock()
        recovered = [interrupt(m, now, CRASH_NOTE) for m in stored.unfinished]
        with self._lock:
            self._history = recovered + list(stored.history)
            self._history_load_status = stored.status
            self._dirty = bool(recovered)
            self._state = "running"
            self._thread = threading.Thread(target=self._run, name=WORKER_NAME, daemon=True)
        if recovered:
            _LOGGER.warning("%d unfinished mission(s) from the last run recorded as interrupted.", len(recovered))
        self._commit()
        self._thread.start()

    def stop(self) -> None:
        """Apply the D10 shutdown rule within ``stop_timeout``; never raises."""
        try:
            with self._lock:
                if self._state in ("stopping", "stopped"):
                    return
                started = self._state == "running"
                self._state = "stopping"
                while self._queue:
                    self._finish_locked(self._queue.popleft(), MissionStatus.CANCELLED, NOT_STARTED_AT_SHUTDOWN)
                if self._active is not None:
                    self._cancel.add(self._active)
                    self._pause.discard(self._active)
                self._wake.notify_all()
            if started and self._thread is not None:
                self._thread.join(self._stop_timeout)
                if self._thread.is_alive():
                    self._abandon()
            with self._lock:
                self._state = "stopped"
            self._commit()
            self._registry.shutdown_all()  # r9 R-11: after the Mission Manager has stopped; never raises
            _LOGGER.info("Mission Manager stopped.")
        except Exception:  # noqa: BLE001 - shutdown records failures, never raises (SM-6)
            _LOGGER.exception("Mission Manager stop failed.")

    def _abandon(self) -> None:
        """Record the still-running mission failed (interrupted) and stop waiting for it."""
        with self._lock:
            self._abandoned = True
            mission_id = self._active
            if mission_id is not None:
                running = self._missions[mission_id].current_action()
                what = running.action.describe() if running is not None else "an action"
                note = (
                    f"KYRON shut down while {what} was running. Commands already sent to the "
                    "application may still run there"
                )
                snapshot = interrupt(self._missions.pop(mission_id), self._clock(), note)
                self._history.insert(0, snapshot)
                self._active = None
                self._dirty = True
        _LOGGER.warning(
            "Mission worker did not stop within %.1f s; mission %s recorded as interrupted.",
            self._stop_timeout,
            mission_id,
        )

    # -- mission worker --------------------------------------------------------------

    def _run(self) -> None:
        while True:
            with self._lock:
                while self._state == "running" and not self._queue and not self._dirty:
                    self._wake.wait()
                if self._state != "running":
                    return
                mission_id = self._queue.popleft() if self._queue else None
                if mission_id is not None:
                    self._active = mission_id
                    self._missions[mission_id] = replace(
                        self._missions[mission_id], status=MissionStatus.RUNNING, started_at=self._clock()
                    )
                    self._dirty = True
            self._commit()
            if mission_id is not None:
                self._run_mission(mission_id)

    def _run_mission(self, mission_id: str) -> None:
        count = len(self._missions[mission_id].actions)
        for index in range(count):
            if not self._checkpoint(mission_id):
                return
            with self._lock:
                mission = self._missions[mission_id]
                record = replace(mission.actions[index], status=ActionStatus.RUNNING)
                self._missions[mission_id] = _with_action(mission, index, record)
                self._dirty = True
            self._commit()
            result = self._execute(record)
            with self._lock:
                if self._abandoned or self._active != mission_id:
                    return  # stop() already recorded the interruption
                status = ActionStatus.COMPLETED if result.completed else ActionStatus.FAILED
                finished = replace(record, status=status, message=result.message, outcome=result.outcome.value,
                                   partial=result.partial.value, applied=result.applied)
                mission = _with_action(self._missions[mission_id], index, finished)
                self._missions[mission_id] = mission
                if not result.completed:
                    failure = result.message
                    if result.outcome is ActionOutcome.OUTCOME_UNKNOWN and INTERRUPTED_NOTE not in failure.lower():
                        failure = f"{failure} ({INTERRUPTED_NOTE})"
                    self._finish_locked(mission_id, MissionStatus.FAILED, failure)
                self._dirty = True
            self._commit()
            if not result.completed:
                _LOGGER.info("Mission %s failed.", mission_id)
                return
        if self._checkpoint(mission_id):
            with self._lock:
                self._finish_locked(mission_id, MissionStatus.COMPLETED, None)
            self._commit()
            _LOGGER.info("Mission %s completed.", mission_id)

    def _checkpoint(self, mission_id: str) -> bool:
        """Between actions: honour cancel, pause and shutdown. Return True to continue."""
        while True:
            with self._lock:
                if self._abandoned:
                    return False
                mission = self._missions[mission_id]
                if mission_id in self._cancel or self._state != "running":
                    reason = CANCELLED_BY_USER if self._state == "running" else CANCELLED_AT_SHUTDOWN
                    self._finish_locked(mission_id, MissionStatus.CANCELLED, reason)
                    changed, proceed = True, False
                elif mission_id in self._pause:
                    if mission.status is MissionStatus.PAUSED:
                        self._wake.wait()
                        continue
                    self._missions[mission_id] = replace(mission, status=MissionStatus.PAUSED)
                    self._dirty = True
                    changed, proceed = True, None
                elif mission.status is MissionStatus.PAUSED:
                    self._missions[mission_id] = replace(mission, status=MissionStatus.RUNNING)
                    self._dirty = True
                    changed, proceed = True, True
                else:
                    return True
            if changed:
                self._commit()
            if proceed is not None:
                return proceed

    def _execute(self, record: ActionRecord) -> ActionResult:
        engine = record.action.engine
        refusal = self._registry.refusal_for(record.action)  # r9 R-3, row B-1: before execute
        if refusal is not None:
            return refusal
        executor = self._registry.executor_for(engine)
        assert executor is not None
        try:
            result = executor.execute(record.action)
        except Exception as error:  # noqa: BLE001 - r9 R-8, row B-9: never FAILED, outcome unknown
            _LOGGER.error("Executor for %s raised %s.", engine, type(error).__name__, exc_info=error)
            return outcome_unknown(executor_error_message(engine, error))
        if not isinstance(result, ActionResult) or not result.is_allowed():  # r9 row B-11
            _LOGGER.error("Executor for %s returned a result that is not allowed.", engine)
            return outcome_unknown(contract_violation_message(engine))
        return result

    # -- shared helpers -----------------------------------------------------------------

    def _finish_locked(self, mission_id: str, status: MissionStatus, failure: str | None) -> None:
        """Move a mission to history with a terminal status (caller holds the lock)."""
        snapshot = replace(self._missions.pop(mission_id), status=status, finished_at=self._clock(), failure=failure)
        self._history.insert(0, snapshot)
        if self._active == mission_id:
            self._active = None
        self._pause.discard(mission_id)
        self._cancel.discard(mission_id)
        self._dirty = True

    def _view_locked(self, history: int) -> MissionsView:
        active = self._missions.get(self._active) if self._active is not None else None
        return MissionsView(
            active=active,
            queued=tuple(self._missions[i] for i in self._queue),
            history=tuple(self._history[:history]),
        )

    def _commit(self) -> None:
        """Persist the current state and notify observers.

        The snapshot is taken and written under one lock, so an older snapshot
        never overwrites a newer one and observers see views in order.
        Lock order: ``_store_lock`` then ``_lock``.
        """
        with self._store_lock:
            with self._lock:
                self._dirty = False
                unfinished = [m for m in self._missions.values() if not m.status.terminal]
                history = list(self._history)
                view = self._view_locked(VISIBLE_HISTORY)
            try:
                self._store.save(unfinished, history)
            except MissionStoreError:
                _LOGGER.exception("Mission records could not be saved.")
            self._notify(view)

    def _notify(self, view: MissionsView) -> None:
        with self._lock:
            observers = tuple(self._observers)
        for observer in observers:
            try:
                observer.on_missions(view)
            except Exception:  # noqa: BLE001 - listener errors are isolated (D15 rule 3)
                _LOGGER.exception("Mission observer failed.")
