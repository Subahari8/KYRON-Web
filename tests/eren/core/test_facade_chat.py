"""AI-010 chat through the EREN facade (FR-AI-06 to FR-AI-13; §5 integration, privacy, threading; AA-2, AA-6).

The real Brain decides; only ``NOT_UNDERSTOOD`` text reaches the chat model,
here a fake Ollama transport (no network).
"""

from __future__ import annotations

import json
import logging
import threading
import time
import urllib.error
from collections.abc import Iterator
from pathlib import Path

import pytest

from eren.ai.config import AIConfig
from eren.ai.ollama_provider import OllamaProvider
from eren.ai.service import AIService
from eren.brain.brain import Brain
from eren.brain.knowledge import KnowledgeBase
from eren.conversation.handler import RequestHandler
from eren.core.contracts import ErenRequest, ErenResult, ResultStatus
from eren.core.facade import CHAT_KIND, WORKER_NAME, ErenFacade, create_default_facade
from eren.execution.history import MissionStore
from eren.memory.session import SessionCache
from tests.eren.ai.fake_ollama import PRIVATE_TEXT, FakeOllama
from tests.eren.core.test_facade import WAIT, Recorder

BRAIN = Brain(KnowledgeBase())

# Commands and other Brain outcomes from M3–M8 that must never reach the chat model (FR-AI-13).
GOLDEN = [
    "start recording minecraft", "stop recording", "switch to gameplay scene", "mark this as boss fight",
    "create a red cube in blender", "open godot", "run godot", "don't start recording",
    "open", "create", "start recording please now",
]


class TrackingOllama(FakeOllama):
    """Records the calling thread; can block until released."""

    def __init__(self) -> None:
        super().__init__()
        self.threads: list[str] = []
        self.entered = threading.Event()
        self.release: threading.Event | None = None

    def __call__(self, request, timeout):  # type: ignore[override]
        self.threads.append(threading.current_thread().name)
        self.entered.set()
        if self.release is not None:
            self.release.wait(WAIT)
        return super().__call__(request, timeout)


@pytest.fixture
def facades() -> Iterator[list[ErenFacade]]:
    created: list[ErenFacade] = []
    yield created
    for facade in created:
        facade.stop()


def chat_facade(facades: list[ErenFacade], fake: FakeOllama, *, stop_timeout: float = 2.0,
                session: SessionCache | None = None) -> ErenFacade:
    service = AIService(lambda c: OllamaProvider(c.base_url, urlopen=fake), lambda: AIConfig())
    facade = ErenFacade(RequestHandler(BRAIN), stop_timeout=stop_timeout, chat=service, session=session)
    facades.append(facade)
    facade.start()
    return facade


def ask(facade: ErenFacade, text: str) -> ErenResult:
    recorder = Recorder()
    facade.add_observer(recorder)
    facade.submit(ErenRequest(text))
    assert recorder.done.wait(WAIT)
    facade.remove_observer(recorder)
    return recorder.results[-1]


def test_free_text_is_answered_by_the_chat_model_on_the_worker(facades: list[ErenFacade]) -> None:
    fake = TrackingOllama()
    result = ask(chat_facade(facades, fake), "hello there, how are you?")
    assert (result.status, result.kind, result.message) == (ResultStatus.COMPLETED, CHAT_KIND, "Hello, I am EREN.")
    assert fake.threads == [WORKER_NAME]
    body = fake.requests[0][2]
    assert body["model"] == "llama3.2:3b" and body["stream"] is False
    assert [m["role"] for m in body["messages"]] == ["system", "user"]
    assert body["messages"][-1]["content"] == "hello there, how are you?"


def test_follow_up_carries_the_previous_exchange(facades: list[ErenFacade]) -> None:
    fake = TrackingOllama()
    facade = chat_facade(facades, fake)
    ask(facade, "tell me about saturn")
    fake.answer = "It has rings."
    ask(facade, "and its moons?")
    messages = fake.requests[1][2]["messages"]
    assert [(m["role"], m["content"]) for m in messages[1:]] == [
        ("user", "tell me about saturn"), ("assistant", "Hello, I am EREN."), ("user", "and its moons?")]


