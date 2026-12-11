"""Unified input: one text field and a Send button at the bottom of the shell.

A submission emits the text on ``submitted`` and clears the field. Without
EREN (M2) the user is told plainly that EREN is not available. With EREN (M3)
the shell connects ``submitted`` to the EREN bridge and shows EREN's answer
through ``show_feedback``. Empty or blank input is
rejected with a hint. Enter submits; Escape clears the field and the message.
"""

from __future__ import annotations

from enum import Enum

from PyQt6.QtCore import QEvent, QObject, Qt, pyqtSignal
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout

from desktop.ui.stylesheet import FEEDBACK, INPUT_BAR, INPUT_FIELD, PROP_STATE, SUBMIT_BUTTON

PLACEHOLDER_TEXT = "Type a message for EREN"
IDLE_HINT = "Press Enter to send."
EMPTY_MESSAGE = "Type something before sending."
UNAVAILABLE_MESSAGE = "EREN is not available yet, so nothing was run. Your message was not sent anywhere."
MAX_LENGTH = 2000


class InputState(str, Enum):
    """The states the unified input can show."""

    IDLE = "idle"
    FOCUSED = "focused"
    EMPTY = "empty"
    SUBMITTED = "submitted"
    # M3: shown for answers from the EREN facade.
    PROCESSING = "processing"
    COMPLETED = "completed"
    UNSUPPORTED = "unsupported"
    ERROR = "error"


class UnifiedInput(QFrame):
    """Text input surface with local validation and an explicit unavailable response."""

    submitted = pyqtSignal(str)

    def __init__(self) -> None:
        """Build the field, the Send button and the feedback line."""
        super().__init__()
        self.setObjectName(INPUT_BAR)
        self._state = InputState.IDLE

        self.field = QLineEdit()
        self.field.setObjectName(INPUT_FIELD)
        self.field.setPlaceholderText(PLACEHOLDER_TEXT)
        self.field.setMaxLength(MAX_LENGTH)
        self.field.setAccessibleName("Message for EREN")
        self.field.returnPressed.connect(self.submit)
        self.field.installEventFilter(self)

        self.send_button = QPushButton("Send")
        self.send_button.setObjectName(SUBMIT_BUTTON)
        self.send_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.send_button.clicked.connect(self.submit)

        self.feedback = QLabel(IDLE_HINT)
        self.feedback.setObjectName(FEEDBACK)
        self.feedback.setWordWrap(True)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(self.field, 1)
        row.addWidget(self.send_button)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 12, 24, 12)
        layout.setSpacing(6)
        layout.addLayout(row)
        layout.addWidget(self.feedback)

    def state(self) -> InputState:
        """Return the current input state."""
        return self._state

    def submit(self) -> None:
        """Validate and submit the current text (Enter or Send).

        Blank text sets ``EMPTY`` and keeps the field. Otherwise the stripped
        text is emitted on ``submitted``, the field is cleared and the state
        becomes ``SUBMITTED`` with the unavailable message.
        """
        text = self.field.text().strip()
        if not text:
            self._set_state(InputState.EMPTY, EMPTY_MESSAGE)
            self.field.setFocus()
            return
        self.field.clear()
        self._set_state(InputState.SUBMITTED, UNAVAILABLE_MESSAGE)
        self.submitted.emit(text)

    def show_feedback(self, state: InputState, message: str) -> None:
        """Show ``message`` in ``state`` (M3: EREN's processing, answer or error)."""
        self._set_state(state, message)

    def clear(self) -> None:
        """Clear the field and return to the idle hint (Escape)."""
        self.field.clear()
        self._set_state(InputState.FOCUSED if self.field.hasFocus() else InputState.IDLE, IDLE_HINT)

    def eventFilter(self, watched: QObject | None, event: QEvent | None) -> bool:  # noqa: N802 - Qt API
        """Track focus and handle Escape on the field."""
        if watched is self.field and event is not None:
            if event.type() == QEvent.Type.FocusIn and self._state is InputState.IDLE:
                self._set_state(InputState.FOCUSED, IDLE_HINT)
            elif event.type() == QEvent.Type.FocusOut and self._state is InputState.FOCUSED:
                self._set_state(InputState.IDLE, IDLE_HINT)
            elif (
                event.type() == QEvent.Type.KeyPress
                and isinstance(event, QKeyEvent)
                and event.key() == Qt.Key.Key_Escape
            ):
                self.clear()
                return True
        return super().eventFilter(watched, event)

    def _set_state(self, state: InputState, message: str) -> None:
        self._state = state
        self.feedback.setText(message)
        self.feedback.setProperty(PROP_STATE, state.value)
        style = self.feedback.style()
        if style is not None:
            style.unpolish(self.feedback)
            style.polish(self.feedback)
