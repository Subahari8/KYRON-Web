"""Local AI runtime management (AI-011; ADR-011 Addendum B Revision 0.6; specification v0.1.5).

``AIRuntime`` prepares the local Ollama server and the configured
general-conversation (``chat``) model, and reports a truthful status.

Threads (FR-RM-23; D15 addition approved as Q-3, Q-C5, Q-C7):
**one** standard-library daemon worker with **one** queue, created once in
``start()``. Jobs: PREPARE (once), HIDE, RESUME, RECHECK, KEEP (each coalesced)
and SHUTDOWN (once). The worker blocks on its queue between jobs: no timer and
no polling. It is the only caller of ``integrations.ollama``. Calls from other
threads (``set_visible``, ``request_recheck``, ``report_unavailable``,
``request_keep``, ``status``) only change state under a short lock, close an
in-flight socket, or queue a job; they never wait (Q-C4: non-blocking on the Qt
main thread). ``stop()`` waits at most the 3 s cleanup limit.

Behaviour (FR-RM-01 to FR-RM-30):

* **Owned server:** if nothing listens, start ``ollama.exe serve`` (only via
  ``integrations.ollama``), wait at most 90 s of visible time for it, load the
  model with ``keep_alive: "5m"`` (at most 60 s), confirm it in ``/api/ps``, set
  ``keep_alive: -1``, then READY. At most one owned process at a time; a new
  start only to replace one KYRON ended because the window was hidden during
  preparation (O-1); never after READY (O-3).
* **External server (E1, O-2):** identification and model presence only, then
  AVAILABLE; the first chat loads the model (``"5m"``), then KEEP sets ``-1``.
  An external server is never ended.
* **Hidden window (SY-003 AC-7):** no request starts; the in-flight request's
  socket is closed; an owned server that is not READY is terminated (HIDE);
  preparation resumes when the window is shown. After READY nothing happens.
* **Exit (D-4 with the O-5 clarification):** unload the model on the server
  (owned or external), confirmed only through ``/api/ps``; end the owned tree;
  everything within 3 s.

Logs record state names and outcomes only (D16).
"""

from __future__ import annotations

import logging
import os
import queue
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from typing import Any, Protocol

from eren.ai.config import AIConfig, load_ai_config
from eren.ai.ollama_provider import (
    IDENT_ABSENT,
    IDENT_NO_ANSWER,
    IDENT_OLLAMA,
    IDENT_OTHER,
    OllamaRuntimeApi,
    RawHttpClient,
    RequestAbandoned,
    SocketSlot,
)
from integrations.ollama.server import OllamaServer, OllamaStartError, host_is_local

_LOGGER = logging.getLogger(__name__)

WORKER_NAME = "eren-ai-runtime"
AVAILABILITY_LIMIT = 90.0  # D-5: seconds of visible time per availability wait (FR-RM-07)
LOAD_LIMIT = 60.0  # per load attempt, from the model check to READY (FR-RM-09)
REQUEST_LIMIT = 2.0  # per request, capped at the time left (FR-RM-07)
CLEANUP_LIMIT = 3.0  # stop step (e) (FR-RM-15)
TERMINATE_LIMIT = 2.0  # owned tree after TerminateJobObject (FR-RM-28)
WAIT_STEP = 1.0  # pause between identification attempts after a start
STAGED_KEEP_ALIVE = "5m"  # FR-RM-09, FR-RM-29
KEEP_LOADED = -1  # D-3


class RuntimeState(str, Enum):
    NOT_STARTED = "not_started"
    CHECKING = "checking"
    STARTING = "starting"
    LOADING = "loading"
    DEFERRED = "deferred"
    AVAILABLE = "available"
    READY = "ready"
    NOT_INSTALLED = "not_installed"
    FAILED_HOST = "failed_host"
    PORT_TAKEN = "port_taken"
    FAILED_START = "failed_start"
    NOT_RESPONDING = "not_responding"
    MODEL_MISSING = "model_missing"
    FAILED_LOAD = "failed_load"
    LOAD_TIMEOUT = "load_timeout"
    STOPPED_RUNNING = "stopped_running"
    STOPPED = "stopped"


PREPARING = frozenset({RuntimeState.NOT_STARTED, RuntimeState.CHECKING, RuntimeState.STARTING,
                       RuntimeState.LOADING, RuntimeState.DEFERRED})
