"""MM-004 in the shell (FR-MM-08; M10-D4; AA-M5): T-19, memory answers use the feedback line only."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from desktop.ui.main_window import MainWindow
from desktop.ui.unified_input import InputState
from eren.ai.config import AIConfig
from eren.ai.ollama_provider import OllamaProvider
from eren.ai.service import AIService
from eren.conversation.handler import RequestHandler
from eren.core.facade import ErenFacade
from eren.memory.user_memory import UserMemory
from tests.desktop.ui.test_conversation import BRAIN, GatedOllama, type_and_send
from tests.desktop.ui.test_eren_integration import _wait_for


@pytest.fixture
def facades() -> Iterator[list[ErenFacade]]:
    created: list[ErenFacade] = []
    yield created
    for facade in created:
        facade.stop()


def shell(facades: list[ErenFacade], tmp_path: Path, fake: GatedOllama) -> MainWindow:
    service = AIService(lambda c: OllamaProvider(c.base_url, urlopen=fake), lambda: AIConfig())
    facade = ErenFacade(RequestHandler(BRAIN), chat=service, memory=UserMemory(tmp_path / "user_memory.json"))
    facades.append(facade)
    facade.start()
    return MainWindow(assistant=facade)


def answered(window: MainWindow, text: str) -> None:
    type_and_send(window, text)
    assert _wait_for(lambda: window.unified_input.state() is not InputState.PROCESSING)


def test_t19_memory_answers_use_the_feedback_line_and_leave_the_transcript(facades, tmp_path) -> None:
    fake = GatedOllama()
    window = shell(facades, tmp_path, fake)
    assert window.conversation is not None
    answered(window, "hello there")
    transcript = window.conversation.entries()
    assert len(transcript) == 2

    answered(window, "remember my favourite colour is black")
    assert window.unified_input.state() is InputState.COMPLETED
    assert window.unified_input.feedback.text() == "I'll remember your favourite colour."
    answered(window, "what do you remember")
    assert window.unified_input.feedback.text() == "I remember: favourite colour is black."
    answered(window, "remember my")
    assert window.unified_input.state() is InputState.UNSUPPORTED
    assert window.unified_input.feedback.text() == "To save a fact, say: remember my favourite colour is black."

    assert window.conversation.entries() == transcript  # unchanged by memory commands
    assert len(fake.requests) == 1  # only "hello there" reached the chat transport
