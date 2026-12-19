"""SY-003 (M14) through the EREN facade: briefing, plan check after the Brain, session context and rest.

T-11 to T-14. The real Brain decides first; web uses a fake opener and chat a fake transport.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import pytest

import eren.core.facade as facade_module
from eren.ai.config import AIConfig
from eren.ai.ollama_provider import OllamaProvider
from eren.ai.service import AIService
from eren.conversation.daily import PLAN_ANSWER, REST_ANSWER
from eren.conversation.handler import RequestHandler
from eren.core.contracts import CHAT_RESULT_KIND, REST_RESULT_KIND, ErenRequest, ErenResult, ResultStatus
from eren.core.facade import ErenFacade
from eren.engines.web import WebCommands
from eren.execution.history import MissionStore
from eren.execution.mission_manager import MissionManager
from eren.execution.registry import ExecutorRegistry
from eren.memory.session import SessionCache
from eren.memory.user_memory import UserMemory
from tests.eren.conversation.test_daily import PLANS
from tests.eren.core.test_facade import WAIT, Recorder
from tests.eren.core.test_facade_chat import BRAIN, TrackingOllama
from tests.eren.core.test_facade_web import GOLDEN_ALL, WEB, Blocking

MORNING = datetime(2026, 12, 18, 8, 0)
COMMANDS = ["Open Blender now", "run my godot project", "start recording", "create a red cube in blender"]


class BrainSpy:
    """The real request handler, recording every text it receives."""

    def __init__(self) -> None:
        self.inner, self.texts = RequestHandler(BRAIN), []

    def handle(self, text: str):
        self.texts.append(text)
        return self.inner.handle(text)


class Setup:
    def __init__(self, folder: Path, registry: ExecutorRegistry | None = None) -> None:
        self.brain, self.ollama, self.session, self.opened = BrainSpy(), TrackingOllama(), SessionCache(), []
        self.folder = folder
        self.facade = ErenFacade(
            self.brain, missions=MissionManager(registry or ExecutorRegistry(), MissionStore(folder / "missions.json")),
            chat=AIService(lambda c: OllamaProvider(c.base_url, urlopen=self.ollama), lambda: AIConfig()),
            session=self.session, memory=UserMemory(folder / "memory.json"),
            web=WebCommands(folder / "web.json", opener=lambda a: (self.opened.append(a), True)[1]))

    def ask(self, text: str) -> ErenResult:
        recorder = Recorder()
        self.facade.add_observer(recorder)
        self.facade.submit(ErenRequest(text))
        assert recorder.done.wait(WAIT)
        self.facade.remove_observer(recorder)
        return recorder.results[-1]

    def mission_count(self) -> int:
        view = self.facade.missions()
        return len(view.queued) + len(view.history) + (view.active is not None)


@pytest.fixture
def make(tmp_path: Path) -> Iterator:
    made: list[Setup] = []

    def build(name: str = "a", registry: ExecutorRegistry | None = None, start: bool = True) -> Setup:
        made.append(Setup(tmp_path / name, registry))
        if start:
            made[-1].facade.start()
        return made[-1]

    yield build
    for setup in made:
        setup.facade.stop()


def same(a: ErenResult, b: ErenResult) -> bool:
    return (a.status, a.kind, a.message, a.reason, a.thought) == (b.status, b.kind, b.message, b.reason, b.thought)


def test_t11_briefing_only_from_a_running_eren_and_without_ai(make) -> None:
    setup = make(start=False)
    assert setup.facade.start_briefing(MORNING) is None  # EREN has not started
    setup.facade.start()
    assert setup.facade.start_briefing(MORNING) == (  # SY-004: with yesterday's summary
        "Good morning. KYRON is ready. Yesterday: no missions recorded. What are your plans for today?")
    assert setup.ollama.requests == [] and setup.brain.texts == [] and setup.mission_count() == 0
    setup.facade.stop()
    assert setup.facade.start_briefing(MORNING) is None


@pytest.mark.parametrize("text", PLANS)
def test_t12_plans_are_acknowledged_after_the_brain_and_nothing_runs(make, text: str) -> None:
    setup = make()
    setup.facade.start_briefing(MORNING)
    result = setup.ask(text)
    assert (result.status, result.kind, result.message, result.reason) == (
        ResultStatus.COMPLETED, CHAT_RESULT_KIND, PLAN_ANSWER, "plans_acknowledged")
    assert setup.brain.texts == [text]  # Brain first, unchanged text
    assert setup.mission_count() == 0 and setup.ollama.requests == [] and setup.opened == []
    assert not (setup.folder / "memory.json").exists() and not (setup.folder / "web.json").exists()


@pytest.mark.parametrize("text", [*COMMANDS, "open youtube", "search google for tea", "remember my favourite colour is black",
                                  "you can rest", "what can you do?", "hello", "open", "don't start recording"])
def test_t12_other_first_messages_give_exactly_todays_result(make, text: str) -> None:
    briefed, plain = make("a"), make("b")
    briefed.facade.start_briefing(MORNING)
    first, today = briefed.ask(text), plain.ask(text)
    assert (first.status, first.kind, first.reason) == (today.status, today.kind, today.reason)
    assert first.message == today.message and briefed.opened == plain.opened
    assert briefed.mission_count() == plain.mission_count()


def test_t12_only_the_first_message_is_checked(make) -> None:
    setup = make()
    setup.facade.start_briefing(MORNING)
    setup.ask("hello")  # any first message ends the check
    result = setup.ask("I plan to run my Godot project tonight")
    assert result.kind == "mission_created" and setup.mission_count() == 1


def test_t12_without_a_briefing_nothing_changes(make) -> None:
    assert make().ask("I plan to run my Godot project tonight").kind == "mission_created"


def test_t12_the_check_can_only_withhold(make, monkeypatch: pytest.MonkeyPatch) -> None:
    """Even a check that says yes to everything never produces an action."""
    monkeypatch.setattr(facade_module, "is_plan_statement", lambda text: True)
    setup = make()
    for text in GOLDEN_ALL + WEB:
        setup.facade.start_briefing(MORNING)
        assert setup.ask(text).reason == "plans_acknowledged"
    assert setup.mission_count() == 0 and setup.ollama.requests == [] and setup.opened == []


def test_t12_a_brain_failure_is_reported_and_ends_the_check(make, monkeypatch: pytest.MonkeyPatch) -> None:
    setup = make()
    setup.facade.start_briefing(MORNING)
    monkeypatch.setattr(setup.brain, "handle", lambda text: (_ for _ in ()).throw(RuntimeError("x")))
    assert setup.ask("I need to work").status is ResultStatus.ERROR
    monkeypatch.undo()
    assert setup.ask("I plan to run my Godot project tonight").kind == "mission_created"


def test_t13_plans_live_in_the_session_only(make, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    setup = make()
    setup.facade.start_briefing(MORNING)
    setup.ask("I need to finish the secretword report")
    assert [m.content for m in setup.session.messages()] == ["I need to finish the secretword report", PLAN_ANSWER]
    files = [p for p in setup.folder.rglob("*") if p.is_file()]
    assert all(b"secretword" not in p.read_bytes() for p in files)
    assert "secretword" not in caplog.text and "plans acknowledged" in caplog.text
    setup.facade.stop()
    assert setup.session.messages() == []


def test_t14_rest_is_a_direct_result_without_side_effects(make) -> None:
    setup = make()
    result = setup.ask("You can rest.")
    assert REST_RESULT_KIND == "rest"
    assert (result.status, result.kind, result.message) == (ResultStatus.COMPLETED, REST_RESULT_KIND, REST_ANSWER)
    assert setup.mission_count() == 0 and setup.ollama.requests == [] and setup.session.messages() == []
    assert setup.brain.texts == ["You can rest."]


def test_t14_golden_phrases_are_identical_with_and_without_rest(make, monkeypatch: pytest.MonkeyPatch) -> None:
    with_rest, without = make("a"), make("b")
    for text in GOLDEN_ALL + WEB:
        new = with_rest.ask(text)
        with monkeypatch.context() as patch:
            patch.setattr(facade_module, "is_rest_request", lambda value: False)
            old = without.ask(text)
        if new.kind in ("mission_created", "web"):
            assert (new.kind, new.status) == (old.kind, old.status), text
        else:
            assert same(new, old), text
        assert new.kind != REST_RESULT_KIND


def test_t14_rest_during_a_mission_leaves_it_running(make) -> None:
    executor, registry = Blocking(), ExecutorRegistry()
    registry.add(executor)
    setup = make(registry=registry)
    try:
        setup.ask("open godot")
        assert executor.entered.wait(WAIT)
        active = setup.facade.missions().active
        assert setup.ask("you can rest").kind == REST_RESULT_KIND
        assert active is not None and setup.facade.missions().active.id == active.id
    finally:
        executor.release.set()
