"""M2 navigation sidebar tests."""

from __future__ import annotations

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

from desktop.ui.navigation import SETTINGS, SIDEBAR_WIDTH, NavigationBar
from desktop.workspaces.names import WORKSPACES
from tests.qt_app import APPLICATION


def test_destinations_are_the_workspaces_then_settings() -> None:
    bar = NavigationBar(WORKSPACES)

    assert bar.destinations() == (*WORKSPACES, SETTINGS)
    assert bar.width() == SIDEBAR_WIDTH
    assert bar.current() is None
    assert APPLICATION is not None


def test_click_emits_the_destination(qt_signals: list[str]) -> None:
    bar = NavigationBar(WORKSPACES)
    bar.destination_selected.connect(qt_signals.append)

    QTest.mouseClick(bar.button("Learn"), Qt.MouseButton.LeftButton)
    QTest.mouseClick(bar.button(SETTINGS), Qt.MouseButton.LeftButton)

    assert qt_signals == ["Learn", SETTINGS]


def test_only_one_destination_is_checked() -> None:
    bar = NavigationBar(WORKSPACES)

    bar.set_current("Create")
    bar.set_current("System")

    assert bar.current() == "System"
    assert [name for name in bar.destinations() if bar.button(name).isChecked()] == ["System"]


def test_set_current_does_not_emit(qt_signals: list[str]) -> None:
    bar = NavigationBar(WORKSPACES)
    bar.destination_selected.connect(qt_signals.append)

    bar.set_current("Projects")

    assert qt_signals == []


def test_buttons_take_focus_from_tab_only() -> None:
    bar = NavigationBar(WORKSPACES)

    for name in bar.destinations():
        assert bar.button(name).focusPolicy() == Qt.FocusPolicy.TabFocus


def test_keyboard_activation_emits() -> None:
    bar = NavigationBar(WORKSPACES)
    seen: list[str] = []
    bar.destination_selected.connect(seen.append)
    button = bar.button("Record")

    QTest.keyClick(button, Qt.Key.Key_Space)

    assert seen == ["Record"]


@pytest.mark.parametrize("workspaces", [(), ("Home", "Home"), ("Home", SETTINGS)])
def test_invalid_workspace_lists_are_rejected(workspaces: tuple[str, ...]) -> None:
    with pytest.raises(ValueError):
        NavigationBar(workspaces)


def test_unknown_destination_raises() -> None:
    with pytest.raises(KeyError):
        NavigationBar(WORKSPACES).set_current("Missions")


@pytest.fixture
def qt_signals() -> list[str]:
    return []
