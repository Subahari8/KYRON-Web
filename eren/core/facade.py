"""The EREN facade: KYRON Desktop's single entry point to EREN (ADR-011 D5, D15).

``submit`` validates the request, queues it and returns its identifier
immediately. One standard-library worker thread handles requests one at a
time, in arrival order, with the injected handler, and reports status and
results to the registered observers on that worker thread. Observer errors
are logged and isolated. ``stop`` is the one cleanup EREN gives RT-001's
ShutdownManager: it stops accepting requests, lets the current request
finish within a bound, and never raises.

Logs name the request identifier, kind and outcome only, never the text (D16).

M4: the facade classifies requests (ADR-011 D10). An understood command on a
host application (Blender, Godot, OBS, Premiere) becomes a mission with a one-action
plan, handed to the Mission Manager; the answer says a mission was created.
Every other request stays a direct request, as in M3. The facade also exposes
the mission view and pause/resume/cancel, and its ``stop`` applies D15 rule 8:
stop accepting requests, let the current one finish, then the D10 mission
shutdown rule, each within its bound.

M5: read-only file discovery. Folder changes and re-indexing are handed to
the indexing thread; a search is queued on the request worker and its result
is delivered to file observers. ``stop`` ends the indexing thread last, within
its bound. Search text is never logged.

M9 (AI-010; Owner decisions M9-D1 to M9-D6; Architecture Authority AA-2,
AA-6): a request the Brain returns as ``NOT_UNDERSTOOD`` is answered by the
local AI chat model through ``AIService``, as a direct request on the request
worker (never a mission). Every other outcome is unchanged. Recent chat
exchanges live in the in-memory Session Cache, cleared at ``stop``. A chat
still waiting when ``stop`` runs is abandoned within the stop bound and its
answer is discarded. Conversation text is never logged (D16).

M10 (MM-004; Owner decisions M10-D1 to M10-D5; Architecture Authority AA-M1,
AA-M5): before that chat fallback, a ``NOT_UNDERSTOOD`` request is checked
against the four user-memory commands; a recognized one is answered from the
per-user User Memory store as a direct request (``kind="memory"``), never a
mission and never sent to the chat model. Other requests are unchanged.

M12 (EX-004; Owner decisions M12-D1 to M12-D7; Architecture Authority AA-W1,
AA-W5): a request that is not an understood application command is checked
against the web command forms, whatever the Brain's outcome, before memory and
chat. A complete form opens a listed site or a search in the default browser as
a direct request (``kind="web"``), never a mission. Other requests are unchanged.

M14 (SY-003; Owner decisions M14-D1 to M14-D9; Architecture Authority AA-T7 to
AA-T9): ``start_briefing`` returns the fixed start-up briefing. The Brain still
processes every message first, unchanged. For the first message after a
briefing only, a message that states plans is then acknowledged and its action
is **withheld**: no mission, web, memory or AI request. The check cannot start
or change anything. "You can rest" is answered as a direct request
(``kind="rest"``) after application and web commands; the desktop hides its window.

SY-004 (Owner decisions D-1 to D-8, S-1 to S-4): the briefing is given once per local
calendar day, with the previous day's mission summary. Six fixed phrases give today's
summary as a direct request (``kind="mission_summary"``), after rest and before memory
and chat. The facade only reads the Mission Manager's view and history-load status and
hands both to ``eren.conversation.continuity``; nothing is changed or re-run.
"""

from __future__ import annotations

import itertools
import logging
import queue
import threading
from collections.abc import Callable
from datetime import datetime, timezone, tzinfo
from pathlib import Path
from typing import Protocol

