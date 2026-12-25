"""Web M5-B5: shutdown and sleep through EREN's facade, on a stand-in. Nothing is ever really shut down."""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest

from eren.conversation.handler import RequestHandler
from eren.core import web_power
from eren.core.contracts import ErenRequest, ErenResult, FacadeState, ResultStatus
from eren.core.facade import _LazyBrain
from eren.core.web_apps import AppControl
from eren.core.web_facade import WebFacade
from eren.core.web_files import FileControl
from eren.core.web_power import PowerControl
from eren.core.web_windows import WindowControl
from eren.engines.power import COUNTDOWN_SECONDS, ENGINE, SystemPower
from eren.execution.history import MissionStore
from eren.execution.mission_manager import MissionManager
from eren.execution.registry import ActionOutcome, ExecutorRegistry
from eren.planning.plan import Action
from tests.eren.ai.fake_ollama_server import stop_all, wait_for
from tests.eren.core.test_web_composition import Results, ask
from tests.eren.fake_desk import open_windows
from tests.eren.fake_files import workspaces
from tests.eren.fake_power import system_power
from tests.eren.fake_windows import applications


class Made:
    """EREN with power, files, windows and applications over stand-ins."""

    def __init__(self, folder: Path) -> None:
        self.folder, self.offset = folder, 0.0
        self.power, self.pc = system_power()
        self.apps, self.programs = applications(folder / "apps.json", folder / "windows", "notepad", "brave", on=False)
        windows, self.desk = open_windows(folder / "desk")
        self.space = workspaces(folder / "spaces")
        registry = ExecutorRegistry()
        for part in (self.apps, windows, self.space.files, self.power):
            registry.add(part.executor)
        missions = MissionManager(registry, MissionStore(folder / "missions.json"))
        self.control = PowerControl(self.power, windows, missions, clock=lambda: time.monotonic() + self.offset)
        self.eren = WebFacade(RequestHandler(_LazyBrain()), missions=missions, power=self.control,
                              workspace_files=FileControl(self.space.files, missions),
                              apps=AppControl(self.apps, missions, folder / "web.json"),
                              windows=WindowControl(windows, missions))

    def say(self, text: str) -> ErenResult:
        return ask(self.eren, text)


@pytest.fixture
def made(tmp_path: Path) -> Iterator[Made]:
    one = Made(tmp_path)
    one.eren.start()
    yield one
    stop_all([one.eren])


@pytest.mark.parametrize("text, asked, says", [("Shut down my PC", "shut down", "I asked Windows to shut down."),
                                               ("Put the PC to sleep", "sleep", "I asked Windows to put the PC to sleep.")])
def test_only_after_yes_and_the_countdown(made, text, asked, says):
    question = made.say(text)
    assert (question.kind, question.status) == ("power", ResultStatus.COMPLETED)
    assert "Please answer yes or no" in question.message and "10 seconds" in question.message
    assert made.pc.asked == [] and made.eren.missions().history == ()
    began = made.pc.clock()
    answer = made.say("yes")
    assert answer.message.startswith(says) and answer.status is ResultStatus.COMPLETED and made.pc.asked == [asked]
    assert made.pc.clock() - began >= COUNTDOWN_SECONDS
    assert made.say("yes").kind != "power" and made.pc.asked == [asked]  # it counted once


def test_the_question_names_the_open_programs_but_no_title(made, caplog):
    caplog.set_level("DEBUG")
    made.desk.add("obs", "zebrafinch recording")
    made.desk.add("brave", "KYRON - Brave")
    store = made.desk.add(title="zebrafinch letter \u2014 Chatter", program=r"C:\Windows\System32\ApplicationFrameHost.exe")
    store.facts = replace(store.facts, identity=replace(store.facts.identity, store="Invented.Chatter_1!App"))
    message = made.say("shut down").message
    assert message.startswith("Open now: Brave, Chatter, OBS Studio. I cannot see whether") and "zebrafinch" not in message
    made.say("no")
    assert "OBS" not in caplog.text and "zebrafinch" not in caplog.text


@pytest.mark.parametrize("reply", ["no", "nope", "maybe", "yes but later", "wait", "good night", "what is the time", "yes yes yes no"])
def test_anything_but_a_clear_yes_drops_it(made, reply):
    made.say("shut down")
    made.say(reply)
    made.say("yes")
    assert made.pc.asked == []


def test_the_question_ends_after_thirty_seconds(made):
    made.say("shut down")
    made.offset += 31
    assert made.say("yes").kind != "power" and made.pc.asked == []


def test_a_yes_to_another_question_never_counts(made):
    made.space.add("c/letter.docx")
    made.desk.add("brave", "Mail - Brave")
    for other in ("open notepad", "open letter.docx", "close brave"):
        made.say("shut down")
        made.say(other)
        made.say("yes")  # the answer to the newer question
        made.say("yes")  # and the old one is over
        assert made.pc.asked == [], other
    for other in ("open notepad", "open letter.docx", "close brave"):
        made.say(other)
        started, opened, closed = len(made.programs.started), len(made.space.opening.started), len(made.desk.asked)
        made.say("shut down")
        made.say("no")
        made.say("yes")
        assert (len(made.programs.started), len(made.space.opening.started), len(made.desk.asked)) == (started, opened, closed)
    assert made.pc.asked == []


def test_whatever_another_part_answers_ends_the_question(made):
    for other in ("open setup.exe", "show recent files", "show my windows"):  # the first is answered before power looks
        made.say("shut down")
        assert made.say(other).kind in ("app", "file", "window")
        made.say("yes")
        assert made.pc.asked == [], other


