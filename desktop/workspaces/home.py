"""Home workspace: KYRON's landing page.

Deliberately minimal. It centres the AI Core visual it is given and adds one
line of orientation. M4: when the shell supplies a mission panel, it is shown
on the right (Owner decision D-6). M5: a Find files section, when supplied,
is shown below both (Owner decision F-2). M9 (AI-010, M9-D5): a
conversation transcript, when supplied, is shown above the Find files section. The content sits in a frameless
vertical scroll area so that, at small window sizes, nothing is squeezed
below its natural size. Planning and system monitoring are not shown.
"""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from desktop.workspaces.names import HOME

ORIENTATION_TEXT = "Choose a workspace on the left. EREN will arrive in a later version."


class HomeWorkspace(QWidget):
    """Landing page that hosts the AI Core visual and, optionally, the mission panel."""

    def __init__(
        self,
        ai_core: QWidget | None = None,
        orientation: str = ORIENTATION_TEXT,
        mission_panel: QWidget | None = None,
        file_panel: QWidget | None = None,
        conversation: QWidget | None = None,
    ) -> None:
        """Build the Home page.

        Args:
            ai_core: The AI Core visual to centre on the page; the shell
                supplies it, so this module imports no UI component.
            orientation: The one line of orientation under the visual.
            mission_panel: The compact mission panel (M4), shown on the right.
            file_panel: The compact Find files section (M5), shown below both.
            conversation: The chat transcript (M9), shown above the Find files section.
        """
        super().__init__()
        self.workspace_name = HOME
        self.ai_core = ai_core
        self.mission_panel = mission_panel
        self.file_panel = file_panel
        self.conversation = conversation

        self.orientation = QLabel(orientation)
        self.orientation.setProperty("kyronRole", "secondary")
        self.orientation.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.orientation.setWordWrap(True)

        centre = QVBoxLayout()
        centre.setSpacing(16)
        centre.addStretch()
        if ai_core is not None:
            centre.addWidget(ai_core, 0, Qt.AlignmentFlag.AlignHCenter)
        centre.addWidget(self.orientation)
        centre.addStretch()

        upper = QHBoxLayout()
        upper.setSpacing(24)
        upper.addLayout(centre, 1)
        if mission_panel is not None:
            upper.addWidget(mission_panel, 0, Qt.AlignmentFlag.AlignTop)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(32, 16, 32, 16)
        layout.setSpacing(12)
        layout.addLayout(upper, 1)
        if conversation is not None:
            layout.addWidget(conversation)
        if file_panel is not None:
            layout.addWidget(file_panel)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setWidget(content)
        viewport = self.scroll.viewport()
        if viewport is not None:
            viewport.setAutoFillBackground(False)
        content.setAutoFillBackground(False)
        self.scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.scroll)
