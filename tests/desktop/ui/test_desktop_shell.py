"""M2 desktop shell tests: Home, navigation, content selection, input wiring and resizing."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QMainWindow

from desktop.ui.ai_core import AiCoreVisual
from desktop.ui.main_window import MINIMUM_HEIGHT, MINIMUM_WIDTH, MainWindow
from desktop.ui.navigation import SETTINGS, SIDEBAR_WIDTH
from desktop.ui.settings_panel import SettingsPanel
from desktop.ui.theme_manager import ThemeManager
from desktop.ui.unified_input import UNAVAILABLE_MESSAGE
from desktop.ui.window_manager import WindowManager
from desktop.workspaces.home import HomeWorkspace
from desktop.workspaces.names import WORKSPACES
from desktop.workspaces.placeholder import PlaceholderWorkspace
from shared.configuration.config_manager import ConfigManager
from tests.qt_app import APPLICATION


def _config(tmp_path: Path) -> ConfigManager:
    settings = tmp_path / "settings.json"
    settings.write_text(
        json.dumps({"window": {"title": "KYRON", "width": 1400, "height": 850}}),
        encoding="utf-8",
    )
    config = ConfigManager(settings)
    config.load()
    return config


@pytest.fixture
def shell(tmp_path: Path) -> Iterator[tuple[QMainWindow, MainWindow]]:
    theme = ThemeManager()
    theme.load()
    windows = WindowManager()
    windows.create_main_window(_config(tmp_path), theme)
    window = windows.window
    assert window is not None
    central = window.centralWidget()
    assert isinstance(central, MainWindow)
    yield window, central
    window.close()
    window.deleteLater()
    APPLICATION.processEvents()


def test_shell_starts_on_home_with_the_ai_core(shell: tuple[QMainWindow, MainWindow]) -> None:
    _, main = shell

    assert main.current_destination() == "Home"
    assert main.title.text() == "Home"
    assert main.navigation.current() == "Home"
    home = main.page("Home")
    assert isinstance(home, HomeWorkspace)
    assert isinstance(home.ai_core, AiCoreVisual)
    assert home.ai_core.isVisible()
    assert main.unified_input.isVisible()


def test_keyboard_focus_goes_to_the_input(shell: tuple[QMainWindow, MainWindow]) -> None:
    _, main = shell

    assert main.focusProxy() is main.unified_input.field


def test_shell_receives_the_loaded_theme(shell: tuple[QMainWindow, MainWindow]) -> None:
    _, main = shell

    assert main.theme.name == "KYRON Dark"
    assert isinstance(main.page(SETTINGS), SettingsPanel)


def test_destinations_are_the_seven_workspaces_and_settings(
    shell: tuple[QMainWindow, MainWindow],
) -> None:
    _, main = shell

    assert main.destinations() == (*WORKSPACES, SETTINGS)
    assert main.navigation.destinations() == main.destinations()


@pytest.mark.parametrize("name", [*WORKSPACES, SETTINGS])
def test_clicking_each_destination_shows_its_page(
    shell: tuple[QMainWindow, MainWindow],
    name: str,
) -> None:
    _, main = shell

    QTest.mouseClick(main.navigation.button(name), Qt.MouseButton.LeftButton)

    assert main.current_destination() == name
    assert main.pages.currentWidget() is main.page(name)
    assert main.title.text() == name
    assert main.navigation.current() == name


@pytest.mark.parametrize("name", [n for n in WORKSPACES if n != "Home"])
def test_future_workspaces_are_placeholders(shell: tuple[QMainWindow, MainWindow], name: str) -> None:
    _, main = shell

    page = main.page(name)

    assert isinstance(page, PlaceholderWorkspace)
    assert page.workspace_name == name


def test_navigation_round_trip_returns_home(shell: tuple[QMainWindow, MainWindow]) -> None:
    _, main = shell

    for name in (*WORKSPACES, SETTINGS, "Home"):
        main.show_destination(name)

    assert main.current_destination() == "Home"


def test_unknown_destination_is_rejected(shell: tuple[QMainWindow, MainWindow]) -> None:
    _, main = shell

    with pytest.raises(KeyError):
        main.show_destination("Missions")
    assert main.current_destination() == "Home"


def test_submission_is_not_connected_to_any_backend(shell: tuple[QMainWindow, MainWindow]) -> None:
    _, main = shell
    surface = main.unified_input

    assert surface.receivers(surface.submitted) == 0
    surface.field.setText("render my scene")
    surface.submit()

    assert surface.feedback.text() == UNAVAILABLE_MESSAGE
    assert main.current_destination() == "Home"
    assert main.page("Home").ai_core.state_text() == "Idle"  # type: ignore[attr-defined]


def test_input_stays_available_on_every_destination(shell: tuple[QMainWindow, MainWindow]) -> None:
    _, main = shell

    for name in main.destinations():
        main.show_destination(name)
        assert main.unified_input.isVisible()


@pytest.mark.parametrize(("width", "height"), [(MINIMUM_WIDTH, MINIMUM_HEIGHT), (1400, 850), (1920, 1080)])
def test_layout_holds_at_reasonable_sizes(
    shell: tuple[QMainWindow, MainWindow],
    width: int,
    height: int,
) -> None:
    window, main = shell

    window.resize(width, height)
    APPLICATION.processEvents()

    assert main.navigation.width() == SIDEBAR_WIDTH
    assert main.navigation.geometry().right() < main.pages.geometry().left()
    assert main.pages.width() >= width - SIDEBAR_WIDTH - 2
    assert main.pages.height() > 0
    assert main.unified_input.geometry().top() >= main.pages.geometry().bottom()
    assert main.unified_input.geometry().bottom() <= main.height()


def test_window_cannot_shrink_below_the_minimum(shell: tuple[QMainWindow, MainWindow]) -> None:
    window, _ = shell

    window.resize(300, 200)
    APPLICATION.processEvents()

    assert window.width() >= MINIMUM_WIDTH
    assert window.height() >= MINIMUM_HEIGHT


def test_minimize_maximize_and_restore(shell: tuple[QMainWindow, MainWindow]) -> None:
    window, main = shell

    window.showMaximized()
    APPLICATION.processEvents()
    window.showNormal()
    APPLICATION.processEvents()
    window.showMinimized()
    APPLICATION.processEvents()
    window.showNormal()
    APPLICATION.processEvents()

    assert window.isVisible()
    assert main.current_destination() == "Home"
