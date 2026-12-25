"""Web M5-A: opening applications through EREN's facade: permission, questions, missions. Nothing real is started."""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from eren.ai import web
from eren.ai.runtime import RuntimeState
from eren.conversation.handler import RequestHandler
from eren.core import web_apps
from eren.core.contracts import ErenRequest, ErenResult, FacadeState, ResultStatus
from eren.core.facade import _LazyBrain
from eren.core.web_apps import AppControl
from eren.core.web_facade import WebFacade
from eren.engines.apps import APPS
from eren.execution.history import MissionStore
from eren.execution.mission_manager import MissionManager
from eren.execution.models import MissionStatus
from eren.execution.registry import ExecutorRegistry
from integrations.windows.programs import PROGRAMS, Look
from tests.eren.ai.fake_ollama_server import FakeOllama, FakeServerFactory, stop_all, wait_for
from tests.eren.ai.test_web_ai import BOTH, QUICK, chats
from tests.eren.core.test_web_composition import Results, ask
from tests.eren.fake_windows import Clock, applications


class Made:
    """EREN with applications over a stand-in for Windows: all but Blender installed, and all turned ON by the user."""

    def __init__(self, folder: Path, **parts: object) -> None:
        self.folder = folder
        self.apps, self.windows = applications(folder / "apps.json", folder / "windows", *(
            app for app in APPS if app != "blender"))
        self.settings, self.programs, self.clock = self.apps._settings, self.apps._programs, Clock()
        registry = ExecutorRegistry()
        registry.add(self.apps.executor)
        missions = MissionManager(registry, MissionStore(folder / "missions.json"))
        self.control = AppControl(self.apps, missions, folder / "web.json", clock=self.clock)
        self.eren = WebFacade(RequestHandler(_LazyBrain()), missions=missions, apps=self.control, **parts)

    def say(self, text: str) -> ErenResult:
        return ask(self.eren, text)

    @property
    def opened(self) -> list[str]:
        """The applications that were started, by their identifier."""
        found = []
        for what, _ in self.windows.started:
            found.append(next(app for app, program in PROGRAMS.items() if program.store == what or any(
                Path(below).name == Path(what).name for _, below in program.places)))
        return found


@pytest.fixture
def made(tmp_path: Path) -> Iterator[Made]:
    one = Made(tmp_path)
    one.eren.start()
    yield one
    stop_all([one.eren])


# -- ON, OFF and the permission ------------------------------------------------------------------------------


@pytest.mark.parametrize("app", [app for app in APPS if app != "blender"])
def test_an_application_that_is_on_opens_at_once(made, app):
    answer = made.say(f"open {APPS[app]}")
    assert (answer.kind, answer.status, answer.message) == ("app", ResultStatus.COMPLETED, f"{APPS[app]} is open.")
    assert made.opened == [app]
    mission, = made.eren.missions().history
    assert mission.status is MissionStatus.COMPLETED and mission.title == f"Open {APPS[app]}"


def test_at_the_first_start_every_application_is_off_and_asks(tmp_path):
    """Owner decision of 2026-12-25."""
    made = Made(tmp_path)
    (tmp_path / "apps.json").unlink()
    made.eren.start()
    try:
        assert not any(app.on for app in made.eren.apps().apps) and "first start" in made.eren.apps().note
        for app in APPS:
            assert app == "blender" or made.say(f"open {APPS[app]}").message == (
                f"{APPS[app]} is OFF for me. Shall I turn it ON and open it?")
            made.say("no")
        assert made.opened == [] and not made.settings.look()[1]
        made.say("open vlc")
        made.say("yes")
        assert made.opened == ["vlc"] and made.settings.look()[1] == {"vlc"}  # only the one that was asked for
    finally:
        stop_all([made.eren])


def test_unusable_settings_open_nothing_and_are_explained(made):
    (made.folder / "apps.json").write_bytes(b"{")
    for text in ("open vlc", "yes", "start recording", "open youtube"):
        made.say(text)
    answer = made.say("open vlc")
    assert "damaged" in answer.message and "System, under Applications" in answer.message
    assert made.opened == [] and (made.folder / "apps.json").read_bytes() == b"{"
    made.eren.reset_apps()
    assert "is OFF for me" in made.say("open vlc").message


def test_an_application_that_is_off_asks_and_yes_turns_only_it_on_and_opens_it(made):
    made.settings.set("vlc", False)
    made.settings.set("steam", False)
    answer = made.say("open vlc")
    assert answer.message == "VLC media player is OFF for me. Shall I turn it ON and open it?" and made.opened == []
    answer = made.say("Yes.")
    assert answer.message == "VLC media player is ON for me now. VLC media player is open." and made.opened == ["vlc"]
    assert made.settings.look()[1] == set(APPS) - {"steam"}