FAILURES = frozenset({RuntimeState.NOT_INSTALLED, RuntimeState.FAILED_HOST, RuntimeState.PORT_TAKEN,
                      RuntimeState.FAILED_START, RuntimeState.NOT_RESPONDING, RuntimeState.MODEL_MISSING,
                      RuntimeState.FAILED_LOAD, RuntimeState.LOAD_TIMEOUT, RuntimeState.STOPPED_RUNNING})

STILL_STARTING = "EREN's AI is still starting. Please try again in a moment."
_TEXTS = {  # approved by the Owner (O-4); <model> is the configured chat model (FR-RM-11)
    RuntimeState.CHECKING: "EREN's AI: checking for Ollama…",
    RuntimeState.STARTING: "EREN's AI: starting Ollama…",
    RuntimeState.LOADING: "EREN's AI: loading {model}…",
    RuntimeState.NOT_INSTALLED: "EREN's AI is not available: Ollama was not found in its default location.",
    RuntimeState.FAILED_HOST: ("EREN's AI did not start Ollama, because Ollama is set to accept connections "
                               "from other computers."),
    RuntimeState.PORT_TAKEN: "EREN's AI is not available: another program is using Ollama's port.",
    RuntimeState.FAILED_START: "EREN's AI could not start Ollama.",
    RuntimeState.NOT_RESPONDING: "EREN's AI is not available: Ollama did not respond in time.",
    RuntimeState.MODEL_MISSING: ("EREN's AI is not available: the model {model} is not installed. "
                                 "Install it with: ollama pull {model}"),
    RuntimeState.FAILED_LOAD: "EREN's AI could not load {model}.",
    RuntimeState.LOAD_TIMEOUT: "EREN's AI could not load {model} within 60 seconds.",
    RuntimeState.STOPPED_RUNNING: "EREN's AI is not available: Ollama has stopped. KYRON does not restart it.",
}
READY_OWNED = "EREN's AI: ready ({model})"
READY_EXTERNAL = "EREN's AI: ready ({model}, using an Ollama started outside KYRON)"
AVAILABLE_EXTERNAL = "EREN's AI: ready ({model} loads with your first message, using an Ollama started outside KYRON)"

PREPARE, HIDE, RESUME, RECHECK, KEEP, SHUTDOWN = "prepare", "hide", "resume", "recheck", "keep", "shutdown"


@dataclass(frozen=True)
class RuntimeStatus:
    """An immutable status snapshot; ``text`` is the line shown in the window ("" shows nothing)."""

    state: RuntimeState
    model: str
    external: bool = False

    @property
    def text(self) -> str:
        if self.state is RuntimeState.READY:
            template = READY_EXTERNAL if self.external else READY_OWNED
        elif self.state is RuntimeState.AVAILABLE:
            template = AVAILABLE_EXTERNAL
        else:
            template = _TEXTS.get(self.state, "")
        return template.format(model=self.model)


class RuntimeObserver(Protocol):
    def on_ai_status(self, status: RuntimeStatus) -> None: ...


class _Hidden(Exception):
    """The window was hidden or KYRON is stopping: stop the current job here."""


def _default_api(config: AIConfig, slot: SocketSlot) -> OllamaRuntimeApi:
    return OllamaRuntimeApi(RawHttpClient(config.base_url, slot))


