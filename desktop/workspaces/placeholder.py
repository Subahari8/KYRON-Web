"""Placeholder page for a workspace whose features belong to a later module."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLabel, QVBoxLayout, QWidget

UNAVAILABLE_TEXT = "This workspace is not available yet. It will be added in a later version of KYRON."


class PlaceholderWorkspace(QWidget):
    """A restrained empty state naming the workspace and saying it is not available."""

    def __init__(self, name: str) -> None:
        """Build the empty state for workspace ``name``.

        Args:
            name: Workspace name shown as the heading.

        Raises:
            ValueError: If ``name`` is empty.
        """
        super().__init__()
        if not name:
            raise ValueError("Workspace name cannot be empty.")
        self.workspace_name = name

        self.heading = QLabel(name)
        self.heading.setProperty("kyronRole", "heading")
        self.heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.message = QLabel(UNAVAILABLE_TEXT)
        self.message.setProperty("kyronRole", "secondary")
        self.message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.message.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(8)
        layout.addStretch()
        layout.addWidget(self.heading)
        layout.addWidget(self.message)
        layout.addStretch()