from eren.ai.provider import ChatStatus
from eren.ai.runtime import AIRuntime, RuntimeObserver, RuntimeStatus
from eren.ai.service import AIService
from eren.ai.skills import CHAT
from eren.brain.brain import Brain, BrainResult
from eren.brain.knowledge import KnowledgeBase
from eren.conversation.continuity import (
    YESTERDAY_UNAVAILABLE,
    BriefingDateStore,
    is_summary_request,
    local_now,
    today_text,
    yesterday_sentence,
)
from eren.conversation.daily import PLAN_ANSWER, REST_ANSWER, briefing_text, is_plan_statement, is_rest_request
from eren.conversation.handler import Outcome, OutcomeKind, RequestHandler
from eren.core.contracts import (
    CHAT_RESULT_KIND,
    MEMORY_RESULT_KIND,
    MISSION_SUMMARY_RESULT_KIND,
    REST_RESULT_KIND,
    WEB_RESULT_KIND,
    ErenObserver,
    ErenRequest,
    ErenResult,
    ErenUnavailableError,
    FacadeState,
    FacadeStatus,
    MAX_REQUEST_LENGTH as MAX_SEARCH_LENGTH,
    InvalidRequestError,
    MissionObserver,
    MissionsView,
    ResultStatus,
)
from eren.execution.history import HISTORY_LIMIT, HistoryLoadStatus, MissionStore
from eren.execution.mission_manager import MissionManager, MissionUnavailableError
from eren.execution.models import MissionSnapshot
from eren.engines.blender import BlenderExecutor
from eren.engines.godot import GodotExecutor
from eren.engines.premiere import PremiereExecutor
from eren.engines.web import WebAnswer, WebCommands, WebStatus
from eren.engines.obs import ObsExecutor
from eren.execution.registry import ExecutorRegistry
from eren.files.folders import FolderStore, default_files_root
from eren.files.service import FileDiscovery, FileObserver
from eren.memory.commands import MemoryCommand
from eren.memory.commands import parse as parse_memory_command
from eren.memory.session import SessionCache
from eren.memory.user_memory import AnswerStatus, UserMemory
from eren.planning.plan import is_mission_request, plan_from_thought
from shared.contracts.files import IndexState, IndexStatus, SearchResult
from shared.storage.file_index import FileIndex, FileIndexError

_LOGGER = logging.getLogger(__name__)

DEFAULT_STOP_TIMEOUT = 2.0
ERROR_MESSAGE = "EREN could not handle that request. The problem has been logged."
MISSION_CREATED = "Mission created: {title}. Follow it in the Missions panel on Home."
MISSIONS_UNAVAILABLE = "Missions are not available right now, so no mission was created."
SEARCH_FAILED = "The search could not be completed. The problem has been logged."
WORKER_NAME = "eren-request-worker"
CHAT_KIND = CHAT_RESULT_KIND
_MEMORY_STATUS = {  # M10 FR-MM-07
    AnswerStatus.COMPLETED: ResultStatus.COMPLETED,
    AnswerStatus.UNSUPPORTED: ResultStatus.UNSUPPORTED,
    AnswerStatus.ERROR: ResultStatus.ERROR,
}
_WEB_STATUS = {  # M12 FR-WB-10
    WebStatus.COMPLETED: ResultStatus.COMPLETED,
    WebStatus.UNSUPPORTED: ResultStatus.UNSUPPORTED,
    WebStatus.ERROR: ResultStatus.ERROR,
}
_CHAT_STATUS = {  # FR-AI-06: refused when Ollama or the model is unavailable; an error on failure
    ChatStatus.OK: ResultStatus.COMPLETED,
    ChatStatus.UNAVAILABLE: ResultStatus.UNSUPPORTED,
    ChatStatus.MODEL_MISSING: ResultStatus.UNSUPPORTED,
    ChatStatus.TIMEOUT: ResultStatus.ERROR,
    ChatStatus.FAILED: ResultStatus.ERROR,
}

_STATUS_BY_KIND = {
    OutcomeKind.UNDERSTOOD: ResultStatus.COMPLETED,
    OutcomeKind.INCOMPLETE: ResultStatus.UNSUPPORTED,
    OutcomeKind.AMBIGUOUS: ResultStatus.UNSUPPORTED,
    OutcomeKind.NOT_UNDERSTOOD: ResultStatus.UNSUPPORTED,
    OutcomeKind.NEGATED: ResultStatus.UNSUPPORTED,
}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class _Handler(Protocol):
    def handle(self, text: str) -> Outcome: ...


class _Stop:
    """Queue sentinel that ends the worker loop."""


class _Search:
    """A file search queued on the request worker (M5)."""

    def __init__(self, search_id: int, query: str) -> None:
        self.search_id = search_id
        self.query = query


