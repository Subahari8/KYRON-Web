"""KYRON Web V1, M4: EREN's facade with the local models, against the Ollama stand-in."""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from eren.ai import web
from eren.ai.runtime import RuntimeState
from eren.conversation.handler import RequestHandler
from eren.core.contracts import ErenRequest, FacadeState, ResultStatus
from eren.core.facade import _LazyBrain
from eren.core.web_facade import WebFacade
from eren.execution.history import MissionStore
from eren.execution.mission_manager import MissionManager
from eren.execution.registry import ExecutorRegistry
from eren.memory.user_memory import UserMemory
from tests.eren.ai.fake_ollama_server import FakeOllama, FakeServerFactory, stop_all, wait_for
from tests.eren.ai.test_web_ai import BOTH, QUICK, chats
from tests.eren.core.test_web_composition import Results, ask


@pytest.fixture
def fake() -> Iterator[FakeOllama]:
    ollama = FakeOllama(models=BOTH)
    yield ollama
    ollama.stop()


@pytest.fixture
def eren(fake: FakeOllama, tmp_path: Path) -> Iterator[WebFacade]:
    runtime, chat = web.create_web_ai(web.web_config(fake.base_url), server_factory=FakeServerFactory(fake), **QUICK)
    facade = WebFacade(RequestHandler(_LazyBrain()), chat=chat, runtime=runtime,
                       missions=MissionManager(ExecutorRegistry(), MissionStore(tmp_path / "missions.json")),
                       memory=UserMemory(tmp_path / "memory.json"))
    facade.start()
    assert wait_for(lambda: facade.ai_status().state is RuntimeState.AVAILABLE)
    yield facade
    stop_all([facade])


def test_a_message_gets_the_models_answer_and_the_next_one_knows_it(eren, fake):
    answer = ask(eren, "tell me something about rivers")
    assert (answer.kind, answer.status, answer.message) == ("chat", ResultStatus.COMPLETED, "hi")
    ask(eren, "why?")
    assert [(m["role"], m["content"]) for m in chats(fake)[1]["messages"][1:]] == [
        ("user", "tell me something about rivers"), ("assistant", "hi"), ("user", "why?")]


def test_a_cut_off_answer_says_so_and_the_model_does_not_see_that(eren, fake):
    fake.says = [("half a", "length")]
    assert ask(eren, "tell me a long story").message == f"half a\n\n{web.CUT_OFF}"
    assert ask(eren, "go on").message == "hi"
    assert chats(fake)[1]["messages"][2]["content"] == "half a"


@pytest.mark.parametrize("text", ["make it shorter", "create a story about a robot", "how do I open a door",
                                  "don't create a list, just tell me", "stop talking so much"])
def test_what_names_no_application_is_conversation(eren, fake, text):
    assert ask(eren, text).kind == "chat" and chats(fake)[0]["messages"][-1]["content"] == text


@pytest.mark.parametrize("text", ["create a function that sorts a list", "make a small website with html",
                                  "open a file in python", "build a table in sql"])
def test_coding_questions_with_command_words_reach_the_coding_model(eren, fake, text):
    assert ask(eren, text).kind == "chat" and chats(fake)[0]["model"] == web.CODE_MODEL


@pytest.mark.parametrize("text", ["create a cube in blender", "open my godot project", "start recording"])
def test_real_commands_stay_commands_and_never_reach_a_model(eren, fake, text):
    assert ask(eren, text).kind == "mission_created" and chats(fake) == []


def test_memory_works_as_before_and_no_fact_is_given_to_a_model(eren, fake):
    """Owner decision M10-D2."""
    assert "remember" in ask(eren, "remember my pet is a zebrafinch").message
    assert "zebrafinch" in ask(eren, "what is my pet").message
    ask(eren, "tell me something nice")
    ask(eren, "write a python script")
    assert len(chats(fake)) == 2 and "zebrafinch" not in str(fake.requests)


def test_what_is_forgotten_also_leaves_the_conversation(eren, fake):
    ask(eren, "remember my pet is a zebrafinch")
    ask(eren, "I like my zebrafinch very much")
    ask(eren, "forget my pet")
    ask(eren, "how are you?")
    assert len(chats(fake)[-1]["messages"]) == 2 and "zebrafinch" not in str(chats(fake)[-1])


def test_only_the_running_answer_can_be_stopped(eren, fake):
    fake.chat_gate = threading.Event()
    results = Results()
    eren.add_observer(results)
    first, second = eren.submit(ErenRequest("tell me a story")), eren.submit(ErenRequest("and another one"))
    assert wait_for(lambda: len(chats(fake)) == 1)
    assert not eren.cancel_answer(second) and not eren.cancel_answer(99)
    assert eren.cancel_answer(first)
    assert wait_for(lambda: len(results.results) == 1 and len(chats(fake)) == 2)
    assert results.results[0].message == web.CANCELLED and results.results[0].status is ResultStatus.ERROR
    fake.chat_gate.set()
    assert wait_for(lambda: len(results.results) == 2) and results.results[1].message == "hi"
    assert len(chats(fake)[1]["messages"]) == 2  # the stopped one is no part of the conversation


def test_a_stop_does_not_wait_for_an_answer(eren, fake):
    fake.chat_gate = threading.Event()
    eren.submit(ErenRequest("tell me a long story"))
    assert wait_for(lambda: len(chats(fake)) == 1)
    before = {thread for thread in threading.enumerate() if thread.name.startswith("eren")}
    began = time.monotonic()
    eren.stop()
    assert time.monotonic() - began < 2 and eren.status().state is FacadeState.STOPPED
    assert before and not [thread for thread in before if thread.is_alive()]
