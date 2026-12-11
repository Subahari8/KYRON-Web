"""Minimal WindowManager tests (RT-004 M1-FR-002; M1-T-UI-008 to M1-T-UI-010)."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QMainWindow

from desktop.ui.main_window import MainWindow
from desktop.ui.theme_manager import ThemeManager
from desktop.ui.window_manager import WindowManager
from shared.configuration.config_manager import ConfigManager
from tests.qt_app import APPLICATION


def _config(tmp_path: Path, *, maximize: bool = False) -> ConfigManager:
    settings = tmp_path / "settings.json"
    settings.write_text(
        json.dumps(
            {
                "window": {
                    "title": "KYRON Test",
                    "width": 1024,
                    "height": 768,
                    "maximize": maximize,
                },
            },
        ),
        encoding="utf-8",
    )
    config = ConfigManager(settings)
    config.load()
    return config


@pytest.fixture
def windows() -> Iterator[WindowManager]:
    manager = WindowManager()
    yield manager
    if manager.window is not None:
        manager.window.close()
        manager.window.deleteLater()
    APPLICATION.processEvents()


def test_no_window_before_creation() -> None:
    assert WindowManager().window is None


# M1-T-UI-008


def test_title_and_size_come_from_configuration(
    tmp_path: Path,
    windows: WindowManager,
) -> None:
    windows.create_main_window(_config(tmp_path), ThemeManager())

    window = windows.window
    assert window is not None
    assert window.windowTitle() == "KYRON Test"
    assert window.width() == 1024
    assert window.height() == 768


# M1-T-UI-009


def test_window_is_shown_with_the_placeholder_central_widget(
    tmp_path: Path,
    windows: WindowManager,
) -> None:
    windows.create_main_window(_config(tmp_path), ThemeManager())

    window = windows.window
    assert isinstance(window, QMainWindow)
    assert isinstance(window.centralWidget(), MainWindow)
    assert window.isVisible()


# M1-T-UI-010


def test_theme_background_is_applied_and_maximize_is_not(
    tmp_path: Path,
    windows: WindowManager,
) -> None:
    windows.create_main_window(_config(tmp_path, maximize=True), ThemeManager())

    window = windows.window
    assert window is not None
    assert "#000109" in window.styleSheet()
    assert window.styleSheet() == "QMainWindow { background: #000109; }"
    assert not window.isMaximized()


def test_no_shell_chrome_is_created(tmp_path: Path, windows: WindowManager) -> None:
    windows.create_main_window(_config(tmp_path), ThemeManager())

    window = windows.window
    assert window is not None
    assert window.menuWidget() is None
    assert window.findChildren(QMainWindow) == []


def test_second_call_replaces_the_window(tmp_path: Path, windows: WindowManager) -> None:
    config = _config(tmp_path)
    windows.create_main_window(config, ThemeManager())
    first = windows.window

    windows.create_main_window(config, ThemeManager())

    assert windows.window is not None and windows.window is not first
    assert first is not None
    first.close()
    first.deleteLater()


def test_theme_without_window_mapping_is_rejected(
    tmp_path: Path,
    windows: WindowManager,
) -> None:
    class NoWindowTheme:
        def get(self, key: str, default: object = None) -> object:
            return default

    with pytest.raises(TypeError):
        windows.create_main_window(_config(tmp_path), NoWindowTheme())

    assert windows.window is None
