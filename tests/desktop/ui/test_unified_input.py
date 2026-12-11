"""M2 unified input tests: validation, submission without EREN, keyboard and states."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

from desktop.ui.unified_input import (
    EMPTY_MESSAGE,
    IDLE_HINT,
    MAX_LENGTH,
    UNAVAILABLE_MESSAGE,
    InputState,
    UnifiedInput,
)
from tests.qt_app import APPLICATION


@pytest.fixture
def widget() -> Iterator[UnifiedInput]:
    surface = UnifiedInput()
    surface.show()
    yield surface
    surface.close()
    surface.deleteLater()
    APPLICATION.processEvents()


def test_starts_idle_with_hint(widget: UnifiedInput) -> None:
    assert widget.state() is InputState.IDLE
    assert widget.feedback.text() == IDLE_HINT
    assert widget.field.placeholderText()
    assert widget.field.maxLength() == MAX_LENGTH


@pytest.mark.parametrize("text", ["", "   ", "\t"])
def test_empty_input_is_rejected_and_nothing_is_emitted(widget: UnifiedInput, text: str) -> None:
    seen: list[str] = []
    widget.submitted.connect(seen.append)
    widget.field.setText(text)

    widget.submit()

    assert seen == []
    assert widget.state() is InputState.EMPTY
    assert widget.feedback.text() == EMPTY_MESSAGE
    assert widget.feedback.property("kyronState") == "empty"


def test_text_submission_emits_clears_and_says_eren_is_unavailable(widget: UnifiedInput) -> None:
    seen: list[str] = []
    widget.submitted.connect(seen.append)
    widget.field.setText("  open my last project  ")

    QTest.mouseClick(widget.send_button, Qt.MouseButton.LeftButton)

    assert seen == ["open my last project"]
    assert widget.field.text() == ""
    assert widget.state() is InputState.SUBMITTED
    assert widget.feedback.text() == UNAVAILABLE_MESSAGE
    assert "not available" in UNAVAILABLE_MESSAGE and "nothing was run" in UNAVAILABLE_MESSAGE
    assert widget.feedback.property("kyronState") == "submitted"


def test_enter_key_submits(widget: UnifiedInput) -> None:
    seen: list[str] = []
    widget.submitted.connect(seen.append)

    QTest.keyClicks(widget.field, "hello")
    QTest.keyClick(widget.field, Qt.Key.Key_Return)

    assert seen == ["hello"]
    assert widget.state() is InputState.SUBMITTED


def test_escape_clears_text_and_message(widget: UnifiedInput) -> None:
    widget.submit()
    QTest.keyClicks(widget.field, "draft")

    QTest.keyClick(widget.field, Qt.Key.Key_Escape)

    assert widget.field.text() == ""
    assert widget.feedback.text() == IDLE_HINT
    assert widget.state() in {InputState.IDLE, InputState.FOCUSED}


def test_focus_changes_between_idle_and_focused(widget: UnifiedInput) -> None:
    widget.activateWindow()
    widget.field.setFocus()
    APPLICATION.processEvents()
    if not widget.field.hasFocus():
        pytest.skip("The offscreen platform did not grant keyboard focus.")

    assert widget.state() is InputState.FOCUSED
    assert widget.feedback.property("kyronState") == "focused"

    widget.send_button.setFocus()
    APPLICATION.processEvents()
    assert widget.state() is InputState.IDLE


def test_new_submission_after_empty_recovers(widget: UnifiedInput) -> None:
    widget.submit()
    widget.field.setText("again")

    widget.submit()

    assert widget.state() is InputState.SUBMITTED
