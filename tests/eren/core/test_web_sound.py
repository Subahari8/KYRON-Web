"""Web M5-B4: volume and mute through EREN's facade. Every device here is invented."""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from eren.conversation.handler import RequestHandler
from eren.core import web_sound
from eren.core.contracts import ErenRequest, ErenResult, FacadeState, ResultStatus
from eren.core.facade import _LazyBrain
from eren.core.web_apps import AppControl
from eren.core.web_facade import WebFacade
from eren.core.web_sound import SoundControl
from eren.core.web_windows import WindowControl
from eren.engines.sound import ENGINE, NO_DEVICE, SystemSound
from eren.execution.history import MissionStore
from eren.execution.mission_manager import MissionManager
from eren.execution.models import MissionStatus
from eren.execution.registry import ActionOutcome, ExecutorRegistry
from eren.planning.plan import Action
from tests.eren.ai.fake_ollama_server import stop_all, wait_for
from tests.eren.core.test_web_composition import Results, ask
from tests.eren.fake_desk import open_windows
from tests.eren.fake_sound import system_sound
from tests.eren.fake_windows import applications

DEVICE = " Device: Zebrafinch Speakers."


class Made:
    """EREN with sound, windows and applications over stand-ins."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.sound, self.windows = system_sound()
        self.apps, self.programs = applications(folder / "apps.json", folder / "windows", "notepad", "brave", on=False)
        desk, self.desk = open_windows(folder / "desk")
        registry = ExecutorRegistry()
        for part in (self.apps, desk, self.sound):
            registry.add(part.executor)
        missions = MissionManager(registry, MissionStore(folder / "missions.json"))
        self.control = SoundControl(self.sound, missions)
        self.eren = WebFacade(RequestHandler(_LazyBrain()), missions=missions, sound=self.control,
                              apps=AppControl(self.apps, missions, folder / "web.json"),
                              windows=WindowControl(desk, missions))

    def say(self, text: str) -> ErenResult:
        return ask(self.eren, text)

    @property
    def device(self):
        return self.windows.device


@pytest.fixture
def made(tmp_path: Path) -> Iterator[Made]:
    one = Made(tmp_path)
    one.eren.start()
    yield one
    stop_all([one.eren])


def test_reading_makes_no_mission_and_changes_nothing(made):
    answer = made.say("What is my current volume?")
    assert (answer.kind, answer.status) == ("sound", ResultStatus.COMPLETED)
    assert answer.message == "Volume is 50%. The system is not muted." + DEVICE
    assert made.eren.missions().history == () and made.device.asked == []


@pytest.mark.parametrize("text, says, level", [
    ("Increase volume.", "Volume is 60%. The system is not muted.", 60), ("Volume up.", "Volume is 60%. The system is not muted.", 60),
    ("Decrease volume.", "Volume is 40%. The system is not muted.", 40), ("Decrease volume by 5.", "Volume is 45%. The system is not muted.", 45),
    ("Set volume to 40 percent.", "Volume is 40%. The system is not muted.", 40), ("Volume 40%.", "Volume is 40%. The system is not muted.", 40),
    ("set volume to 100%", "Volume is 100%. The system is not muted.", 100),
    ("set volume to 0", "Volume is 0%. The system is not muted, but you hear nothing.", 0)])
def test_the_volume(made, text, says, level):
    answer = made.say(text)
    assert (answer.message, answer.status) == (says + DEVICE, ResultStatus.COMPLETED) and made.device.level == level
    assert made.eren.missions().history[0].status is MissionStatus.COMPLETED


def test_mute_unmute_and_volume_stay_apart(made):
    assert made.say("Mute system.").message == "Volume is 50%. The system is muted, so you hear nothing." + DEVICE
    assert made.say("mute").message.startswith("That was so already. Volume is 50%. The system is muted")
    assert made.say("set volume to 40").message == "Volume is 40%. The system is muted, so you hear nothing." + DEVICE
    assert "is muted" in made.say("louder").message and made.device.silent
    assert made.say("Is my system muted?").message == "Volume is 50%. The system is muted, so you hear nothing." + DEVICE
    assert made.say("Unmute.").message == "Volume is 50%. The system is not muted." + DEVICE


def test_louder_never_jumps(made):
    made.device.level = 5
    heard = []
    for _ in range(12):
        made.say("louder")
        heard.append(made.device.level)
    assert heard == [15, 25, 35, 45, 55, 65, 75, 85, 95, 100, 100, 100]
    assert made.say("louder").message.startswith("That was so already. Volume is 100%.")


@pytest.mark.parametrize("text, says", [
    ("set volume to 150", web_sound.BAD_VOLUME), ("set volume to -5", web_sound.BAD_VOLUME),
    ("set volume to 40.5", web_sound.BAD_VOLUME), ("set volume to loud", web_sound.BAD_VOLUME),
    ("increase volume by 500", web_sound.BAD_STEP), ("Mute Brave", web_sound.ONE_ONLY),
    ("set the volume of brave to 20", web_sound.ONE_ONLY)])
def test_what_is_not_possible_changes_nothing(made, text, says):
    answer = made.say(text)
    assert (answer.message, answer.status) == (says, ResultStatus.UNSUPPORTED)
    assert made.windows.looks == 0 and made.eren.missions().history == ()


@pytest.mark.parametrize("change, says, status", [
    ({"off_by": 9.0}, "I read something else afterwards. Volume is 29%.", ResultStatus.ERROR),
    ({"obeys": False}, "I read something else afterwards. Volume is 50%.", ResultStatus.ERROR),
    ({"error": 5}, "Windows refused the request", ResultStatus.ERROR),
    ({"lost_after_change": True}, "disappeared or changed in the middle", ResultStatus.ERROR)])
def test_no_success_without_the_proof(made, change, says, status):
    for name, value in change.items():
        setattr(made.device, name, value)
    answer = made.say("set volume to 20")
    assert says in answer.message and answer.status is status
    assert made.eren.missions().history[0].status is MissionStatus.FAILED


def test_without_a_device(made):
    made.windows.device = None
    assert made.say("volume").message == "Windows reports no playback device now."
    for text in ("mute", "louder", "set volume to 40"):
        answer = made.say(text)
        assert (answer.message, answer.status) == (NO_DEVICE, ResultStatus.UNSUPPORTED)


def test_the_device_for_calls_stays_as_it_is(made):
    for text in ("mute", "set volume to 10", "louder", "unmute", "volume"):
        made.say(text)
    assert (made.windows.calls.asked, made.windows.calls.level) == ([], 80.0)


@pytest.mark.parametrize("action", [
    Action(ENGINE, "SET_VOLUME"), Action(ENGINE, "SET_VOLUME", (("percent", 101),)), Action(ENGINE, "SET_VOLUME", (("percent", "40"),)),
    Action(ENGINE, "SET_VOLUME", (("percent", True),)), Action(ENGINE, "CHANGE_VOLUME", (("percent", 0),)),
    Action(ENGINE, "CHANGE_VOLUME", (("percent", 500),)), Action(ENGINE, "MUTE", (("device", "calls-2"),)),
    Action(ENGINE, "SET_DEVICE", (("percent", 40),)), Action(ENGINE, "RUN", (("command", "x"),))])
def test_the_executor_checks_everything_again(made, action):
    """The last gate, whatever led to the mission."""
    result = made.sound.executor.execute(action)
    assert result.outcome is ActionOutcome.REFUSED and result.is_allowed() and made.device.asked == []
    assert made.sound.executor.capabilities == {"SET_VOLUME", "CHANGE_VOLUME", "MUTE", "UNMUTE"}


def test_the_name_of_the_device_is_saved_and_logged_nowhere(made, caplog):
    caplog.set_level("DEBUG")
    made.device.name = "Zebrafinch\n\u202eSpeakers"
    for text in ("volume", "mute", "set volume to 30", "louder", "unmute"):
        assert "Device: Zebrafinch Speakers." in made.say(text).message
    saved = (made.folder / "missions.json").read_text(encoding="utf-8")
    for private in ("Zebrafinch", "speakers-1", "Speakers"):
        assert private not in saved and private not in caplog.text
    assert "Set the volume to 30%" in saved and "Sound action SET_VOLUME: done." in caplog.text


def test_the_core_gets_nothing_of_the_integrations(made):
    public = [getattr(made.sound, name) for name in dir(SystemSound) if not name.startswith("_")]
    assert not [one for one in (*public, made.sound.read()) if type(one).__module__.startswith("integrations")]


# -- together with the other parts -----------------------------------------------------------------------------------------


def test_applications_and_windows_work_as_before(made):
    made.desk.add("brave", "Mail - Brave")
    assert made.say("maximise brave").message == "Brave is maximised now."
    assert made.say("open notepad").message == "Notepad is OFF for me. Shall I turn it ON and open it?"
    assert made.say("mute").kind == "sound"  # no answer to the question, which is dropped
    assert made.say("yes").kind not in ("app", "sound", "window") and made.programs.started == []
    assert "closes all its tabs" in made.say("close brave").message
    made.say("volume")
    made.say("yes")
    assert [what for _, what in made.desk.asked] == ["maximise"]
    assert made.say("what is the volume of a sphere").kind != "sound"


def test_stop_and_the_end_of_kyron(made, monkeypatch):
    assert not made.eren.cancel_answer(1)
    made.device.obeys, waiting = False, threading.Event()
    monkeypatch.setattr(made.sound._sound, "_sleep", lambda seconds: (waiting.set(), time.sleep(0.01)))
    monkeypatch.setattr(made.sound._sound, "_clock", lambda: 0.0)  # it would wait for ever
    results = Results()
    made.eren.add_observer(results)
    number = made.eren.submit(ErenRequest("mute"))
    assert waiting.wait(5) and made.eren.cancel_answer(number)
    assert wait_for(lambda: results.results) and "muted, so" not in results.results[0].message
    monkeypatch.setattr(made.sound._sound, "_clock", time.monotonic)
    began = time.monotonic()
    made.eren.stop()
    assert time.monotonic() - began < 3 and made.eren.status().state is FacadeState.STOPPED


def test_an_error_is_an_honest_answer(made, monkeypatch, caplog):
    def broken() -> None:
        raise RuntimeError("zebrafinch")
    monkeypatch.setattr(made.sound, "read", broken)
    answer = made.say("volume")
    assert (answer.kind, answer.status) == ("sound", ResultStatus.ERROR) and "zebrafinch" not in answer.message + caplog.text
