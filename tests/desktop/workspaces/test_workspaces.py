"""M2 workspace page tests: names, Home and placeholders."""

from __future__ import annotations

import pytest
from PyQt6.QtWidgets import QLabel, QLineEdit, QPushButton, QWidget

from desktop.workspaces.home import ORIENTATION_TEXT, HomeWorkspace
from desktop.workspaces.names import HOME, WORKSPACES
from desktop.workspaces.placeholder import UNAVAILABLE_TEXT, PlaceholderWorkspace
from tests.qt_app import APPLICATION


def test_workspace_names_are_the_seven_v1_workspaces_in_order() -> None:
    assert WORKSPACES == ("Home", "Create", "Develop", "Record", "Learn", "Projects", "System")
    assert WORKSPACES[0] == HOME


def test_home_hosts_the_given_ai_core() -> None:
    core = QWidget()
    home = HomeWorkspace(core)

    assert home.workspace_name == "Home"
    assert home.ai_core is core
    assert home.isAncestorOf(core)  # M5: inside Home's scroll area, so no longer a direct child
    assert home.orientation.text() == ORIENTATION_TEXT
    assert APPLICATION is not None


def test_home_without_ai_core_still_builds() -> None:
    home = HomeWorkspace()

    assert home.ai_core is None
    assert [label.text() for label in home.findChildren(QLabel)] == [ORIENTATION_TEXT]


def test_home_shows_no_invented_dashboard() -> None:
    home = HomeWorkspace(QWidget())

    assert home.findChildren(QPushButton) == []
    assert home.findChildren(QLineEdit) == []
    assert len(home.findChildren(QLabel)) == 1


@pytest.mark.parametrize("name", [name for name in WORKSPACES if name != HOME])
def test_placeholder_names_the_workspace_and_says_it_is_unavailable(name: str) -> None:
    page = PlaceholderWorkspace(name)

    texts = [label.text() for label in page.findChildren(QLabel)]
    assert texts == [name, UNAVAILABLE_TEXT]
    assert "not available" in UNAVAILABLE_TEXT
    assert page.findChildren(QPushButton) == []
    assert page.findChildren(QLineEdit) == []


def test_placeholder_rejects_an_empty_name() -> None:
    with pytest.raises(ValueError):
        PlaceholderWorkspace("")
