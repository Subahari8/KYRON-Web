"""MainWindow tests (RT-004 M1-T-UI-011, M1-T-UI-012, updated for M2 Desktop UI Core).

M1 asserted a single-label placeholder with no shell API. M2 turns MainWindow
into the desktop shell, so M1-T-UI-011 now checks the central-widget role and
the KYRON wordmark, and M1-T-UI-012 keeps excluding every surface that still
belongs to later modules (missions, chat, notifications, tray, status bar and
the old workspace-service closure). The shell itself is tested in
``test_desktop_shell.py``.
"""

from __future__ import annotations

import pytest
from PyQt6.QtWidgets import QLabel, QMainWindow, QWidget

from desktop.ui.main_window import MainWindow
from tests.qt_app import APPLICATION

# M1-T-UI-011 (updated for M2)


def test_main_window_is_a_central_widget_with_the_kyron_wordmark() -> None:
    window = MainWindow()

    assert isinstance(window, QWidget)
    assert not isinstance(window, QMainWindow)
    assert "KYRON" in [label.text() for label in window.findChildren(QLabel)]
    assert APPLICATION is not None


# M1-T-UI-012 (updated for M2: "unified_input" is now an M2 surface)


@pytest.mark.parametrize(
    "attribute",
    [
        "sidebar",
        "workspace_host",
        "workspace_manager",
        "navigation_manager",
        "workspace_service",
        "status_bar",
        "chat",
        "notifications",
        "tray",
    ],
)
def test_main_window_exposes_no_later_module_api(attribute: str) -> None:
    assert not hasattr(MainWindow(), attribute)
