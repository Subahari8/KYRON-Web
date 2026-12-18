"""KYRON desktop shell: the central widget of the main window (M2 Desktop UI Core).

Layout: the navigation sidebar on the left; on the right, the current
destination's title, the destination page and the unified input. Home hosts
the AI Core visual; the other workspaces show placeholders; Settings shows the
read-only settings surface. Navigation is UI-only: selecting a destination
shows its page.

M3: when an EREN facade is supplied, the unified input submits to it through
the one ``ErenBridge``, and EREN's status and answers are shown on the Qt main
thread. Without a facade the shell behaves exactly as in M2.

M4: with a facade, Home also shows the compact Missions panel; its Pause,
Resume and Cancel buttons go to the facade through the bridge, and mission
updates arrive through the bridge signal. Nothing here reaches integrations.

M5: Home also shows the Find files section (read-only discovery). Its
requests go to the facade through the bridge; status and results come back
through bridge signals. No file is opened from the shell.

M9 (AI-010, M9-D5): Home also shows the conversation transcript. The shell
remembers each submitted text by request id until its result arrives; a
chat result adds the exchange to the transcript. Nothing is saved.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QShowEvent
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QStackedWidget, QVBoxLayout, QWidget

from desktop.ui.ai_core import AiCoreVisual
from desktop.ui.eren_bridge import AssistantPort, ErenBridge
from desktop.ui.navigation import SETTINGS, NavigationBar
from desktop.ui.settings_panel import SettingsPanel
from desktop.ui.stylesheet import SHELL, WORKSPACE_TITLE, build_stylesheet
from desktop.ui.theme_manager import ThemeManager
from desktop.ui.unified_input import InputState, UnifiedInput
from desktop.workspaces.home import HomeWorkspace
from desktop.workspaces.names import HOME, WORKSPACES
from desktop.workspaces.placeholder import PlaceholderWorkspace
from desktop.mission_manager.mission_view import MissionPanel
from desktop.ui.file_search import FileSearchPanel
from desktop.ui.conversation_view import ConversationView
from eren.core.contracts import (
    CHAT_RESULT_KIND,
    REST_RESULT_KIND,
    ErenResult,
    FacadeState,
    FacadeStatus,
    IndexStatus,
    MissionsView,
    ResultStatus,
    SearchResult,
)

if TYPE_CHECKING:
    from shared.configuration.config_manager import ConfigManager

MINIMUM_WIDTH = 900
MINIMUM_HEIGHT = 600
PROCESSING_MESSAGE = "EREN is working on it…"
CONNECTED_DETAIL = "EREN understands typed commands. Running them is not available yet."
CONNECTED_ORIENTATION = "Choose a workspace on the left, or type a command for EREN below."
STATE_TEXT = {
    FacadeState.NOT_STARTED: "Not running",
    FacadeState.IDLE: "Idle",
    FacadeState.PROCESSING: "Processing",
    FacadeState.STOPPED: "Stopped",
}
FEEDBACK_LIMIT = 200
REST_REFUSED = "KYRON cannot hide here, because Windows offers no tray. The window stays open."


def _first_line(text: str) -> str:
    """Return the first line of ``text``, shortened for the one-line feedback (M9 FR-AI-09)."""
    line = text.strip().splitlines()[0] if text.strip() else ""
    return line if len(line) <= FEEDBACK_LIMIT else line[: FEEDBACK_LIMIT - 1] + "…"


_INPUT_STATE = {
    ResultStatus.COMPLETED: InputState.COMPLETED,
    ResultStatus.UNSUPPORTED: InputState.UNSUPPORTED,
    ResultStatus.ERROR: InputState.ERROR,
}


class MainWindow(QWidget):
    """The KYRON desktop shell."""

    def __init__(
        self,
        theme: ThemeManager | None = None,
        config: ConfigManager | None = None,
        assistant: AssistantPort | None = None,
    ) -> None:
        """Build the shell and show Home.

        Args:
            theme: Loaded theme manager; a default KYRON Dark manager is used
                when omitted.
            config: Loaded configuration, used only by the Settings surface.
            assistant: The EREN facade (M3); ``None`` keeps the M2 behaviour.
        """
        super().__init__()
        self.theme = theme if theme is not None else ThemeManager()
        self.setObjectName(SHELL)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setMinimumSize(MINIMUM_WIDTH, MINIMUM_HEIGHT)
        self.setStyleSheet(build_stylesheet(self.theme.tokens))

        self.navigation = NavigationBar(WORKSPACES)
        self.title = QLabel()
        self.title.setObjectName(WORKSPACE_TITLE)
        self.pages = QStackedWidget()
        self.unified_input = UnifiedInput()
        self.ai_core = AiCoreVisual(self.theme.tokens.accent_secondary)

        self.bridge: ErenBridge | None = None
        self.mission_panel: MissionPanel | None = None
        self.file_panel: FileSearchPanel | None = None
        self.conversation: ConversationView | None = None
        self._rest_handler: Callable[[], bool] | None = None  # M14: set by the tray through WindowManager
        self._submitted: dict[int, str] = {}  # request id -> text, until its result arrives (M9)
        if assistant is not None:
            self.bridge = ErenBridge(assistant)
            self.mission_panel = MissionPanel()
            self.file_panel = FileSearchPanel()
            self.conversation = ConversationView()
            self.ai_core.set_detail(CONNECTED_DETAIL)
            home = HomeWorkspace(self.ai_core, CONNECTED_ORIENTATION, self.mission_panel, self.file_panel,
                                 self.conversation)
        else:
            home = HomeWorkspace(self.ai_core)

        self._pages: dict[str, QWidget] = {HOME: home}
        for name in WORKSPACES:
            if name != HOME:
                self._pages[name] = PlaceholderWorkspace(name)
        self._pages[SETTINGS] = SettingsPanel(self.theme, config)
        for page in self._pages.values():
            self.pages.addWidget(page)

        content = QVBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(0)
        header = QHBoxLayout()
        header.setContentsMargins(32, 24, 32, 8)
        header.addWidget(self.title)
        content.addLayout(header)
        content.addWidget(self.pages, 1)
        content.addWidget(self.unified_input)

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self.navigation)
        root.addLayout(content, 1)

        self.navigation.destination_selected.connect(self.show_destination)
        self.show_destination(HOME)
        if self.bridge is not None:
            self.unified_input.submitted.connect(self._submit_to_eren)
            self.bridge.result_ready.connect(self._show_result)
            self.bridge.status_changed.connect(self._show_status)
            self._show_status(self.bridge.status())
            self.bridge.ai_status_changed.connect(self._show_ai_status)  # AI-011 FR-RM-11
            self._show_ai_status(self.bridge.ai_status())
        if self.bridge is not None and self.mission_panel is not None:
            self.bridge.missions_changed.connect(self._show_missions)
            self.mission_panel.pause_requested.connect(self.bridge.pause_mission)
            self.mission_panel.resume_requested.connect(self.bridge.resume_mission)
            self.mission_panel.cancel_requested.connect(self.bridge.cancel_mission)
            self._show_missions(self.bridge.missions())
        if self.bridge is not None and self.file_panel is not None:
            self.bridge.index_status_changed.connect(self._show_index_status)
            self.bridge.search_result_ready.connect(self._show_search_result)
            self.file_panel.search_requested.connect(self._search_files)
            self.file_panel.add_folder_requested.connect(self.bridge.add_index_folder)
            self.file_panel.remove_folder_requested.connect(self.bridge.remove_index_folder)
            self.file_panel.reindex_requested.connect(self.bridge.reindex_files)
            self._show_index_status(self.bridge.file_status())
        self.setFocusProxy(self.unified_input.field)
        self._focused_once = False

    def _submit_to_eren(self, text: str) -> None:
        """Hand ``text`` to EREN without waiting; a refusal arrives as a result."""
        if self.bridge is None:
            return
        self.unified_input.show_feedback(InputState.PROCESSING, PROCESSING_MESSAGE)
        request_id = self.bridge.submit(text)
        if request_id is not None:
            self._submitted[request_id] = text

    def _show_result(self, result: object) -> None:
        """Show EREN's answer (main thread, via the bridge signal)."""
        if not isinstance(result, ErenResult):
            return
        text = self._submitted.pop(result.request_id, None)
        if result.kind == REST_RESULT_KIND and (self._rest_handler is None or not self._rest_handler()):
            self.unified_input.show_feedback(InputState.UNSUPPORTED, REST_REFUSED)
            return
        if result.kind == CHAT_RESULT_KIND and text is not None and self.conversation is not None:
            self.conversation.add_exchange(text, result.message)  # M9: the full answer is in the transcript
            self.unified_input.show_feedback(_INPUT_STATE[result.status], _first_line(result.message))
            return
        self.unified_input.show_feedback(_INPUT_STATE[result.status], result.message)

    def _show_ai_status(self, status: object) -> None:
        """Show the AI runtime status in the existing detail line (AI-011 FR-RM-11; main thread)."""
        text = getattr(status, "text", "")
        if isinstance(text, str) and text:
            self.ai_core.set_detail(text)

    def set_rest_handler(self, handler: Callable[[], bool]) -> None:
        """Use ``handler`` to hide the window when EREN rests (M14 FR-ST-17)."""
        self._rest_handler = handler

    def show_briefing(self, text: str) -> None:
        """Show EREN's start-up briefing in the Home conversation (M14 FR-ST-14)."""
        if self.conversation is not None:
            self.conversation.add_eren_message(text)

    def _search_files(self, query: str) -> None:
        """Hand a file search to EREN without waiting; the result arrives via the bridge."""
        if self.bridge is None or self.file_panel is None:
            return
        self.file_panel.expect_search(None)
        self.file_panel.expect_search(self.bridge.search_files(query))

    def _show_index_status(self, status: object) -> None:
        """Show the index status (main thread, via the bridge signal)."""
        if isinstance(status, IndexStatus) and self.file_panel is not None:
            self.file_panel.show_status(status)

    def _show_search_result(self, result: object) -> None:
        """Show a search result (main thread, via the bridge signal)."""
        if isinstance(result, SearchResult) and self.file_panel is not None:
            self.file_panel.show_result(result)

    def _show_missions(self, view: object) -> None:
        """Show the mission view (main thread, via the bridge signal)."""
        if isinstance(view, MissionsView) and self.mission_panel is not None:
            self.mission_panel.show_view(view)

    def _show_status(self, status: object) -> None:
        """Show EREN's facade state on the AI Core (main thread, via the bridge signal)."""
        if isinstance(status, FacadeStatus):
            self.ai_core.set_state(STATE_TEXT[status.state])

    def showEvent(self, event: QShowEvent | None) -> None:  # noqa: N802 - Qt API
        """Give the unified input keyboard focus the first time the shell is shown."""
        super().showEvent(event)
        if not self._focused_once:
            self._focused_once = True
            self.unified_input.field.setFocus(Qt.FocusReason.OtherFocusReason)

    def destinations(self) -> tuple[str, ...]:
        """Return every destination: the workspaces in order, then Settings."""
        return tuple(self._pages)

    def current_destination(self) -> str:
        """Return the destination whose page is shown."""
        current = self.pages.currentWidget()
        for name, page in self._pages.items():
            if page is current:
                return name
        raise RuntimeError("No destination page is shown.")

    def page(self, name: str) -> QWidget:
        """Return the page for destination ``name``.

        Raises:
            KeyError: If ``name`` is not a destination.
        """
        return self._pages[name]

    def show_destination(self, name: str) -> None:
        """Show destination ``name`` and mark it in the navigation.

        Raises:
            KeyError: If ``name`` is not a destination.
        """
        page = self._pages[name]
        self.pages.setCurrentWidget(page)
        self.title.setText(name)
        self.navigation.set_current(name)