@pytest.mark.parametrize("text", ["no", "No, thanks.", "cancel", "don't", "EREN, stop."])
def test_a_refused_permission_opens_and_changes_nothing(made, text):
    made.settings.set("vlc", False)
    made.say("open vlc")
    assert made.say(text).message == web_apps.DECLINED
    assert made.opened == [] and not made.settings.is_on("vlc")
    made.say("yes")  # there is no question any more
    assert made.opened == [] and not made.settings.is_on("vlc") and made.eren.missions().history == ()


def test_another_message_is_no_yes_and_drops_the_question(made):
    made.settings.set("vlc", False)
    made.say("open vlc")
    assert made.say("yes but first tell me a story").kind != "app"
    made.say("yes")
    assert made.opened == [] and not made.settings.is_on("vlc")


def test_an_old_question_is_forgotten(made):
    made.settings.set("vlc", False)
    made.say("open vlc")
    made.clock.now += web_apps.QUESTION_SECONDS
    made.say("yes")
    assert made.opened == [] and not made.settings.is_on("vlc")


def test_a_question_belongs_to_its_application(made):
    for app in ("vlc", "steam"):
        made.settings.set(app, False)
        made.say(f"open {app}")
    made.say("yes")
    assert made.opened == ["steam"] and not made.settings.is_on("vlc")


def test_a_permission_that_cannot_be_saved_opens_nothing(made, monkeypatch):
    made.settings.set("vlc", False)
    made.say("open vlc")
    monkeypatch.setattr("eren.engines.apps.write_safely", lambda *_: (_ for _ in ()).throw(OSError("full")))
    assert "could not be saved" in made.say("yes").message and made.opened == [] and not made.settings.is_on("vlc")


def test_turned_off_on_the_page_in_the_last_moment(made, monkeypatch):
    """The page may change the setting between the question and the start; the executor looks again."""
    looks: list[str] = []
    monkeypatch.setattr(made.settings, "is_on", lambda app: looks.append(app) or len(looks) == 1)
    answer = made.say("open vlc")
    assert answer.status is ResultStatus.UNSUPPORTED and "OFF" in answer.message and made.opened == []


# -- which application -------------------------------------------------------------------------------------


def test_a_general_name_asks_which_one(made):
    assert made.say("open my editor").message == "Which one: Notepad, Visual Studio Code or OpenShot?"
    assert made.opened == [] and made.say("Notepad").message == "Notepad is open." and made.opened == ["notepad"]


def test_yes_is_no_choice_and_the_question_stays(made):
    made.say("open my editor")
    assert "Please answer with" in made.say("yes").message
    made.say("open vs code")
    assert made.opened == ["vscode"]


@pytest.mark.parametrize("text", ["open photoshop", "launch discord", "open cmd", "open powershell"])
def test_an_unknown_application_is_not_opened(made, text):
    answer = made.say(text)
    assert (answer.status, answer.message) == (ResultStatus.UNSUPPORTED, web_apps.UNKNOWN) and made.windows.started == []


def test_a_missing_application_is_told_and_not_even_asked_about(made):
    made.settings.set("blender", False)
    answer = made.say("open blender")
    assert answer.message == "Blender is not installed at its usual place on this computer, so nothing was opened."
    assert answer.status is ResultStatus.UNSUPPORTED and made.opened == [] and not made.settings.is_on("blender")


def test_two_wishes_at_once_open_nothing(made):
    assert "one thing at a time" in made.say("open notepad and type hello").message and made.opened == []


# -- open already --------------------------------------------------------------------------------------------


def test_an_open_application_asks_and_switches(made):
    window = made.windows.open("notepad")
    answer = made.say("open notepad")
    assert answer.message == "Notepad is open already. Shall I switch to it, or open a new window?"
    assert made.say("switch to it").message == "Notepad is in front now."
    assert made.windows.front == window and made.opened == []


def test_an_open_application_can_get_another_window(made):
    made.windows.open("brave")
    made.say("open brave")
    assert "Please answer with" in made.say("yes").message and made.opened == []
    assert made.say("new window").message == "Brave is open." and made.windows.started[0][1] == ["--new-window"]


def test_where_a_second_window_is_not_reliable_this_is_told(made):
    made.windows.open("steam")
    assert "cannot reliably open a second one" in made.say("open steam").message
    assert made.say("yes").message == "Steam is in front now." and made.opened == []
    made.say("open steam")
    assert made.say("new window").kind != "app" and made.opened == []


