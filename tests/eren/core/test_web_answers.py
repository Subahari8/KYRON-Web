"""Web M5-H: commands work while the AI model writes an answer, through KYRON Web's real composition, over stand-ins."""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator

import pytest

from eren.ai import web
from eren.ai.runtime import RuntimeState
from eren.core import web_composition, web_facade, web_notifications
from eren.core.contracts import ErenRequest, FacadeState, ResultStatus
from tests.eren.ai.fake_ollama_server import FakeOllama, FakeServerFactory, stop_all, wait_for
from tests.eren.ai.test_web_ai import BOTH, QUICK, chats
from tests.eren.core.test_web_composition import Results, guarded, paths  # noqa: F401 - fixtures
from tests.eren.test_m5_integration import Everything


class Busy(Everything):
    """KYRON Web with all stand-ins, whose AI model answers only when the test lets it."""

    def __init__(self, monkeypatch, held, folder, ollama: FakeOllama) -> None:  # noqa: F811
        self.ollama = ollama
        self.gate = ollama.chat_gate = threading.Event()
        runtime, chat = web.create_web_ai(web.web_config(ollama.base_url), server_factory=FakeServerFactory(ollama), **QUICK)
        monkeypatch.setattr(web_composition, "create_ai", lambda: (runtime, chat))
        super().__init__(monkeypatch, held, folder)
        self.results = Results()
        self.eren.add_observer(self.results)

    def send(self, text: str) -> int:
        return self.eren.submit(ErenRequest(text))

    def writes(self, count: int = 1) -> bool:
        """Wait until the model has got its message number ``count``."""
        return wait_for(lambda: len(chats(self.ollama)) == count)

    def of(self, number: int):
        """Wait for the answer to one message."""
        assert wait_for(lambda: any(one.request_id == number for one in self.results.results))
        return next(one for one in self.results.results if one.request_id == number)

    def has(self, number: int) -> bool:
        return any(one.request_id == number for one in self.results.results)


@pytest.fixture
def made(guarded, paths, monkeypatch, tmp_path) -> Iterator[Busy]:  # noqa: F811
    ollama = FakeOllama(models=BOTH)
    one = Busy(monkeypatch, paths, tmp_path / "stand-ins", ollama)
    one.eren.start()
    assert wait_for(lambda: one.eren.ai_status().state is RuntimeState.AVAILABLE)
    yield one
    one.gate.set()
    stop_all([one.eren, ollama])


def test_a_command_is_done_while_the_model_writes(made):
    story = made.send("tell me a long story")
    assert made.writes()
    assert made.say("mute").kind == "sound" and made.done()["sound"] == 1 and not made.has(story)
    status = made.eren.status()
    assert (status.state, status.current_request) == (FacadeState.PROCESSING, story)
    made.gate.set()
    assert made.of(story).message == "hi" and wait_for(lambda: made.eren.status().state is FacadeState.IDLE)


def test_questions_and_steps_work_meanwhile(made):
    made.desk.add("brave", "Mail - Brave")
    story = made.send("tell me a long story")
    assert made.writes()
    assert "yes or no" in made.say("close brave").message
    assert made.say("yes").kind == "window" and made.done()["window"] == 1
    assert made.say("mute and set volume to 40").kind == "steps" and not made.has(story)


def test_the_model_answers_in_order_and_knows_what_came_before(made):
    first, second = made.send("tell me about rivers"), made.send("and about seas")
    assert made.writes() and wait_for(lambda: made.eren.status().pending == 1)  # EREN first looks for a command in the second one
    made.gate.set()
    assert made.of(second) and [one.request_id for one in made.results.results] == [first, second]
    assert [m["content"] for m in chats(made.ollama)[1]["messages"][1:]] == ["tell me about rivers", "hi", "and about seas"]


# -- stop ---------------------------------------------------------------------------------------------------------------------


def test_stop_ends_the_answer_and_starts_no_waiting_one(made):
    first, second, third = (made.send(text) for text in ("a story", "another story", "a third story"))
    assert made.writes() and wait_for(lambda: made.eren.status().pending == 2)
    answer = made.say("stop")
    assert answer.message == web_facade.STOPPED + " 2 waiting messages were not started."
    assert made.of(first).message == web.CANCELLED
    assert {made.of(second).message, made.of(third).message} == {web_facade.NOT_BEGUN} and len(chats(made.ollama)) == 1
    made.gate.set()
    assert made.say("a new story").message == "hi"


