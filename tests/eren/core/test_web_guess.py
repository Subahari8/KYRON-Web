"""Web QM-2: "Did you mean ...?" for the user's own words, and what EREN learns from the answer, in the real composition of KYRON Web."""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator

import pytest

from eren.ai.web import Asked, WebAIService
from eren.conversation import guess
from eren.core import web_composition
from eren.core.contracts import ErenRequest, ResultStatus
from eren.core.web_guess import TALK_SECONDS, Guesser
from tests.eren.ai.fake_ollama_server import FakeOllama, FakeServerFactory, stop_all, wait_for
from tests.eren.ai.test_web_ai import BOTH, QUICK
from tests.eren.core.test_web_composition import Results, guarded, paths  # noqa: F401 - fixtures
from tests.eren.test_m5_integration import Everything
from eren.ai.runtime import RuntimeState
from eren.ai.web import create_web_ai, web_config


class Model:
    """The part of the AI service that chooses. ``means``: the command for a message."""

    def __init__(self) -> None:
        self.asked, self.means, self.how, self.stopped, self.gate = [], {}, Asked.ANSWERED, 0, None

    def think(self, question, form, coding, may_ask, limit):
        said = question.split("<message>")[1].split("</message>")[0]
        self.asked.append(said)
        if self.gate is not None:
            self.gate.wait(10)
            return Asked.STOPPED, ""
        command = self.means.get(said, "")
        return self.how, json.dumps({"number": guess.COMMANDS.index(command) + 1 if command else 0})

    def stop_check(self) -> None:
        self.stopped += 1
        if self.gate is not None:
            self.gate.set()


class Talking(Everything):
    """With a conversation model that answers "Of course."; only the choice is a stand-in of its own."""

    def __init__(self, monkeypatch, held, folder) -> None:  # noqa: F811
        self.ollama = FakeOllama(models=BOTH, listen=True)
        runtime, service = create_web_ai(web_config(self.ollama.base_url), server_factory=FakeServerFactory(self.ollama), **QUICK)
        monkeypatch.setattr(web_composition, "create_ai", lambda: (runtime, service))
        super().__init__(monkeypatch, held, folder)
        assert isinstance(self.eren._guesser._ai, WebAIService)
        self.model = self.eren._guesser._ai = Model()
        self.eren.start()
        assert wait_for(lambda: runtime.status().state in (RuntimeState.AVAILABLE, RuntimeState.READY), 10)

    def cards(self) -> dict[str, str]:
        return {card["title"]: card["state"] for card in self.eren.experience()["cards"]}


@pytest.fixture
def made(guarded, paths, monkeypatch, tmp_path) -> Iterator[Talking]:  # noqa: F811
    one = Talking(monkeypatch, paths, tmp_path / "stand-ins")
    one.speakers.device.level = 40
    one.model.means = {"no sound please": "mute", "dont disturb me": "quiet mode", "get me the browser": "open brave", "im going to bed": "shut down my pc",
                       "make the sound stop": "mute", "make it shorter": "decrease volume"}
    yield one
    stop_all([one.eren, one.ollama])


def test_a_yes_does_it_and_the_next_time_it_is_done_at_once(made):
    asked = made.say("no sound please")
    assert asked.message == "Did you mean: mute? Please answer yes or no." and asked.kind == "control" and set(made.done().values()) == {0}
    done = made.say("yes")
    assert done.kind == "sound" and made.speakers.device.silent and "Next time I do this at once when you say \"no sound\"." in done.message
    made.say("unmute")
    again = made.say("No sound, please!")
    assert again.kind == "sound" and made.speakers.device.silent and made.model.asked == ["no sound please"]
    assert any("no sound" in title for title in made.cards())


def test_a_no_makes_it_conversation_and_it_is_never_suggested_again(made):
    made.say("no sound please")
    talk = made.say("no")
    assert talk.kind == "chat" and talk.status is ResultStatus.COMPLETED and set(made.done().values()) == {0}
    assert made.say("no sound please").kind == "chat" and made.model.asked == ["no sound please"]
    made.say("yes")
    assert set(made.done().values()) == {0}


@pytest.mark.parametrize("between", ["what a nice day it is", "unmute", "stop", "what have you learned?", "show my windows"])
def test_anything_else_ends_the_question_and_nothing_is_learned(made, between):
    made.say("no sound please")
    made.say(between)
    made.say("yes")
    assert not made.speakers.device.silent and not any("no sound" in title for title in made.cards())


