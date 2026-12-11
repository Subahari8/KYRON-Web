"""Minimal KYRON window manager for Module 1 (RT-004 M1-FR-002).

Creates the main ``QMainWindow``, applies ``window.title``, ``window.width``
and ``window.height`` from configuration, sets the ``MainWindow`` desktop shell
(M2) as the central widget, passing it the theme and configuration, applies
the theme background and shows the window.
``window.maximize`` is validated by ``ConfigManager`` but not applied here.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from PyQt6.QtWidgets import QMainWindow

from desktop.ui.eren_bridge import AssistantPort
from desktop.ui.main_window import MainWindow
from desktop.ui.theme_manager import ThemeManager

if TYPE_CHECKING:
    from shared.configuration.config_manager import ConfigManager


@runtime_checkable
class _ThemeValues(Protocol):
    def get(self, key: str, default: object = None) -> object: ...


class WindowManager:
    """Own the KYRON main window."""

    def __init__(self, assistant: AssistantPort | None = None) -> None:
        """Start with no window; ``create_main_window()`` creates it (M1-WM-1).

        Args:
            assistant: The EREN facade handed to the shell (M3); ``None``
                keeps the M2 shell behaviour.
        """
        self.window: QMainWindow | None = None
        self._assistant = assistant

    def create_main_window(self, config: ConfigManager, theme: object) -> None:
        """Create, size, style and show the main window (M1-WM-2 to M1-WM-9).

        Args:
            config: Loaded configuration providing the ``window`` mapping.
            theme: Loaded theme whose ``get("window")["background"]`` is used
                as the window background.

        Raises:
            KeyError: If the ``window`` mapping lacks title, width or height.
            TypeError: If the theme has no ``get`` method or does not
                provide a ``window`` mapping.
        """
        window_settings = config.get("window")
        background = self._background(theme)

        window = QMainWindow()
        window.setWindowTitle(window_settings["title"])
        window.resize(window_settings["width"], window_settings["height"])
        shell_theme = theme if isinstance(theme, ThemeManager) else None
        window.setCentralWidget(MainWindow(shell_theme, config, self._assistant))
        window.setStyleSheet(f"QMainWindow {{ background: {background}; }}")
        self.window = window
        window.show()

    @staticmethod
    def _background(theme: object) -> str:
        """Return the theme's window background value."""
        if not isinstance(theme, _ThemeValues):
            raise TypeError("theme must provide get(key, default).")
        window_values = theme.get("window")
        if not isinstance(window_values, dict):
            raise TypeError("theme.get('window') must return a mapping.")
        return str(window_values["background"])
