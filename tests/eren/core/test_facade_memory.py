"""MM-004 through the EREN facade (FR-MM-06 to FR-MM-09, FR-MM-20 to FR-MM-22; AA-M1, AA-M5).

T-01 to T-05, T-18 and T-20 to T-24, plus privacy and threading. The real
Brain decides first; chat goes to a fake Ollama transport (no network).
"""

from __future__ import annotations

import builtins
import io
import json
import logging
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

import eren.core.facade as facade_module
import eren.memory
from eren.ai.config import AIConfig
from eren.ai.ollama_provider import OllamaProvider
from eren.ai.service import AIService
from eren.conversation.handler import OutcomeKind, RequestHandler
from eren.core.contracts import CHAT_RESULT_KIND, MEMORY_RESULT_KIND, ErenRequest, ErenResult, ResultStatus
from eren.core.facade import WORKER_NAME, ErenFacade, create_default_facade
from eren.execution.history import MissionStore
from eren.memory.session import SessionCache
from eren.memory.user_memory import UserMemory
from tests.eren.ai.fake_ollama import PRIVATE_TEXT
from tests.eren.core.test_facade import WAIT, Recorder
from tests.eren.core.test_facade_chat import BRAIN, GOLDEN, TrackingOllama

HANDLER = RequestHandler(BRAIN)
MEMORY_COMMANDS = ["remember my favourite colour is black", "what is my favourite colour", "what do you remember",
                   "forget my favourite colour", "remember my", "what is my", "forget my"]


@pytest.fixture
def facades() -> Iterator[list[ErenFacade]]:
    created: list[ErenFacade] = []
    yield created
    for facade in created:
        facade.stop()


def build(facades: list[ErenFacade], tmp_path: Path, fake: TrackingOllama | None = None, *,
          session: SessionCache | None = None, memory: UserMemory | None = None) -> ErenFacade:
    fake = fake if fake is not None else TrackingOllama()
    service = AIService(lambda c: OllamaProvider(c.base_url, urlopen=fake), lambda: AIConfig())
    memory = memory if memory is not None else UserMemory(tmp_path / "memory" / "user_memory.json")
    facade = ErenFacade(HANDLER, chat=service, session=session, memory=memory)
    facades.append(facade)
    facade.start()
    return facade


def plain(facades: list[ErenFacade]) -> ErenFacade:
    facade = ErenFacade(HANDLER)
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


class ParseSpy:
    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.calls: list[str] = []
        real = facade_module.parse_memory_command

        def spy(text: str) -> object:
            self.calls.append(text)
            return real(text)

        monkeypatch.setattr(facade_module, "parse_memory_command", spy)


# -- T-01 to T-05 routing (AA-M1) --------------------------------------------------------------


@pytest.mark.parametrize("text", GOLDEN + ["open godot", "Remember to open Godot tomorrow."])
def test_t01_brain_understood_requests_are_unchanged(facades, tmp_path, monkeypatch, text: str) -> None:
    spy = ParseSpy(monkeypatch)
    fake = TrackingOllama()
    with_memory = ask(build(facades, tmp_path, fake), text)
    without = ask(plain(facades), text)
    assert (with_memory.status, with_memory.kind, with_memory.message) == (without.status, without.kind, without.message)
    assert with_memory.kind != MEMORY_RESULT_KIND and fake.requests == []
    if HANDLER.handle(text).kind is not OutcomeKind.NOT_UNDERSTOOD:
        assert spy.calls == []


@pytest.mark.parametrize("text", GOLDEN + MEMORY_COMMANDS + ["hello there", "remember to call mum", "open godot"])
def test_t02_parser_runs_once_and_only_after_not_understood(facades, tmp_path, monkeypatch, text: str) -> None:
    spy = ParseSpy(monkeypatch)
    ask(build(facades, tmp_path), text)
    expected = 1 if HANDLER.handle(text).kind is OutcomeKind.NOT_UNDERSTOOD else 0
    assert len(spy.calls) == expected


@pytest.mark.parametrize("text", MEMORY_COMMANDS + ["REMEMBER THAT MY Car is red!", "what\u2019s my car?",
                                                    "What do you remember about me"])
def test_t03_recognized_commands_are_memory_results(facades, tmp_path, text: str) -> None:
    fake = TrackingOllama()
    result = ask(build(facades, tmp_path, fake), text)
    assert result.kind == MEMORY_RESULT_KIND and fake.requests == []


@pytest.mark.parametrize("text", ["remember when we talked", "remember to call mum", "remember this conversation",
                                  "remember my birthday party was fun"])
def test_t04_ordinary_remember_reaches_chat(facades, tmp_path, text: str) -> None:
    fake = TrackingOllama()
    result = ask(build(facades, tmp_path, fake), text)
    assert result.kind == CHAT_RESULT_KIND and len(fake.requests) == 1
    assert fake.requests[0][2]["messages"][-1]["content"] == text


