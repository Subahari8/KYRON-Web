"""KYRON Web V1, M4: the local Qwen models on top of EREN's one Ollama manager.

Everything runs against the Ollama stand-in on a free port. No test uses port 11434 or starts ``ollama.exe``.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterator
from typing import Any

import pytest

from eren.ai import web
from eren.ai.provider import ChatStatus, Message
from eren.ai.runtime import STILL_STARTING, RuntimeState
from eren.ai.web import CHAT_MODEL, CODE_MODEL, Asked, WebAIService, WebRuntime, create_web_ai, web_config
from integrations.ollama.server import OllamaStartError
from tests.eren.ai.fake_ollama_server import FakeOllama, FakeServerFactory, stop_all, wait_for

BOTH = (CHAT_MODEL, CODE_MODEL)
QUICK: dict[str, Any] = {"watch_seconds": 0.05, "wait_step": 0.02}


class World:
    """One stand-in for Ollama and the parts of KYRON Web that use it."""

    def __init__(self) -> None:
        self.made: list[Any] = []

    def ollama(self, *, running: bool, models: tuple[str, ...] = BOTH) -> FakeOllama:
        fake = FakeOllama(models=models, listen=running)
        self.made.append(fake)
        return fake

    def ai(self, fake: FakeOllama, **limits: Any) -> tuple[WebRuntime, WebAIService, FakeServerFactory]:
        factory = FakeServerFactory(fake)
        runtime, service = create_web_ai(web_config(fake.base_url), server_factory=factory, **{**QUICK, **limits})
        self.made.insert(0, runtime)
        return runtime, service, factory


@pytest.fixture
def world() -> Iterator[World]:
    world = World()
    yield world
    stop_all(world.made)


def state(runtime: WebRuntime, *wanted: RuntimeState, seconds: float = 5.0) -> bool:
    return wait_for(lambda: runtime.status().state in wanted, seconds)


def say(service: WebAIService, text: str) -> Any:
    return service.chat("chat", [Message("system", "invented"), Message("user", text)])


def chats(fake: FakeOllama) -> list[dict[str, Any]]:
    """The user's chats, without the manager's own proof."""
    return [body for _, path, body, _ in fake.requests if path == "/api/chat" and "num_predict" not in body["options"]]


def in_thread(action: Callable[[], Any]) -> tuple[threading.Thread, list[Any]]:
    results: list[Any] = []
    thread = threading.Thread(target=lambda: results.append(action()), daemon=True)
    thread.start()
    return thread, results


# -- the configuration ---------------------------------------------------------------------------------


def test_only_the_two_approved_models_are_known():
    config = web_config()
    assert config.models == {"chat": "qwen3.5:4b-q4_K_M", "code": "qwen2.5-coder:7b"}
    assert config.base_url == "http://127.0.0.1:11434"


def test_no_settings_file_can_bring_in_another_model(isolated_local_app_data, world):
    file = isolated_local_app_data / "KYRON" / "ai.json"
    file.parent.mkdir(parents=True)
    file.write_text('{"models": {"chat": "llama3.2:3b"}}')
    fake = world.ollama(running=True, models=(*BOTH, "llama3.2:3b"))
    runtime, service, _ = world.ai(fake)
    runtime.start()
    assert state(runtime, RuntimeState.AVAILABLE) and say(service, "hello").ok
    assert {body["model"] for body in chats(fake)} == {CHAT_MODEL}


# -- 1, 10: an Ollama that runs independently ----------------------------------------------------------


def test_an_independent_ollama_is_used_and_nothing_is_loaded_before_the_first_message(world):
    fake = world.ollama(running=True)
    runtime, service, factory = world.ai(fake)
    runtime.start()
    assert state(runtime, RuntimeState.AVAILABLE)
    assert not runtime.owned and runtime.status().external and factory.starts == 0
    assert fake.loaded == {} and fake.generates() == [] and chats(fake) == []
    assert say(service, "hello").text == "hi"
    assert state(runtime, RuntimeState.READY)
    assert chats(fake)[0]["keep_alive"] == "5m"  # never for good: it is not KYRON's Ollama


def test_the_stop_leaves_an_independent_ollama_and_all_its_models_as_they_are(world):
    fake = world.ollama(running=True)
    fake.loaded["another:1b"] = "24h"
    runtime, service, factory = world.ai(fake)
    runtime.start()
    assert state(runtime, RuntimeState.AVAILABLE)
    say(service, "hello")
    say(service, "write a python script")
    before, asked = dict(fake.loaded), len(fake.requests)
    runtime.stop()
    time.sleep(0.2)
    assert fake.loaded == before and set(before) == {"another:1b", *BOTH}
    assert [r for r in fake.requests[asked:] if r[0] == "POST"] == [] and factory.terminations == 0
    assert all(body.get("keep_alive") != 0 for body in fake.generates())
    assert runtime.status().state is RuntimeState.STOPPED


def test_an_independent_ollama_is_never_asked_to_unload_while_switching(world):
    fake = world.ollama(running=True)
    runtime, service, _ = world.ai(fake)
    runtime.start()
    assert state(runtime, RuntimeState.AVAILABLE)
    for text in ("hello", "fix this python code", "thank you"):
        assert say(service, text).ok
    assert fake.generates() == []


# -- 2, 9: KYRON starts Ollama itself --------------------------------------------------------------------


def test_kyrons_own_ollama_is_ready_only_after_a_real_answer(world):
    fake = world.ollama(running=False)
    runtime, service, factory = world.ai(fake)
    seen = []
    runtime.add_observer(type("Seen", (), {"on_ai_status": lambda self, s: seen.append(s.state)})())
    fake.chat_gate = threading.Event()
    runtime.start()
    assert wait_for(lambda: any(path == "/api/chat" for path in fake.paths()))
    time.sleep(0.1)
    assert runtime.status().state is RuntimeState.LOADING  # loaded, but it has not answered yet
    assert say(service, "hello").text == STILL_STARTING
    fake.chat_gate.set()
    assert state(runtime, RuntimeState.READY) and runtime.owned and factory.starts == 1
    assert fake.loaded == {CHAT_MODEL: -1} and seen[-1] is RuntimeState.READY and seen.count(RuntimeState.READY) == 1
    sizes = {body["options"]["num_ctx"] for _, path, body, _ in fake.requests if path in ("/api/chat", "/api/generate")}
    assert sizes == {web.CONTEXT}  # another size would load the model again


def test_a_model_that_loads_but_does_not_answer_is_not_ready(world, monkeypatch):
    fake = world.ollama(running=False)
    monkeypatch.setattr(web.WebApi, "answers", lambda *_: False)
    runtime, service, _ = world.ai(fake)
    runtime.start()
    assert state(runtime, RuntimeState.FAILED_LOAD)
    answer = say(service, "hello")
    assert not answer.ok and "could not load" in answer.text


def test_the_stop_ends_kyrons_own_ollama_after_unloading(world):
    fake = world.ollama(running=False)
    runtime, _, factory = world.ai(fake)
    runtime.start()
    assert state(runtime, RuntimeState.READY)
    runtime.stop()
    assert factory.live == 0 and factory.terminations >= 1
    assert fake.generates()[-1] == {"model": CHAT_MODEL, "keep_alive": 0}
    assert not runtime._watcher.is_alive() and not runtime._thread.is_alive()


def test_a_stop_during_the_start_ends_what_was_started(world):
    fake = world.ollama(running=False)
    fake.load_gate = threading.Event()
    runtime, _, factory = world.ai(fake)
    runtime.start()
    assert state(runtime, RuntimeState.LOADING)
    began = time.monotonic()
    runtime.stop()
    assert time.monotonic() - began < 4 and factory.live == 0


# -- 3: a missing model ----------------------------------------------------------------------------------


@pytest.mark.parametrize("running", [True, False])
def test_a_missing_conversation_model_is_named_and_no_other_one_is_used(world, running):
    fake = world.ollama(running=running, models=(CODE_MODEL, "llama3.2:3b"))
    runtime, service, _ = world.ai(fake)
    runtime.start()
    assert state(runtime, RuntimeState.MODEL_MISSING)
    answer = say(service, "hello")
    assert not answer.ok and CHAT_MODEL in answer.text and "llama3" not in answer.text
    assert chats(fake) == [] and fake.loaded == {}


def test_a_model_that_is_installed_later_is_noticed(world):
    fake = world.ollama(running=True, models=())
    runtime, _, _ = world.ai(fake)
    runtime.start()
    assert state(runtime, RuntimeState.MODEL_MISSING)
    fake.models.extend(BOTH)
    assert state(runtime, RuntimeState.AVAILABLE)


def test_a_missing_coding_model_is_said_and_conversation_goes_on(world):
    fake = world.ollama(running=True, models=(CHAT_MODEL,))
    runtime, service, _ = world.ai(fake)
    runtime.start()
    assert state(runtime, RuntimeState.AVAILABLE) and CODE_MODEL in runtime.status().notice
    refused = say(service, "write a python script")
    assert refused.reply.status is ChatStatus.MODEL_MISSING and CODE_MODEL in refused.text
    assert say(service, "hello").ok and [b["model"] for b in chats(fake)] == [CHAT_MODEL]
    fake.models.append(CODE_MODEL)
    assert say(service, "write a python script").ok and runtime.status().notice == ""


# -- 4: no service ---------------------------------------------------------------------------------------


def test_without_ollama_on_this_computer_the_reason_is_said(world):
    fake = world.ollama(running=False)
    runtime, service, factory = world.ai(fake)
    factory.installed = False
    runtime.start()
    assert state(runtime, RuntimeState.NOT_INSTALLED)
    assert not say(service, "hello").ok and "not found" in say(service, "hello").text


def test_an_ollama_that_cannot_be_started_is_a_failure(world):
    fake = world.ollama(running=False)
    runtime, _, factory = world.ai(fake)
    factory.start_error = OllamaStartError("invented")
    runtime.start()
    assert state(runtime, RuntimeState.FAILED_START)


@pytest.mark.parametrize("answered_before", [True, False])
def test_an_ollama_that_goes_away_is_noticed_without_a_message_and_so_is_its_return(world, answered_before):
    fake = world.ollama(running=True)
    runtime, service, factory = world.ai(fake)
    runtime.start()
    assert state(runtime, RuntimeState.AVAILABLE)
    if answered_before:
        say(service, "hello")
        assert state(runtime, RuntimeState.READY)
    fake.stop()
    assert state(runtime, RuntimeState.STOPPED_RUNNING)
    assert not say(service, "hello").ok and factory.starts == 0  # it is not KYRON's to start again
    fake.start()
    assert state(runtime, RuntimeState.AVAILABLE)


def test_a_model_that_ollama_has_unloaded_is_no_longer_called_ready(world):
    fake = world.ollama(running=True)
    runtime, service, _ = world.ai(fake)
    runtime.start()
    assert state(runtime, RuntimeState.AVAILABLE)
    say(service, "hello")
    assert state(runtime, RuntimeState.READY)
    fake.loaded.clear()
    assert state(runtime, RuntimeState.AVAILABLE)


def test_a_slow_load_is_no_failure_and_a_too_slow_one_names_the_real_limit(world):
    fake = world.ollama(running=False)
    fake.load_delay = 0.4
    runtime, _, _ = world.ai(fake, load_limit=0.2)
    runtime.start()
    assert state(runtime, RuntimeState.LOAD_TIMEOUT)
    assert "within 180 seconds" in runtime.status().text and web.LOAD_SECONDS == 180


# -- 5, 6, 7: which model, and one at a time ---------------------------------------------------------------


def test_every_chat_goes_to_its_own_model_with_its_own_instructions(world):
    fake = world.ollama(running=True)
    runtime, service, _ = world.ai(fake)
    runtime.start()
    assert state(runtime, RuntimeState.AVAILABLE)
    for text in ("how are you today?", "why does my code throw an error?", "tell me a story"):
        assert say(service, text).ok
    first, code, last = chats(fake)
    assert [first["model"], code["model"], last["model"]] == [CHAT_MODEL, CODE_MODEL, CHAT_MODEL]
    assert code["messages"][0]["content"] == web.CODE.system_prompt and first["messages"][0]["content"] == "invented"
    assert all(body["think"] is False and body["stream"] is False for body in (first, code, last))


def test_kyrons_own_ollama_never_holds_both_models(world):
    fake = world.ollama(running=False)
    runtime, service, _ = world.ai(fake)
    runtime.start()
    assert state(runtime, RuntimeState.READY)
    assert say(service, "write a python function").ok
    assert set(fake.loaded) == {CODE_MODEL} and runtime.status().state is RuntimeState.AVAILABLE
    assert say(service, "thank you").ok
    assert fake.loaded == {CHAT_MODEL: -1} and runtime.status().state is RuntimeState.READY


def test_a_missing_coding_model_does_not_unload_the_conversation_model(world):
    fake = world.ollama(running=False, models=(CHAT_MODEL,))
    runtime, service, _ = world.ai(fake)
    runtime.start()
    assert state(runtime, RuntimeState.READY)
    assert not say(service, "write a python function").ok
    assert fake.loaded == {CHAT_MODEL: -1} and runtime.status().state is RuntimeState.READY


# -- 8: an answer is being made ----------------------------------------------------------------------------


def test_a_running_answer_can_be_stopped_and_the_next_one_works(world):
    fake = world.ollama(running=True)
    runtime, service, _ = world.ai(fake)
    runtime.start()
    assert state(runtime, RuntimeState.AVAILABLE) and not service.cancel()
    fake.chat_gate = threading.Event()
    thread, results = in_thread(lambda: say(service, "hello"))
    assert wait_for(lambda: len(chats(fake)) == 1)
    began = time.monotonic()
    assert service.cancel()
    thread.join(2)
    assert time.monotonic() - began < 1 and results[0].text == web.CANCELLED and not results[0].ok
    assert runtime.status().state is RuntimeState.AVAILABLE  # the service itself is fine
    fake.chat_gate.set()
    assert say(service, "hello").ok


def test_after_the_close_no_answer_is_made(world):
    fake = world.ollama(running=True)
    runtime, service, _ = world.ai(fake)
    runtime.start()
    assert state(runtime, RuntimeState.AVAILABLE)
    fake.chat_gate = threading.Event()
    thread, results = in_thread(lambda: say(service, "hello"))
    assert wait_for(lambda: len(chats(fake)) == 1)
    service.close()
    thread.join(2)
    assert results[0].text == web.CANCELLED and say(service, "hello").text == web.CANCELLED and len(chats(fake)) == 1


def test_an_answer_that_takes_too_long_is_ended(world):
    fake = world.ollama(running=True)
    config = web_config(fake.base_url)
    slow = type(config)(config.base_url, config.models, 0.3)
    runtime, service = create_web_ai(slow, server_factory=FakeServerFactory(fake), **QUICK)
    world.made.insert(0, runtime)
    runtime.start()
    assert state(runtime, RuntimeState.AVAILABLE)
    fake.chat_gate = threading.Event()
    answer = say(service, "hello")
    assert answer.reply.status is ChatStatus.TIMEOUT and "did not answer" in answer.text


def available(world, **more):
    fake = world.ollama(running=True, **more)
    runtime, service, _ = world.ai(fake)
    runtime.start()
    assert state(runtime, RuntimeState.AVAILABLE, RuntimeState.MODEL_MISSING)
    return fake, runtime, service


def test_an_empty_answer_is_asked_for_once_more_and_only_once(world):
    fake, _, service = available(world)
    fake.says = [("  ", "stop"), ("second", "stop")]
    assert say(service, "hello").text == "second" and len(chats(fake)) == 2
    fake.says = [("", "stop"), ("", "stop"), ("third", "stop")]
    answer = say(service, "hello")
    assert not answer.ok and answer.text == web.EMPTY and len(chats(fake)) == 4


def test_a_stop_during_the_second_try_ends_it(world):
    fake, _, service = available(world)
    fake.says = [("", "stop")]
    real, gate = fake.says, threading.Event()

    class Says(list):
        def pop(self, at):  # from the second chat on, the answer waits
            fake.chat_gate = gate
            return super().pop(at)
    fake.says = Says(real)
    thread, results = in_thread(lambda: say(service, "hello"))
    assert wait_for(lambda: len(chats(fake)) == 2)
    assert service.cancel()
    thread.join(2)
    assert results[0].text == web.CANCELLED and len(chats(fake)) == 2
    gate.set()


def test_only_an_answer_at_the_length_limit_is_cut_off(world):
    fake, _, service = available(world)
    fake.says = [("half a", "length"), ("whole", "stop"), ("", "length"), ("whole", "stop")]
    assert say(service, "hello").text == "half a" and service.was_cut_off
    assert say(service, "hello").text == "whole" and not service.was_cut_off
    assert say(service, "hello").text == "whole" and not service.was_cut_off


# -- the look for a health check -----------------------------------------------------------------------------


def test_a_look_finds_both_models_and_a_real_answer(world):
    fake, runtime, service = available(world)
    found = service.look(lambda: True)
    assert (found.problem, found.chat, found.code, found.asked) == ("", True, True, Asked.ANSWERED) and 0 < found.seconds < 5
    assert chats(fake) == [] and set(fake.loaded) == {CHAT_MODEL} and runtime.status().state is RuntimeState.READY
    assert not service.cancel()  # it is no answer of the user


def test_a_look_asks_nothing_in_gaming_mode(world):
    fake, _, service = available(world)
    assert service.look(lambda: False).asked is Asked.NOT_ASKED and fake.loaded == {}


def test_a_look_takes_the_model_that_is_loaded(world):
    fake, _, service = available(world)
    assert say(service, "write a python function").ok and set(fake.loaded) == {CODE_MODEL}
    assert service.look(lambda: True).asked is Asked.ANSWERED and set(fake.loaded) == {CODE_MODEL}


def test_a_look_keeps_kyrons_own_model_loaded(world):
    fake = world.ollama(running=False)
    runtime, service, _ = world.ai(fake)
    runtime.start()
    assert state(runtime, RuntimeState.READY) and service.look(lambda: True).asked is Asked.ANSWERED
    assert fake.loaded == {CHAT_MODEL: -1}


@pytest.mark.parametrize("models, chat, code, asked", [((CODE_MODEL,), False, True, Asked.NOT_ASKED), ((), False, False, Asked.NOT_ASKED),
                                                       ((CHAT_MODEL,), True, False, Asked.ANSWERED)])
def test_a_look_names_what_is_missing(world, models, chat, code, asked):
    _, _, service = available(world, models=models)
    found = service.look(lambda: True)
    assert (found.problem, found.chat, found.code, found.asked) == ("", chat, code, asked)


def test_a_look_without_an_answer(world):
    fake, runtime, service = available(world)
    fake.says = [("", "stop")]
    assert service.look(lambda: True).asked is Asked.NO_ANSWER
    fake.chat_gate = threading.Event()
    assert service.look(lambda: True, 0.3).asked is Asked.LATE
    fake.chat_gate.set()
    fake.stop()
    assert service.look(lambda: True).problem


def test_the_user_comes_before_a_look(world):
    fake, _, service = available(world)
    fake.chat_gate = threading.Event()
    thread, found = in_thread(lambda: service.look(lambda: True))
    assert wait_for(lambda: any(path == "/api/chat" for _, path, _, _ in fake.requests))
    other, answers = in_thread(lambda: say(service, "hello"))
    thread.join(3)
    assert found[0].asked is Asked.BUSY and service.look(lambda: True).asked is Asked.BUSY
    fake.chat_gate.set()
    other.join(3)
    assert answers[0].text == "hi" and service.look(lambda: True).asked is Asked.ANSWERED


def test_the_end_of_kyron_ends_a_look(world):
    fake, _, service = available(world)
    fake.chat_gate = threading.Event()
    thread, found = in_thread(lambda: service.look(lambda: True))
    assert wait_for(lambda: any(path == "/api/chat" for _, path, _, _ in fake.requests))
    service.close()
    thread.join(2)
    assert found[0].asked is Asked.STOPPED and service.look(lambda: True).asked is Asked.STOPPED


def test_nothing_of_the_conversation_reaches_the_log(world, caplog):
    fake = world.ollama(running=True)
    runtime, service, _ = world.ai(fake)
    with caplog.at_level("DEBUG"):
        runtime.start()
        assert state(runtime, RuntimeState.AVAILABLE)
        say(service, "my invented secret word")
        fake.stop()
        say(service, "my invented secret word")
    assert "invented secret" not in caplog.text


# -- coding tasks --------------------------------------------------------------------------------------------


@pytest.mark.parametrize("text", [
    "write a python function that adds two numbers", "create a function that sorts a list", "run this code",
    "why does my code throw an error?", "make a small website with html", "what is recursion?", "main.py does not start",
    "```\nx = 1\n```", "explain this function", "how do I write a loop in C++?", "what does git commit do"])
def test_coding_tasks_are_recognised(text):
    assert web.is_coding_request(text)


@pytest.mark.parametrize("text", [
    "hello", "how are you today?", "tell me a joke", "what is my postal code", "is there a dress code tonight?",
    "I start a new class on Monday", "make it shorter", "what is the capital of France?", "there is a bug on my window",
    "write a poem about the sea", "which program is on television tonight?", "scan the QR code"])
def test_daily_language_is_no_coding_task(text):
    assert not web.is_coding_request(text)


@pytest.mark.parametrize("text, code", [("make it shorter", True), ("why?", True), ("and with three numbers?", True),
                                        ("explain that", True), ("thank you", False), ("how are you today?", False),
                                        ("tell me a story about a river", False)])
def test_a_short_question_about_a_coding_answer_stays_with_the_coding_model(world, text, code):
    fake = world.ollama(running=True)
    runtime, service, _ = world.ai(fake)
    runtime.start()
    assert state(runtime, RuntimeState.AVAILABLE)
    talk = [Message("system", "invented"), Message("user", "write a python function"), Message("assistant", "hi")]
    assert service.chat("chat", talk[:2]).ok
    assert service.chat("chat", [*talk, Message("user", text)]).ok
    assert chats(fake)[1]["model"] == (CODE_MODEL if code else CHAT_MODEL)


def test_the_same_words_after_a_talk_or_in_a_new_one_are_conversation(world):
    fake = world.ollama(running=True)
    runtime, service, _ = world.ai(fake)
    runtime.start()
    assert state(runtime, RuntimeState.AVAILABLE)
    talk = [Message("system", "x"), Message("user", "tell me a story"), Message("assistant", "hi")]
    service.chat("chat", talk[:2])
    service.chat("chat", [*talk, Message("user", "make it shorter")])
    service.chat("chat", [Message("system", "x"), Message("user", "write a python function")])
    service.chat("chat", [Message("system", "x"), Message("user", "make it shorter")])  # its history was cleared
    assert [b["model"] for b in chats(fake)] == [CHAT_MODEL, CHAT_MODEL, CODE_MODEL, CHAT_MODEL]


# -- looking at a picture (Web K2) ------------------------------------------------------------------------------------


def see(service, may=lambda: True, limit=5.0):
    return service.see(b"picture", "What is it?", {"type": "object"}, may, limit)


def test_a_picture_goes_only_to_the_conversation_model_on_this_computer(world):
    fake, runtime, service = available(world)
    assert see(service) == (Asked.ANSWERED, "hi")
    body, = chats(fake) or [body for _, path, body, _ in fake.requests if path == "/api/chat"]
    assert body["model"] == CHAT_MODEL and body["messages"][0]["images"] == ["cGljdHVyZQ=="] and body["format"] == {"type": "object"}
    assert runtime.status().state is RuntimeState.READY and not service.cancel()
    assert see(service, lambda: False) == (Asked.NOT_ASKED, "")
    fake.says = [("", "stop")]
    assert see(service) == (Asked.NO_ANSWER, "")


def test_the_user_comes_before_a_picture(world):
    fake, _, service = available(world)
    fake.chat_gate = threading.Event()
    thread, found = in_thread(lambda: see(service))
    assert wait_for(lambda: any(path == "/api/chat" for _, path, _, _ in fake.requests))
    other, answers = in_thread(lambda: say(service, "hello"))
    thread.join(3)
    assert found[0] == (Asked.BUSY, "") and see(service) == (Asked.BUSY, "")
    fake.chat_gate.set()
    other.join(3)
    assert answers[0].text == "hi" and see(service)[0] is Asked.ANSWERED
    assert see(service, limit=0.0001)[0] in (Asked.LATE, Asked.ANSWERED)


def test_the_end_of_kyron_ends_a_picture(world):
    fake, _, service = available(world)
    fake.chat_gate = threading.Event()
    thread, found = in_thread(lambda: see(service))
    assert wait_for(lambda: any(path == "/api/chat" for _, path, _, _ in fake.requests))
    service.close()
    thread.join(2)
    assert found[0] == (Asked.STOPPED, "") == see(service)


def test_without_a_ready_service_no_picture_is_looked_at(world):
    _, service, _ = world.ai(world.ollama(running=True))
    assert see(service) == (Asked.NOT_ASKED, "")
