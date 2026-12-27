"""Web SY-1 to SY-4: storage, startup apps and the network in the real composition; Windows is a stand-in and everything is invented."""

from __future__ import annotations

import json
import logging
import time
from dataclasses import replace
from pathlib import Path

import pytest

from eren.conversation.computer import ComputerWish, understand
from eren.core import web_composition
from eren.core import web_computer as w
from eren.core.contracts import ResultStatus
from eren.engines.computer import ENGINE, NOT_AGREED, SWITCH, Computer
from eren.execution.registry import refused
from eren.planning.plan import Action
from integrations.windows.computer import Drive, Entry, Network
from tests.eren.ai.fake_ollama_server import stop_all
from tests.eren.core.test_web_composition import guarded, paths  # noqa: F401 - fixtures
from tests.eren.test_m5_integration import Everything

GB = 2 ** 30


class Windows:
    """What ``integrations.windows.computer`` would say."""

    def __init__(self) -> None:
        self.all = (Drive("C", 465 * GB, 300 * GB), Drive("E", 466 * GB, 12 * GB))
        self.now = Network("internet", "cable", 10 ** 9, 1000, 2000)
        self.apps = [Entry("run", "Zebra", "Zebra Chat", True, True, "a"), Entry("run", "Quiet", "Quiet", False, True, "b"), Entry("all", "Driver", "Driver", True, False, "c")]
        self.shown, self.switched, self.refuses = [], [], False

    def drives(self):
        return self.all

    def network(self):
        return self.now

    def entries(self):
        return tuple(self.apps)

    def switch(self, entry, on):
        self.switched.append((entry.name, on))
        if self.refuses:
            return False
        self.apps = [replace(one, on=on) if one.name == entry.name else one for one in self.apps]
        return True

    def show(self, page):
        self.shown.append(page)
        return not self.refuses


@pytest.fixture
def made(guarded, paths, monkeypatch, tmp_path):  # noqa: F811
    windows, big, small = Windows(), tmp_path / "big", tmp_path / "small"
    (big / "deep").mkdir(parents=True)
    small.mkdir()
    (big / "deep" / "zebrafinch.bin").write_bytes(b"x" * 3_000_000)
    (small / "a.txt").write_bytes(b"x" * 10)
    monkeypatch.setattr(web_composition, "create_computer", lambda files, kyron: Computer({"Small": small, "Big": big, "Gone": tmp_path / "gone"}, windows))
    one = Everything(monkeypatch, paths, tmp_path / "stand-ins")
    one.win = windows
    one.eren.start()
    yield one
    stop_all([one.eren])


def view(made, what: str = "show") -> dict:
    return made.eren.home("computer " + what)


def test_the_room_on_the_drives(made):
    told = made.say("how much space is free?")
    assert told.kind == "computer" and told.message == ("Drive C: 300 GB of 465 GB are free (64%).\nDrive E: 12 GB of 466 GB are free (2%).\n"
                                                        "Drive E is nearly full. To make room, say \"clean up my drive\", and I open the page of Windows for that.")
    assert made.say("how full is drive c").message == "Drive C: 300 GB of 465 GB are free (64%)." and made.say("how much space is left on x").message == "There is no built-in drive X."
    made.win.all = ()
    assert made.say("show my storage").message == w.NOT_KNOWN


def test_what_takes_the_room_is_measured_beside(made):
    assert made.say("what takes up so much space?").message == w.MEASURING
    end = time.monotonic() + 5
    while view(made)["measuring"] and time.monotonic() < end:
        time.sleep(0.01)
    told = made.say("what takes up so much space?").message
    assert told.startswith("These folders I know:\n1. Big: 3 MB\n2. Small: 0 MB") and "Gone" not in told and "zebrafinch" not in told
    assert [(one["name"], one["size"], one["whole"]) for one in view(made)["places"]] == [("Small", 10, True), ("Big", 3_000_000, True)]


def test_cleaning_up_only_opens_the_page_of_windows(made):
    before = sorted(Path(made.folder).parent.rglob("*.bin"))
    assert made.say("delete the temporary files").message == w.CLEAN and made.say("clean up my drive").message == w.CLEAN and made.win.shown == ["storage", "storage"]
    assert sorted(Path(made.folder).parent.rglob("*.bin")) == before
    made.win.refuses = True
    assert made.say("open startup settings").message == w.NO_PAGE


def test_a_startup_app_is_switched_only_after_a_yes_and_can_be_switched_back(made):
    told = made.say("what starts with windows?").message
    assert "1. Zebra Chat\n2. Driver (for all users or from the Store)" in told and "Switched off: Quiet." in told and "turn off Zebra Chat at startup" in told
    assert made.say("turn off zebra at startup").message == w.ASK_OFF.format(name="Zebra Chat") and made.win.switched == []
    assert made.say("no").message == w.KEPT and made.win.switched == []
    made.say("stop zebra chat from starting with windows")
    done = made.say("yes")
    assert done.message == w.IS_OFF.format(name="Zebra Chat") and made.win.switched == [("Zebra", False)] and not made.win.apps[0].on
    made.say("turn on zebra chat at startup")
    assert made.say("yes").message == w.IS_ON.format(name="Zebra Chat") and made.win.apps[0].on
    missions = made.eren.mission_list()["ended"]
    assert [one["what"] for one in missions][:2] == [w.GOAL] * 2 and "ebra" not in json.dumps(missions)