def test_t04_remember_to_open_godot_keeps_its_brain_outcome(facades, tmp_path) -> None:
    text = "Remember to open Godot tomorrow."
    assert HANDLER.handle(text).kind is OutcomeKind.UNDERSTOOD  # C-1: unchanged Brain behaviour since M7
    assert ask(build(facades, tmp_path), text).kind == ask(plain(facades), text).kind


@pytest.mark.parametrize("text", ["forget it", "forget about it", "recall my birthday", "what do you remember about saturn"])
def test_t05_ordinary_forget_and_recall_reach_chat(facades, tmp_path, text: str) -> None:
    fake = TrackingOllama()
    assert ask(build(facades, tmp_path, fake), text).kind == CHAT_RESULT_KIND and len(fake.requests) == 1


def test_t06_t07_help_reads_and_writes_nothing(facades, tmp_path, monkeypatch) -> None:
    memory = UserMemory(tmp_path / "memory" / "user_memory.json")

    def no_load() -> None:
        raise AssertionError("help must not read the store")

    monkeypatch.setattr(memory, "_load", no_load)
    facade = build(facades, tmp_path, memory=memory)
    for text, message in [("remember my colour is", "To save a fact, say: remember my favourite colour is black."),
                          ("remember my", "To save a fact, say: remember my favourite colour is black."),
                          ("what is my", "To recall a fact, say: what is my favourite colour."),
                          ("forget my", "To remove a fact, say: forget my favourite colour.")]:
        result = ask(facade, text)
        assert (result.status, result.reason, result.message) == (ResultStatus.UNSUPPORTED, "help", message)
    assert not memory.path.parent.exists()


# -- T-18, T-20 to T-22 isolation (M10-D2; AA-M3, AA-M5) --------------------------------------


def test_t18_no_automatic_chat_memory_injection(facades, tmp_path) -> None:
    fake = TrackingOllama()
    facade = build(facades, tmp_path, fake)
    ask(facade, f"remember my secret phrase is {PRIVATE_TEXT}")
    assert ask(facade, "tell me what you know about me").kind == CHAT_RESULT_KIND
    body = json.dumps(fake.requests[0][2])
    assert PRIVATE_TEXT not in body and "secret phrase" not in body


def test_t20_session_cache_is_unchanged(facades, tmp_path) -> None:
    session = SessionCache()
    facade = build(facades, tmp_path, session=session)
    ask(facade, "hello there")
    before = session.messages()
    for text in MEMORY_COMMANDS:
        ask(facade, text)
    assert session.messages() == before and len(session) == 1


def test_t21_no_mission_is_created(facades, tmp_path) -> None:
    store = tmp_path / "missions.json"
    facade = create_default_facade(mission_store=MissionStore(store), files_root=tmp_path / "files")
    facades.append(facade)
    facade.start()
    before_bytes = store.read_bytes() if store.exists() else None
    for text in MEMORY_COMMANDS:
        assert ask(facade, text).kind == MEMORY_RESULT_KIND
    view = facade.missions()
    assert view.active is None and view.queued == () and view.history == ()
    assert (store.read_bytes() if store.exists() else None) == before_bytes


def test_t22_no_chat_transport_delivery(facades, tmp_path) -> None:
    fake = TrackingOllama()
    facade = build(facades, tmp_path, fake)
    for text in MEMORY_COMMANDS:
        ask(facade, text)
    assert fake.requests == []


# -- T-23 legacy file (M10-D1) ----------------------------------------------------------------


def test_t23_no_memory_module_refers_to_the_legacy_folder() -> None:
    folder = Path(eren.memory.__file__).parent
    for source in folder.glob("*.py"):
        text = source.read_text(encoding="utf-8").lower()
        assert "c:\\eren" not in text and "c:/eren" not in text and "eren\\memory\\memory.json" not in text, source