class ErenFacade:
    """Accept typed requests and answer them on one EREN worker thread."""

    def __init__(
        self,
        handler: _Handler,
        *,
        stop_timeout: float = DEFAULT_STOP_TIMEOUT,
        missions: MissionManager | None = None,
        files: FileDiscovery | None = None,
        chat: AIService | None = None,
        session: SessionCache | None = None,
        memory: UserMemory | None = None,
        web: WebCommands | None = None,
        runtime: AIRuntime | None = None,
        briefings: BriefingDateStore | None = None,
        clock: Callable[[], datetime] = _utc_now,
        local_zone: tzinfo | None = None,
    ) -> None:
        """Prepare the facade; no thread starts until ``start()``.

        Args:
            handler: Turns request text into an Outcome; injected.
            stop_timeout: Seconds ``stop()`` waits for the request worker.
            missions: The Mission Manager (M4); ``None`` keeps M3 behaviour,
                where every request is a direct request.
            files: Read-only file discovery (M5); ``None`` disables it.
            chat: The AI service (M9); ``None`` keeps the earlier answer for
                requests the Brain does not understand.
            session: The chat Session Cache (M9); created when ``chat`` is
                given and this is omitted.
            memory: The User Memory store (M10); ``None`` disables memory
                commands.
            web: Web commands (M12); ``None`` disables them.
            runtime: Local AI runtime management (AI-011); ``None`` keeps the
                AI-010 behaviour (Ollama must already be running).
            briefings: The date of the last briefing (SY-004); ``None`` gives
                a briefing whenever one is requested.
            clock: The current time, for the briefing and today's summary.
            local_zone: The zone of the user's calendar day; ``None`` uses
                Windows' current zone.

        Raises:
            ValueError: If ``stop_timeout`` is not positive.
        """
        if stop_timeout <= 0:
            raise ValueError("stop_timeout must be positive.")
        self._handler = handler
        self._missions = missions
        self._files = files
        self._chat = chat
        self._session = session if session is not None else (SessionCache() if chat is not None else None)
        self._memory = memory
        self._web = web
        self._runtime = runtime
        self._briefings = briefings
        self._clock = clock
        self._local_zone = local_zone
        self._briefed = False  # M14: the next message is the first one after a briefing
        self._search_ids = itertools.count(1)
        self._stop_timeout = stop_timeout
        self._queue: queue.Queue[tuple[int, ErenRequest] | _Search | _Stop] = queue.Queue()
        self._ids = itertools.count(1)
        self._lock = threading.Lock()
        self._observers: list[ErenObserver] = []
        self._state = FacadeState.NOT_STARTED
        self._pending = 0
        self._current: int | None = None
        self._thread: threading.Thread | None = None

    # -- desktop-facing calls: all return immediately ------------------------

    def add_observer(self, observer: ErenObserver) -> None:
        """Register ``observer`` for status and result updates."""
        with self._lock:
            if observer not in self._observers:
                self._observers.append(observer)

    def remove_observer(self, observer: ErenObserver) -> None:
        """Unregister ``observer``; unknown observers are ignored."""
        with self._lock:
            if observer in self._observers:
                self._observers.remove(observer)

    def status(self) -> FacadeStatus:
        """Return the current status snapshot."""
        with self._lock:
            return FacadeStatus(self._state, self._pending, self._current)

    def submit(self, request: ErenRequest) -> int:
        """Queue ``request`` and return its identifier without waiting.

        Raises:
            InvalidRequestError: If ``request`` is not an ``ErenRequest``.
            ErenUnavailableError: If the facade is not running.
        """
        if not isinstance(request, ErenRequest):
            raise InvalidRequestError("submit() expects an ErenRequest.")
        with self._lock:
            if self._state not in (FacadeState.IDLE, FacadeState.PROCESSING):
                raise ErenUnavailableError(f"EREN is {self._state.value.replace('_', ' ')}.")
            request_id = next(self._ids)
            self._pending += 1
            self._queue.put((request_id, request))
        _LOGGER.info("EREN request %d accepted (%s).", request_id, request.source.value)
        return request_id

    def start_briefing(self, now: datetime | None = None) -> str | None:
        """Return the start-up briefing, or ``None`` if EREN is not running or today's was given (SY-004 DS-1).

        Fixed text with the previous day's mission summary: no AI model is
        loaded or contacted. The next message is then checked once for a plan
        statement (FR-ST-15). ``now`` defaults to the clock; a naive ``now`` is
        local time.
        """
        with self._lock:
            if self._state not in (FacadeState.IDLE, FacadeState.PROCESSING):
                return None
        local = local_now(now if now is not None else self._clock(), self._local_zone)
        if self._briefings is not None and not self._briefings.due(local.date()):
            _LOGGER.info("Start-up briefing skipped (already given today).")
            return None
        sentence = self._yesterday(local)
        if self._briefings is not None:
            self._briefings.record(local.date())
        with self._lock:
            self._briefed = True
        _LOGGER.info("Start-up briefing given.")
        return briefing_text(local.hour, sentence)

    def _yesterday(self, now: datetime) -> str | None:
        """Return the briefing's sentence about yesterday; a failure makes it "unavailable", never counts."""
        try:
            history, status = self._mission_record()
            return yesterday_sentence(history, status, now, self._local_zone)
        except Exception as error:  # noqa: BLE001 - the briefing is given without the summary
            _LOGGER.error("Mission summary failed: %s.", type(error).__name__)
            return YESTERDAY_UNAVAILABLE

    def _mission_record(self) -> tuple[tuple[MissionSnapshot, ...], HistoryLoadStatus | None]:
        """Read the finished missions and how their history was loaded (SY-004 DS-6, DS-14); changes nothing."""
        if self._missions is None:
            return (), None
        return self._missions.view(history=HISTORY_LIMIT).history, self._missions.history_load_status

    # -- local AI runtime (AI-011): all return immediately -----------------------

    def set_window_visible(self, visible: bool) -> None:
        """The desktop shows or hides the window (FR-RM-27). Non-blocking (Q-C4)."""
        if self._runtime is not None:
            self._runtime.set_visible(visible)

    def ai_status(self) -> RuntimeStatus | None:
        """Return the AI runtime status snapshot, or ``None`` without runtime management."""
        return self._runtime.status() if self._runtime is not None else None

    def add_ai_observer(self, observer: RuntimeObserver) -> None:
        """Register ``observer`` for AI runtime status (called on the AI runtime worker or the request worker)."""
        if self._runtime is not None:
            self._runtime.add_observer(observer)

    # -- missions (M4): all return immediately ---------------------------------

    def add_mission_observer(self, observer: MissionObserver) -> None:
        """Register ``observer`` for mission snapshots (called on the mission worker)."""
        if self._missions is not None:
            self._missions.add_observer(observer)

    def missions(self) -> MissionsView:
        """Return the current mission view (empty without a Mission Manager)."""
        return self._missions.view() if self._missions is not None else MissionsView()

    def pause_mission(self, mission_id: str) -> bool:
        """Request a pause of the active mission between actions."""
        return self._missions is not None and self._missions.pause(mission_id)

    def resume_mission(self, mission_id: str) -> bool:
        """Resume a paused mission."""
        return self._missions is not None and self._missions.resume(mission_id)

    def cancel_mission(self, mission_id: str) -> bool:
        """Cancel a queued mission, or the active one between actions."""
        return self._missions is not None and self._missions.cancel(mission_id)

    # -- file discovery (M5): all return immediately ---------------------------

    def add_file_observer(self, observer: FileObserver) -> None:
        """Register ``observer`` for index status and search results (called on EREN threads)."""
        if self._files is not None:
            self._files.add_observer(observer)

    def file_status(self) -> IndexStatus:
        """Return the index status (``NOT_STARTED`` without file discovery)."""
        return self._files.status() if self._files is not None else IndexStatus(IndexState.NOT_STARTED)

    def add_index_folder(self, folder: str) -> bool:
        """Ask EREN to add ``folder`` to the folders to index."""
        with self._lock:  # stop() sets STOPPED first, long before the indexing thread ends
            running = self._state is not FacadeState.STOPPED
            return running and self._files is not None and self._files.add_folder(folder)

    def remove_index_folder(self, folder: str) -> bool:
        """Ask EREN to remove ``folder`` and its entries from the index."""
        with self._lock:
            running = self._state is not FacadeState.STOPPED
            return running and self._files is not None and self._files.remove_folder(folder)

    def reindex_files(self) -> bool:
        """Ask EREN to rebuild the index from the chosen folders."""
        with self._lock:
            running = self._state is not FacadeState.STOPPED
            return running and self._files is not None and self._files.reindex()

    def search_files(self, query: str) -> int:
        """Queue a search of indexed names; the result arrives on file observers.

        Raises:
            InvalidRequestError: If ``query`` is blank or too long.
            ErenUnavailableError: If EREN or file discovery is not running.
        """
        if not isinstance(query, str) or not query.strip():
            raise InvalidRequestError("Search text is empty.")
        if len(query.strip()) > MAX_SEARCH_LENGTH:
            raise InvalidRequestError("Search text is too long.")
        with self._lock:
            if self._files is None or self._state not in (FacadeState.IDLE, FacadeState.PROCESSING):
                raise ErenUnavailableError("File search is not available.")
            search_id = next(self._search_ids)
            self._queue.put(_Search(search_id, query.strip()))
        _LOGGER.info("File search %d accepted.", search_id)
        return search_id

    # -- lifecycle ------------------------------------------------------------

    def start(self) -> None:
        """Start the Mission Manager (recording missions left by a crash), then the request worker.

        Raises:
            RuntimeError: If the facade was already started or stopped.
        """
        with self._lock:
            if self._state is not FacadeState.NOT_STARTED:
                raise RuntimeError(f"EREN facade cannot start from state {self._state.value}.")
        if self._missions is not None:
            self._missions.start()  # before EREN accepts requests (D10 recovery)
        if self._files is not None:
            self._files.start()
        with self._lock:
            self._thread = threading.Thread(target=self._run, name=WORKER_NAME, daemon=True)
            self._state = FacadeState.IDLE
        self._thread.start()
        if self._runtime is not None:
            self._runtime.start()  # AI-011: its own worker; the window and briefing never wait for it
        _LOGGER.info("EREN facade started.")
        self._notify_status()

    def stop(self) -> None:
        """Stop accepting requests and end the worker within the bound; never raises."""
        with self._lock:
            if self._state is FacadeState.STOPPED:
                return
            was_started = self._thread is not None
            self._state = FacadeState.STOPPED
        if self._files is not None:
            self._files.begin_stop()  # now, not after the waits below: file work must not write results meanwhile
        try:
            if was_started and self._thread is not None:
                self._queue.put(_Stop())
                self._thread.join(self._stop_timeout)
                if self._thread.is_alive():
                    _LOGGER.warning(
                        "EREN worker did not stop within %.1f s; left as a daemon thread.",
                        self._stop_timeout,
                    )
        except Exception:  # noqa: BLE001 - shutdown records failures, never raises (SM-6)
            _LOGGER.exception("EREN facade stop failed.")
        if self._missions is not None:
            self._missions.stop()  # D15 rule 8 (c): the D10 mission shutdown rule; never raises
        if self._files is not None:
            self._files.stop()  # D15 rule 8 (d): the indexing thread, within its bound; never raises
        if self._runtime is not None:
            self._runtime.stop()  # AI-011 step (e): unload, end the owned server; at most 3 s; never raises
        if self._session is not None:
            self._session.clear()  # M9 FR-AI-07: the Session Cache ends with the session
        _LOGGER.info("EREN facade stopped.")
        self._notify_status()

    # -- worker ---------------------------------------------------------------

    def _run(self) -> None:
        while True:
            item = self._queue.get()
            if isinstance(item, _Stop):
                return
            if isinstance(item, _Search):
                self._run_search(item)
                continue
            request_id, request = item
            with self._lock:
                self._pending -= 1
                if self._state is FacadeState.STOPPED:
                    _LOGGER.info("EREN request %d dropped at shutdown.", request_id)
                    continue
                self._current = request_id
                self._state = FacadeState.PROCESSING
            self._notify_status()
            result = self._answer(request_id, request)
            with self._lock:
                self._current = None
                stopped = self._state is FacadeState.STOPPED
                if not stopped:
                    self._state = FacadeState.PROCESSING if self._pending else FacadeState.IDLE
            if stopped and result.kind == CHAT_KIND:
                _LOGGER.info("EREN request %d: chat answer discarded at shutdown.", request_id)  # AA-6
                continue
            self._notify_result(result)
            self._notify_status()

    def _answer(self, request_id: int, request: ErenRequest) -> ErenResult:
        with self._lock:
            first_after_briefing, self._briefed = self._briefed, False  # M14: one message only
        try:
            outcome = self._handler.handle(request.text)
        except Exception as error:  # noqa: BLE001 - every failure becomes an error result
            _LOGGER.error(
                "EREN request %d failed: %s.",
                request_id,
                type(error).__name__,
                exc_info=error,
            )
            return ErenResult(
                request_id=request_id,
                status=ResultStatus.ERROR,
                kind="error",
                message=ERROR_MESSAGE,
                reason=type(error).__name__,
                error=type(error).__name__,
            )
        if first_after_briefing and is_plan_statement(request.text):  # M14: after the Brain; only withholds
            return self._acknowledge_plans(request_id, request.text, outcome)
        app_command = outcome.kind is OutcomeKind.UNDERSTOOD and is_mission_request(outcome.thought)
        if self._missions is not None and app_command:
            return self._create_mission(request_id, outcome)
        if self._web is not None and not app_command:  # M12: AA-W1, after app commands, before memory and chat
            web_result = self._answer_web(request_id, request.text, outcome)
            if web_result is not None:
                return web_result
        if not app_command and is_rest_request(request.text):  # M14: after web commands, before memory and chat
            _LOGGER.info("EREN request %d completed (rest).", request_id)
            return ErenResult(request_id=request_id, status=ResultStatus.COMPLETED, kind=REST_RESULT_KIND,
                              message=REST_ANSWER, reason="rest", thought=outcome.thought)
        if not app_command and is_summary_request(request.text):  # SY-004: after rest, before memory and chat
            return self._answer_summary(request_id, outcome)
        if self._memory is not None and outcome.kind is OutcomeKind.NOT_UNDERSTOOD:
            command = parse_memory_command(request.text)  # M10: AA-M1, after the Brain, before chat
            if command is not None:
                return self._answer_memory(request_id, command, outcome)
        if self._chat is not None and outcome.kind is OutcomeKind.NOT_UNDERSTOOD:
            return self._answer_chat(request_id, request.text, outcome)  # M9: AA-2, Brain first
        status = _STATUS_BY_KIND[outcome.kind]
        _LOGGER.info("EREN request %d %s (%s).", request_id, status.value, outcome.kind.value)
        return ErenResult(
            request_id=request_id,
            status=status,
            kind=outcome.kind.value,
            message=outcome.message,
            reason=outcome.reason,
            thought=outcome.thought,
        )

    def _acknowledge_plans(self, request_id: int, text: str, outcome: Outcome) -> ErenResult:
        """Acknowledge the plans given after a briefing; carry nothing out and never log the text (M14)."""
        if self._session is not None:
            self._session.add(text, PLAN_ANSWER)  # FR-ST-16: this session's memory only
        _LOGGER.info("EREN request %d completed (briefing: plans acknowledged).", request_id)
        return ErenResult(request_id=request_id, status=ResultStatus.COMPLETED, kind=CHAT_RESULT_KIND,
                          message=PLAN_ANSWER, reason="plans_acknowledged", thought=outcome.thought)

    def _answer_summary(self, request_id: int, outcome: Outcome) -> ErenResult:
        """Answer with today's mission summary (SY-004 DS-5); never logs the text, titles or counts."""
        try:
            history, status = self._mission_record()
            text = today_text(history, status, self._clock(), self._local_zone)
        except Exception as error:  # noqa: BLE001 - an unexpected failure becomes an error result
            _LOGGER.error("EREN request %d failed: %s.", request_id, type(error).__name__)
            return ErenResult(request_id=request_id, status=ResultStatus.ERROR, kind="error", message=ERROR_MESSAGE,
                              reason=type(error).__name__, thought=outcome.thought, error=type(error).__name__)
        _LOGGER.info("EREN request %d completed (mission summary).", request_id)
        return ErenResult(request_id=request_id, status=ResultStatus.COMPLETED, kind=MISSION_SUMMARY_RESULT_KIND,
                          message=text, reason="mission_summary", thought=outcome.thought)

    def _answer_web(self, request_id: int, text: str, outcome: Outcome) -> ErenResult | None:
        """Answer a web command, or return ``None`` if ``text`` is not one (M12); never logs the text or address."""
        if self._web is None:
            return None
        try:
            answer: WebAnswer | None = self._web.answer(text)
        except Exception as error:  # noqa: BLE001 - an unexpected failure becomes an error result
            _LOGGER.error("EREN request %d web command failed: %s.", request_id, type(error).__name__)
            return ErenResult(request_id=request_id, status=ResultStatus.ERROR, kind=WEB_RESULT_KIND,
                              message=ERROR_MESSAGE, reason=type(error).__name__, thought=outcome.thought,
                              error=type(error).__name__)
        if answer is None:
            return None
        status = _WEB_STATUS[answer.status]
        _LOGGER.info("EREN request %d %s (web: %s, %s).", request_id, status.value, answer.kind, answer.reason)
        return ErenResult(request_id=request_id, status=status, kind=WEB_RESULT_KIND, message=answer.message,
                          reason=answer.reason, thought=outcome.thought)

    def _answer_memory(self, request_id: int, command: MemoryCommand, outcome: Outcome) -> ErenResult:
        """Answer a user-memory command (M10 FR-MM-07); never logs keys or values."""
        memory = self._memory
        if memory is None:  # not reachable: only called when memory is composed
            return ErenResult(request_id=request_id, status=ResultStatus.UNSUPPORTED, kind=outcome.kind.value,
                              message=outcome.message, reason=outcome.reason, thought=outcome.thought)
        try:
            answer = memory.execute(command)
        except Exception as error:  # noqa: BLE001 - an unexpected failure becomes an error result
            _LOGGER.error("EREN request %d memory failed: %s.", request_id, type(error).__name__)
            return ErenResult(request_id=request_id, status=ResultStatus.ERROR, kind=MEMORY_RESULT_KIND,
                              message=ERROR_MESSAGE, reason=type(error).__name__, thought=outcome.thought,
                              error=type(error).__name__)
        status = _MEMORY_STATUS[answer.status]
        _LOGGER.info("EREN request %d %s (memory: %s, %s).", request_id, status.value, command.kind.value,
                     answer.reason)
        return ErenResult(
            request_id=request_id,
            status=status,
            kind=MEMORY_RESULT_KIND,
            message=answer.message,
            reason=answer.reason,
            thought=outcome.thought,
            error=answer.error,
        )

    def _answer_chat(self, request_id: int, text: str, outcome: Outcome) -> ErenResult:
        """Answer free text with the local chat model (M9 FR-AI-06 to FR-AI-08); never logs the text."""
        chat, session = self._chat, self._session
        if chat is None or session is None:  # not reachable: only called when chat is composed
            return ErenResult(request_id=request_id, status=ResultStatus.UNSUPPORTED, kind=outcome.kind.value,
                              message=outcome.message, reason=outcome.reason, thought=outcome.thought)
        try:
            answer = chat.chat(CHAT.task, CHAT.messages(session.messages(), text))
        except Exception as error:  # noqa: BLE001 - an unexpected failure becomes an error result
            _LOGGER.error("EREN request %d chat failed: %s.", request_id, type(error).__name__)
            return ErenResult(request_id=request_id, status=ResultStatus.ERROR, kind=CHAT_KIND, message=ERROR_MESSAGE,
                              reason=type(error).__name__, thought=outcome.thought, error=type(error).__name__)
        status = _CHAT_STATUS[answer.reply.status]
        with self._lock:
            stopped = self._state is FacadeState.STOPPED
        if answer.ok and not stopped:
            session.add(text, answer.text)
        _LOGGER.info("EREN request %d %s (chat: %s).", request_id, status.value, answer.reply.status.value)
        return ErenResult(
            request_id=request_id,
            status=status,
            kind=CHAT_KIND,
            message=answer.text,
            reason=answer.reply.status.value,
            thought=outcome.thought,
            error=answer.reply.error if not answer.ok else None,
        )

    def _run_search(self, job: _Search) -> None:
        """Search on the request worker and deliver the result; never logs the text."""
        files = self._files
        with self._lock:
            stopped = self._state is FacadeState.STOPPED
        if files is None or stopped:
            return
        try:
            result = files.search(job.search_id, job.query)
            _LOGGER.info("File search %d: %d match(es).", job.search_id, result.total)
        except FileIndexError as error:
            _LOGGER.error("File search %d failed: %s.", job.search_id, type(error).__name__, exc_info=error)
            result = SearchResult(search_id=job.search_id, records=(), total=0, error=SEARCH_FAILED)
        files.notify_search(result)

    def _create_mission(self, request_id: int, outcome: Outcome) -> ErenResult:
        """Hand an understood host-application command to the Mission Manager (D10)."""
        plan = plan_from_thought(outcome.thought)
        try:
            if self._missions is None:
                raise MissionUnavailableError("No Mission Manager is composed.")
            mission_id = self._missions.submit(plan)
        except MissionUnavailableError:
            _LOGGER.warning("EREN request %d: Mission Manager unavailable.", request_id)
            return ErenResult(
                request_id=request_id,
                status=ResultStatus.ERROR,
                kind="error",
                message=MISSIONS_UNAVAILABLE,
                reason="MissionUnavailableError",
                thought=outcome.thought,
                error="MissionUnavailableError",
            )
        _LOGGER.info("EREN request %d created mission %s.", request_id, mission_id)
        return ErenResult(
            request_id=request_id,
            status=ResultStatus.COMPLETED,
            kind="mission_created",
            message=MISSION_CREATED.format(title=plan.goal),
            reason=outcome.reason,
            thought=outcome.thought,
            mission_id=mission_id,
        )

    def _observers_snapshot(self) -> tuple[ErenObserver, ...]:
        with self._lock:
            return tuple(self._observers)

    def _notify_status(self) -> None:
        status = self.status()
        for observer in self._observers_snapshot():
            try:
                observer.on_status(status)
            except Exception:  # noqa: BLE001 - listener errors are isolated (D15 rule 3)
                _LOGGER.exception("EREN observer failed in on_status.")

    def _notify_result(self, result: ErenResult) -> None:
        for observer in self._observers_snapshot():
            try:
                observer.on_result(result)
            except Exception:  # noqa: BLE001 - listener errors are isolated (D15 rule 3)
                _LOGGER.exception("EREN observer failed in on_result.")


