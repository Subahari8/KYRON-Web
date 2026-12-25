"""Web M5-B1: managing open windows through EREN's facade. Every window here is invented."""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest

from eren.conversation.handler import RequestHandler
from eren.core import web_windows
from eren.core.contracts import ErenRequest, ErenResult, FacadeState, ResultStatus
from eren.core.facade import _LazyBrain
from eren.core.web_apps import AppControl
from eren.core.web_facade import WebFacade
from eren.core.web_windows import WindowControl
from eren.engines.apps import APPS
from eren.engines.windows import CLOSE, ENGINE, OpenWindow, OpenWindows
from eren.execution.history import MissionStore
from eren.execution.mission_manager import MissionManager
from eren.execution.registry import ActionOutcome, ExecutorRegistry
from eren.planning.plan import Action
from tests.eren.ai.fake_ollama_server import stop_all, wait_for
from tests.eren.core.test_web_composition import Results, ask
from tests.eren.fake_desk import Window, open_windows
from tests.eren.fake_windows import Clock, applications


class Made:
    """EREN with open windows and applications over stand-ins. Every application is OFF."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.windows: OpenWindows
        self.windows, self.desk = open_windows(folder / "desk")
        self.apps, self.programs = applications(folder / "apps.json", folder / "windows", *APPS, on=False)
        registry = ExecutorRegistry()
        registry.add(self.apps.executor)
        registry.add(self.windows.executor)
        self.clock = Clock()
        self.missions = MissionManager(registry, MissionStore(folder / "missions.json"))
        self.control = WindowControl(self.windows, self.missions, clock=self.clock)
        self.eren = WebFacade(RequestHandler(_LazyBrain()), missions=self.missions,
                              apps=AppControl(self.apps, self.missions, folder / "web.json"), windows=self.control)
        self.windows._watcher = threading.Thread(target=lambda: None)  # a test decides itself when EREN looks

    def say(self, text: str) -> ErenResult:
        return ask(self.eren, text)

    def page(self, title: str = "KYRON - Brave") -> Window:
        """The user enters KYRON: its page comes to the front, and EREN notices."""
        page = self.desk.add("brave", title)
        self.windows.look()
        return page

    def use(self, *arguments, **more) -> Window:
        """The user works in a new window, and EREN notices."""
        window = self.desk.add(*arguments, **more)
        self.windows.look()
        return window

    @property
    def done(self) -> list[str]:
        return [what for _, what in self.desk.asked]


@pytest.fixture
def made(tmp_path: Path) -> Iterator[Made]:
    one = Made(tmp_path)
    one.eren.start()
    yield one
    stop_all([one.eren])


# -- lists ---------------------------------------------------------------------------------------------------------


def test_the_open_windows_are_listed_and_marked(made):
    made.use("notepad", "shopping.txt - Notepad", minimised=True)
    made.use(title="photo.png")
    made.page()
    made.desk.add(title="far")
    made.desk.order[0].here = False
    made.desk.user_works_in(made.desk.order[1])
    answer = made.say("EREN, show my open windows.")
    assert (answer.kind, answer.status) == ("window", ResultStatus.COMPLETED)
    assert answer.message == ("Open windows:\n1. Brave: KYRON (shows KYRON)\n2. GNU Image Program: far (on another desktop)\n"
                              "3. GNU Image Program: photo.png (used before KYRON)\n4. Notepad: shopping.txt (minimised)")
    assert made.desk.asked == [] and made.eren.missions().history == ()


def test_open_windows_in_brave_lists_brave_only_and_opens_nothing(made):
    made.use("brave", "YouTube - Brave")
    made.use("notepad", "x")
    made.page()
    assert made.say("Open windows in Brave").message == (
        "Open windows:\n1. Brave: KYRON (shows KYRON)\n2. Brave: YouTube")
    assert made.say("open windows in steam").message == web_windows.NONE_OF.format(name="Steam")
    assert made.programs.started == [] and made.desk.asked == [] and not made.apps.is_on("brave")


def test_no_window_and_too_many(made):
    assert made.say("open windows").message == web_windows.NONE_OPEN
    for number in range(30):
        made.desk.add(title=f"w{number} " + "long " * 40)
    answer = made.say("open windows").message
    assert answer.endswith("\nand 5 more") and max(len(line) for line in answer.split("\n")) < 160


def test_a_title_cannot_change_the_answer_around_it(made):
    made.desk.add(title="a\n2. Notepad: fake\u202e\x07")
    assert made.say("open windows").message.count("\n") == 1


# -- the window before KYRON -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("text, done", [("Minimise this window", "minimise"), ("maximise this window", "maximise"),
                                        ("close this window", "close"), ("go back to my previous window", "bring")])
def test_this_window_is_the_one_before_kyron(made, text, done):
    window = made.use("notepad", "mine")
    page = made.page()
    assert made.say(text).status is ResultStatus.COMPLETED
    assert made.desk.asked == [(window.facts.identity.window, done)] and page in made.desk.order


def test_the_window_in_use_can_be_asked_for(made):
    assert made.say("what window am I using?").message == web_windows.NO_BEFORE
    made.use("notepad", "mine")
    made.page()
    assert made.say("what window am I using?").message == "Before KYRON you used: Notepad: mine (used before KYRON)"


def test_kyrons_page_the_desktop_and_its_console_are_never_this_window(made):
    window = made.use("notepad", "mine")
    made.use(title="desktop", program=r"C:\Windows\explorer.exe", kind="Progman")
    console = made.desk.add(title="console", kind="ConsoleWindowClass")
    made.desk.consoles = (frozenset({console.facts.identity.window}), True)
    made.windows.look()
    page = made.page()
    assert made.windows.before_kyron().title == "mine"
    page.facts = replace(page.facts, title="Mail - Brave")  # another tab of KYRON's window: still KYRON's window
    made.windows.look()
    assert made.windows.before_kyron().title == "mine"
    made.say("minimise this window")
    assert made.desk.asked == [(window.facts.identity.window, "minimise")]


@pytest.mark.parametrize("text", ["minimise this window", "close this window", "restore this window", "switch back"])
def test_if_that_window_is_gone_eren_asks_and_takes_no_other(made, text):
    made.use("vlc", "another")
    window = made.use("notepad", "mine")
    made.page()
    made.desk.remove(window)
    made.desk.user_works_in(made.desk.order[-1])
    made.windows._before = window.facts.identity
    made.desk.front = 0
    answer = made.say(text)
    assert answer.message == web_windows.NO_BEFORE and answer.status is ResultStatus.UNSUPPORTED and made.desk.asked == []


def test_the_watch_notices_by_itself_and_ends_with_kyron(tmp_path):
    windows, desk = open_windows(tmp_path)
    windows.begin()
    try:
        desk.add("notepad", "mine")
        assert wait_for(lambda: windows._before is not None)
    finally:
        windows.close()
    assert not windows._watcher.is_alive() and windows._before is None and not windows._known and not windows._hosts


def test_a_look_that_fails_does_not_end_the_watch(tmp_path, monkeypatch, caplog):
    windows, desk = open_windows(tmp_path)
    looks: list[int] = []

    def broken() -> None:
        looks.append(1)
        raise OSError("secret title")
    monkeypatch.setattr(desk, "in_front", broken)
    windows.begin()
    try:
        assert wait_for(lambda: len(looks) > 2) and windows._watcher.is_alive()
    finally:
        windows.close()
    assert caplog.text.count("could not be read") == 1 and "secret" not in caplog.text


# -- the five actions, for any application, and with everything OFF -------------------------------------------------------


@pytest.mark.parametrize("verb, says", [
    ("Minimise", "is minimised now."), ("Maximise", "is maximised now."), ("Switch to", "is in front now."),
    ("Close", "is closed now.")])
@pytest.mark.parametrize("app, name", [("notepad", "Notepad"), ("vlc", "VLC media player"), ("", "GNU Image Program")])
def test_every_application_can_be_managed_although_it_is_off(made, verb, says, app, name):
    made.desk.add(app, "one")
    made.page()
    answer = made.say(f"{verb} {name}.")
    assert (answer.message, answer.status) == (f"{name} {says}", ResultStatus.COMPLETED) and len(made.desk.asked) == 1
    assert not made.apps._settings.look()[1] and made.programs.started == []  # OFF stays OFF, and nothing was opened


def test_restore(made):
    window = made.desk.add("notepad", "one", minimised=True)
    made.page()
    assert made.say("restore notepad").message == "Notepad is restored now." and not window.facts.minimised
    assert made.say("restore notepad").message == "Notepad has its normal size already."


def test_a_window_that_is_not_open_is_told_and_not_opened(made):
    made.page()
    for text in ("switch to notepad", "close notepad", "minimise steam", "restore vlc"):
        assert "I see no open window of" in made.say(text).message
    assert made.programs.started == [] and made.desk.asked == [] and made.eren.missions().history == ()


@pytest.mark.parametrize("change, says, status", [
    ({"higher": True}, "administrator rights", ResultStatus.UNSUPPORTED), ({"error": 5}, "administrator rights", ResultStatus.UNSUPPORTED),
    ({"hangs": True}, "does not answer", ResultStatus.UNSUPPORTED), ({"here": False}, "another virtual desktop", ResultStatus.UNSUPPORTED),
    ({"obeys": False}, "is still open", ResultStatus.ERROR), ({"asks": "dialog"}, "dialog that needs your answer", ResultStatus.ERROR),
    ({"asks": "inside"}, "may be asking you something", ResultStatus.ERROR)])
def test_the_answer_is_what_was_seen(made, change, says, status):
    window = made.desk.add("notepad", "one")
    made.page()
    for name, value in change.items():
        setattr(window, name, value)
    answer = made.say("close notepad")
    assert says in answer.message and answer.status is status and "is closed now" not in answer.message
    assert answer.message.startswith("Notepad ") and window in made.desk.order


# -- which one ----------------------------------------------------------------------------------------------------------


def test_several_windows_are_never_chosen_by_eren(made):
    first, second = made.desk.add("notepad", "one"), made.desk.add("notepad", "two")
    made.page()
    assert made.say("close notepad").message == (
        "Which window do you mean? Please answer with its number.\n1. Notepad: two\n2. Notepad: one")
    assert made.desk.asked == []
    assert "number" in made.say("yes").message and made.say("7").message == web_windows.NO_NUMBER
    assert made.say("the second one").message == "Notepad is closed now."
    assert made.desk.asked == [(first.facts.identity.window, "close")] and second in made.desk.order


@pytest.mark.parametrize("text", ["no", "cancel", "EREN, never mind"])
def test_no_and_other_messages_end_the_question(made, text):
    made.desk.add("notepad", "one")
    made.desk.add("notepad", "two")
    made.say("close notepad")
    assert made.say(text).message == web_windows.DECLINED
    made.say("close notepad")
    made.say("tell me something nice")
    assert made.say("1").kind != "window" and made.desk.asked == []


def test_an_old_question_is_forgotten(made):
    made.desk.add("notepad", "one")
    made.desk.add("notepad", "two")
    made.say("close notepad")
    made.clock.now += web_windows.QUESTION_SECONDS
    assert made.say("1").kind != "window" and made.say("close window 1").message == web_windows.NO_NUMBER
    assert made.desk.asked == []


def test_a_question_about_an_application_replaces_the_one_about_a_window(made):
    made.desk.add("brave", "Mail - Brave")
    made.say("close brave")
    made.say("open vlc")  # OFF: EREN asks whether to turn it ON
    made.say("yes")
    assert made.desk.asked == [] and made.apps.is_on("vlc")


def test_the_numbers_of_the_last_list_can_be_used(made):
    made.desk.add("notepad", "one")
    window = made.desk.add(title="two")
    made.page()
    made.say("open windows")
    assert made.say("minimise 2").message == "GNU Image Program is minimised now."
    assert made.desk.asked == [(window.facts.identity.window, "minimise")]
    assert made.say("minimise 9").message == web_windows.NO_NUMBER


def test_a_chosen_window_that_has_changed_meanwhile_is_not_touched(made):
    window = made.desk.add("notepad", "one")
    made.desk.add("notepad", "two")
    made.say("close notepad")
    window.facts = replace(window.facts, identity=replace(window.facts.identity, began=99))
    answer = made.say("2")
    assert "is not there any more, or has changed" in answer.message and made.desk.asked == []


def test_a_title_is_only_offered_and_never_taken(made):
    made.desk.add(title="budget 2026.ods")
    made.page()
    assert "1. GNU Image Program: budget 2026.ods" in made.say("close the budget window").message and made.desk.asked == []
    assert made.say("close the holiday window").message == web_windows.NONE_SUCH
    assert made.say("close the budget").kind != "window"


def test_a_web_page_cannot_pretend_to_be_an_application(made):
    made.desk.add("brave", "Notepad - Brave")
    made.page()
    assert "I see no open window of Notepad" in made.say("close notepad").message and made.desk.asked == []


def test_only_one_window_at_a_time(made):
    made.desk.add("notepad", "one")
    for text in ("close all windows", "minimise everything", "close notepad and brave"):
        assert made.say(text).message == web_windows.ONE_ONLY
    assert made.desk.asked == []


@pytest.mark.parametrize("text", ["minimise the risk", "maximise my profit", "switch to dark mode", "restore my backup",
                                  "focus on the essentials", "close the discussion", "go to sleep"])
def test_ordinary_sentences_stay_conversation(made, text):
    made.desk.add(title="the risk, my profit, dark mode, discussion")
    assert made.say(text).kind != "window" and made.desk.asked == []


# -- closing Brave ----------------------------------------------------------------------------------------------------------


def test_the_window_with_kyron_is_closed_only_after_a_clear_yes(made):
    page = made.page()
    assert made.say("close brave").message == web_windows.CLOSE_HOST.format(name="Brave") and made.desk.asked == []
    assert made.say("no").message == web_windows.DECLINED and made.desk.asked == []
    made.say("close brave")
    made.say("what is the weather")
    made.say("yes")
    assert made.desk.asked == [] and page in made.desk.order
    made.say("close brave")
    assert made.say("yes").message == "Brave is closed now." and made.done == ["close"]


def test_every_brave_window_asks_before_it_closes_but_not_before_other_actions(made):
    made.use("brave", "Mail - Brave")
    made.use("notepad", "x")
    assert "closes all its tabs: Brave: Mail" in made.say("close brave").message and made.desk.asked == []
    made.say("no")
    assert made.say("maximise brave").message == "Brave is maximised now."


def test_the_executor_itself_refuses_to_close_brave_without_a_yes(made):
    """The last gate, whatever led to the mission."""
    made.page()
    window, = made.windows.all()
    close = Action(ENGINE, CLOSE, (("window", window.key),))
    result = made.windows.executor.execute(close)
    assert result.outcome is ActionOutcome.REFUSED and "clear yes" in result.message
    made.windows.agree_to_close(window.key)
    assert made.windows.executor.execute(close).completed
    assert made.windows.executor.execute(close).outcome is ActionOutcome.REFUSED  # a yes counts once


@pytest.mark.parametrize("details", [(), (("window", 999),), (("window", "1"),), (("window", True),), (("title", "x"),)])
@pytest.mark.parametrize("what", ["CLOSE_WINDOW", "MINIMISE", "TYPE", "CLICK", "KILL"])
def test_the_executor_knows_only_its_own_keys_and_five_actions(made, details, what):
    made.desk.add("notepad", "one")
    made.windows.all()
    assert made.windows.executor.execute(Action(ENGINE, what, details)).outcome is ActionOutcome.REFUSED
    assert made.windows.executor.capabilities == {"MINIMISE", "MAXIMISE", "RESTORE", "SWITCH_TO", "CLOSE_WINDOW"}
    assert made.desk.asked == []


# -- privacy ------------------------------------------------------------------------------------------------------------------


def test_titles_and_the_window_before_are_saved_and_logged_nowhere(made, caplog):
    caplog.set_level("DEBUG")
    made.use(title="zebrafinch diary", program=r"C:\Private\secretprogram.exe")
    made.page()
    for text in ("show my open windows", "what window am I using", "minimise this window", "close the zebrafinch window", "1"):
        assert made.say(text).kind == "window"
    assert len(made.eren.missions().history) == 2 and made.done == ["minimise", "close"]
    saved = json.dumps([str(mission) for mission in made.eren.missions().history]) + "".join(
        file.read_text(encoding="utf-8", errors="replace") for file in made.folder.rglob("*.json"))
    for private in ("zebrafinch", "secretprogram", "diary"):
        assert private not in saved and private not in caplog.text
    assert [mission.title for mission in made.eren.missions().history] == ["Close a window", "Minimise a window"]


def test_the_core_gets_no_identity(made):
    made.page()
    window, = made.windows.all()
    assert type(window) is OpenWindow and all(type(value) in (int, str, bool) for value in vars(window).values())
    public = [getattr(made.windows, name) for name in dir(OpenWindows) if not name.startswith("_")]
    assert not [one for one in public if type(one).__module__.startswith("integrations")]


# -- stop, and what was there before ----------------------------------------------------------------------------------------------


def test_stop_ends_the_waiting(made, monkeypatch):
    window = made.desk.add("notepad", "one")
    window.asks, waiting = "inside", threading.Event()
    monkeypatch.setattr(made.windows._desk, "_sleep", lambda seconds: (waiting.set(), time.sleep(0.01)))
    results = Results()
    made.eren.add_observer(results)
    assert not made.eren.cancel_answer(1)
    number = made.eren.submit(ErenRequest("close notepad"))
    assert waiting.wait(5) and made.eren.cancel_answer(number) and wait_for(lambda: results.results)
    assert "when you stopped me" in results.results[0].message and "closed now" not in results.results[0].message
    assert made.eren.status().state is FacadeState.IDLE or wait_for(lambda: made.eren.status().state is FacadeState.IDLE)
    window.asks = ""
    assert made.say("close notepad").message == "Notepad is closed now."  # an old stop does not end a new action


def test_kyron_stops_while_a_window_is_awaited(made, monkeypatch):
    made.desk.add("notepad", "one").asks = "inside"
    waiting = threading.Event()
    monkeypatch.setattr(made.windows._desk, "_sleep", lambda seconds: (waiting.set(), time.sleep(0.01)))
    made.eren.submit(ErenRequest("close notepad"))
    assert waiting.wait(5)
    began = time.monotonic()
    made.eren.stop()
    assert time.monotonic() - began < 2 and made.eren.status().state is FacadeState.STOPPED


def test_opening_applications_still_works_as_in_m5_a(made):
    made.page()
    assert made.say("open notepad").message == "Notepad is OFF for me. Shall I turn it ON and open it?"
    assert made.say("yes").message == "Notepad is ON for me now. Notepad is open."
    assert made.say("open windows settings").message.startswith("Windows Settings is OFF")
    assert len(made.programs.started) == 1 and made.desk.asked == []


def test_an_error_is_an_honest_answer(made, monkeypatch, caplog):
    def broken() -> None:
        raise RuntimeError("zebrafinch")
    monkeypatch.setattr(made.windows, "all", broken)
    answer = made.say("open windows")
    assert (answer.kind, answer.status) == ("window", ResultStatus.ERROR) and "zebrafinch" not in answer.message + caplog.text
