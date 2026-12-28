"""Web M5-F1: the three modes in the real composition, over stand-ins for Windows and Ollama."""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator

import pytest

from eren.ai.runtime import RuntimeState
from eren.ai.web import CHAT_MODEL, CODE_MODEL, create_web_ai, web_config
from eren.core import web_composition, web_modes
from eren.core.contracts import ErenRequest
from eren.core.web_modes import ASK_AI as ASKS, NO_AI, RECORDING, told
from eren.engines.system import SystemValues
from tests.eren.ai.fake_ollama_server import FakeOllama, FakeServerFactory, stop_all, wait_for
from tests.eren.ai.test_web_ai import BOTH, QUICK, chats
from tests.eren.core.test_web_composition import Results, ask, guarded, paths  # noqa: F401 - fixtures
from tests.eren.fake_system import FakeSystem
from tests.eren.fake_windows import applications

FOREIGN = "llama:1b"
ASK_AI = ASKS.format(mode="Gaming Mode", what="game")


class Kyron:
    """KYRON Web as it is composed, with an Ollama that somebody else has started, or with its own."""

    def __init__(self, monkeypatch, held, folder, *, running: bool) -> None:  # noqa: F811
        self.ollama = FakeOllama(models=(*BOTH, FOREIGN), listen=running)
        self.runtime, self.service = create_web_ai(web_config(self.ollama.base_url),
                                                   server_factory=FakeServerFactory(self.ollama), **QUICK)
        self.system = FakeSystem()
        self.apps, self.programs = applications(held.apps_config, folder, "openshot", on=True)
        monkeypatch.setattr(web_composition, "create_ai", lambda: (self.runtime, self.service))
        monkeypatch.setattr(web_composition, "create_applications", lambda _: self.apps)
        monkeypatch.setattr(web_composition, "create_system", lambda: self.system.state)
        self.eren = web_composition.create_web_facade(held)
        self.eren.talk(True)  # as in test_m5_integration
        self.eren.start()
        assert wait_for(lambda: self.runtime.status().state in (RuntimeState.AVAILABLE, RuntimeState.READY), 10)

    def say(self, text: str):
        return ask(self.eren, text)

    def unloaded(self) -> list[str]:
        return [body["model"] for _, path, body, _ in self.ollama.requests if path == "/api/generate" and body["keep_alive"] == 0]


@pytest.fixture
def make(guarded, paths, monkeypatch, tmp_path) -> Iterator:  # noqa: F811
    made: list[Kyron] = []

    def one(*, running: bool = True) -> Kyron:
        made.append(Kyron(monkeypatch, paths, tmp_path / "programs", running=running))
        return made[-1]
    yield one
    stop_all([thing for kyron in made for thing in (kyron.eren, kyron.ollama)])


# -- the video memory ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("running", [True, False], ids=["the user's Ollama", "KYRON's own"])
def test_gaming_mode_takes_only_kyrons_models_out(make, running):
    kyron = make(running=running)
    kyron.ollama.loaded.update({CHAT_MODEL: "5m", CODE_MODEL: "5m", FOREIGN: "5m"})
    answer = kyron.say("EREN, Gaming Mode")
    assert answer.message == f"Gaming Mode is on. {web_modes._FREED[web_modes.Freed.DONE]} {RECORDING}"
    assert set(kyron.ollama.loaded) == {FOREIGN} and kyron.unloaded() == [CHAT_MODEL, CODE_MODEL]
    assert kyron.eren.mode() == "gaming" and kyron.runtime.status().state is RuntimeState.AVAILABLE


def test_nothing_loaded_and_no_ollama_are_told_as_they_are(make):
    kyron = make()
    assert "No AI model of KYRON was in the video memory" in kyron.say("gaming mode").message and kyron.unloaded() == []
    kyron.ollama.stop()
    assert "Ollama does not answer" in kyron.say("gaming mode").message


def test_an_ollama_that_is_slow_while_it_unloads_is_no_failure(make):
    """Seen in the Owner's test of 2026-12-25: the model was gone, but KYRON had given up after two seconds."""
    kyron = make()
    kyron.ollama.loaded[CHAT_MODEL] = "5m"
    kyron.ollama.slow_unloads = [2.6]
    results = Results()
    kyron.eren.add_observer(results)
    kyron.eren.submit(ErenRequest("gaming mode"))
    assert wait_for(lambda: results.results, 15)
    assert web_modes._FREED[web_modes.Freed.DONE] in results.results[0].message and kyron.ollama.loaded == {}


