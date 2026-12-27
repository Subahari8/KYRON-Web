"""Web SY-6 to SY-11: what this computer is, its power plan and Windows' windows, in the real composition; Windows is a stand-in and everything is invented."""

from __future__ import annotations

import json
import logging
import os
from datetime import date

import pytest

from eren.conversation.details import DetailWish, understand
from eren.core import web_composition
from eren.core import web_details as w
from eren.core.contracts import ResultStatus
from eren.engines.details import ENGINE, NOT_AGREED, USE, ComputerDetails, Details, Driver, Power, PowerPlan
from eren.execution.registry import refused
from eren.planning.plan import Action
from tests.eren.ai.fake_ollama_server import stop_all
from tests.eren.core.test_web_composition import guarded, paths  # noqa: F401 - fixtures
from tests.eren.test_m5_integration import Everything

PLANS = (PowerPlan("a", "Balanced", True), PowerPlan("b", "High performance", False), PowerPlan("c", "Power saver", False))


class Windows:
    """What ``integrations.windows.details`` would say."""

    def __init__(self) -> None:
        self.now = Details("Windows 11 Pro", "Zebra 5500", "Quokka 3050", "B450", 17 * 10 ** 9, "1920 x 1080, 60 Hz", 209022, (Driver("Graphics", "Quokka 3050", "32.0", "2026-11-28"),), 0, "2026-12-21", False,
                           "good", "good", Power(PLANS, 10, 0, None), 5000)
        self.used, self.opened, self.refuses, self.reads = [], [], False, 0

    def read(self):
        self.reads += 1
        return self.now

    def use_plan(self, code):
        self.used.append(code)
        if self.refuses:
            return False
        plans = tuple(PowerPlan(one.code, one.name, one.code == code) for one in self.now.power.plans)
        self.now = Details(**{**self.now.__dict__, "power": Power(plans, 10, 0, None)})
        return True

    def open_tool(self, name):
        self.opened.append(name)
        return not self.refuses


@pytest.fixture
def made(guarded, paths, monkeypatch, tmp_path):  # noqa: F811
    windows, backups = Windows(), tmp_path / "backups"
    for name in ("one", "two"):
        (backups / name).mkdir(parents=True)
        (backups / name / "SHA256SUMS.txt").write_text("x", encoding="utf-8")
    os.utime(backups / "one" / "SHA256SUMS.txt", (1790000000, 1790000000))
    os.utime(backups / "two" / "SHA256SUMS.txt", (1780000000, 1780000000))
    (backups / "no backup").mkdir()
    monkeypatch.setattr(web_composition, "create_details", lambda logs: ComputerDetails(logs, backups, windows, clock=lambda: windows.reads * 100.0))
    one = Everything(monkeypatch, paths, tmp_path / "stand-ins")
    one.win, one.backups = windows, backups
    one.eren._details._today = lambda: date(2026, 12, 22)
    one.eren.start()
    yield one
    stop_all([one.eren])


def view(made, what: str = "show") -> dict:
    return made.eren.home("details " + what)


def change(made, **more) -> None:
    made.win.now = Details(**{**made.win.now.__dict__, **more})


def test_what_the_computer_is(made):
    told = made.say("what pc do I have?")
    assert told.kind == "computer" and "Processor: Zebra 5500\nGraphics card: Quokka 3050\nMemory: 16 GB" in told.message and "running for 2 days and 10 hours." in told.message
    assert made.say("which graphics card do I have").message == "You have Quokka 3050." and made.say("how long has my pc been on").message == "This computer has been running for 2 days and 10 hours."
    change(made, graphics="", running=None)
    assert made.say("which graphics card do I have").message == w.NOT_KNOWN and made.say("uptime").message == w.NOT_KNOWN


def test_drivers_updates_and_security_claim_nothing_unknown(made):
    told = made.say("are my drivers up to date?").message
    assert told == "Graphics: Quokka 3050, version 32.0 from 28 November 2026\nNo device reports a problem.\n" + w.NOT_THE_NEWEST
    change(made, problems=2, restart=True, antivirus="off")
    assert "2 devices report a problem." in made.say("check my drivers").message
    assert made.say("is there an update").message == f"The last update was installed yesterday. {w.RESTART} {w.UPDATES_PAGE}"
    assert made.say("is my pc safe").message == "The firewall is on and all right. The virus protection is switched off."
    change(made, antivirus="")
    assert made.say("is my pc safe").message == "The firewall is on and all right. The virus protection is not known to me."
    change(made, firewall="", antivirus="", updated="", restart=None, drivers=())
    for words in ("is my pc safe", "is there an update", "check my drivers"):
        assert made.say(words).message == w.NOT_KNOWN


