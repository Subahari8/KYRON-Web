"""Web M5-B3: finding and opening files through EREN's facade. Every file is invented and nothing is really opened."""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import pytest

from eren.conversation.handler import RequestHandler
from eren.core import web_files
from eren.core.contracts import ErenRequest, ErenResult, FacadeState, ResultStatus
from eren.core.facade import _LazyBrain
from eren.core.web_apps import AppControl
from eren.core.web_facade import WebFacade
from eren.core.web_files import FileControl
from eren.core.web_sound import SoundControl
from eren.core.web_windows import WindowControl
from eren.engines import files as engine
from eren.engines.files import ASKS, ENGINE, OPENS, SystemFiles
from eren.execution.history import MissionStore
from eren.execution.mission_manager import MissionManager
from eren.execution.registry import ActionOutcome, ExecutorRegistry
from eren.planning.plan import Action
from integrations.windows.files import Opener
from tests.eren.ai.fake_ollama_server import stop_all, wait_for
from tests.eren.core.test_web_composition import Results, ask
from tests.eren.fake_desk import open_windows
from tests.eren.fake_files import CHAT, NOTEPAD, workspaces
from tests.eren.fake_sound import system_sound
from tests.eren.fake_windows import applications


class Made:
    """EREN with files, sound, windows and applications over stand-ins."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.space = workspaces(folder / "spaces")
        self.opening = self.space.opening
        self.apps, self.programs = applications(folder / "apps.json", folder / "windows", "notepad", "brave", on=False)
        windows, self.desk = open_windows(folder / "desk")
        sound, _ = system_sound()
        registry = ExecutorRegistry()
        for part in (self.apps, windows, sound, self.space.files):
            registry.add(part.executor)
        missions = MissionManager(registry, MissionStore(folder / "missions.json"))
        self.offset = 0.0
        self.control = FileControl(self.space.files, missions, clock=lambda: time.monotonic() + self.offset)
        self.eren = WebFacade(RequestHandler(_LazyBrain()), missions=missions, workspace_files=self.control,
                              apps=AppControl(self.apps, missions, folder / "web.json"), sound=SoundControl(sound, missions),
                              windows=WindowControl(windows, missions))

    def say(self, text: str) -> ErenResult:
        return ask(self.eren, text)

    @property
    def opened(self) -> list[str]:
        return [path.rstrip("\\").rsplit("\\", 1)[-1] for path in self.opening.started]


@pytest.fixture
def made(tmp_path: Path) -> Iterator[Made]:
    one = Made(tmp_path)
    one.eren.start()
    yield one
    stop_all([one.eren])


# -- finding ---------------------------------------------------------------------------------------------------------


def test_a_list_with_place_date_and_size(made):
    made.space.add("c/Taxes/budget.pdf", text="x" * 2048)
    made.space.add("e/budget photos/a.png", age=1)
    answer = made.say("Find budget")
    assert (answer.kind, answer.status) == ("file", ResultStatus.COMPLETED)
    lines = answer.message.split("\n")
    assert lines[0] == "Found: 2" and "budget photos (folder, E workspace)" in answer.message
    changed = f"{datetime.fromtimestamp(1_790_000_000):%Y-%m-%d %H:%M}"
    assert f"budget.pdf (C workspace\\Taxes, {changed}, 2.0 KB)" in answer.message
    assert made.eren.missions().history == () and made.opened == []


def test_kinds_places_and_recent_files(made):
    for number in range(22):
        made.space.add(f"c/note {number:02}.txt", age=number)
    made.space.add("e/film.mp4", age=0.5)
    assert "Found: 1\n1. film.mp4" in made.say("find videos").message
    recent = made.say("show recent files").message.split("\n")
    assert recent[0] == "Changed last:" and "note 00" in recent[1] and "film" in recent[2] and recent[20].startswith("20. ")
    assert len(recent) == 22 and "more" not in recent[-1]
    assert "and 2 more" in made.say("find files named note").message
    assert made.say("find files named note in the E workspace").message == web_files.NONE_FOUND


def test_empty_workspaces_are_told_and_a_number_never_reaches_the_model(made):
    assert made.say("show recent files").message == web_files.EMPTY.format(where="your workspaces")
    answer = made.say("Open 1")
    assert (answer.kind, answer.message, answer.status) == ("file", web_files.NOTHING_SHOWN, ResultStatus.UNSUPPORTED)
    assert made.say("open the folder of 1").message == web_files.NOTHING_SHOWN
    made.space.add("e/plan.txt")
    assert made.say("recent files in my C workspace").message == web_files.EMPTY.format(where="your C workspace")
    assert made.say("show recent pictures").message == web_files.NONE_FOUND  # there are files, but none of these
    made.say("show recent files")
    assert made.say("open 1").status is ResultStatus.COMPLETED


def test_a_short_find_without_a_result_stays_conversation(made):
    assert made.say("find happiness").kind != "file" and made.say("find a recipe for pancakes").kind != "file"
    assert made.say("find my pdf files").message == web_files.NONE_FOUND


def test_a_missing_drive_and_an_incomplete_search_are_told(made):
    made.space.add("c/budget.pdf")
    made.space.e.rmdir()
    assert "The E workspace is not there now" in made.say("find budget").message
    assert "The E workspace is not there now" in made.say("find happiness").message  # it may be there: no silence
    assert made.say("open my E workspace").message == web_files.NO_WORKSPACE.format(letter="E")
    assert "Which one" in made.say("open budget.pdf").message and made.opened == []  # there may be another one
    made.space.files._finder._most = 0
    assert "not complete" in made.say("find budget").message


# -- opening ---------------------------------------------------------------------------------------------------------


def test_open_by_number_and_by_name(made):
    made.space.add("c/plan.txt")
    made.space.add("e/film.mp4", age=1)
    made.say("show recent files")
    assert made.say("open 2").message == "\"film.mp4\" is open in VLC media player now."
    assert made.say("open the first file").message == "\"plan.txt\" is open in Notepad now."
    assert made.say("open plan.txt").status is ResultStatus.COMPLETED and made.opened == ["film.mp4", "plan.txt", "plan.txt"]
    assert made.say("open the file nothing").message == web_files.NONE_FOUND


def test_several_files_with_the_name_lead_to_a_question(made):
    made.space.add("c/budget.txt")
    made.space.add("e/budget.txt", age=1)
    assert made.say("open the file budget").message.startswith(web_files.WHICH) and made.opened == []
    assert made.say("yes").message.startswith("Please answer with the number") and made.say("7").message == web_files.NO_LIST
    assert made.say("2").status is ResultStatus.COMPLETED
    assert made.opening.started == [str(made.space.e / "budget.txt")]


@pytest.mark.parametrize("ending", sorted(OPENS))
def test_every_allowed_kind(made, ending):
    made.opening.openers[ending] = NOTEPAD
    made.space.add(f"c/thing{ending}")
    answer = made.say(f"open thing{ending}").message
    if ending in ASKS:
        assert "with Notepad. Shall I open it there?" in answer and made.opened == []
        made.say("yes")
    assert made.opened == [f"thing{ending}"]


@pytest.mark.parametrize("name", [
    "tool.exe", "run.bat", "run.cmd", "x.ps1", "x.vbs", "x.js", "x.msi", "x.lnk", "x.url", "x.reg", "x.hta", "x.jar", "x.iso",
    "x.docm", "x.xlsm", "x.scr", "x.chm", "x.py", "x.pyw", "x.com", "x.unknown", "without ending", "invoice.pdf.exe",
    "holiday.jpg.bat"])
def test_everything_else_is_never_opened_but_its_folder_can_be(made, name):
    made.opening.openers = dict.fromkeys(engine.OPENS | {Path(name).suffix}, NOTEPAD)
    made.space.add(f"c/Odd/{name}")
    made.say("show recent files")
    assert "of a kind that I never open" in made.say("open 1").message and made.opened == []
    assert made.say("yes").message == "\"Odd\" is open in File Explorer now." and made.opened == ["Odd"]


def test_a_document_is_opened_only_after_yes_to_this_program(made):
    made.space.add("c/letter.docx")
    ask_text = "Windows would open \"letter.docx\" with Invented Chat. Shall I open it there? Please answer yes or no."
    assert made.say("open letter.docx").message == ask_text
    assert made.say("no").message == web_files.DECLINED and made.say("yes").kind != "file" and made.opened == []
    made.say("open letter.docx")
    made.say("volume")  # another part takes the message, so the question is over
    assert made.say("yes").kind != "file" and made.opened == []
    made.say("open letter.docx")
    made.opening.openers[".docx"] = Opener("Another Chat", "", "another.chat_9")  # changed after the question
    assert "with Another Chat only after a clear yes" in made.say("yes").message and made.opened == []
    made.opening.openers[".docx"] = CHAT
    made.say("open letter.docx")
    assert made.say("yes").message == "\"letter.docx\" is open in Invented Chat now."
    assert made.say("open letter.docx").message == ask_text  # the yes counted once


def test_an_unexpected_program_is_asked_about_whatever_it_calls_itself(made):
    made.space.add("c/plan.txt")
    made.opening.openers[".txt"] = Opener("Notepad", "upload.exe", "invented.notepad_1")
    assert "Shall I open it there?" in made.say("open plan.txt").message and made.opened == []


def test_without_a_program_the_folder_is_offered(made):
    made.space.add("c/model.blend")
    assert "Windows has no program for \"model.blend\"" in made.say("open model.blend").message
    assert made.say("yes").message == "\"space c\" is open in File Explorer now."


@pytest.mark.parametrize("change", ["changed", "gone"])
def test_a_file_that_changed_after_the_list_is_not_opened(made, change):
    path = made.space.add("c/plan.txt")
    made.say("show recent files")
    path.unlink() if change == "gone" else path.write_text("something else", encoding="utf-8")
    assert "Please search again" in made.say("open 1").message and made.opened == []


def test_it_is_checked_again_by_the_executor(made, monkeypatch):
    """Between the answer and the action something may change as well."""
    path = made.space.add("c/plan.txt")
    view = made.space.files.search("plan")
    path.write_text("something else", encoding="utf-8")
    for key in (view.files[0].key, 999, True, "1", None):
        result = made.space.files.executor.execute(Action(ENGINE, "OPEN_FILE", (("item", key),)))
        assert result.outcome is ActionOutcome.REFUSED and result.is_allowed()
    assert made.opened == []


def test_the_executor_refuses_whatever_led_to_it(made):
    for name in ("letter.docx", "run.bat", "plan.txt"):
        made.space.add(f"c/{name}")
    keys = {file.name: file.key for file in made.space.files.search().files}
    folder = made.space.files.workspace("C").key
    for action in (Action(ENGINE, "OPEN_FILE", (("item", keys["letter.docx"]),)),
                   Action(ENGINE, "OPEN_FILE", (("item", keys["run.bat"]),)),
                   Action(ENGINE, "OPEN_FILE", (("item", folder),)),
                   Action(ENGINE, "OPEN_FOLDER", (("item", keys["plan.txt"]),)),
                   Action(ENGINE, "OPEN_FILE", (("item", keys["plan.txt"]), ("program", "x.exe"))),
                   Action(ENGINE, "OPEN_FILE", (("path", r"C:\x.txt"),)), Action(ENGINE, "OPEN_FILE"),
                   Action(ENGINE, "DELETE", (("item", keys["plan.txt"]),))):
        assert made.space.files.executor.execute(action).outcome is ActionOutcome.REFUSED, action
    assert made.opened == [] and made.space.files.executor.capabilities == {"OPEN_FILE", "OPEN_FOLDER"}


@pytest.mark.parametrize("change, says", [({"error": 5}, "Windows refused it"), ({"error": 1155}, "has no program"),
                                          ({"shows": "nothing"}, "could not confirm that it is open"),
                                          ({"shows": "nothing", "asks_after": 1}, "Windows is asking which program to use")])
def test_no_success_without_the_proof(made, change, says):
    made.space.add("c/plan.txt")
    for name, value in change.items():
        setattr(made.opening, name, value)
    answer = made.say("open plan.txt")
    assert says in answer.message and answer.status is not ResultStatus.COMPLETED


def test_a_file_that_is_open_already(made):
    made.space.add("c/plan.txt")
    made.space.desk.add(title="plan.txt - Notepad", program=r"C:\Tools\notepad.exe")
    made.opening.shows = "nothing"
    answer = made.say("open plan.txt")
    assert answer.message == "\"plan.txt\" seems to be open already: a window of Notepad shows a file with this name."
    assert answer.status is ResultStatus.COMPLETED


# -- folders ---------------------------------------------------------------------------------------------------------


def test_folders_and_workspaces(made):
    made.space.add("c/photos/beach.png")
    made.space.add("c/photos.exe")  # Windows could start it when the folder is meant
    assert made.say("open the photos folder").message == "\"photos\" is open in File Explorer now."
    assert made.opening.started == [str(made.space.c / "photos") + "\\"]
    made.say("find beach")
    assert made.say("open the folder of 1").message == "\"photos\" is open in File Explorer now."
    assert made.say("open my C workspace").message == "\"space c\" is open in File Explorer now."
    assert made.say("open my workspace").message.startswith(web_files.WHICH)
    assert made.say("2").message == "\"space e\" is open in File Explorer now."


# -- numbers and answers of other parts ---------------------------------------------------------------------------------


def test_numbers_are_not_mixed_up_with_windows(made):
    made.space.add("c/plan.txt")
    made.desk.add("notepad", "A")
    made.desk.add("notepad", "B")
    made.say("show my windows")
    made.say("show recent files")
    assert made.say("close 1").message == web_files.NOT_WINDOWS and made.desk.asked == []  # the last list shows files
    made.say("show my windows")
    assert made.say("open 1").message == web_files.NOTHING_SHOWN and made.opened == []  # and now windows
    assert made.say("minimise 1").kind == "window" and [what for _, what in made.desk.asked] == ["minimise"]


def test_questions_are_not_mixed_up(made):
    made.space.add("c/letter.docx")
    made.desk.add("brave", "Mail - Brave")
    made.say("close brave")
    made.say("open letter.docx")
    made.say("yes")
    assert made.opened == ["letter.docx"] and made.desk.asked == []  # yes to the file only
    made.say("open letter.docx")
    made.say("open notepad")  # asks whether it should be turned ON
    made.say("yes")
    assert made.opened == ["letter.docx"] and len(made.programs.started) == 1
    made.say("open letter.docx")
    made.say("close brave")
    made.say("yes")
    assert made.opened == ["letter.docx"] and [what for _, what in made.desk.asked] == ["close"]


def test_numbers_and_questions_end_after_two_minutes(made):
    made.space.add("c/letter.docx")
    made.say("open letter.docx")
    made.offset += 121
    assert made.say("yes").kind != "file" and made.opened == []
    assert made.say("open 1").message == made.say("open file 1").message == web_files.NOTHING_SHOWN and made.opened == []
    made.say("show recent files")
    assert made.say("open 9").message == web_files.NO_LIST


# -- privacy ---------------------------------------------------------------------------------------------------------


def test_names_are_saved_and_logged_nowhere(made, caplog):
    caplog.set_level("DEBUG")
    made.space.add("c/Zebrafinch/private plan.txt")
    made.space.add("c/Zebrafinch/run.bat", age=1)
    for text in ("find files named private", "open 1", "open private plan.txt", "show recent files", "open 2", "yes",
                 "open the folder of 1", "find zebrafinch", "open the file nothing private"):
        made.say(text)
    assert made.opened == ["private plan.txt", "private plan.txt", "Zebrafinch", "Zebrafinch"]
    made.space.add("c/Zebrafinch/broken.txt")
    saved = (made.folder / "missions.json").read_text(encoding="utf-8")
    for private in ("ebrafinch", "private", "run.bat", "space c", str(made.folder.name)):
        assert private not in saved and private not in caplog.text, private
    assert "Open a file" in saved and "File action OPEN_FILE: opened." in caplog.text


def test_hidden_signs_are_removed_from_names(made):
    made.space.add("c/invoice\u202etxt.exe")
    answer = made.say("show recent files").message
    assert "\u202e" not in answer and "invoice txt.exe" in answer


def test_the_core_gets_no_path_and_nothing_of_the_integrations(made):
    made.space.add("c/plan.txt")
    file = made.space.files.search("plan").files[0]
    assert str(made.space.c) not in repr(file) and type(made.space.files.may_open(file.key)).__module__ == "eren.engines.files"


def test_an_error_is_an_honest_answer(made, monkeypatch, caplog):
    def broken(*_: object, **__: object) -> None:
        raise RuntimeError("zebrafinch")
    monkeypatch.setattr(made.space.files, "search", broken)
    answer = made.say("show recent files")
    assert (answer.kind, answer.status) == ("file", ResultStatus.ERROR) and "zebrafinch" not in answer.message + caplog.text
    assert not made.control.cancel()


# -- stop and the end of KYRON ---------------------------------------------------------------------------------------------


def waiting(made: Made, text: str, began: threading.Event) -> tuple[int, Results]:
    results = Results()
    made.eren.add_observer(results)
    number = made.eren.submit(ErenRequest(text))
    assert began.wait(5)
    return number, results


def test_the_search_can_be_stopped(made, monkeypatch):
    made.space.add("c/plan.txt")
    began, stopped = threading.Event(), made.space.files.executor.stopped

    def search(query, enough):
        began.set()
        assert wait_for(stopped)
        return real(query, enough)
    real = made.space.files._finder.search
    monkeypatch.setattr(made.space.files._finder, "search", search)
    number, results = waiting(made, "show recent files", began)
    assert made.eren.cancel_answer(number)
    assert wait_for(lambda: results.results) and results.results[0].message == web_files.SEARCH_STOPPED


def test_stop_while_waiting_for_the_window_and_the_end_of_kyron(made, monkeypatch):
    made.space.add("c/plan.txt")
    began = threading.Event()
    made.opening.shows = "nothing"
    monkeypatch.setattr(made.space.files.windows, "_clock", lambda: 0.0)  # it would wait for ever
    monkeypatch.setattr(made.space.files.windows, "_sleep", lambda seconds: (began.set(), time.sleep(0.01)))
    number, results = waiting(made, "open plan.txt", began)
    assert made.eren.cancel_answer(number)
    assert wait_for(lambda: results.results) and "already when you stopped me" in results.results[0].message
    began.clear()
    waiting(made, "open plan.txt", began)
    start = time.monotonic()
    made.eren.stop()
    assert time.monotonic() - start < 3 and made.eren.status().state is FacadeState.STOPPED


def test_other_parts_work_as_before(made):
    made.desk.add("brave", "Mail - Brave")
    assert made.say("maximise brave").message == "Brave is maximised now." and made.say("mute").kind == "sound"
    assert made.say("open notepad").message == "Notepad is OFF for me. Shall I turn it ON and open it?"
    assert made.say("open setup.exe").kind == "app" and made.say("what is the volume of a sphere").kind != "file"


def test_a_test_never_sees_the_real_workspaces():
    view = SystemFiles().search("budget")
    assert (view.total, view.missing) == (0, ()) and SystemFiles().workspace("C") is None
