"""The Home conversation transcript (AI-010 FR-AI-09; Owner decision M9-D5; Architecture Authority AA-5).

A minimal, read-only view of the current session's chat: each exchange is
the user's message, then EREN's answer or refusal, newest last. At most
``MAX_ENTRIES`` entries are shown (the oldest are dropped). Text is shown as
**plain text** only (``QPlainTextEdit``), so HTML or Markdown is never
rendered. The text lives only in this widget, in memory: nothing is saved,
and the transcript is empty when KYRON starts. A dedicated Chat workspace is
not part of M9.
"""

from __future__ import annotations

from PyQt6.QtWidgets import QFrame, QLabel, QPlainTextEdit, QVBoxLayout

MAX_ENTRIES = 50
TITLE = "Conversation with EREN"
EMPTY_HINT = "Ask EREN anything below. This conversation is not saved."
USER_LABEL = "You"
EREN_LABEL = "EREN"


class ConversationView(QFrame):
    """A read-only, current-session chat transcript."""

    def __init__(self) -> None:
        """Build an empty transcript."""
        super().__init__()
        self.setObjectName("conversationView")
        self._entries: list[tuple[str, str]] = []
        self.title = QLabel(TITLE)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setPlaceholderText(EMPTY_HINT)
        self.text.setAccessibleName(TITLE)
        self.text.setMinimumHeight(140)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addWidget(self.title)
        layout.addWidget(self.text)

    def add_exchange(self, user_text: str, answer: str) -> None:
        """Append the user's message and EREN's answer, keeping at most ``MAX_ENTRIES`` entries."""
        self._entries.append((USER_LABEL, user_text))
        self._entries.append((EREN_LABEL, answer))
        self._refresh()

    def _refresh(self) -> None:
        del self._entries[: max(0, len(self._entries) - MAX_ENTRIES)]
        self.text.setPlainText("\n\n".join(f"{speaker}: {content}" for speaker, content in self._entries))
        scroll = self.text.verticalScrollBar()
        if scroll is not None:
            scroll.setValue(scroll.maximum())

    def add_eren_message(self, text: str) -> None:
        """Append one message from EREN, such as the start-up briefing (M14 FR-ST-14)."""
        self._entries.append((EREN_LABEL, text))
        self._refresh()

    def entries(self) -> list[tuple[str, str]]:
        """Return a copy of the entries shown, oldest first."""
        return list(self._entries)

    def clear(self) -> None:
        """Remove every entry."""
        self._entries.clear()
        self.text.clear()