def test_the_last_backup(made):
    assert made.say("when was the last backup?").message.startswith("The last backup of KYRON on drive E is from ") and view(made)["backup"].startswith("2026-09")
    for name in ("one", "two"):
        (made.backups / name / "SHA256SUMS.txt").unlink()
    assert made.say("when was the last backup?").message == w.NO_BACKUP


def test_the_power_plan_is_changed_only_after_a_yes_and_can_be_changed_back(made):
    told = made.say("which power plan is on?").message
    assert "The power plan is \"Balanced\". The screen goes off after 10 minutes. The computer never sleeps by itself." in told and "High performance, Power saver" in told
    assert made.say("use the power plan power saver").message == w.ASK.format(old="Balanced", new="Power saver") and made.win.used == []
    assert made.say("no").message == w.KEPT and made.win.used == []
    made.say("switch to high performance")
    assert made.say("yes").message == w.CHANGED.format(new="High performance", old="Balanced") and made.win.used == ["b"]
    made.say("use the power plan balanced")
    made.say("yes")
    assert made.win.used == ["b", "a"] and [one["what"] for one in made.eren.mission_list()["ended"]][:2] == [w.GOAL] * 2
    assert "is on already" in made.say("use the balanced power plan").message and "There is no power plan \"turbo\"" in made.say("use the turbo power plan").message
    assert made.say("switch to brave").kind != "computer"
    made.win.refuses = True
    made.say("use the power plan power saver")
    assert made.say("yes").status is ResultStatus.UNSUPPORTED


@pytest.mark.parametrize("between", ["mute", "what a nice day", "stop", "is my pc safe", "how much space is free", "show my notes", "shut down my pc", "quiz me"])
def test_a_yes_to_something_else_changes_no_plan(made, between):
    made.say("use the power plan power saver")
    made.say(between)
    if "shut" in between:
        made.say("no")
    made.say("yes")
    assert made.win.used == []


def test_the_executor_does_nothing_without_a_yes(made):
    computer = made.eren._details._computer
    for action in (Action(ENGINE, USE), Action(ENGINE, "OTHER"), Action(ENGINE, USE, (("plan", "b"),))):
        assert computer.executor.execute(action) == refused(NOT_AGREED)
    assert not computer.agree("x") and computer.agree("b")
    computer.executor.execute(Action(ENGINE, USE))
    computer.executor.execute(Action(ENGINE, USE))
    assert made.win.used == ["b"]  # a yes counts once


def test_windows_own_windows(made):
    assert made.say("open device manager").message == "The device manager is open now. What you do there is up to you." and made.win.opened == ["device manager"]
    assert made.say("open update settings").message.startswith("The page for updates") and made.win.opened[-1] == "updates"
    made.say("open task manager")
    assert made.win.opened[-1] == "updates"  # this application has its own switch in System
    for bad in ("cmd", "ms-settings:", "C:\\x.exe"):
        with pytest.raises(ValueError):
            made.eren._details._computer.open_tool(bad)
    made.win.refuses = True
    assert made.say("open the control panel").message == w.NOT_OPENED


def test_the_page_can_do_everything_and_nothing_else(made):
    shown = view(made)
    assert shown["power"]["plans"] == [{"name": "Balanced", "active": True}, {"name": "High performance", "active": False}, {"name": "Power saver", "active": False}] and "code" not in json.dumps(shown)
    assert view(made, "use 2")["power"]["plans"][2]["active"] and made.win.used == ["c"] and view(made, "use 9")["told"] == w.NOT_KNOWN
    assert "is open now" in view(made, "open terminal")["told"] and made.win.opened == ["terminal"] and isinstance(shown["logs"], int)
    for bad in ("", "x", "use", "use a", "use -1", "open", "open cmd", "open C:\\x.exe", "open ms-settings:", "show all"):
        with pytest.raises(ValueError):
            view(made, bad)


def test_nothing_about_the_computer_is_in_the_log(made, caplog):
    caplog.set_level(logging.DEBUG)
    made.say("what pc do I have")
    made.say("use the power plan power saver")
    made.say("yes")
    view(made)
    assert "zebra" not in caplog.text.casefold() and "quokka" not in caplog.text.casefold()


@pytest.mark.parametrize("words, wish", [("does my pc need a restart", DetailWish("updates")), ("change the power plan to Balanced", DetailWish("use", "Balanced")), ("open powershell", DetailWish("tool", "terminal")),
                                         ("switch to high performance", DetailWish("use", "high performance", False))])
def test_wishes(words, wish):
    assert understand(words) == wish


@pytest.mark.parametrize("words", ["how is my pc doing", "shut down my pc", "restart my pc", "open startup settings", "turn on the light", "how much ram do i have", "update my note", "back up my files"])
def test_no_wishes(words):
    assert understand(words) is None