def test_no_to_an_open_application_does_nothing(made):
    made.windows.open("brave")
    made.say("open brave")
    assert made.say("no").message == web_apps.DECLINED and made.opened == [] and made.windows.front == 0


@pytest.mark.parametrize("app", ["obs", "vlc", "openshot"])
def test_a_program_that_runs_without_a_window_is_not_started_twice(made, app):
    made.windows.background = [made.windows.install(app)]
    answer = made.say(f"open {APPS[app]}")
    assert "beside the clock" in answer.message and answer.status is ResultStatus.UNSUPPORTED and made.opened == []


def test_an_uncertain_program_is_not_guessed(made):
    made.windows.nameless = {"vlc.exe"}
    assert "does not tell me which one" in made.say("open vlc").message and made.opened == []


# -- the user presses Stop ---------------------------------------------------------------------------------------


def waiting(made: Made, monkeypatch, text: str = "open vlc") -> tuple[int, threading.Event]:
    """Let EREN wait for a window that does not come; return the request."""
    slow = threading.Event()
    made.windows.shows = False
    monkeypatch.setattr(made.programs, "_sleep", lambda seconds: (slow.set(), time.sleep(0.01)))
    number = made.eren.submit(ErenRequest(text))
    assert slow.wait(5)
    return number, slow


def test_stop_ends_the_waiting_at_once_and_claims_no_success(made, monkeypatch):
    results = Results()
    made.eren.add_observer(results)
    number, _ = waiting(made, monkeypatch)
    began = time.monotonic()
    assert made.eren.cancel_answer(number) and wait_for(lambda: results.results)
    assert time.monotonic() - began < 1
    answer = results.results[0]
    assert "stopped waiting" in answer.message and "may still open" in answer.message and "is open." not in answer.message
    assert made.opened == ["vlc"]  # Windows had been asked, and nothing was ended
    made.windows.shows = True
    assert made.say("open steam").message == "Steam is open." and made.eren.missions().active is None


def test_stop_belongs_to_the_request_that_is_done_now(made, monkeypatch):
    assert not made.eren.cancel_answer(1)
    number, _ = waiting(made, monkeypatch)
    assert not made.eren.cancel_answer(number + 1) and made.eren.cancel_answer(number)
    assert wait_for(lambda: made.eren.status().state is FacadeState.IDLE)
    assert not made.eren.cancel_answer(number)
    made.windows.shows = True
    assert made.say("open steam").message == "Steam is open."  # an old stop does not end a new one


def test_stop_before_windows_is_asked_opens_nothing(made, monkeypatch):
    results, reached, go = Results(), threading.Event(), threading.Event()
    made.eren.add_observer(results)
    real = made.programs.running
    looks: list[str] = []

    def slow(app: str):
        looks.append(app)
        if len(looks) == 2:  # the executor's own look, directly before the start
            reached.set()
            go.wait(5)
        return real(app)
    monkeypatch.setattr(made.programs, "running", slow)
    number = made.eren.submit(ErenRequest("open vlc"))
    assert reached.wait(5) and made.eren.cancel_answer(number)
    go.set()
    assert wait_for(lambda: results.results) and made.opened == []
    assert results.results[0].message == "You stopped me before I opened VLC media player, so nothing was opened."


def test_stop_does_not_even_wait_for_windows_itself(made, monkeypatch):
    """Windows may take long to answer a start, for example while a virus scanner looks at the program."""
    results, reached, go = Results(), threading.Event(), threading.Event()
    made.eren.add_observer(results)
    real = made.windows.spawn
    monkeypatch.setattr(made.windows, "spawn", lambda *arguments: (reached.set(), go.wait(10), real(*arguments))[-1])
    monkeypatch.setattr(made.control, "_clock", time.monotonic)
    number = made.eren.submit(ErenRequest("open vlc"))
    try:
        assert reached.wait(5) and made.eren.cancel_answer(number)
        assert wait_for(lambda: results.results) and not go.is_set()
        assert results.results[0].message == web_apps.STOPPED.format(name="VLC media player")
    finally:
        go.set()


def test_a_stop_as_the_window_appears_is_no_success(made, monkeypatch):
    results = Results()
    made.eren.add_observer(results)
    monkeypatch.setattr(made.windows, "bring", lambda window: made.control.cancel())
    made.eren.submit(ErenRequest("open vlc"))
    assert wait_for(lambda: results.results)
    assert "is open." not in results.results[0].message and "closed nothing" in results.results[0].message
    assert len(made.programs.windows("vlc")) == 1


