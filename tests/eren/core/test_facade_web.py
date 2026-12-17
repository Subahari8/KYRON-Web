"""EX-004 (M12) through the EREN facade: routing order, isolation, contract and privacy.

Specification v0.1.1: T-02 to T-05, T-12 and T-13. The real Brain decides
first; a fake opener records addresses and chat uses a fake transport.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

from eren.ai.config import AIConfig
from eren.ai.ollama_provider import OllamaProvider
from eren.ai.service import AIService
from eren.conversation.handler import RequestHandler
from eren.core.contracts import CHAT_RESULT_KIND, MEMORY_RESULT_KIND, WEB_RESULT_KIND, ErenRequest, ErenResult, ResultStatus
from eren.core.facade import WORKER_NAME, ErenFacade, create_default_facade
from eren.engines.web import WebCommands
from eren.execution.history import MissionStore
from eren.execution.mission_manager import MissionManager
from eren.execution.registry import ExecutorMetadata, ExecutorRegistry, completed
from eren.memory.session import SessionCache
from eren.memory.user_memory import UserMemory
from tests.eren.core.test_facade import WAIT, Recorder
from tests.eren.core.test_facade_chat import BRAIN, GOLDEN, TrackingOllama

HANDLER = RequestHandler(BRAIN)
WEB = ["open youtube", "launch gmail", "search google for weather", "search for tea on youtube", "search google",
       "open https://example.com"]
GOLDEN_ALL = GOLDEN + [
    "open blender", "create 10 red cubes in blender", "run my godot project", "close godot", "open premiere",
    "open my premiere project", "close premiere", "open my project", "add a marker", "start recording", "find my file",
    "update files", "search for my notes", "remember my favourite colour is black", "what is my favourite colour",
    "what do you remember", "forget my favourite colour", "hello there", "what is google",
    # T-04: negated, combined and unlisted requests keep today's answers
    "don't open youtube", "never open youtube", "please do not open gmail", "open youtube and google",
    "open youtube and open blender", "open blender and search google for cats", "stop and open youtube", "close youtube",
    "open github", "play music on youtube", "search the web for cats", "go to youtube",
]


class Opener:
    def __init__(self, error: Exception | None = None) -> None:
        self.addresses: list[str] = []
        self.threads: set[str] = set()
        self.error = error

    def __call__(self, address: str) -> bool:
        self.threads.add(threading.current_thread().name)
        self.addresses.append(address)
        if self.error is not None:
            raise self.error
        return True


@pytest.fixture
def facades() -> Iterator[list[ErenFacade]]:
    created: list[ErenFacade] = []
    yield created
    for facade in created:
        facade.stop()


def build(facades, folder: Path, *, web: bool = True, opener: Opener | None = None, missions=None, session=None):
    opener, fake = opener or Opener(), TrackingOllama()
    facade = ErenFacade(HANDLER, missions=missions, session=session,
                        chat=AIService(lambda c: OllamaProvider(c.base_url, urlopen=fake), lambda: AIConfig()),
                        memory=UserMemory(folder / "memory.json"),
                        web=WebCommands(folder / "web.json", opener=opener) if web else None)
    facades.append(facade)
    facade.start()
    return facade, opener, fake


def ask(facade: ErenFacade, text: str) -> ErenResult:
    recorder = Recorder()
    facade.add_observer(recorder)
    facade.submit(ErenRequest(text))
    assert recorder.done.wait(WAIT)
    facade.remove_observer(recorder)
    return recorder.results[-1]


def test_t03_t04_golden_requests_are_identical_with_and_without_web(facades, tmp_path: Path) -> None:
    with_web, opener, chat_with = build(facades, tmp_path / "a")
    without, _, chat_without = build(facades, tmp_path / "b", web=False)
    for text in GOLDEN_ALL:
        new, old = ask(with_web, text), ask(without, text)
        assert (new.status, new.kind, new.message, new.reason, new.thought) == (
            old.status, old.kind, old.message, old.reason, old.thought), text
        assert new.kind != WEB_RESULT_KIND, text
    assert opener.addresses == [] and len(chat_with.requests) == len(chat_without.requests) > 0
    assert not (tmp_path / "a" / "web.json").exists()


@pytest.mark.parametrize("text, address", [
    ("search youtube for blender tutorials", "https://www.youtube.com/results?search_query=blender+tutorials"),
    ("search google for how to open blender", "https://www.google.com/search?q=how+to+open+blender"),
    ("search google for cats and open blender", "https://www.google.com/search?q=cats+and+open+blender"),
    ("search google for why cats do not swim", "https://www.google.com/search?q=why+cats+do+not+swim"),
    ("search youtube for how to stop recording", "https://www.youtube.com/results?search_query=how+to+stop+recording"),
    ("search for my files on google", "https://www.google.com/search?q=my+files"),
])
def test_t02_searches_with_command_words_only_search(facades, tmp_path: Path, text: str, address: str) -> None:
    manager = MissionManager(ExecutorRegistry(), MissionStore(tmp_path / "m.json"))
    facade, opener, _ = build(facades, tmp_path, missions=manager)
    result = ask(facade, text)
    assert (result.kind, result.status) == (WEB_RESULT_KIND, ResultStatus.COMPLETED) and opener.addresses == [address]
    view = facade.missions()
    assert view.active is None and view.queued == () and view.history == ()


@pytest.mark.parametrize("missions", [True, False])
def test_t03_app_commands_win_over_a_site_of_the_same_name(facades, tmp_path: Path, missions: bool) -> None:
    (tmp_path / "web.json").write_text('{"sites": {"blender": "https://www.blender.org"}}', encoding="utf-8")
    manager = MissionManager(ExecutorRegistry(), MissionStore(tmp_path / "m.json")) if missions else None
    facade, opener, _ = build(facades, tmp_path, missions=manager)
    assert ask(facade, "open blender").kind != WEB_RESULT_KIND and opener.addresses == []


def test_t05_direct_request_without_side_effects(facades, tmp_path: Path) -> None:
    session = SessionCache()
    facade, opener, fake = build(facades, tmp_path, session=session)
    ask(facade, "hello there")
    before, sent = session.messages(), len(fake.requests)
    for text in WEB:
        assert ask(facade, text).kind == WEB_RESULT_KIND
    assert session.messages() == before and len(fake.requests) == sent
    assert opener.threads == {WORKER_NAME} and len(opener.addresses) == 4


class Blocking:
    def __init__(self) -> None:
        self.entered, self.release = threading.Event(), threading.Event()

    metadata = ExecutorMetadata(engine="GODOT", name="Godot", contract_version="1", action_timeout=30.0)
    capabilities = frozenset({"OPEN"})

    def execute(self, action):
        self.entered.set()
        self.release.wait(WAIT)
        return completed("done")

    def shutdown(self) -> None:
        self.release.set()


def test_t05_web_commands_work_while_a_mission_is_active(facades, tmp_path: Path) -> None:
    executor, registry = Blocking(), ExecutorRegistry()
    registry.add(executor)
    facade, opener, _ = build(facades, tmp_path, missions=MissionManager(registry, MissionStore(tmp_path / "m.json")))
    try:
        ask(facade, "open godot")
        assert executor.entered.wait(WAIT)
        active = facade.missions().active
        assert ask(facade, "open youtube").reason == "opened" and len(opener.addresses) == 1
        assert active is not None and facade.missions().active.id == active.id and facade.missions().queued == ()
    finally:
        executor.release.set()


def test_t12_result_contract(facades, tmp_path: Path) -> None:
    assert WEB_RESULT_KIND == "web" and (CHAT_RESULT_KIND, MEMORY_RESULT_KIND) == ("chat", "memory")
    facade, _, _ = build(facades, tmp_path)
    expected = [(ResultStatus.COMPLETED, "opened"), (ResultStatus.COMPLETED, "opened"), (ResultStatus.COMPLETED, "searched"),
                (ResultStatus.COMPLETED, "searched"), (ResultStatus.UNSUPPORTED, "help"),
                (ResultStatus.UNSUPPORTED, "typed_address")]
    results = [ask(facade, text) for text in WEB]
    assert [(r.status, r.reason) for r in results] == expected and all(r.error is None for r in results)
    failing, _, _ = build(facades, tmp_path, opener=Opener(OSError("x")))
    failed = ask(failing, "open youtube")
    assert (failed.status, failed.reason, failed.kind) == (ResultStatus.ERROR, "browser_failed", WEB_RESULT_KIND)


def test_unexpected_failure_is_an_error_result_without_content(facades, tmp_path: Path, caplog) -> None:
    facade, _, _ = build(facades, tmp_path, opener=Opener(RuntimeError("secretword")))
    result = ask(facade, "search google for secretword")
    assert (result.status, result.kind, result.error) == (ResultStatus.ERROR, WEB_RESULT_KIND, "RuntimeError")
    assert "secretword" not in caplog.text and "secretword" not in result.message


def test_t13_logs_hold_type_and_outcome_only(facades, tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    facade, _, _ = build(facades, tmp_path)
    for text in ("search google for secretword", "open instagram", "open https://secretword.com", "search youtube"):
        ask(facade, text)
    assert "(web: search, searched)" in caplog.text and "(web: open, opened)" in caplog.text
    for private in ("secretword", "instagram", "https", "google", str(tmp_path)):
        assert private not in caplog.text.lower()


def test_default_facade_has_web_commands(facades, tmp_path: Path, monkeypatch, isolated_local_app_data: Path) -> None:
    opened: list[str] = []
    monkeypatch.setattr("webbrowser.open", lambda address: (opened.append(address), True)[1])
    facade = create_default_facade(mission_store=MissionStore(tmp_path / "m.json"), files_root=tmp_path / "files")
    assert not (isolated_local_app_data / "KYRON" / "web.json").exists()  # construction performs no I/O
    facades.append(facade)
    facade.start()
    assert ask(facade, "open youtube").reason == "opened" and opened == ["https://www.youtube.com"]