class _LazyBrain:
    """Load the knowledge tables on first use, on the worker thread, not at startup."""

    def __init__(self) -> None:
        self._brain: Brain | None = None

    def think(self, sentence: str) -> BrainResult:
        if self._brain is None:
            self._brain = Brain(KnowledgeBase())
        return self._brain.think(sentence)


def create_default_facade(
    *,
    stop_timeout: float = DEFAULT_STOP_TIMEOUT,
    mission_store: MissionStore | None = None,
    files_root: Path | None = None,
) -> ErenFacade:
    """Compose the facade: Brain -> RequestHandler -> ErenFacade + Mission Manager + file discovery.

    The executor registry holds the Blender executor (M6, CREATE only, experimental
    bypass OD-8) and the Godot executor (M7, OPEN and RUN of the configured project,
    experimental bypass M7-D1) and the OBS executor (M8, recording start/stop and scene
    switch in a running OBS, experimental bypass M8-D1); r9 R-10: registration only here. Missions for other
    engines are refused with "no executor available yet". The mission file, the folder list
    and the file index default to the per-user data folder
    (``%LOCALAPPDATA%\\KYRON``). Construction performs no I/O and starts no
    thread.
    """
    registry = ExecutorRegistry()
    registry.add(BlenderExecutor())
    registry.add(GodotExecutor())  # M7: open or run the configured Godot project
    registry.add(PremiereExecutor())  # M11 (PR-003): start Premiere with the configured project
    registry.add(ObsExecutor())  # M8: recording sessions and scenes in a running OBS
    missions = MissionManager(registry, mission_store or MissionStore())
    root = files_root if files_root is not None else default_files_root()
    files = FileDiscovery(FileIndex(root / "index.sqlite3"), FolderStore(root / "folders.json"))
    runtime = AIRuntime()  # AI-011: local runtime management; no I/O or thread until start()
    chat = AIService(runtime=runtime)  # M9: the local Ollama provider; ai.json is read per request, not here
    memory = UserMemory()  # M10: %LOCALAPPDATA%\KYRON\memory\user_memory.json, read per command
    web = WebCommands()  # M12: %LOCALAPPDATA%\KYRON\web.json, read per open request
    briefings = BriefingDateStore()  # SY-004: %LOCALAPPDATA%\KYRON\conversation\briefing.json, read per start
    return ErenFacade(RequestHandler(_LazyBrain()), stop_timeout=stop_timeout, missions=missions, files=files,
                      chat=chat, memory=memory, web=web, runtime=runtime, briefings=briefings)