@pytest.mark.parametrize("between", ["mute", "what a nice day", "stop", "how much space is free", "go to learn", "show my notes", "shut down my pc", "what have you learned"])
def test_a_yes_to_something_else_switches_nothing(made, between):
    made.say("turn off zebra at startup")
    made.say(between)
    if "shut" in between:
        made.say("no")
    made.say("yes")
    assert made.win.switched == []


def test_what_cannot_be_switched(made):
    assert made.say("turn off driver at startup").message == w.NOT_YOURS.format(name="Driver") and made.win.shown == ["startup"] and made.win.switched == []
    assert "no startup app with the name \"moon\"" in made.say("turn off moon at startup").message
    assert made.say("turn off quiet at startup").message == "\"Quiet\" is switched off already."
    made.win.refuses = True
    made.say("turn off zebra at startup")
    failed = made.say("yes")
    assert failed.status is ResultStatus.UNSUPPORTED and "did not let me switch it" in failed.message


def test_the_executor_does_nothing_without_a_yes(made):
    computer = made.eren._computer._computer
    for action in (Action(ENGINE, SWITCH), Action(ENGINE, "OTHER"), Action(ENGINE, SWITCH, (("name", "x"),))):
        assert computer.executor.execute(action) == refused(NOT_AGREED)
    keys = {one.name: one.key for one in computer.apps()}
    assert not computer.agree(keys["Driver"], False) and not computer.agree(5, False) and computer.agree(keys["Zebra Chat"], False)
    computer.executor.execute(Action(ENGINE, SWITCH))
    computer.executor.execute(Action(ENGINE, SWITCH))
    assert made.win.switched == [("Zebra", False)]  # a yes counts once


def test_the_network(made):
    assert made.say("am I online?").message == "This computer is connected to the internet by cable. The line to your router or switch has 1 Gbit a second."
    made.win.now = Network("none")
    assert made.say("is the internet working").message == "This computer is not connected to a network."
    made.win.now = Network()
    assert made.say("show my network").message == w.NOT_KNOWN


def test_the_traffic_needs_two_looks():
    windows, now = Windows(), [100.0]
    computer = Computer({}, windows, clock=lambda: now[0])
    assert (computer.network().down, computer.network().up) == (None, None)
    now[0], windows.now = 102.0, Network("internet", "cable", 10 ** 9, 5000, 2400)
    found = computer.network()
    assert (found.down, found.up) == (2000, 200)
    now[0], windows.now = 103.0, Network("internet", "cable", 10 ** 9, 10, 10)  # it was connected again
    assert computer.network().down is None


def test_the_page_can_do_everything_and_nothing_else(made):
    shown = view(made)
    key = next(one["key"] for one in shown["apps"] if one["name"] == "Zebra Chat")
    assert [(one["letter"], one["low"]) for one in shown["drives"]] == [("C", False), ("E", True)] and set(view(made, "network")) == {"network", "told"}
    assert not next(one for one in view(made, f"off {key}")["apps"] if one["key"] == key)["on"] and made.win.switched == [("Zebra", False)]
    other = next(one["key"] for one in shown["apps"] if one["name"] == "Driver")
    assert view(made, f"off {other}")["told"] and made.win.switched == [("Zebra", False)]
    assert view(made, "page storage")["told"] == w.PAGE and made.win.shown == ["storage"]
    for bad in ("", "x", "off", "off x", "page", "page privacy", "page ms-settings:privacy", "switch 1", f"off {key} now", "measure C:\\"):
        with pytest.raises(ValueError):
            view(made, bad)


def test_no_name_is_in_the_log(made, caplog):
    caplog.set_level(logging.DEBUG)
    made.say("turn off zebra at startup")
    made.say("yes")
    made.say("what takes up so much space")
    view(made)
    assert "zebra" not in caplog.text.casefold()


@pytest.mark.parametrize("words, wish", [("how much space is left on C?", ComputerWish("storage", "C")), ("stop spotify from starting with windows", ComputerWish("off", "spotify")),
                                         ("turn steam back on at startup", ComputerWish("on", "steam")), ("don't start discord with windows", ComputerWish("off", "discord")), ("is the wifi working", ComputerWish("network"))])
def test_wishes(words, wish):
    assert understand(words) == wish


@pytest.mark.parametrize("words", ["how is my pc doing", "open steam", "start steam", "turn off the pc", "stop the program", "clean up this note", "how much is 5 plus 5", "tell me about the internet", "delete the file a.txt"])
def test_no_wishes(words):
    assert understand(words) is None
