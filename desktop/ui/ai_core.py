"""AI Core visual: the static placeholder for the future EREN assistant.

UI only. It shows the owner-approved EREN Core emblem
(``assets/icons/eren/eren_core_emblem.svg``), tinted with a theme colour, the
name ``EREN`` and a state line the shell sets (Idle, or EREN's facade state in
M3). It connects to no model, runs nothing and has no animation. If the emblem cannot be loaded it shows the text and an
error note instead of failing the shell.
"""

from __future__ import annotations

import re
from pathlib import Path

from PyQt6.QtCore import QByteArray, Qt
from PyQt6.QtGui import QPainter, QPixmap
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import QLabel, QVBoxLayout, QWidget

from desktop.ui.stylesheet import AI_CORE_NAME, PROP_ROLE, ROLE_MUTED, ROLE_SECONDARY

EMBLEM_PATH = Path(__file__).resolve().parents[2] / "assets" / "icons" / "eren" / "eren_core_emblem.svg"
EMBLEM_SIZE = 128
IDLE_TEXT = "Idle"
NOT_CONNECTED_TEXT = "EREN is not connected yet."
EMBLEM_ERROR_TEXT = "EREN emblem could not be loaded."
_CURRENT_COLOR = re.compile(r"currentColor", re.IGNORECASE)
_RENDER_SCALE = 2


def render_emblem(path: Path, color_hex: str, size: int) -> QPixmap | None:
    """Render the emblem SVG at ``path``, stroked in ``color_hex``.

    Args:
        path: SVG file whose strokes use ``currentColor``.
        color_hex: ``#RRGGBB`` colour that replaces ``currentColor``.
        size: Logical edge length in pixels.

    Returns:
        A transparent square pixmap, or ``None`` if the file is missing or not
        a valid SVG.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    renderer = QSvgRenderer(QByteArray(_CURRENT_COLOR.sub(color_hex, text).encode("utf-8")))
    if not renderer.isValid():
        return None
    pixmap = QPixmap(size * _RENDER_SCALE, size * _RENDER_SCALE)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(_RENDER_SCALE)
    return pixmap


class AiCoreVisual(QWidget):
    """Emblem, name and idle state of the future EREN assistant."""

    def __init__(self, color_hex: str, emblem_path: Path = EMBLEM_PATH) -> None:
        """Build the visual.

        Args:
            color_hex: Emblem stroke colour, taken from the theme tokens.
            emblem_path: Emblem SVG; replaceable for tests.
        """
        super().__init__()
        self.emblem = QLabel()
        self.emblem.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.emblem.setFixedSize(EMBLEM_SIZE, EMBLEM_SIZE)
        pixmap = render_emblem(emblem_path, color_hex, EMBLEM_SIZE)
        self.emblem_loaded = pixmap is not None
        if pixmap is not None:
            self.emblem.setPixmap(pixmap)
        self.emblem.setAccessibleName("EREN Core emblem")

        self.name = QLabel("EREN")
        self.name.setObjectName(AI_CORE_NAME)
        self.name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.state = QLabel(IDLE_TEXT)
        self.state.setProperty(PROP_ROLE, ROLE_SECONDARY)
        self.state.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.detail = QLabel(NOT_CONNECTED_TEXT if self.emblem_loaded else EMBLEM_ERROR_TEXT)
        self.detail.setProperty(PROP_ROLE, ROLE_MUTED)
        self.detail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.detail.setWordWrap(True)  # M5: lets Home shrink at the minimum window size

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(self.emblem, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(8)
        layout.addWidget(self.name)
        layout.addWidget(self.state)
        layout.addWidget(self.detail)

    def state_text(self) -> str:
        """Return the displayed assistant state."""
        return self.state.text()

    def set_state(self, text: str) -> None:
        """Show ``text`` as the assistant state (M3: from the EREN facade status)."""
        self.state.setText(text)

    def set_detail(self, text: str) -> None:
        """Show ``text`` under the state, unless the emblem error is being shown."""
        if self.emblem_loaded:
            self.detail.setText(text)
