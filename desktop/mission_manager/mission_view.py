"""Compact Missions panel for Home (M4, Owner decision D-6; ADR-011 D10).

Presentation and user commands only: it shows the current mission, the queue
size and the last five finished missions from an immutable ``MissionsView``,
and turns the Pause, Resume and Cancel buttons into signals. It holds no
mission state of its own and calls nothing in EREN; the shell connects the
signals to the facade through the bridge.
"""

from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from eren.core.contracts import MissionSnapshot, MissionStatus, MissionsView

PANEL_WIDTH = 320
HISTORY_ROWS = 5
NO_MISSION = "No active mission."
NO_HISTORY = "No missions yet."
STATUS_TEXT = {
    MissionStatus.CREATED: "Created",
    MissionStatus.QUEUED: "Queued",
    MissionStatus.RUNNING: "Running",
    MissionStatus.PAUSED: "Paused",
    MissionStatus.COMPLETED: "Completed",
    MissionStatus.FAILED: "Failed",
    MissionStatus.CANCELLED: "Cancelled",
}


def status_text(mission: MissionSnapshot) -> str:
    """Return the display status, marking interrupted missions."""
    text = STATUS_TEXT[mission.status]
    return f"{text} (interrupted)" if mission.interrupted else text


class MissionPanel(QFrame):
    """Current mission with Pause/Resume/Cancel, queue size, and recent history."""

    pause_requested = pyqtSignal(str)
    resume_requested = pyqtSignal(str)
    cancel_requested = pyqtSignal(str)

    def __init__(self) -> None:
        """Build the empty panel."""
        super().__init__()
        self.setProperty("kyronSurface", "panel")
        self.setFixedWidth(PANEL_WIDTH)
        self._active_id: str | None = None

        heading = QLabel("Missions")
        heading.setProperty("kyronRole", "heading")
        self.current_title = QLabel(NO_MISSION)
        self.current_title.setWordWrap(True)
        self.current_status = QLabel("")
        self.current_status.setProperty("kyronRole", "secondary")
        self.current_status.setWordWrap(True)
        self.pause_button = self._button("Pause", self.pause_requested)
        self.resume_button = self._button("Resume", self.resume_requested)
        self.cancel_button = self._button("Cancel", self.cancel_requested)
        self.queued = QLabel("")
        self.queued.setProperty("kyronRole", "muted")
        recent = QLabel("Recent")
        recent.setProperty("kyronRole", "heading")
        self.history_rows: list[tuple[QLabel, QLabel]] = []

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        for button in (self.pause_button, self.resume_button, self.cancel_button):
            buttons.addWidget(button)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(6)
        layout.addWidget(heading)
        layout.addWidget(self.current_title)
        layout.addWidget(self.current_status)
        layout.addLayout(buttons)
        layout.addWidget(self.queued)
        layout.addSpacing(12)
        layout.addWidget(recent)
        for _ in range(HISTORY_ROWS):
            title, detail = QLabel(), QLabel()
            title.setWordWrap(True)
            detail.setWordWrap(True)
            detail.setProperty("kyronRole", "muted")
            layout.addWidget(title)
            layout.addWidget(detail)
            self.history_rows.append((title, detail))
        layout.addStretch()
        self.show_view(MissionsView())

    def active_mission_id(self) -> str | None:
        """Return the id of the mission the buttons act on."""
        return self._active_id

    def show_view(self, view: MissionsView) -> None:
        """Display ``view``; called on the Qt main thread only."""
        active = view.active
        self._active_id = active.id if active is not None else None
        if active is None:
            self.current_title.setText(NO_MISSION)
            self.current_status.setText("")
        else:
            self.current_title.setText(active.title)
            action = active.current_action()
            step = f" · {action.action.describe()}: {action.status.value}" if action is not None else ""
            self.current_status.setText(f"{status_text(active)}{step}")
        running = active is not None and active.status is MissionStatus.RUNNING
        paused = active is not None and active.status is MissionStatus.PAUSED
        self.pause_button.setEnabled(running)
        self.resume_button.setEnabled(paused)
        self.cancel_button.setEnabled(running or paused)
        self.queued.setText(f"Queued: {len(view.queued)}" if view.queued else "")

        missions = list(view.history[:HISTORY_ROWS])
        for index, (title, detail) in enumerate(self.history_rows):
            if index < len(missions):
                mission = missions[index]
                when = f" · {mission.finished_at.astimezone():%H:%M}" if mission.finished_at else ""
                title.setText(f"{mission.title} — {status_text(mission)}{when}")
                detail.setText(mission.failure or "")
            else:
                title.setText(NO_HISTORY if index == 0 and not missions else "")
                detail.setText("")
            title.setVisible(bool(title.text()))
            detail.setVisible(bool(detail.text()))

    def _button(self, text: str, signal: pyqtSignal) -> QPushButton:
        button = QPushButton(text)
        button.setProperty("kyronRole", "action")
        button.clicked.connect(lambda _checked=False: self._emit(signal))
        return button

    def _emit(self, signal: pyqtSignal) -> None:
        if self._active_id is not None:
            signal.emit(self._active_id)  # type: ignore[attr-defined]