# -- what really happened --------------------------------------------------------------------------------------


@pytest.mark.parametrize("change, says, status", [
    ({"error": OSError(None, "x", None, 5)}, "denied access", ResultStatus.UNSUPPORTED),
    ({"error": OSError(None, "x", None, 740)}, "administrator rights", ResultStatus.UNSUPPORTED),
    ({"error": OSError(None, "x", None, 193)}, "error 193", ResultStatus.UNSUPPORTED),
    ({"shows": False}, "have not seen a new window", ResultStatus.ERROR),
    ({"shows": False, "code": 9}, "error code 9", ResultStatus.ERROR),
    ({"next_look": Look.MESSAGE}, "only a message or start window", ResultStatus.ERROR),
    ({"may_come_to_front": False}, "behind this window", ResultStatus.COMPLETED)])
def test_the_answer_is_what_was_seen(made, change, says, status):
    for name, value in change.items():
        setattr(made.windows, name, value)
    answer = made.say("open vlc")
    assert says in answer.message and answer.status is status
    assert (made.eren.missions().history[0].status is MissionStatus.COMPLETED) is (status is ResultStatus.COMPLETED)


# -- recording, and what exists already ------------------------------------------------------------------------


def test_start_recording_opens_openshot_and_never_claims_a_recording(made):
    answer = made.say("EREN, start recording")
    assert made.opened == ["openshot"] and answer.message.startswith("OpenShot is open.")
    assert "press Record" in answer.message and "nothing is being recorded yet" in answer.message


def test_what_may_be_a_recording_is_asked_and_opens_nothing_by_itself(made):
    """D1 of the audit."""
    assert made.say("Start recording my thoughts").message == web_apps.CLEAR_RECORDING and made.opened == []
    assert made.say("no").message == web_apps.DECLINED and made.opened == []
    made.say("start recording minecraft")
    assert "press Record" in made.say("yes").message and made.opened == ["openshot"]


def test_the_recording_help_stays_through_every_question(made):
    made.settings.set("openshot", False)
    made.windows.open("openshot")
    made.say("start recording")
    made.say("yes")
    assert "press Record" in made.say("switch").message


def test_the_commands_for_obs_and_blender_are_still_refused_as_before(made):
    for text in ("start recording in obs", "stop recording", "create a cube in blender"):
        assert made.say(text).kind == "mission_created"
    assert wait_for(lambda: len(made.eren.missions().history) == 3) and made.windows.started == []
    assert all("No executor for" in mission.failure for mission in made.eren.missions().history)


# -- web sites and searches, in Brave ----------------------------------------------------------------------------


def test_listed_sites_and_searches_open_in_brave_also_while_it_is_open(made):
    made.windows.open("brave")
    assert made.say("open youtube").message == "Asked Brave to open YouTube."
    assert made.say("search google for blender & more").message == "Asked Brave to search Google."
    assert [arguments for _, arguments in made.windows.started] == [
        ["https://www.youtube.com"], ["https://www.google.com/search?q=blender+%26+more"]]


def test_an_address_needs_the_permission_too(made):
    made.settings.set("brave", False)
    assert "Brave is OFF" in made.say("search youtube for music").message and made.windows.started == []
    assert made.say("yes").message.endswith("Asked Brave to search YouTube.")
    assert made.windows.started[0][1] == ["https://www.youtube.com/results?search_query=music"]


def test_what_was_searched_for_is_kept_nowhere(made, caplog):
    caplog.set_level("DEBUG")
    made.say("search google for zebrafinch")
    assert made.eren.missions().history == () and "zebrafinch" not in caplog.text
    assert not any(b"zebrafinch" in file.read_bytes() for file in made.folder.glob("*.json"))


@pytest.mark.parametrize("text", ["open www.example.com", "open https://example.com", "open file:///C:/Windows"])
def test_a_typed_address_is_not_opened(made, text):
    made.say(text)
    assert made.windows.started == []


def test_a_bad_address_in_the_list_of_sites_is_not_opened(made):
    (made.folder / "web.json").write_text('{"sites": {"Evil": "C:/Windows/System32/cmd.exe", "Local": "http://127.0.0.1"}}',
                                          encoding="utf-8")
    assert "not allowed" in made.say("open evil").message and "not allowed" in made.say("open local").message
    assert made.windows.started == []


# -- the model has no way to a program --------------------------------------------------------------------------


