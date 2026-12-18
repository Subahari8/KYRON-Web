"""Minimal KYRON window manager for Module 1 (RT-004 M1-FR-002).

Creates the main ``QMainWindow``, applies ``window.title``, ``window.width``
and ``window.height`` from configuration, sets the ``MainWindow`` desktop shell
(M2) as the central widget, passing it the theme and configuration, applies
the theme background and shows the window.
``window.maximize`` is validated by ``ConfigManager`` but not applied here.

M14 (SY-003): the window can be hidden and shown again. A close handler, set by
the tray, may turn closing into hiding; without one, closing works as before.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QCloseEvent
from PyQt6.QtWidgets import QMainWindow

from desktop.ui.eren_bridge import AssistantPort
from desktop.ui.main_window import MainWindow
from desktop.ui.theme_manager import ThemeManager

if TYPE_CHECKING:
    from shared.configuration.config_manager import ConfigManager


@runtime_checkable
class _ThemeValues(Protocol):
    def get(self, key: str, default: object = None) -> object: ...


class _KyronWindow(QMainWindow):
    """The main window; ``close_handler`` may turn closing into hiding (M14 FR-ST-03)."""

    close_handler: Callable[[], bool] | None = None

    def closeEvent(self, event: QCloseEvent | None) -> None:  # noqa: N802 - Qt API
        if event is not None and self.close_handler is not None and self.close_handler():
            event.ignore()
            return
        super().closeEvent(event)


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

        window = _KyronWindow()
        window.setWindowTitle(window_settings["title"])
        window.resize(window_settings["width"], window_settings["height"])
        shell_theme = theme if isinstance(theme, ThemeManager) else None
        window.setCentralWidget(MainWindow(shell_theme, config, self._assistant))
        window.setStyleSheet(f"QMainWindow {{ background: {background}; }}")
        self.window = window
        window.show()

    def show_window(self) -> None:
        """Show, restore and raise the window, ready for typing (M14 FR-ST-04: the one resume action)."""
        if self.window is None:
            return
        self.window.setWindowState(self.window.windowState() & ~Qt.WindowState.WindowMinimized)
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()
        shell = self.window.centralWidget()
        if shell is not None:
            shell.setFocus(Qt.FocusReason.OtherFocusReason)
        self._tell_visibility(True)

    def hide_window(self) -> None:
        """Hide the window without closing it (M14)."""
        if self.window is not None:
            self.window.hide()
            self._tell_visibility(False)

    def _tell_visibility(self, visible: bool) -> None:
        """Tell EREN whether the window is shown (AI-011 FR-RM-27); the call returns at once."""
        set_visible = getattr(self._assistant, "set_window_visible", None)
        if set_visible is not None:
            set_visible(visible)

    def set_close_handler(self, handler: Callable[[], bool]) -> None:
        """Let ``handler`` decide whether closing only hides the window (M14)."""
        if isinstance(self.window, _KyronWindow):
            self.window.close_handler = handler

    def set_rest_handler(self, handler: Callable[[], bool]) -> None:
        """Pass ``handler`` to the shell for EREN's rest answer (M14)."""
        shell = self.window.centralWidget() if self.window is not None else None
        if isinstance(shell, MainWindow):
            shell.set_rest_handler(handler)

    def show_briefing(self, text: str) -> None:
        """Show EREN's start-up briefing in the shell (M14)."""
        shell = self.window.centralWidget() if self.window is not None else None
        if isinstance(shell, MainWindow):
            shell.show_briefing(text)

    @staticmethod
    def _background(theme: object) -> str:
        """Return the theme's window background value."""
        if not isinstance(theme, _ThemeValues):
            raise TypeError("theme must provide get(key, default).")
        window_values = theme.get("window")
        if not isinstance(window_values, dict):
            raise TypeError("theme.get('window') must return a mapping.")
        return str(window_values["background"])