def test_a_question_of_the_command_itself_still_needs_its_own_yes(made):
    made.say("get me the browser")
    enable = made.say("yes")
    assert enable.reason == "question: enable" and made.programs.started == [] and made.cards() == {}
    done = made.say("yes")
    assert len(made.programs.started) == 1 and "Next time" in done.message


def test_a_no_to_that_question_is_not_learned_as_a_yes(made):
    made.say("get me the browser")
    assert made.say("yes").reason == "question: enable"
    assert "Next time" not in made.say("no").message and made.cards() == {} and made.programs.started == []


def test_the_next_command_is_not_taken_for_what_was_meant(made):
    assert "Did you mean: open brave?" in made.say("get me the browser").message
    assert "get me the browser" not in made.say("mute").message  # no second question about the same words


def test_a_no_that_cannot_be_saved_is_still_a_no(made, monkeypatch):
    monkeypatch.setattr(made.eren._experience.experience, "decline", lambda said: None)
    made.say("no sound please")
    assert made.say("no").kind == "chat"


def test_shutdown_is_asked_twice_and_never_learned(made):
    made.say("im going to bed")
    assert made.pc.asked == []
    assert made.say("yes").reason.startswith("question") and made.pc.asked == []
    made.say("no")
    assert made.cards() == {} and "Did you mean" in made.say("im going to bed").message and made.pc.asked == []


def test_what_did_not_work_is_not_learned(made):
    made.speakers.device.error = 5
    made.say("make the sound stop")
    answer = made.say("yes")
    assert answer.status is not ResultStatus.COMPLETED and "Next time" not in answer.message
    assert not any("make the sound stop" in title for title in made.cards())
    made.speakers.device.error = 0
    assert "Did you mean: mute?" in made.say("make the sound stop").message


def test_talk_is_answered_as_always(made):
    assert made.say("tell me a joke").kind == "chat" and made.model.asked == ["tell me a joke"]
    assert made.say("make it shorter").kind == "chat" and made.model.asked == ["tell me a joke"]  # it belongs to the talk


def test_not_in_gaming_mode_and_not_without_an_answer(made):
    for made.model.how in (Asked.BUSY, Asked.LATE, Asked.NO_ANSWER, Asked.NOT_ASKED, Asked.STOPPED):
        assert made.say("dont disturb me").kind == "chat"
    made.model.how, before = Asked.ANSWERED, len(made.model.asked)
    made.say("gaming mode")
    made.say("no")
    assert "Did you mean" not in made.say("dont disturb me").message and len(made.model.asked) == before


def test_stop_ends_the_choice(made):
    made.model.gate = threading.Event()
    results = Results()
    made.eren.add_observer(results)
    made.eren.submit(ErenRequest("dont disturb me"))
    assert wait_for(lambda: made.model.asked == ["dont disturb me"])
    made.eren.submit(ErenRequest("stop"))
    assert wait_for(lambda: len(results.results) == 2, 5) and made.model.stopped >= 1
    assert not any("Did you mean" in one.message for one in results.results)


def test_a_new_message_does_not_wait_for_the_choice(made):
    made.model.gate = threading.Event()  # as while the model is still loading
    results = Results()
    made.eren.add_observer(results)
    made.eren.submit(ErenRequest("dont disturb me"))
    assert wait_for(lambda: made.model.asked == ["dont disturb me"])
    made.eren.submit(ErenRequest("mute"))
    assert wait_for(lambda: made.speakers.device.silent, 5) and wait_for(lambda: len(results.results) == 2, 5)
    assert sorted(one.kind for one in results.results) == ["chat", "sound"]


def test_a_typing_mistake_is_learned_too(made):
    assert "Did you mean: gaming mode?" in made.say("gamin mode").message
    assert "Next time" in made.say("yes").message or made.eren.mode() == "gaming"
    assert made.model.asked == []


def test_nothing_is_logged(made, caplog):
    caplog.set_level("DEBUG")
    made.model.means["my zebrafinch sleeps"] = "mute"
    made.say("my zebrafinch sleeps")
    made.say("yes")
    made.say("my zebrafinch sleeps")
    assert made.speakers.device.silent and "zebrafinch" not in caplog.text


def test_after_a_while_a_short_message_is_no_follow_up_any_more():
    now, model = [0.0], Model()
    model.means = {"stop this noise": "mute"}
    one = Guesser(model, lambda: False, clock=lambda: now[0])
    one.talked()
    assert one.command_for("stop this noise") == ""
    now[0] = TALK_SECONDS + 1
    assert one.command_for("stop this noise") == "mute" and Guesser(None, lambda: False).command_for("stop this noise") == ""
