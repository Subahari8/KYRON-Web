"""KYRON's tray icon: hide, resume, rest, launch at login and exit (M14 / SY-003 FR-ST-01 to FR-ST-08).

A desktop responsibility: EREN never reaches this module. While a tray is
available, closing the window hides it. "Exit KYRON" ends the application
through the one existing path (``quit``, ``aboutToQuit``, ``ShutdownManager``).
As soon as KYRON is quitting, also when Windows ends the session, the window
closes normally and nothing is asked.

The one sentence shown at the first hide is the tray's own help (FR-ST-03a;
Architecture Authority AA-T5). It is **not** the Desktop Notifications feature
and offers nothing to other modules.

Reworked from ErenAI ``Managers/tray_engine.py`` (snapshot S-ERN-1): PyQt6
instead of ``pystray``; ``os._exit`` and the console entries are not kept.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from typing import Any, Protocol

from PyQt6.QtCore import QCoreApplication, Qt
from PyQt6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from desktop.system.launch_at_login import LaunchAtLogin, LoginState
from desktop.system.single_instance import default_folder
from desktop.ui.ai_core import EMBLEM_PATH, render_emblem
from desktop.ui.theme_tokens import ThemeTokens

_LOGGER = logging.getLogger(__name__)

TOOLTIP = "KYRON"
OPEN, START, EXIT = "Open KYRON", "Start with Windows", "Exit KYRON"
EXPLANATION = "KYRON is still running here. Use Exit KYRON to close it."
MISSION_QUESTION = "A mission is still running. Exit anyway?"
LOGIN_SWITCHED_OFF = "Start-up is switched off in Task Manager."  # FR-ST-08, exact text
LOGIN_UNKNOWN = "Windows' start-up list could not be read or changed, so nothing was switched on."
LOGIN_OTHER = "Another KYRON installation is in Windows' start-up list, so this one was not switched on."
MARKER_NAME = "tray.json"
_ICON_SIZE = 64
_PROBLEMS = {LoginState.SWITCHED_OFF_IN_WINDOWS: LOGIN_SWITCHED_OFF, LoginState.UNKNOWN: LOGIN_UNKNOWN,
             LoginState.OTHER: LOGIN_OTHER}


class _Windows(Protocol):
    def show_window(self) -> None: ...

    def hide_window(self) -> None: ...

    def set_close_handler(self, handler: Callable[[], bool]) -> None: ...

    def set_rest_handler(self, handler: Callable[[], bool]) -> None: ...


def tray_available() -> bool:
    """Return whether Windows offers a notification area."""
    return QSystemTrayIcon.isSystemTrayAvailable()


def ask_user(text: str) -> bool:
    """Ask a yes/no question; No is the default."""
    buttons = QMessageBox.StandardButton
    return QMessageBox.question(None, TOOLTIP, text, buttons.Yes | buttons.No, buttons.No) == buttons.Yes


def tell_user(text: str) -> None:
    """Show one plain sentence."""
    QMessageBox.information(None, TOOLTIP, text)


def _icon() -> QIcon:
    """The EREN emblem on a small dark tile, so that it is visible on light and dark taskbars."""
    pixmap = QPixmap(_ICON_SIZE, _ICON_SIZE)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor("#12121C"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(0, 0, _ICON_SIZE, _ICON_SIZE, 12, 12)
    emblem = render_emblem(EMBLEM_PATH, ThemeTokens().accent_secondary, _ICON_SIZE - 8)
    if emblem is not None:
        painter.drawPixmap(4, 4, _ICON_SIZE - 8, _ICON_SIZE - 8, emblem)
    painter.end()
    return QIcon(pixmap)


class TrayIcon:
    """The real Windows tray icon."""

    def __init__(self, icon: QIcon, menu: QMenu, tooltip: str, on_click: Callable[[], None]) -> None:
        self._tray = QSystemTrayIcon(icon)
        self._tray.setToolTip(tooltip)
        self._tray.setContextMenu(menu)
        clicks = (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick)
        self._tray.activated.connect(lambda reason: on_click() if reason in clicks else None)

    def show(self) -> None:
        self._tray.show()

    def hide(self) -> None:
        self._tray.hide()

    def explain(self, text: str) -> None:
        """Show the tray's one-time help (FR-ST-03a)."""
        self._tray.showMessage(TOOLTIP, text, QSystemTrayIcon.MessageIcon.Information)