def countdown(made: Busy, monkeypatch: pytest.MonkeyPatch) -> int:
    """Begin a shutdown whose countdown lasts until it is stopped; return the number of the message."""
    runs = threading.Event()
    monkeypatch.setattr(made.power.executor, "_clock", lambda: 0.0)
    monkeypatch.setattr(made.power.executor, "_sleep", lambda seconds: (runs.set(), time.sleep(0.01)))
    made.say("shut down my pc")
    number = made.send("yes")
    assert runs.wait(5)
    return number


def test_the_stop_button_ends_a_countdown_beside_an_answer(made, monkeypatch):
    """The page names its oldest message, which is the one for the model."""
    story = made.send("tell me a long story")
    assert made.writes()
    shutdown = countdown(made, monkeypatch)
    assert made.eren.cancel_answer(story)
    assert made.of(shutdown).kind == "power" and made.of(story).message == web.CANCELLED and made.pc.asked == []


def test_stopping_a_command_leaves_the_answer_alone(made, monkeypatch):
    story = made.send("tell me a long story")
    assert made.writes()
    shutdown = countdown(made, monkeypatch)
    assert made.eren.cancel_answer(shutdown)
    assert made.of(shutdown).kind == "power" and made.pc.asked == [] and not made.has(story)
    made.gate.set()
    assert made.of(story).message == "hi"


def test_the_end_of_kyron_waits_for_no_answer(made):
    made.send("a story")
    made.send("another story")
    assert made.writes()
    began = time.monotonic()
    made.eren.stop()
    assert time.monotonic() - began < 2 and made.eren.status().state is FacadeState.STOPPED and made.results.results == []
    assert "eren-answer-worker" not in [thread.name for thread in threading.enumerate()]


# -- forgetting, Gaming Mode, errors --------------------------------------------------------------------------------------------


@pytest.mark.parametrize("waits", [False, True])
def test_what_is_forgotten_meanwhile_does_not_stay_in_the_conversation(made, waits):
    made.say("remember my pet is a zebrafinch")
    if waits:
        made.send("a story")
    story = made.send("tell me about a zebrafinch")
    assert made.writes()
    made.say("forget my pet")
    made.gate.set()
    made.of(story)
    count = len(chats(made.ollama))
    made.say("tell me something else")
    assert "zebrafinch" not in str(chats(made.ollama)[count])


def test_gaming_mode_that_begins_meanwhile(made):
    made.ollama.loaded[web.CHAT_MODEL] = "5m"
    story, waiting = made.send("a story"), made.send("another story")
    assert made.writes()
    assert "leaves the video memory as soon as" in made.say("gaming mode").message
    made.gate.set()
    assert made.of(story).message == "hi"
    assert (made.of(waiting).message, made.of(waiting).status) == (web_facade.GAMING_NOW, ResultStatus.UNSUPPORTED)
    assert len(chats(made.ollama)) == 1 and wait_for(lambda: web.CHAT_MODEL not in made.ollama.loaded)
    assert "Gaming Mode is on" in made.say("another story").message
    assert made.say("yes").message == "hi"


def test_a_long_answer_is_noted_and_a_stopped_one_is_not(made, monkeypatch):
    monkeypatch.setattr(web_notifications, "LONG_SECONDS", 0.0)
    story = made.send("a story")
    assert made.writes()
    made.eren.cancel_answer(story)
    made.of(story)
    assert made.eren.news().unread == 0
    made.gate.set()
    made.say("another story")
    assert [note["text"][:29] for note in made.eren.notifications().view()["notes"]] == ["The AI model's answer is read"]


def test_an_error_does_not_end_the_worker(made, monkeypatch):
    made.gate.set()
    real = made.eren._modes.may_answer
    monkeypatch.setattr(made.eren._modes, "may_answer", lambda agreed: 1 / 0)
    answer = made.say("a story")
    assert answer.status is ResultStatus.ERROR and "Zero" not in answer.message
    monkeypatch.setattr(made.eren._modes, "may_answer", real)
    assert made.say("a story").message == "hi"