class AIRuntime:
    """Prepare and keep the local Ollama runtime; never blocks a caller beyond ``stop()``'s limit."""

    def __init__(
        self,
        *,
        config_loader: Callable[[], AIConfig] = load_ai_config,
        server_factory: Callable[[], Any] = OllamaServer,
        api_factory: Callable[[AIConfig, SocketSlot], Any] = _default_api,
        clock: Callable[[], float] = time.monotonic,
        availability_limit: float = AVAILABILITY_LIMIT,
        load_limit: float = LOAD_LIMIT,
        request_limit: float = REQUEST_LIMIT,
        cleanup_limit: float = CLEANUP_LIMIT,
        terminate_limit: float = TERMINATE_LIMIT,
        wait_step: float = WAIT_STEP,
    ) -> None:
        """Prepare the runtime; no thread starts and no I/O happens until ``start()``."""
        self._config_loader = config_loader
        self._server_factory = server_factory
        self._api_factory = api_factory
        self._clock = clock
        self._availability_limit = availability_limit
        self._load_limit = load_limit
        self._request_limit = request_limit
        self._cleanup_limit = cleanup_limit
        self._terminate_limit = terminate_limit
        self._wait_step = wait_step
        self._slot = SocketSlot()
        self._lock = threading.Lock()
        self._queue: queue.Queue[tuple[str, float]] = queue.Queue()
        self._pending: set[str] = set()
        self._interrupt = threading.Event()  # set while hidden or stopping: cuts the pauses short
        self._observers: list[RuntimeObserver] = []
        self._thread: threading.Thread | None = None
        self._stopping = False
        self._visible = True
        self._status = RuntimeStatus(RuntimeState.NOT_STARTED, "")
        self._server: Any = None
        self._owned = False
        self._ever_ready = False
        self._keep_pending = False
        self._wait_remaining = availability_limit
        self._config: AIConfig | None = None
        self._api: Any = None

    # -- calls from other threads: all return at once ----------------------------------------------

    def add_observer(self, observer: RuntimeObserver) -> None:
        with self._lock:
            if observer not in self._observers:
                self._observers.append(observer)

    def status(self) -> RuntimeStatus:
        with self._lock:
            return self._status

    def start(self) -> None:
        """Create the one worker and queue PREPARE; a second call does nothing (FR-RM-23)."""
        with self._lock:
            if self._thread is not None or self._stopping:
                return
            self._thread = threading.Thread(target=self._run, name=WORKER_NAME, daemon=True)
            self._queue.put((PREPARE, 0.0))
        self._thread.start()

    def set_visible(self, visible: bool) -> None:
        """Record the window's visibility (FR-RM-27). Non-blocking: closes a socket and queues a job at most."""
        with self._lock:
            if self._visible == visible:
                return
            self._visible = visible
            if self._thread is None or self._stopping:
                return
            state = self._status.state
            if visible:
                self._interrupt.clear()
                self._slot.open()
                if state is RuntimeState.DEFERRED or self._keep_pending or state in (
                        RuntimeState.CHECKING, RuntimeState.STARTING, RuntimeState.LOADING):
                    self._enqueue(RESUME)
                return
            self._interrupt.set()
            if state is not RuntimeState.READY and state is not RuntimeState.STOPPED:
                self._enqueue(HIDE)
        if not visible:
            self._slot.close()

    def request_recheck(self) -> None:
        """A chat met a failure state (FR-RM-12, FR-RM-14): one coalesced RECHECK, visible only."""
        with self._lock:
            if self._thread is not None and not self._stopping and self._visible and self._status.state in FAILURES:
                self._enqueue(RECHECK)

    def report_unavailable(self) -> None:
        """A chat found Ollama unavailable after READY or AVAILABLE (FR-RM-14)."""
        with self._lock:
            if self._stopping or self._status.state not in (RuntimeState.READY, RuntimeState.AVAILABLE):
                return
            self._status = RuntimeStatus(RuntimeState.STOPPED_RUNNING, self._status.model, self._status.external)
            status = self._status
            if self._visible:
                self._enqueue(RECHECK)
        self._log_and_notify(status)

    def request_keep(self) -> None:
        """The first chat loaded the model on an external server (FR-RM-29): set ``-1`` while visible."""
        with self._lock:
            if self._stopping or self._status.state is not RuntimeState.AVAILABLE:
                return
            self._keep_pending = True
            if self._visible:
                self._enqueue(KEEP)

    def stop(self) -> None:
        """Stop step (e): at most ``cleanup_limit`` seconds in all; never raises (FR-RM-15, FR-RM-16)."""
        deadline = self._clock() + self._cleanup_limit
        with self._lock:
            if self._stopping:
                return
            self._stopping = True
            self._pending.clear()
            thread = self._thread
            if thread is not None:
                self._queue.put((SHUTDOWN, deadline))
        self._interrupt.set()
        self._slot.close()
        if thread is None:
            self._set(RuntimeState.STOPPED)
            return
        thread.join(max(deadline - self._clock(), 0.0))
        if thread.is_alive():
            _LOGGER.warning("AI runtime worker did not stop within %.1f s; left as a daemon thread.",
                            self._cleanup_limit)

    # -- worker --------------------------------------------------------------------------------------

    def _enqueue(self, job: str) -> None:  # caller holds the lock
        if job not in self._pending:
            self._pending.add(job)
            self._queue.put((job, 0.0))

    def _run(self) -> None:
        while True:
            job, deadline = self._queue.get()
            with self._lock:
                self._pending.discard(job)
                stopping = self._stopping
            if stopping and job != SHUTDOWN:
                continue
            try:
                if job == SHUTDOWN:
                    self._job_shutdown(deadline)
                else:
                    getattr(self, "_job_" + job)()
            except Exception as error:  # noqa: BLE001 - a runtime failure never stops the worker or EREN
                _LOGGER.error("AI runtime job %s failed: %s.", job, type(error).__name__)
                if job != SHUTDOWN and self.status().state in PREPARING:
                    self._set(RuntimeState.FAILED_START)
            if job == SHUTDOWN:
                return

    def _job_prepare(self) -> None:
        config = self._config_loader()
        self._config = config
        self._api = self._api_factory(config, self._slot)
        self._wait_remaining = self._availability_limit
        self._run_preparation()

    def _job_resume(self) -> None:
        if not self._is_visible():
            return
        state = self.status().state
        if state in (RuntimeState.DEFERRED, RuntimeState.CHECKING, RuntimeState.STARTING, RuntimeState.LOADING):
            self._run_preparation()
        with self._lock:
            keep = self._keep_pending
        if keep and self.status().state is RuntimeState.AVAILABLE:
            self._job_keep()

    def _job_hide(self) -> None:
        """Hidden before READY: end KYRON's own server (FR-RM-28; Q-C5). External servers are left alone.

        Runs even if the window was shown again meanwhile: the termination belongs to the hide. Jobs run in
        order, so the RESUME queued by that show follows and starts the one replacement (O-1).
        """
        if self._is_stopping():
            return
        state = self.status().state
        if state is RuntimeState.READY or state is RuntimeState.STOPPED:
            return
        terminated = self._server is not None
        if terminated:
            self._server.terminate(self._terminate_limit)
            self._server = None
            self._owned = False
            self._wait_remaining = self._availability_limit  # a replacement start gets its own wait (O-1)
            _LOGGER.info("AI runtime: owned Ollama ended because the window was hidden before READY.")
        if state in PREPARING or terminated:
            self._set(RuntimeState.DEFERRED, keep_model=True)

    def _job_recheck(self) -> None:
        """Detection and loading only; never starts Ollama (FR-RM-14; O-3)."""
        if not self._is_visible() or self._api is None:
            return
        if self._server is not None and not self._server.alive():
            self._server.terminate(self._terminate_limit)
            self._server, self._owned = None, False
        previous = self.status().state
        try:
            ident = self._api.identify(self._request_limit)
            if ident == IDENT_OLLAMA:
                self._owned = self._server is not None and self._server.alive()
                self._after_available()
            elif ident == IDENT_OTHER:
                self._set(RuntimeState.PORT_TAKEN)
            elif previous in (RuntimeState.STOPPED_RUNNING, RuntimeState.READY, RuntimeState.AVAILABLE):
                self._set(RuntimeState.STOPPED_RUNNING)
        except (RequestAbandoned, _Hidden):
            return
        except (TimeoutError, OSError, ValueError):
            if previous in (RuntimeState.READY, RuntimeState.AVAILABLE):
                self._set(RuntimeState.STOPPED_RUNNING)

    def _job_keep(self) -> None:
        """External server: after the first chat's load, keep the model loaded (FR-RM-29)."""
        if not self._is_visible() or self._api is None or self.status().state is not RuntimeState.AVAILABLE:
            return
        model = self.status().model
        try:
            if self._api.loaded(model, self._request_limit) and self._api.set_keep_alive(
                    model, KEEP_LOADED, self._request_limit):
                with self._lock:
                    self._keep_pending = False
                self._ever_ready = True
                self._set(RuntimeState.READY, external=True)
        except (RequestAbandoned, TimeoutError, OSError, ValueError):
            return

    def _job_shutdown(self, deadline: float) -> None:
        """Unload (owned or external, D-4), confirmed only through ``/api/ps``; then end the owned tree."""
        model = self.status().model or (self._config.model_for("chat") if self._config else "")
        api = self._api
        self._slot.open()  # stop() closed the in-flight request; the exit requests are this job's own
        try:
            if api is not None and model and self._left(deadline) > 0:
                if api.identify(self._limit(deadline)) == IDENT_OLLAMA and self._left(deadline) > 0:
                    accepted = api.unload(model, self._limit(deadline))
                    confirmed = accepted and self._left(deadline) > 0 and not api.loaded(model, self._limit(deadline))
                    _LOGGER.info("AI runtime: model unload %s.", "confirmed" if confirmed else "not confirmed")
                else:
                    _LOGGER.info("AI runtime: model unload not confirmed (no Ollama answered in time).")
        except (RequestAbandoned, TimeoutError, OSError, ValueError) as error:
            _LOGGER.info("AI runtime: model unload not confirmed (%s).", type(error).__name__)
        finally:
            if self._server is not None:
                self._server.terminate(max(min(self._terminate_limit, self._left(deadline)), 0.1))
                self._server, self._owned = None, False
            self._set(RuntimeState.STOPPED, keep_model=True)

    # -- preparation steps -------------------------------------------------------------------------------

    def _run_preparation(self) -> None:
        if self._api is None:
            return
        try:
            self._prepare_steps()
        except (RequestAbandoned, _Hidden):
            if not self._is_stopping():
                self._set(RuntimeState.DEFERRED, keep_model=True)
                _LOGGER.info("AI runtime: preparation deferred while the window is hidden.")

    def _prepare_steps(self) -> None:
        self._check_visible()
        self._set(RuntimeState.CHECKING)
        ident = self._api.identify(min(self._request_limit, max(self._wait_remaining, 0.001)))
        if ident == IDENT_OTHER:
            self._set(RuntimeState.PORT_TAKEN)
            return
        if ident == IDENT_OLLAMA:
            self._adopt_identified()
            self._after_available()
            return
        if ident == IDENT_ABSENT and (self._server is None or not self._server.alive()):
            if not self._start_owned():
                return
        self._wait_for_server()

    def _start_owned(self) -> bool:
        """Start the owned server (FR-RM-04, FR-RM-05); False when a failure state was set."""
        if self._ever_ready:  # never after READY (O-1, O-3)
            self._set(RuntimeState.STOPPED_RUNNING)
            return False
        server = self._server_factory()
        if not server.installed():
            self._set(RuntimeState.NOT_INSTALLED)
            return False
        if not host_is_local(os.environ.get("OLLAMA_HOST")):
            self._set(RuntimeState.FAILED_HOST)
            return False
        self._check_visible()
        self._set(RuntimeState.STARTING)
        try:
            server.start()
        except OllamaStartError as error:
            reason = str(error)
            self._set(RuntimeState.NOT_INSTALLED if reason == "NotInstalled" else
                      RuntimeState.FAILED_HOST if reason == "HostNotLocal" else RuntimeState.FAILED_START)
            return False
        self._server = server
        self._wait_remaining = self._availability_limit
        return True

    def _wait_for_server(self) -> None:
        """Up to 90 s of visible time for the first identification (FR-RM-07, D-5)."""
        if self._status.state is not RuntimeState.STARTING:
            self._set(RuntimeState.STARTING)
        while True:
            self._check_visible()
            if self._wait_remaining <= 0:
                owned = self._server is not None
                if owned:
                    self._server.terminate(self._terminate_limit)
                    self._server, self._owned = None, False
                self._set(RuntimeState.FAILED_START if owned else RuntimeState.NOT_RESPONDING)
                return
            if self._server is not None and not self._server.alive():
                self._server.terminate(self._terminate_limit)
                self._server, self._owned = None, False
                self._set(RuntimeState.FAILED_START)
                return
            began = self._clock()
            ident = self._api.identify(min(self._request_limit, self._wait_remaining))
            self._wait_remaining -= self._clock() - began
            if ident == IDENT_OLLAMA:
                self._adopt_identified()
                self._after_available()
                return
            if ident == IDENT_OTHER:
                if self._server is not None:
                    self._server.terminate(self._terminate_limit)
                    self._server, self._owned = None, False
                self._set(RuntimeState.PORT_TAKEN)
                return
            began = self._clock()
            self._interrupt.wait(min(self._wait_step, max(self._wait_remaining, 0.0)))
            if self._is_visible():
                self._wait_remaining -= self._clock() - began  # hidden time is not counted

    def _adopt_identified(self) -> None:
        """FR-RM-06: owned only if our process is still running when the server first identifies."""
        if self._server is not None and self._server.alive():
            self._owned = True
            return
        if self._server is not None:
            self._server.terminate(self._terminate_limit)
            self._server = None
        self._owned = False

    def _after_available(self) -> None:
        """Model check, then: owned → load and confirm → READY; external → AVAILABLE (E1).

        A request that fails or runs out of time after identification ends this attempt as LOAD_TIMEOUT
        (loading limit reached) or FAILED_LOAD; it is never a start failure.
        """
        config = self._config
        model = config.model_for("chat") if config is not None else ""
        deadline = self._clock() + self._load_limit
        try:
            self._model_steps(model, deadline)
        except (TimeoutError, OSError, ValueError):
            self._set(RuntimeState.LOAD_TIMEOUT if self._left(deadline) <= 0 else RuntimeState.FAILED_LOAD,
                      model=model, external=not self._owned)

    def _model_steps(self, model: str, deadline: float) -> None:
        self._check_visible()
        if not self._api.has_model(model, self._limit(deadline)):
            self._set(RuntimeState.MODEL_MISSING, model=model, external=not self._owned)
            return
        if not self._owned:
            self._set(RuntimeState.AVAILABLE, model=model, external=True)
            return
        self._set(RuntimeState.LOADING, model=model)
        self._check_visible()
        try:
            loaded = self._api.load(model, STAGED_KEEP_ALIVE, self._limit(deadline, cap=False))
        except TimeoutError:
            self._set(RuntimeState.LOAD_TIMEOUT, model=model)
            return
        self._check_visible()
        if not loaded or self._left(deadline) <= 0:
            self._set(RuntimeState.LOAD_TIMEOUT if self._left(deadline) <= 0 else RuntimeState.FAILED_LOAD, model=model)
            return
        if not self._api.loaded(model, self._limit(deadline)):
            self._set(RuntimeState.FAILED_LOAD, model=model)
            return
        if not self._api.set_keep_alive(model, KEEP_LOADED, self._limit(deadline)):
            self._set(RuntimeState.FAILED_LOAD, model=model)
            return
        self._become_ready_if_visible(model)

    def _become_ready_if_visible(self, model: str) -> None:
        """Move to READY only if the window is still shown, decided under the lock ``set_visible`` uses.

        A hide and the move to READY are therefore ordered (FR-RM-28, AC-7): either READY comes first, and the
        hide is a hide after READY (nothing is ended, D-3), or the hide comes first, and this raises ``_Hidden``
        so preparation is deferred and the HIDE job that ``set_visible`` queued ends the owned server.
        """
        with self._lock:
            if not self._visible or self._stopping:
                ready = None
            else:
                self._ever_ready = True
                ready = RuntimeStatus(RuntimeState.READY, model, False)
                changed = ready != self._status
                self._status = ready
        if ready is None:
            raise _Hidden()
        if changed:
            self._log_and_notify(ready)

    # -- helpers -------------------------------------------------------------------------------------

    def _left(self, deadline: float) -> float:
        return deadline - self._clock()

    def _limit(self, deadline: float, *, cap: bool = True) -> float:
        left = max(self._left(deadline), 0.001)
        return min(self._request_limit, left) if cap else left

    def _is_visible(self) -> bool:
        with self._lock:
            return self._visible and not self._stopping

    def _is_stopping(self) -> bool:
        with self._lock:
            return self._stopping

    def _check_visible(self) -> None:
        if not self._is_visible():
            raise _Hidden()

    def _set(self, state: RuntimeState, *, model: str | None = None, external: bool | None = None,
             keep_model: bool = False) -> None:
        with self._lock:
            current = self._status
            name = model if model is not None else (current.model or (
                self._config.model_for("chat") if self._config is not None else ""))
            if keep_model and model is None:
                name = current.model or name
            ext = external if external is not None else (False if state in PREPARING else current.external)
            status = RuntimeStatus(state, name, ext)
            changed = status != current
            self._status = status
        if changed:
            self._log_and_notify(status)

    def _log_and_notify(self, status: RuntimeStatus) -> None:
        _LOGGER.info("AI runtime: %s%s.", status.state.value, " (external)" if status.external else "")
        with self._lock:
            observers = tuple(self._observers)
        for observer in observers:
            try:
                observer.on_ai_status(status)
            except Exception:  # noqa: BLE001 - listener errors are isolated (D15 rule 3)
                _LOGGER.exception("AI runtime observer failed.")