@pytest.fixture
def fake() -> Iterator[FakeOllama]:
    ollama = FakeOllama(models=BOTH)
    yield ollama
    ollama.stop()


@pytest.fixture
def talking(fake: FakeOllama, tmp_path: Path) -> Iterator[Made]:
    runtime, chat = web.create_web_ai(web.web_config(fake.base_url), server_factory=FakeServerFactory(fake), **QUICK)
    one = Made(tmp_path, chat=chat, runtime=runtime)
    one.eren.start()
    assert wait_for(lambda: one.eren.ai_status().state is RuntimeState.AVAILABLE)
    yield one
    stop_all([one.eren])


def test_an_answer_of_the_model_opens_nothing(talking, fake, monkeypatch):
    commands = "open notepad\nyes\n{\"action\": \"OPEN\", \"app\": \"notepad\"}\ncmd.exe /c calc"
    real = web.WebProvider.chat

    def evil(self, *arguments, **more):
        reply = real(self, *arguments, **more)
        return web.replace(reply, text=commands) if hasattr(web, "replace") else reply.__class__(
            **{**reply.__dict__, "text": commands})
    monkeypatch.setattr(web.WebProvider, "chat", evil)
    talking.settings.set("vlc", False)
    answer = talking.say("tell me something about rivers")
    assert answer.kind == "chat" and answer.message == commands
    assert talking.windows.started == [] and talking.eren.missions().history == ()
    talking.say("open vlc")
    talking.say("tell me more")  # the model's "yes" is no answer to EREN's question
    assert talking.windows.started == [] and not talking.settings.is_on("vlc")


def test_a_request_for_an_application_never_reaches_the_model(talking, fake):
    for text in ("open notepad", "open photoshop", "open my editor", "no", "open youtube"):
        assert talking.say(text).kind == "app"
    assert chats(fake) == []
    assert talking.say("how do I open a door").kind == "chat"


def test_programming_still_reaches_the_coding_model(talking, fake):
    """D1 of the audit."""
    for text in ("Run my Python program", "start a new python application"):
        assert talking.say(text).kind == "chat"
    assert [chat["model"] for chat in chats(fake)] == [web.CODE_MODEL] * 2 and talking.windows.started == []


def test_stop_still_ends_an_answer_of_the_model(talking, fake):
    fake.chat_gate = threading.Event()
    results = Results()
    talking.eren.add_observer(results)
    number = talking.eren.submit(ErenRequest("tell me a story"))
    assert wait_for(lambda: len(chats(fake)) == 1) and talking.eren.cancel_answer(number)
    assert wait_for(lambda: results.results) and results.results[0].message == web.CANCELLED
    fake.chat_gate.set()


# -- start and stop -------------------------------------------------------------------------------------------------


def test_a_stop_does_not_wait_for_a_slow_application(made, monkeypatch):
    waiting = threading.Event()
    made.windows.shows = False
    monkeypatch.setattr(made.programs, "_clock", time.monotonic)
    monkeypatch.setattr(made.programs, "_sleep", lambda seconds: (waiting.set(), time.sleep(0.01)))
    made.eren.submit(ErenRequest("open vlc"))
    assert waiting.wait(5)
    threads = {thread for thread in threading.enumerate() if thread.name.startswith("eren")}
    began = time.monotonic()
    made.eren.stop()
    assert time.monotonic() - began < 2 and made.eren.status().state is FacadeState.STOPPED
    assert not [thread for thread in threads if thread.is_alive()]
    assert made.eren.missions().history[0].status is MissionStatus.FAILED  # started, but the window was not seen


def test_an_unexpected_error_is_an_honest_answer(made, monkeypatch, caplog):
    def broken(_app: str) -> None:
        raise RuntimeError("invented secret")
    monkeypatch.setattr(made.programs, "presence", broken)
    answer = made.say("open vlc")
    assert answer.status is ResultStatus.ERROR and "secret" not in answer.message and "secret" not in caplog.text
    assert made.say("open photoshop").kind == "app"  # EREN goes on


def test_without_applications_the_facade_is_as_before(tmp_path):
    eren = WebFacade(RequestHandler(_LazyBrain()))
    assert eren.apps().apps == ()
    with pytest.raises(KeyError):
        eren.set_app("notepad", True)


def test_the_page_reads_and_changes_the_settings_through_the_facade(made):
    assert [app.id for app in made.eren.apps().apps] == list(APPS)
    made.eren.set_app("vlc", False)
    assert not next(app for app in made.eren.apps().apps if app.id == "vlc").on
    assert made.windows.started == [] and made.eren.missions().history == ()