@pytest.mark.parametrize("text, says", [("restart my pc", web_power.OTHER), ("shut down in 10 minutes", web_power.OTHER),
                                        ("hibernate", web_power.OTHER), ("shut down kyron", web_power.KYRON),
                                        ("cancel shutdown", web_power.CANCEL)])
def test_what_is_not_possible(made, text, says):
    answer = made.say(text)
    assert (answer.message, answer.status) == (says, ResultStatus.UNSUPPORTED)
    made.say("yes")
    assert made.pc.asked == [] and made.eren.missions().history == ()


@pytest.mark.parametrize("change", ["takes", "error"])
def test_windows_refuses(made, change):
    made.pc.takes, made.pc.error = change != "takes", change == "error"
    made.say("shut down")
    answer = made.say("yes")
    assert answer.message == "Windows refused it, so the PC stays on." and answer.status is ResultStatus.UNSUPPORTED


def test_a_long_sleep_still_gets_its_answer(made, monkeypatch):
    real = made.pc.sleep

    def sleep() -> bool:
        made.offset += 8 * 3600  # the clock goes on
        time.sleep(0.2)
        return real()
    monkeypatch.setattr(made.pc, "sleep", sleep)
    made.say("sleep mode")
    assert "it is awake again" in made.say("yes").message


def test_the_executor_refuses_whatever_led_to_it(made):
    executor = made.power.executor
    for what in ("SHUT_DOWN", "SLEEP", "RESTART", "SHUT_DOWN_NOW"):
        assert executor.execute(Action(ENGINE, what)).outcome is ActionOutcome.REFUSED
    made.power.agree("SLEEP")
    assert executor.execute(Action(ENGINE, "SHUT_DOWN")).outcome is ActionOutcome.REFUSED  # yes to something else
    assert executor.execute(Action(ENGINE, "SLEEP")).outcome is ActionOutcome.REFUSED  # and that is used up
    made.power.agree("SHUT_DOWN")
    assert executor.execute(Action(ENGINE, "SHUT_DOWN", (("force", True),))).outcome is ActionOutcome.REFUSED
    made.power.agree("SHUT_DOWN")
    made.power.agree("")
    assert executor.execute(Action(ENGINE, "SHUT_DOWN")).outcome is ActionOutcome.REFUSED
    assert made.pc.asked == [] and executor.capabilities == {"SHUT_DOWN", "SLEEP"}


def slow_countdown(made: Made, monkeypatch: pytest.MonkeyPatch) -> threading.Event:
    """Let the countdown last until it is stopped; return the sign that it runs."""
    runs = threading.Event()
    monkeypatch.setattr(made.power.executor, "_clock", lambda: 0.0)
    monkeypatch.setattr(made.power.executor, "_sleep", lambda seconds: (runs.set(), time.sleep(0.01)))
    return runs


def test_the_stop_button_ends_the_countdown(made, monkeypatch):
    runs, results = slow_countdown(made, monkeypatch), Results()
    made.say("shut down")
    made.eren.add_observer(results)
    number = made.eren.submit(ErenRequest("yes"))
    assert runs.wait(5) and made.eren.cancel_answer(number)
    assert wait_for(lambda: results.results) and results.results[0].message == "You stopped it. The PC stays on."
    assert made.pc.asked == [] and not made.control.cancel()


def test_stopping_in_the_last_moment(made):
    executor, stop = made.power.executor, made.power.next_stop()
    made.power.agree("SHUT_DOWN")
    executor._sleep = lambda seconds: (made.pc.clock.sleep(COUNTDOWN_SECONDS), stop.set())
    assert executor.execute(Action(ENGINE, "SHUT_DOWN")).message == "You stopped it. The PC stays on." and made.pc.asked == []


def test_the_end_of_kyron_ends_the_countdown(made, monkeypatch):
    runs = slow_countdown(made, monkeypatch)
    made.say("shut down")
    made.eren.submit(ErenRequest("yes"))
    assert runs.wait(5)
    began = time.monotonic()
    made.eren.stop()
    assert time.monotonic() - began < 3 and made.eren.status().state is FacadeState.STOPPED and made.pc.asked == []


def test_an_error_is_an_honest_answer_and_asks_nothing(made, monkeypatch, caplog):
    def broken() -> str:
        raise RuntimeError("zebrafinch")
    monkeypatch.setattr(made.control, "_open_programs", broken)
    answer = made.say("shut down")
    assert (answer.kind, answer.status) == ("power", ResultStatus.ERROR) and "zebrafinch" not in answer.message + caplog.text
    made.say("yes")
    assert made.pc.asked == []


def test_the_core_gets_nothing_of_the_integrations(made):
    public = [getattr(made.power, name) for name in dir(SystemPower) if not name.startswith("_")]
    assert not [one for one in public if type(one).__module__.startswith("integrations")]


def test_the_end_of_windows_reaches_whoever_listens_or_is_honestly_missing(made, monkeypatch, caplog):
    def broken(ends) -> None:
        raise OSError("zebrafinch")
    monkeypatch.setattr(made.power._signal, "start", broken)
    assert made.eren.watch_windows_end(lambda: None) is False
    assert "cannot be heard (OSError)" in caplog.text and "zebrafinch" not in caplog.text
    assert WebFacade(RequestHandler(_LazyBrain())).watch_windows_end(lambda: None) is False