@pytest.mark.parametrize("text", GOLDEN)
def test_brain_outcomes_are_unchanged_and_never_reach_the_model(facades: list[ErenFacade], text: str) -> None:
    fake = TrackingOllama()
    with_chat = ask(chat_facade(facades, fake), text)
    plain = ErenFacade(RequestHandler(BRAIN))
    facades.append(plain)
    plain.start()
    without_chat = ask(plain, text)
    assert (with_chat.status, with_chat.kind, with_chat.message) == (without_chat.status, without_chat.kind, without_chat.message)
    assert fake.requests == [] and with_chat.kind != CHAT_KIND


def test_mission_commands_still_create_missions_with_chat_composed(facades: list[ErenFacade], tmp_path: Path) -> None:
    facade = create_default_facade(mission_store=MissionStore(tmp_path / "missions.json"), files_root=tmp_path / "files")
    facades.append(facade)
    facade.start()
    assert ask(facade, "switch to gameplay scene").kind == "mission_created"


@pytest.mark.parametrize("failure, status, start", [
    (urllib.error.URLError(ConnectionRefusedError()), ResultStatus.UNSUPPORTED, "EREN's AI model isn't available: Ollama is not running."),
    (TimeoutError("slow"), ResultStatus.ERROR, "EREN's AI model did not answer within 60 seconds."),
    (urllib.error.HTTPError("u", 500, "x", {}, None), ResultStatus.ERROR, "EREN's AI model could not answer (HTTP 500)."),  # type: ignore[arg-type]
])
def test_failures_give_the_specified_messages_and_are_not_remembered(facades, failure, status, start) -> None:
    fake = TrackingOllama()
    session = SessionCache()
    facade = chat_facade(facades, fake, session=session)
    fake.fail = failure
    result = ask(facade, "what is the weather like")
    assert (result.status, result.kind) == (status, CHAT_KIND) and result.message.startswith(start)
    assert len(session) == 0


def test_missing_model_message_names_the_model(facades: list[ErenFacade]) -> None:
    fake = TrackingOllama()
    fake.models = ["qwen2.5-coder:7b"]
    result = ask(chat_facade(facades, fake), "tell me a joke")
    assert result.status is ResultStatus.UNSUPPORTED
    assert result.message == "The AI model 'llama3.2:3b' isn't installed in Ollama. Install it with: ollama pull llama3.2:3b"


def test_default_facade_refuses_cleanly_without_ollama(facades: list[ErenFacade], tmp_path: Path) -> None:
    # AI-011 (M9-D4 superseded within scope): the default facade composes the AI runtime. In tests no Ollama is
    # reachable (port 11434 refused) and the default install path does not exist, so the runtime settles on
    # NOT_INSTALLED and a chat is refused cleanly with that approved status text (O-4).
    from eren.ai.runtime import PREPARING, RuntimeState, RuntimeStatus
    facade = create_default_facade(mission_store=MissionStore(tmp_path / "missions.json"), files_root=tmp_path / "files")
    facades.append(facade)
    facade.start()
    deadline = time.monotonic() + 5
    while facade.ai_status().state in PREPARING and time.monotonic() < deadline:
        time.sleep(0.01)
    assert facade.ai_status().state is RuntimeState.NOT_INSTALLED
    result = ask(facade, "hello there")
    expected = RuntimeStatus(RuntimeState.NOT_INSTALLED, "llama3.2:3b").text
    assert (result.status, result.kind, result.message) == (ResultStatus.UNSUPPORTED, CHAT_KIND, expected)


def test_chat_model_comes_from_ai_json(facades: list[ErenFacade], isolated_local_app_data: Path) -> None:
    (isolated_local_app_data / "KYRON").mkdir(parents=True, exist_ok=True)
    (isolated_local_app_data / "KYRON" / "ai.json").write_text(json.dumps({"models": {"chat": "qwen2.5-coder:7b"}}), encoding="utf-8")
    fake = TrackingOllama()
    facade = ErenFacade(RequestHandler(BRAIN), chat=AIService(lambda c: OllamaProvider(c.base_url, urlopen=fake)))
    facades.append(facade)
    facade.start()
    ask(facade, "hi there friend")
    assert fake.requests[0][2]["model"] == "qwen2.5-coder:7b"


