"""The desktop's one EREN bridge listener (ADR-011 D15 rule 4).

EREN calls its observers on the EREN worker thread. This QObject lives on the
Qt main thread; it re-emits each callback as a Qt signal, which Qt queues to
the main thread, so widgets are only ever updated there. It also submits typed
text to the facade and turns a refused submission into a local error result.
It imports EREN only through ``eren.core`` (validator V-2).
"""

from __future__ import annotations

from typing import Protocol

from PyQt6.QtCore import QObject, pyqtSignal

from eren.core.contracts import (
    ErenObserver,
    ErenRequest,
    ErenResult,
    ErenUnavailableError,
    FacadeStatus,
    FileObserver,
    IndexStatus,
    InvalidRequestError,
    MissionObserver,
    MissionsView,
    ResultStatus,
    SearchResult,
)

UNAVAILABLE_MESSAGE = "EREN is not running, so the request was not sent."
INVALID_MESSAGE = "EREN could not accept that request."
SEARCH_UNAVAILABLE = "File search is not available right now."
SEARCH_INVALID = "Type part of a file name (up to 2000 characters)."


class AssistantPort(Protocol):
    """What the desktop needs from the EREN facade (``eren.core.facade.ErenFacade``)."""

    def add_observer(self, observer: ErenObserver) -> None: ...

    def submit(self, request: ErenRequest) -> int: ...

    def status(self) -> FacadeStatus: ...

    def add_mission_observer(self, observer: MissionObserver) -> None: ...

    def missions(self) -> MissionsView: ...

    def pause_mission(self, mission_id: str) -> bool: ...

    def resume_mission(self, mission_id: str) -> bool: ...

    def cancel_mission(self, mission_id: str) -> bool: ...

    def add_file_observer(self, observer: FileObserver) -> None: ...

    def file_status(self) -> IndexStatus: ...

    def add_index_folder(self, folder: str) -> bool: ...

    def remove_index_folder(self, folder: str) -> bool: ...

    def reindex_files(self) -> bool: ...

    def search_files(self, query: str) -> int: ...


class ErenBridge(QObject):
    """Forward EREN updates to the Qt main thread; submit text and mission commands."""

    status_changed = pyqtSignal(object)
    result_ready = pyqtSignal(object)
    missions_changed = pyqtSignal(object)
    index_status_changed = pyqtSignal(object)
    search_result_ready = pyqtSignal(object)
    ai_status_changed = pyqtSignal(object)  # AI-011: local AI runtime status

    def __init__(self, assistant: AssistantPort) -> None:
        """Register this bridge as a request, mission and file observer of ``assistant``."""
        super().__init__()
        self._assistant = assistant
        assistant.add_observer(self)
        assistant.add_mission_observer(self)
        assistant.add_file_observer(self)
        add_ai_observer = getattr(assistant, "add_ai_observer", None)  # AI-011; optional for older facades
        if add_ai_observer is not None:
            add_ai_observer(self)

    # -- local AI runtime (AI-011) -------------------------------------------------

    def ai_status(self) -> object | None:
        """Return the AI runtime status snapshot, or ``None`` without runtime management."""
        status = getattr(self._assistant, "ai_status", None)
        return status() if status is not None else None

    def on_ai_status(self, status: object) -> None:
        """AI runtime observer: queue ``status`` to the main thread (called on an EREN thread)."""
        self.ai_status_changed.emit(status)

    # -- file discovery (M5): every call returns immediately ----------------------

    def file_status(self) -> IndexStatus:
        """Return the current index status."""
        return self._assistant.file_status()

    def add_index_folder(self, folder: str) -> bool:
        """Ask EREN to add ``folder`` to the folders to index."""
        return self._assistant.add_index_folder(folder)

    def remove_index_folder(self, folder: str) -> bool:
        """Ask EREN to remove ``folder`` from the index."""
        return self._assistant.remove_index_folder(folder)

    def reindex_files(self) -> bool:
        """Ask EREN to rebuild the index."""
        return self._assistant.reindex_files()

    def search_files(self, query: str) -> int | None:
        """Queue a search; a refusal is reported as an error result on ``search_result_ready``."""
        try:
            return self._assistant.search_files(query)
        except (ErenUnavailableError, InvalidRequestError) as error:
            message = SEARCH_UNAVAILABLE if isinstance(error, ErenUnavailableError) else SEARCH_INVALID
            self.search_result_ready.emit(SearchResult(search_id=0, records=(), total=0, error=message))
            return None

    def on_index_status(self, status: IndexStatus) -> None:
        """FileObserver: queue ``status`` to the main thread (called on an EREN thread)."""
        self.index_status_changed.emit(status)

    def on_search_result(self, result: SearchResult) -> None:
        """FileObserver: queue ``result`` to the main thread (called on the request worker)."""
        self.search_result_ready.emit(result)

    def status(self) -> FacadeStatus:
        """Return the facade's current status snapshot."""
        return self._assistant.status()

    def missions(self) -> MissionsView:
        """Return the current mission view."""
        return self._assistant.missions()

    def pause_mission(self, mission_id: str) -> bool:
        """Ask EREN to pause the mission between actions; returns immediately."""
        return self._assistant.pause_mission(mission_id)

    def resume_mission(self, mission_id: str) -> bool:
        """Ask EREN to resume the mission; returns immediately."""
        return self._assistant.resume_mission(mission_id)

    def cancel_mission(self, mission_id: str) -> bool:
        """Ask EREN to cancel the mission; returns immediately."""
        return self._assistant.cancel_mission(mission_id)

    def on_missions(self, view: MissionsView) -> None:
        """MissionObserver: queue ``view`` to the main thread (called on the mission worker)."""
        self.missions_changed.emit(view)

    def submit(self, text: str) -> int | None:
        """Submit ``text``; return its request id, or ``None`` if refused.

        A refusal is reported as an error result on ``result_ready`` so the
        user always sees an answer. Nothing here waits for EREN.
        """
        try:
            return self._assistant.submit(ErenRequest(text))
        except ErenUnavailableError as error:
            self.result_ready.emit(self._refused(UNAVAILABLE_MESSAGE, error))
        except InvalidRequestError as error:
            self.result_ready.emit(self._refused(INVALID_MESSAGE, error))
        return None

    # ErenObserver: called on the EREN worker thread; emit only.

    def on_status(self, status: FacadeStatus) -> None:
        """Queue ``status`` to the main thread."""
        self.status_changed.emit(status)

    def on_result(self, result: ErenResult) -> None:
        """Queue ``result`` to the main thread."""
        self.result_ready.emit(result)

    @staticmethod
    def _refused(message: str, error: Exception) -> ErenResult:
        return ErenResult(
            request_id=0,
            status=ResultStatus.ERROR,
            kind="error",
            message=message,
            reason=str(error),
            error=type(error).__name__,
        )
