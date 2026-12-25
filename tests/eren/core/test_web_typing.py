"""Web M5-B2: typing and scrolling through EREN's facade. Notepad and every note are invented."""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from eren.conversation.handler import RequestHandler
from eren.core import web_typing
from eren.core.contracts import ErenRequest, ErenResult, FacadeState, ResultStatus
from eren.core.facade import _LazyBrain
from eren.core.web_apps import AppControl
from eren.core.web_facade import WebFacade
from eren.core.web_files import FileControl
from eren.core.web_sound import SoundControl
from eren.core.web_typing import TypingControl
from eren.core.web_windows import WindowControl
from eren.engines.typing import ENGINE, OFF, SystemTyping
from eren.engines.windows import OpenWindows
from eren.execution.history import MissionStore
from eren.execution.mission_manager import MissionManager
from eren.execution.registry import ActionOutcome, ExecutorRegistry
from eren.planning.plan import Action
from tests.eren.ai.fake_ollama_server import stop_all, wait_for
from tests.eren.core.test_web_composition import Results, ask
from tests.eren.fake_files import workspaces
from tests.eren.fake_notepad import notepad
from tests.eren.fake_sound import system_sound
from tests.eren.fake_windows import applications


class Made:
    """EREN with typing, files, sound, windows and applications over stand-ins."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.pad, self.notes = notepad(folder / "pad")
        self.apps, self.programs = applications(folder / "apps.json", folder / "windows", "notepad", "brave", on=False)
        self.apps.begin()
        self.apps.set_on("notepad", True)
        self.typing = SystemTyping(lambda: self.apps.is_on("notepad"), self.pad)
        self.space = workspaces(folder / "spaces")
        windows, (sound, _) = OpenWindows(self.pad._desk), system_sound()
        registry = ExecutorRegistry()
        for part in (self.apps, windows, sound, self.space.files, self.typing):
            registry.add(part.executor)
        missions = MissionManager(registry, MissionStore(folder / "missions.json"))
        self.eren = WebFacade(RequestHandler(_LazyBrain()), missions=missions, typing=TypingControl(self.typing, missions),
                              workspace_files=FileControl(self.space.files, missions), sound=SoundControl(sound, missions),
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


def texts(made: Made, window: int) -> list[str]:
    return [tab.text for tab in made.notes.tabs[window]]


def test_typing(made):
    window = made.notes.window("my diary")
    answer = made.say("Type hello  world in Notepad")
    assert (answer.kind, answer.status) == ("typing", ResultStatus.COMPLETED)
    assert answer.message == "Typed into a new tab of Notepad and read back: 12 characters. I did not save it."
    assert texts(made, window) == ["my diary", "hello  world"]
    made.say("write 'one\ntwo' in notepad")
    assert texts(made, window) == ["my diary", "hello  world", "one\ntwo"]  # a new tab every time


def test_scrolling(made):
    window = made.notes.window("long")
    made.notes.tabs[window][0].lines = 60
    assert made.say("scroll down in notepad").message == "Scrolled down by one page in Notepad."
    assert made.say("scroll up in notepad").status is ResultStatus.COMPLETED
    assert "at the beginning already" in made.say("scroll up in notepad").message


def test_only_while_notepad_is_on(made):
    window = made.notes.window("my diary")
    made.eren.set_app("notepad", False)
    for text in ("type hello in notepad", "scroll down in notepad"):
        answer = made.say(text)
        assert (answer.message, answer.status) == (OFF, ResultStatus.UNSUPPORTED)
    key = made.typing.keep("hello")  # and the executor asks again
    for action in (Action(ENGINE, "TYPE_TEXT", (("text", key),)), Action(ENGINE, "SCROLL", (("pages", 1),))):
        assert made.typing.executor.execute(action).message == OFF
    assert texts(made, window) == ["my diary"] and made.notes.asked == [] and made.programs.started == []
    assert not made.apps.is_on("notepad")  # it was not turned ON either


@pytest.mark.parametrize("text, says", [
    ("write a poem in notepad", web_typing.QUOTES), ("type hello in brave", web_typing.ELSEWHERE), ("scroll down", web_typing.WHERE),
    ("type my password in notepad", web_typing.NEVER_TYPED), ("press enter", web_typing.CONTROL),
    ("open the file menu", web_typing.CONTROL), ("click save", web_typing.CONTROL)])
def test_what_is_not_possible(made, text, says):
    made.notes.window()
    answer = made.say(text)
    assert (answer.message, answer.status) == (says, ResultStatus.UNSUPPORTED)
    assert made.notes.asked == [] and made.eren.missions().history == ()


@pytest.mark.parametrize("change, says", [
    ({"adds": 0}, "I typed nothing. Your notes were not touched"), ({"new_text": "old"}, "I typed nothing"),
    ({"keeps": str.upper}, "could not confirm"), ({"error": "put"}, "could not confirm")])
def test_no_success_without_the_proof(made, change, says):
    made.notes.window("my diary")
    for name, value in change.items():
        setattr(made.notes, name, value)
    answer = made.say("type hello in notepad")
    assert says in answer.message and answer.status is not ResultStatus.COMPLETED


def test_the_executor_refuses_whatever_led_to_it(made):
    made.notes.window()
    key = made.typing.keep("hello")
    for action in (Action(ENGINE, "TYPE_TEXT", (("text", "hello"),)), Action(ENGINE, "TYPE_TEXT", (("text", key + 1),)),
                   Action(ENGINE, "TYPE_TEXT", (("text", key), ("app", "brave"))), Action(ENGINE, "TYPE_TEXT"),
                   Action(ENGINE, "SCROLL", (("pages", 50),)), Action(ENGINE, "SCROLL", (("pages", True),)),
                   Action(ENGINE, "PRESS", (("key", "enter"),))):
        assert made.typing.executor.execute(action).outcome is ActionOutcome.REFUSED, action
    assert made.notes.asked == [] and made.typing.executor.capabilities == {"TYPE_TEXT", "SCROLL"}
    assert made.typing.executor.execute(Action(ENGINE, "TYPE_TEXT", (("text", key),))).outcome is ActionOutcome.COMPLETED
    assert made.typing.executor.execute(Action(ENGINE, "TYPE_TEXT", (("text", key),))).outcome is ActionOutcome.REFUSED  # once


@pytest.mark.parametrize("text", ["", "x" * 5001, "a\x00b", "a\x1bb", "\ud800"])
def test_what_cannot_be_typed(made, text):
    assert made.typing.keep(text) == 0


def test_the_text_is_saved_logged_and_kept_nowhere(made, caplog):
    caplog.set_level("DEBUG")
    made.notes.window("zebra diary")
    for text in ("type zebrafinch words in notepad", "write 'zebrafinch' in notepad", "write zebrafinch in notepad"):
        assert "zebra" not in made.say(text).message
    made.notes.error = "put"
    made.say("type zebrafinch in notepad")
    made.eren.set_app("notepad", False)
    made.say("type zebrafinch in notepad")
    saved = (made.folder / "missions.json").read_text(encoding="utf-8")
    assert "zebra" not in saved + caplog.text and "Type a text into Notepad" in saved and made.typing._texts == {}
    assert "Notepad action TYPE_TEXT: done." in caplog.text


def test_typing_is_no_answer_to_a_question_and_other_parts_work_as_before(made):
    window = made.notes.window()
    made.space.add("c/letter.docx")
    made.say("open letter.docx")
    assert made.say("type yes in notepad").status is ResultStatus.COMPLETED
    assert made.say("yes").kind != "file" and made.space.opening.started == []
    made.pad._desk._windows.add("brave", "Mail - Brave")
    made.say("close brave")
    made.say("type yes in notepad")
    assert made.say("yes").kind != "window" and texts(made, window)[1:] == ["yes", "yes"]
    assert made.say("maximise brave").kind == "window" and made.say("mute").kind == "sound"
    assert made.say("find letter.docx").kind == "file" and made.say("write a poem").kind not in ("typing", "file")
    assert made.say("open notepad and type hello").kind == "app"


def test_the_core_gets_nothing_of_the_integrations(made):
    public = [getattr(made.typing, name) for name in dir(SystemTyping) if not name.startswith("_")]
    assert not [one for one in public if type(one).__module__.startswith("integrations")]


def test_an_error_is_an_honest_answer(made, monkeypatch, caplog):
    def broken(text: str) -> int:
        raise RuntimeError("zebrafinch")
    monkeypatch.setattr(made.typing, "keep", broken)
    answer = made.say("type hello in notepad")
    assert (answer.kind, answer.status) == ("typing", ResultStatus.ERROR) and "zebrafinch" not in answer.message + caplog.text


def test_stop_and_the_end_of_kyron(made, monkeypatch):
    made.notes.window()
    made.notes.adds, began = 0, threading.Event()  # the new tab never comes
    monkeypatch.setattr(made.pad, "_clock", lambda: 0.0)  # it would wait for ever
    monkeypatch.setattr(made.pad, "_sleep", lambda seconds: (began.set(), time.sleep(0.01)))
    results = Results()
    made.eren.add_observer(results)
    number = made.eren.submit(ErenRequest("type hello in notepad"))
    assert began.wait(5) and made.eren.cancel_answer(number)
    assert wait_for(lambda: results.results) and "You stopped me before anything was typed" in results.results[0].message
    began.clear()
    made.eren.submit(ErenRequest("type hello in notepad"))
    assert began.wait(5)
    start = time.monotonic()
    made.eren.stop()
    assert time.monotonic() - start < 3 and made.eren.status().state is FacadeState.STOPPED and "put" not in made.notes.asked