class TrayController:
    """Connect the tray icon, the window, the start-up entry and the exit."""

    def __init__(self, windows: _Windows, assistant: Any, about_to_quit: Any, *, login: LaunchAtLogin | None = None,
                 icon_type: Callable[..., Any] = TrayIcon, ask: Callable[[str], bool] | None = None,
                 tell: Callable[[str], None] | None = None,
                 quit_application: Callable[[], None] = QCoreApplication.quit) -> None:
        """Keep the collaborators; nothing is shown until ``start``."""
        self._windows, self._assistant, self._about_to_quit = windows, assistant, about_to_quit
        self._login = login if login is not None else LaunchAtLogin()
        self._icon_type, self._quit = icon_type, quit_application
        self._ask, self._tell = ask or ask_user, tell or tell_user
        self._menu: QMenu | None = None
        self._start_action: QAction | None = None
        self._icon: Any = None
        self._quitting = False
        self._explained = False

    def start(self) -> bool:
        """Show the icon and take over closing; without a tray, change nothing and return ``False``."""
        if not tray_available():
            _LOGGER.info("Tray not available; closing the window ends KYRON.")
            return False
        self._menu = QMenu()
        self._menu.addAction(OPEN, self._windows.show_window)
        self._start_action = QAction(START, self._menu)
        self._start_action.setCheckable(True)
        self._start_action.triggered.connect(self._switch_start)
        self._menu.addAction(self._start_action)
        self._menu.addAction(EXIT, self.exit)
        self._menu.aboutToShow.connect(self._refresh)
        self._icon = self._icon_type(_icon(), self._menu, TOOLTIP, self._windows.show_window)
        self._about_to_quit.connect(self._on_quit)
        self._windows.set_close_handler(self._on_close)
        self._windows.set_rest_handler(self.rest)
        QApplication.setQuitOnLastWindowClosed(False)
        self._icon.show()
        _LOGGER.info("Tray ready.")
        return True

    def rest(self) -> bool:
        """Hide the window; return ``False`` if there is no tray to come back from."""
        if self._icon is None or self._quitting:
            return False
        self._windows.hide_window()
        self._explain_once()
        return True

    def exit(self) -> None:
        """End KYRON through the existing shutdown sequence; ask first while a mission is active."""
        if self._quitting:
            return
        if self._assistant.missions().active is not None and not self._ask(MISSION_QUESTION):
            return
        self._on_quit()  # before quit(): Qt closes the windows first, and they must accept it
        self._quit()

    def _on_close(self) -> bool:
        """Return whether closing was turned into hiding."""
        return self.rest()

    def _on_quit(self) -> None:
        self._quitting = True
        if self._icon is not None:
            self._icon.hide()

    def _refresh(self) -> None:
        if self._start_action is not None:
            self._start_action.setChecked(self._login.state() is LoginState.ON)

    def _switch_start(self) -> None:
        if self._login.state() is LoginState.ON:
            state = self._login.switch_off()
        else:
            state = self._login.switch_on()
        if state in _PROBLEMS:
            self._tell(_PROBLEMS[state])
        if self._start_action is not None:
            self._start_action.setChecked(state is LoginState.ON)

    def _explain_once(self) -> None:
        if self._explained:
            return
        self._explained = True
        marker = default_folder() / MARKER_NAME
        try:
            if marker.exists():
                return
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.write_text(json.dumps({"explained": True}), encoding="utf-8")
        except OSError as error:
            _LOGGER.warning("Tray marker not saved: %s.", type(error).__name__)
        self._icon.explain(EXPLANATION)
