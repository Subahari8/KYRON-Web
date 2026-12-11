"""Sidebar navigation for the KYRON workspaces and the Settings surface.

Pure UI: a button press emits ``destination_selected``; the shell decides what
to show. Exactly one destination is checked at a time.
"""

from __future__ import annotations

from collections.abc import Sequence

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QButtonGroup, QFrame, QLabel, QPushButton, QVBoxLayout

from desktop.ui.stylesheet import PROP_ROLE, ROLE_NAV, SIDEBAR, WORDMARK

SETTINGS = "Settings"
SIDEBAR_WIDTH = 200


class NavigationBar(QFrame):
    """Vertical list of workspace destinations with Settings at the bottom."""

    destination_selected = pyqtSignal(str)

    def __init__(self, workspaces: Sequence[str]) -> None:
        """Build one checkable button per workspace, then Settings.

        Args:
            workspaces: Workspace names in display order.

        Raises:
            ValueError: If ``workspaces`` is empty, has duplicates, or
                contains ``Settings``.
        """
        super().__init__()
        names = tuple(workspaces)
        if not names or len(set(names)) != len(names) or SETTINGS in names:
            raise ValueError("Workspaces must be unique, non-empty and exclude Settings.")
        self.setObjectName(SIDEBAR)
        self.setFixedWidth(SIDEBAR_WIDTH)

        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons: dict[str, QPushButton] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 20, 16, 20)
        layout.setSpacing(4)
        wordmark = QLabel("KYRON")
        wordmark.setObjectName(WORDMARK)
        layout.addWidget(wordmark)
        layout.addSpacing(16)
        for name in names:
            layout.addWidget(self._add_button(name))
        layout.addStretch()
        layout.addWidget(self._add_button(SETTINGS))

    def destinations(self) -> tuple[str, ...]:
        """Return every destination name in display order, Settings last."""
        return tuple(self._buttons)

    def button(self, name: str) -> QPushButton:
        """Return the button for destination ``name``.

        Raises:
            KeyError: If ``name`` is not a destination.
        """
        return self._buttons[name]

    def current(self) -> str | None:
        """Return the checked destination, or ``None`` before any selection."""
        for name, button in self._buttons.items():
            if button.isChecked():
                return name
        return None

    def set_current(self, name: str) -> None:
        """Check destination ``name`` without emitting ``destination_selected``.

        Raises:
            KeyError: If ``name`` is not a destination.
        """
        self._buttons[name].setChecked(True)

    def _add_button(self, name: str) -> QPushButton:
        button = QPushButton(name)
        button.setProperty(PROP_ROLE, ROLE_NAV)
        button.setCheckable(True)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        # Tab reaches the buttons; a mouse click leaves focus (and its ring) where it was.
        button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        button.setAccessibleName(f"{name} workspace" if name != SETTINGS else SETTINGS)
        button.clicked.connect(lambda _checked=False, target=name: self.destination_selected.emit(target))
        self._group.addButton(button)
        self._buttons[name] = button
        return button
