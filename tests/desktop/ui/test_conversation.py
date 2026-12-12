"""AI-010 Home transcript and chat in the shell (FR-AI-09, FR-AI-10; §5 UI and threading; AA-5)."""

from __future__ import annotations

import threading
from collections.abc import Iterator

import pytest

from desktop.ui.conversation_view import EREN_LABEL, MAX_ENTRIES, USER_LABEL, ConversationView
from desktop.ui.main_window import PROCESSING_MESSAGE, MainWindow
from desktop.ui.unified_input import InputState
from desktop.workspaces.home import HomeWorkspace
from eren.ai.config import AIConfig
from eren.ai.ollama_provider import OllamaProvider
from eren.ai.service import AIService
from eren.brain.brain import Brain
from eren.brain.knowledge import KnowledgeBase
from eren.conversation.handler import RequestHandler
from eren.core.facade import ErenFacade
from tests.desktop.ui.test_eren_integration import _wait_for
from tests.eren.ai.fake_ollama import FakeOllama
from tests.qt_app import APPLICATION

BRAIN = Brain(KnowledgeBase())


class GatedOllama(FakeOllama):
    """Answers only after ``release``; records the calling thread."""

    def __init__(self) -> None:
        super().__init__()
        self.release = threading.Event()
        self.release.set()
        self.threads: list[str] = []

    def __call__(self, request, timeout):  # type: ignore[override]
        self.threads.append(threading.current_thread().name)
        self.release.wait(5.0)
        return super().__call__(request, timeout)


@pytest.fixture
def facades() -> Iterator[list[ErenFacade]]:
    created: list[ErenFacade] = []
    yield created
    for facade in created:
        facade.stop()


def shell(facades: list[ErenFacade], fake: FakeOllama) -> MainWindow:
    service = AIService(lambda c: OllamaProvider(c.base_url, urlopen=fake), lambda: AIConfig())
    facade = ErenFacade(RequestHandler(BRAIN), chat=service)
    facades.append(facade)
    facade.start()
    return MainWindow(assistant=facade)


def type_and_send(window: MainWindow, text: str) -> None:
    window.unified_input.field.setText(text)
    window.unified_input.submit()


# -- the widget ----------------------------------------------------------------------------------


def test_view_is_read_only_plain_text_and_starts_empty() -> None:
    view = ConversationView()
    assert view.text.isReadOnly() and view.entries() == [] and view.text.toPlainText() == ""
    view.add_exchange("<b>bold?</b>", "*not markdown*")
    assert "<b>bold?</b>" in view.text.toPlainText() and "*not markdown*" in view.text.toPlainText()
    assert view.entries() == [(USER_LABEL, "<b>bold?</b>"), (EREN_LABEL, "*not markdown*")]


def test_view_keeps_at_most_fifty_entries_oldest_dropped() -> None:
    assert MAX_ENTRIES == 50
    view = ConversationView()
    for i in range(30):
        view.add_exchange(f"q{i}", f"a{i}")
    entries = view.entries()
    assert len(entries) == 50 and entries[0] == (USER_LABEL, "q5") and entries[-1] == (EREN_LABEL, "a29")
    view.clear()
    assert view.entries() == [] and view.text.toPlainText() == ""


def test_home_shows_the_transcript_only_when_supplied() -> None:
    view = ConversationView()
    assert HomeWorkspace(conversation=view).conversation is view
    assert HomeWorkspace().conversation is None


# -- the shell -------------------------------------------------------------------------------------


def test_chat_answer_appears_in_the_transcript_and_feedback(facades: list[ErenFacade]) -> None:
    fake = GatedOllama()
    fake.answer = "Saturn has rings.\nIt also has many moons."
    window = shell(facades, fake)
    assert window.conversation is not None and window.conversation.entries() == []
    type_and_send(window, "tell me about saturn")
    assert _wait_for(lambda: window.conversation.entries() != [])
    assert window.conversation.entries() == [(USER_LABEL, "tell me about saturn"), (EREN_LABEL, "Saturn has rings.\nIt also has many moons.")]
    assert window.unified_input.state() is InputState.COMPLETED
    assert window.unified_input.feedback.text() == "Saturn has rings."  # first line only; the full answer is in the transcript


def test_commands_do_not_enter_the_transcript(facades: list[ErenFacade]) -> None:
    window = shell(facades, GatedOllama())
    type_and_send(window, "don't start recording")
    assert _wait_for(lambda: window.unified_input.state() is not InputState.PROCESSING)
    assert window.conversation.entries() == []


def test_refusal_appears_in_the_transcript(facades: list[ErenFacade]) -> None:
    fake = GatedOllama()
    fake.models = []
    window = shell(facades, fake)
    type_and_send(window, "hello there")
    assert _wait_for(lambda: window.conversation.entries() != [])
    assert window.conversation.entries()[-1][1].startswith("The AI model 'llama3.2:3b' isn't installed")
    assert window.unified_input.state() is InputState.UNSUPPORTED


def test_ui_stays_responsive_while_the_model_thinks(facades: list[ErenFacade]) -> None:
    fake = GatedOllama()
    fake.release.clear()
    window = shell(facades, fake)
    type_and_send(window, "a slow question")
    APPLICATION.processEvents()
    assert window.unified_input.state() is InputState.PROCESSING
    assert window.unified_input.feedback.text() == PROCESSING_MESSAGE
    window.unified_input.field.setText("still typing")  # the Qt thread is free while the model call runs
    assert window.unified_input.field.text() == "still typing"
    fake.release.set()
    assert _wait_for(lambda: window.conversation.entries() != [])
    assert fake.threads == ["eren-request-worker"]