def test_a_model_that_stays_is_no_success(make, monkeypatch):
    kyron = make()
    monkeypatch.setattr("eren.ai.web.FREE_SECONDS", 0.3)
    monkeypatch.setattr(type(kyron.runtime._api), "unload", lambda *_: True)
    kyron.ollama.loaded[CHAT_MODEL] = "5m"
    assert "I could not take" in kyron.say("gaming mode").message and kyron.eren.mode() == "gaming"


def test_ollama_that_hangs_holds_up_nobody_and_stop_works(make):
    kyron = make()
    kyron.ollama.hang_all = True
    results = Results()
    kyron.eren.add_observer(results)
    number, began = kyron.eren.submit(ErenRequest("gaming mode")), time.monotonic()
    assert wait_for(lambda: kyron.eren.cancel_answer(number), 5) and wait_for(lambda: results.results, 5)
    assert time.monotonic() - began < 4 and "as soon as Ollama is ready" in results.results[0].message
    assert kyron.eren.mode() == "gaming"
    kyron.ollama.hang_all = False


def test_kyrons_own_ollama_loads_no_model_again_while_the_user_plays(make):
    kyron = make(running=False)
    kyron.say("gaming mode")
    kyron.ollama.stop()  # it does not answer for a moment; then the manager looks after the model again
    assert wait_for(lambda: kyron.runtime.status().state is RuntimeState.STOPPED_RUNNING, 10)
    kyron.ollama.start()
    assert wait_for(lambda: kyron.runtime.status().state is RuntimeState.AVAILABLE, 10)
    assert kyron.runtime.owned and CHAT_MODEL not in kyron.ollama.loaded


# -- an answer of the AI model ---------------------------------------------------------------------------------


def test_the_ai_model_is_asked_only_after_a_yes_and_leaves_again(make):
    kyron = make()
    kyron.say("gaming mode")
    kyron.say("no")
    for _ in range(2):  # every answer needs its own yes
        before = len(chats(kyron.ollama))
        assert kyron.say("tell me about zebrafinches").message == ASK_AI and len(chats(kyron.ollama)) == before
        assert kyron.say("yes").message == "hi"
        assert chats(kyron.ollama)[-1]["messages"][-1]["content"] == "tell me about zebrafinches"
        assert chats(kyron.ollama)[-1]["keep_alive"] == 0 and CHAT_MODEL not in kyron.ollama.loaded


@pytest.mark.parametrize("reply", ["no", "stop", "mute", "normal mode", "how is my pc doing"])
def test_everything_but_a_yes_drops_the_question(make, reply):
    kyron = make()
    kyron.say("gaming mode")
    kyron.say("tell me about zebrafinches")
    answer = kyron.say(reply)
    assert reply != "no" or answer.message == NO_AI
    kyron.say("yes")
    assert "zebrafinches" not in str(chats(kyron.ollama))


def test_another_question_to_the_model_takes_the_place_of_the_first(make):
    kyron = make()
    kyron.say("gaming mode")
    kyron.say("tell me about zebrafinches")
    assert kyron.say("tell me about penguins").message == ASK_AI
    kyron.say("yes")
    assert "penguins" in str(chats(kyron.ollama)) and "zebrafinches" not in str(chats(kyron.ollama))


def test_an_old_question_is_over(make):
    kyron = make()
    kyron.say("gaming mode")
    kyron.say("tell me about zebrafinches")
    kyron.eren._modes._clock = lambda: time.monotonic() + web_modes.QUESTION_SECONDS + 1
    kyron.say("yes")
    assert "zebrafinches" not in str(chats(kyron.ollama))


@pytest.mark.parametrize("mode", ["normal mode", "stop gaming mode"])
def test_normal_mode_asks_nothing_and_lets_a_model_stay(make, mode):
    kyron = make()
    kyron.say("gaming mode")
    kyron.say(mode)
    kyron.say("no")
    assert kyron.say("tell me about penguins").message == "hi" and CHAT_MODEL in kyron.ollama.loaded
    assert not kyron.runtime.sparing


