"""Web M5-B6: all parts of M5 together, in the real composition of KYRON Web, over stand-ins for Windows.

Every part has its own tests. Here it only matters that a sentence and an answer reach the right one of them.
"""

from __future__ import annotations

import itertools
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

from eren.core import web_composition
from eren.engines.code import CodeProjects
from shared.storage.projects import ProjectStore
from eren.core.contracts import ErenResult, ResultStatus
from eren.engines.typing import SystemTyping
from eren.engines.windows import OpenWindows
from tests.eren.ai.fake_ollama_server import stop_all
from tests.eren.core.test_web_composition import ask, guarded, paths  # noqa: F401 - fixtures
from tests.eren.fake_downloads import arrivals
from tests.eren.fake_files import workspaces
from tests.eren.fake_notepad import notepad
from tests.eren.fake_power import system_power
from tests.eren.fake_sound import system_sound
from tests.eren.fake_system import FakeSystem
from tests.eren.fake_windows import applications


_CREATE_CODE = web_composition.create_code


class Everything:
    """KYRON Web as it is composed, and what every stand-in was really asked."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, held, folder: Path) -> None:  # noqa: F811
        self.folder = folder
        self.pad, self.notes = notepad(folder / "pad")
        self.desk = self.pad._desk._windows
        self.sound, self.speakers = system_sound()
        self.space = workspaces(folder / "spaces")
        self.power, self.pc = system_power()
        self.apps, self.programs = applications(held.apps_config, folder / "windows", "notepad", "brave", on=False)
        self.system = FakeSystem()
        self.typing = SystemTyping(lambda: self.apps.is_on("notepad"), self.pad)
        for name, made in (("create_applications", lambda _: self.apps), ("create_windows", lambda: OpenWindows(self.pad._desk)),
                           ("create_sound", lambda: self.sound), ("create_files", lambda: self.space.files),
                           ("create_typing", lambda _: self.typing), ("create_power", lambda: self.power),
                           ("create_downloads", self.make_downloads), ("create_system", lambda: self.system.state)):
            monkeypatch.setattr(web_composition, name, made)
        if web_composition.create_code is _CREATE_CODE:  # otherwise the Owner's real programs would be looked at
            monkeypatch.setattr(web_composition, "create_code", lambda file, _: CodeProjects(ProjectStore(file), lambda *_: False, new_projects=folder / "code" / "Development", refused=lambda: ()))
        self.eren = web_composition.create_web_facade(held)
        self.eren.talk(True)  # what is no command is conversation here; the options for it have their own tests (test_web_choices)
        self.new_plan, self.eren._plans.new_plan = self.eren._plans.new_plan, None  # and a goal goes to the AI at once; the types of plans too (test_web_new_plan)

    def make_downloads(self, notify):
        self.arrivals = arrivals(self.folder / "downloads", notify)
        return self.arrivals.downloads

    def say(self, text: str) -> ErenResult:
        return ask(self.eren, text)

    def done(self) -> dict[str, int]:
        """How often each part has really done something."""
        return {"app": len(self.programs.started), "file": len(self.space.opening.started),
                "window": len(self.desk.asked), "sound": len(self.speakers.device.asked),
                "typing": self.notes.asked.count("put"), "power": len(self.pc.asked)}


@pytest.fixture
def all_parts(guarded, paths, monkeypatch, tmp_path) -> Iterator[Everything]:  # noqa: F811
    made = Everything(monkeypatch, paths, tmp_path / "stand-ins")
    made.eren.start()
    made.desk.add("brave", "Mail - Brave")
    made.space.add("c/letter.docx")
    yield made
    stop_all([made.eren])


@pytest.mark.parametrize("text, kind", [
    ("open notepad", "app"), ("open setup.exe", "app"), ("open notepad.exe", "app"), ("open notepad and type hello", "steps"),
    ("show recent files", "file"), ("open letter.docx", "file"), ("find letter", "file"), ("open my C workspace", "file"),
    ("show my windows", "window"), ("maximise brave", "window"), ("close brave", "window"),
    ("volume", "sound"), ("mute", "sound"), ("turn off the sound", "sound"),
    ("type shut down my pc in notepad", "typing"), ("type open brave in notepad", "typing"), ("open the file menu", "typing"),
    ("scroll down in notepad", "typing"), ("shut down my pc", "power"), ("go to sleep mode", "power"), ("restart", "power")])
def test_every_sentence_reaches_its_part(all_parts, text, kind):
    assert all_parts.say(text).kind == kind


@pytest.mark.parametrize("text", ["delete 2", "turn it up", "good night", "write a poem", "what is the volume of a sphere",
                                  "find a recipe for pancakes", "how do I shut down windows", "type 2 diabetes"])
def test_conversation_reaches_no_part_and_does_nothing(all_parts, text):
    assert all_parts.say(text).kind not in ("app", "file", "window", "sound", "typing", "power")
    assert set(all_parts.done().values()) == {0}


QUESTIONS = {"app": "open notepad", "file": "open letter.docx", "window": "close brave", "power": "shut down my pc"}


@pytest.mark.parametrize("first, second", itertools.permutations(QUESTIONS, 2))
def test_a_yes_goes_only_to_the_newest_question_and_only_once(all_parts, first, second):
    for kind in (first, second):
        answer = all_parts.say(QUESTIONS[kind])
        assert answer.kind == kind and "yes or no" in answer.message or "turn it ON" in answer.message
    assert set(all_parts.done().values()) == {0}
    for _ in range(3):
        all_parts.say("yes")
    did = all_parts.done()
    assert did.pop(second) >= 1 and set(did.values()) == {0}, did
    assert second != "power" or all_parts.pc.asked == ["shut down"]


@pytest.mark.parametrize("question", QUESTIONS)
@pytest.mark.parametrize("between", ["mute", "show recent files", "show my windows", "type hello in notepad", "good night",
                                     "restart", "no"])
def test_anything_in_between_ends_the_question(all_parts, question, between):
    all_parts.say(QUESTIONS[question])
    all_parts.say(between)
    before = all_parts.done()
    all_parts.say("yes")
    assert all_parts.done() == before


@pytest.mark.parametrize("kind", QUESTIONS)
@pytest.mark.parametrize("mode", ["gaming mode", "creation mode"])
def test_a_yes_never_reaches_a_question_that_a_mode_has_replaced_or_the_other_way_round(all_parts, kind, mode):
    all_parts.say(QUESTIONS[kind])
    all_parts.say(mode)
    all_parts.say("no")
    all_parts.say("yes")
    assert set(all_parts.done().values()) == {0}
    all_parts.say(mode)
    all_parts.say(QUESTIONS[kind])
    all_parts.say("no")
    assert all_parts.say("yes").kind != "mode" and set(all_parts.done().values()) == {0}


def test_numbers_belong_to_the_newest_list(all_parts):
    all_parts.say("show my windows")
    all_parts.say("show recent files")
    all_parts.say("close 1")
    assert all_parts.done()["window"] == 0
    all_parts.say("show my windows")
    all_parts.say("open 1")
    assert all_parts.done()["file"] == 0


def test_a_whole_session_keeps_private_things_private(all_parts, paths, caplog):  # noqa: F811
    caplog.set_level("DEBUG")
    all_parts.eren.set_app("notepad", True)
    all_parts.desk.add("brave", "Zebrafinch bank - Brave")
    all_parts.space.add("e/zebrafinch plan.txt")
    all_parts.speakers.device.name = "Zebrafinch Speakers"
    for text in ("show my windows", "minimise 1", "find zebrafinch", "open 1", "open zebrafinch plan.txt", "volume 30", "mute",
                 "type zebrafinch in notepad", "shut down", "no", "sleep mode", "yes"):
        assert all_parts.say(text).status is not ResultStatus.ERROR, text
    assert min(all_parts.done()[kind] for kind in ("file", "window", "sound", "typing", "power")) >= 1
    saved = paths.missions.read_text(encoding="utf-8")
    assert "zebrafinch" not in saved.lower()
    assert "zebrafinch" not in caplog.text.lower()
    assert "Type a text into Notepad" in saved and "Put the PC to sleep" in saved


def test_off_and_on_mean_the_same_everywhere(all_parts):
    assert "OFF" in all_parts.say("type hello in notepad").message and "OFF" in all_parts.say("open notepad").message
    all_parts.say("yes")
    assert all_parts.say("type hello in notepad").status is ResultStatus.COMPLETED
    all_parts.eren.set_app("notepad", False)
    assert "OFF" in all_parts.say("scroll down in notepad").message
    assert all_parts.say("minimise notepad").kind == "window"  # managing a window needs no permission


def test_everything_ends(guarded, paths, monkeypatch, tmp_path):  # noqa: F811
    before = set(threading.enumerate())
    made = Everything(monkeypatch, paths, tmp_path / "stand-ins")
    made.eren.start()
    assert made.eren.watch_windows_end(lambda: None)
    for text in ("show my windows", "show recent files", "volume", "shut down"):
        made.say(text)
    made.eren.stop()
    assert set(threading.enumerate()) <= before