def test_t23_memory_commands_open_no_legacy_path(facades, tmp_path, monkeypatch) -> None:
    opened: list[str] = []
    real_open = builtins.open

    def recording_open(file, *args, **kwargs):  # type: ignore[no-untyped-def]
        opened.append(str(file))
        return real_open(file, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", recording_open)
    monkeypatch.setattr(io, "open", recording_open)  # pathlib reads through io.open
    facade = create_default_facade(mission_store=MissionStore(tmp_path / "missions.json"), files_root=tmp_path / "files")
    facades.append(facade)
    facade.start()
    for text in MEMORY_COMMANDS:
        ask(facade, text)
    assert any(p.endswith("user_memory.json") for p in opened) and any(p.endswith(".tmp") for p in opened)
    assert not any(p.lower().replace("/", "\\").startswith("c:\\eren") for p in opened)


# -- T-24 result contract (AA-M5) --------------------------------------------------------------

CONTRACT = [
    ("remember my a is 1", ResultStatus.COMPLETED, "saved", "I'll remember your a."),
    ("remember my a is 2", ResultStatus.COMPLETED, "updated", "I've updated your a."),
    ("what is my a", ResultStatus.COMPLETED, "recalled", "Your a is 2."),
    ("remember my b c is 3", ResultStatus.COMPLETED, "saved", "I'll remember your b c."),
    ("remember my b d is 4", ResultStatus.COMPLETED, "saved", "I'll remember your b d."),
    ("what is my b", ResultStatus.COMPLETED, "recalled_several", "Your b c is 3; your b d is 4."),
    ("what is my zz", ResultStatus.COMPLETED, "not_found", "I don't remember your zz."),
    ("forget my a", ResultStatus.COMPLETED, "forgotten", "I've forgotten your a."),
    ("forget my a", ResultStatus.COMPLETED, "not_found", "I don't remember your a."),
    ("what do you remember", ResultStatus.COMPLETED, "listed", "I remember: b c is 3; b d is 4."),
    ("remember my", ResultStatus.UNSUPPORTED, "help", "To save a fact, say: remember my favourite colour is black."),
    ("remember my k is " + "v" * 501, ResultStatus.UNSUPPORTED, "too_long",
     "That fact is too long to remember (key up to 80 characters, value up to 500)."),
]


def test_t24_result_contract(facades, tmp_path) -> None:
    assert MEMORY_RESULT_KIND == "memory" and CHAT_RESULT_KIND == "chat"
    facade = build(facades, tmp_path)
    assert ask(facade, "what do you remember").reason == "empty"
    for text, status, reason, message in CONTRACT:
        result = ask(facade, text)
        assert (result.kind, result.status, result.reason, result.message, result.error) == (
            MEMORY_RESULT_KIND, status, reason, message, None), text
    assert ask(facade, "hello there").kind == CHAT_RESULT_KIND  # M9 contract unchanged


def test_t24_unusable_store_and_save_failure_statuses(facades, tmp_path, monkeypatch) -> None:
    memory = UserMemory(tmp_path / "memory" / "user_memory.json")
    facade = build(facades, tmp_path, memory=memory)
    memory.path.parent.mkdir(parents=True)
    memory.path.write_bytes(b"{bad")
    result = ask(facade, "what is my a")
    assert (result.status, result.reason) == (ResultStatus.UNSUPPORTED, "store_unreadable")
    memory.path.unlink()

    def locked(source: object, target: object) -> None:
        raise PermissionError("locked")

    monkeypatch.setattr("eren.memory.user_memory.os.replace", locked)
    result = ask(facade, "remember my a is 1")
    assert (result.status, result.reason, result.error) == (ResultStatus.ERROR, "save_failed", "PermissionError")


# -- privacy and threading (FR-MM-20, FR-MM-22) -----------------------------------------------


def test_keys_values_and_paths_never_logged(facades, tmp_path, monkeypatch, caplog) -> None:
    caplog.set_level(logging.DEBUG)
    memory = UserMemory(tmp_path / "memory" / "user_memory.json")
    facade = build(facades, tmp_path, memory=memory)
    for text in (f"remember my {PRIVATE_TEXT} is {PRIVATE_TEXT}", f"what is my {PRIVATE_TEXT}",
                 "what do you remember", f"forget my {PRIVATE_TEXT}"):
        ask(facade, text)
    memory.path.write_bytes(json.dumps({"format": "kyron-user-memory", "format_version": 1,
                                        "facts": [{"key": PRIVATE_TEXT, "value": "x", "extra": 1}]}).encode())
    ask(facade, f"what is my {PRIVATE_TEXT}")
    memory.path.unlink()
    monkeypatch.setattr("eren.memory.user_memory.os.replace", lambda s, t: (_ for _ in ()).throw(OSError(PRIVATE_TEXT)))
    ask(facade, f"remember my {PRIVATE_TEXT} is {PRIVATE_TEXT}")
    assert "memory: remember" in caplog.text and "invalid_facts" in caplog.text and "save_failed" in caplog.text
    assert PRIVATE_TEXT not in caplog.text and str(tmp_path) not in caplog.text


def test_store_access_happens_on_the_request_worker_and_stop_completes(facades, tmp_path, monkeypatch) -> None:
    memory = UserMemory(tmp_path / "memory" / "user_memory.json")
    threads: list[str] = []
    real_load = memory._load  # noqa: SLF001

    def tracking_load():  # type: ignore[no-untyped-def]
        threads.append(threading.current_thread().name)
        return real_load()

    monkeypatch.setattr(memory, "_load", tracking_load)
    facade = build(facades, tmp_path, memory=memory)
    for text in MEMORY_COMMANDS:
        ask(facade, text)
    assert threads and set(threads) == {WORKER_NAME}
    facade.stop()
    assert facade.status().state.value == "stopped"