def test_conversation_text_never_logged_nor_in_mission_history(facades: list[ErenFacade], tmp_path: Path, caplog) -> None:
    caplog.set_level(logging.DEBUG)
    store_path = tmp_path / "missions.json"
    fake = TrackingOllama()
    fake.answer = "Answer containing " + PRIVATE_TEXT
    service = AIService(lambda c: OllamaProvider(c.base_url, urlopen=fake), lambda: AIConfig())
    facade = create_default_facade(mission_store=MissionStore(store_path), files_root=tmp_path / "files")
    facade._chat, facade._session = service, SessionCache()  # noqa: SLF001 - inject the fake into the default composition
    facades.append(facade)
    facade.start()
    assert ask(facade, PRIVATE_TEXT).kind == CHAT_KIND
    fake.fail = urllib.error.URLError(ConnectionRefusedError())
    ask(facade, PRIVATE_TEXT + " again")
    assert PRIVATE_TEXT not in caplog.text
    assert facade.missions().history == () or all(PRIVATE_TEXT not in str(m) for m in facade.missions().history)
    assert not store_path.exists() or PRIVATE_TEXT not in store_path.read_text(encoding="utf-8")


def test_pending_chat_is_abandoned_within_the_stop_bound_and_discarded(facades: list[ErenFacade]) -> None:
    fake = TrackingOllama()
    fake.release = threading.Event()
    session = SessionCache()
    facade = chat_facade(facades, fake, stop_timeout=0.3, session=session)
    recorder = Recorder()
    facade.add_observer(recorder)
    facade.submit(ErenRequest("a long question"))
    assert fake.entered.wait(WAIT)
    started = time.monotonic()
    facade.stop()
    assert time.monotonic() - started < 1.5  # the existing bound, not the model timeout
    fake.release.set()
    time.sleep(0.3)
    assert all(r.kind != CHAT_KIND for r in recorder.results)  # AA-6: the answer is discarded
    assert len(session) == 0


def test_session_is_cleared_when_the_facade_stops(facades: list[ErenFacade]) -> None:
    session = SessionCache()
    facade = chat_facade(facades, TrackingOllama(), session=session)
    ask(facade, "remember this conversation")
    assert len(session) == 1
    facade.stop()
    assert len(session) == 0


def test_chat_writes_nothing_under_the_kyron_data_folder(facades: list[ErenFacade], isolated_local_app_data: Path) -> None:
    """Spec §5 privacy: chat only reads ``ai.json``; no file under ``%LOCALAPPDATA%\\KYRON`` is created or changed."""
    kyron = isolated_local_app_data / "KYRON"
    kyron.mkdir(parents=True, exist_ok=True)
    (kyron / "ai.json").write_text(json.dumps({"timeout_seconds": 30}), encoding="utf-8")
    facade = create_default_facade()
    fake = TrackingOllama()
    fake.answer = "Answer containing " + PRIVATE_TEXT
    facade._chat = AIService(lambda c: OllamaProvider(c.base_url, urlopen=fake))  # noqa: SLF001 - fake transport, real ai.json
    facade._session = SessionCache()  # noqa: SLF001
    facades.append(facade)
    facade.start()

    def snapshot() -> dict[str, bytes]:
        return {str(p.relative_to(isolated_local_app_data)): p.read_bytes() for p in isolated_local_app_data.rglob("*") if p.is_file()}

    before = snapshot()
    assert ask(facade, PRIVATE_TEXT).kind == CHAT_KIND
    assert ask(facade, "and a follow-up").kind == CHAT_KIND
    facade.stop()
    after = snapshot()
    assert after == before
    assert all(PRIVATE_TEXT.encode() not in content for content in after.values())
