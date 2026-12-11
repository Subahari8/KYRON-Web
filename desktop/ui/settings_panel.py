"""Read-only Settings surface: the active theme and the current settings.

M2 shows values; it changes none. ``ConfigManager`` has no API to change a
single value, and saving would rewrite the shipped settings file, so editing
waits for a later module. Only one theme (KYRON Dark, Dark mode) exists.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PyQt6.QtWidgets import QFormLayout, QFrame, QLabel, QVBoxLayout, QWidget

from desktop.ui.stylesheet import PROP_ROLE, PROP_SURFACE, ROLE_HEADING, ROLE_MUTED, SURFACE_PANEL

if TYPE_CHECKING:
    from desktop.ui.theme_manager import ThemeManager
    from shared.configuration.config_manager import ConfigManager

READ_ONLY_NOTE = "Settings are read-only in this version."
NOT_AVAILABLE = "Not available"


class SettingsPanel(QWidget):
    """Display the theme and settings values; nothing here is editable."""

    def __init__(self, theme: ThemeManager, config: ConfigManager | None = None) -> None:
        """Build the panel.

        Args:
            theme: Loaded theme manager providing name, mode and tokens.
            config: Loaded configuration, or ``None`` when unavailable.
        """
        super().__init__()
        self.values: dict[str, str] = {
            "Theme": theme.name,
            "Mode": theme.mode,
            "Background": theme.tokens.background,
            "Accent": theme.tokens.accent_primary,
        }
        window = config.get("window", {}) if config is not None else {}
        if not isinstance(window, dict):
            window = {}
        self.values["Version"] = str(config.get("version", NOT_AVAILABLE)) if config is not None else NOT_AVAILABLE
        width, height = window.get("width"), window.get("height")
        self.values["Window size"] = f"{width} x {height}" if width and height else NOT_AVAILABLE

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(12)
        layout.addWidget(self._section("Appearance", ("Theme", "Mode", "Background", "Accent")))
        layout.addWidget(self._section("Application", ("Version", "Window size")))
        note = QLabel(READ_ONLY_NOTE)
        note.setProperty(PROP_ROLE, ROLE_MUTED)
        layout.addWidget(note)
        layout.addStretch()

    def _section(self, title: str, keys: tuple[str, ...]) -> QFrame:
        frame = QFrame()
        frame.setProperty(PROP_SURFACE, SURFACE_PANEL)
        heading = QLabel(title)
        heading.setProperty(PROP_ROLE, ROLE_HEADING)
        form = QFormLayout()
        form.setHorizontalSpacing(24)
        form.setVerticalSpacing(8)
        for key in keys:
            form.addRow(QLabel(key), QLabel(self.values[key]))
        box = QVBoxLayout(frame)
        box.setContentsMargins(16, 16, 16, 16)
        box.setSpacing(12)
        box.addWidget(heading)
        box.addLayout(form)
        return frame