# -- the modes and their questions ---------------------------------------------------------------------------------


def test_recording_after_a_yes_makes_obs_ready(make):
    """Until IX-11 this opened OpenShot, which records no games and is not on this computer any more."""
    kyron = make()
    kyron.say("gaming mode")
    assert "OBS" in kyron.say("yes").message and kyron.programs.started == []


@pytest.mark.parametrize("words", ["EREN, Editing Mode", "creation mode", "I want to go to editing mode", "turn on edit mode"])
def test_editing_mode_leaves_the_graphics_card_to_the_editing_program(make, words):
    """The Owner on 2026-12-28 (IX-11): "go into Editing mode (gaming mode)"."""
    kyron = make()
    kyron.ollama.loaded.update({CHAT_MODEL: "5m", CODE_MODEL: "5m", FOREIGN: "5m"})
    answer = kyron.say(words)
    assert answer.message == f"Editing Mode is on. {web_modes._FREED[web_modes.Freed.DONE]}" and kyron.eren.mode() == "creation"
    assert set(kyron.ollama.loaded) == {FOREIGN} and "already" in kyron.say("editing mode").message
    asked = kyron.say("tell me about zebrafinches")
    assert "Editing Mode is on" in asked.message and "editing program" in asked.message and chats(kyron.ollama) == []
    assert kyron.say("yes").message == "hi" and wait_for(lambda: CHAT_MODEL not in kyron.ollama.loaded, 5)
    assert kyron.say("which mode is on").message == "Editing Mode is on."
    kyron.say("stop editing mode")
    assert kyron.eren.mode() == "normal" and kyron.say("tell me about penguins").message == "hi" and CHAT_MODEL in kyron.ollama.loaded


def test_which_mode_and_the_way_back(make):
    kyron = make()
    assert kyron.say("what mode am I in").message == "Normal Mode is on."
    assert "already" in kyron.say("normal mode").message
    kyron.say("gaming mode")
    again = kyron.say("gaming mode")
    assert "already" in again.message and RECORDING not in again.message
    assert kyron.say("what mode am I in").message == "Gaming Mode is on."
    kyron.say("stop gaming mode")
    assert kyron.eren.mode() == "normal"


def test_the_mode_can_be_a_step(make):
    kyron = make()
    kyron.say("gaming mode")
    answer = kyron.say("normal mode and how much memory is used")
    assert answer.message == ("Step 1: Normal Mode is on. Everything works as usual.\n"
                              "Step 2: Memory: 8.0 of 16.0 GB used, 8.0 GB free.")
    asked = kyron.say("how much memory is used and editing mode")
    assert asked.kind == "steps" and "Editing Mode is on." in asked.message and kyron.eren.mode() == "creation"


# -- measurements ---------------------------------------------------------------------------------------------------


def test_measurements_are_told(make):
    kyron = make()
    text = kyron.say("How is my PC doing?").message
    assert text == ("Processor: 12% busy.\nMemory: 8.0 of 16.0 GB used, 8.0 GB free.\nGraphics card: 41% busy.\n"
                    "Video memory: 5.0 of 6.0 GB used, 1.0 GB free.\nBusiest disk: 3% busy.\nGraphics card: 61 °C.")
    assert kyron.say("how much memory is used").message == "Memory: 8.0 of 16.0 GB used, 8.0 GB free."
    assert web_modes.NO_HEAT in kyron.say("what is the cpu temperature").message
    assert kyron.say("is a game running").message == web_modes.NO_GAME
    assert chats(kyron.ollama) == []


def test_missing_values_are_never_zero():
    text = told("values", SystemValues())
    assert text.count(web_modes.NOT_AVAILABLE) == 6 and "0" not in text


def test_nothing_private_is_logged_and_everything_ends(make, caplog):
    caplog.set_level("DEBUG")
    before = set(threading.enumerate())
    kyron = make()
    for text in ("gaming mode", "no", "tell me about zebrafinches", "yes", "how is my pc doing"):
        kyron.say(text)
    kyron.eren.stop()
    kyron.ollama.stop()
    assert wait_for(lambda: set(threading.enumerate()) <= before, 5)
    assert "zebrafinch" not in caplog.text.lower() and "61" not in " ".join(
        record.getMessage() for record in caplog.records if record.name.startswith("eren.core.web_modes"))
