"""Web CR-10 to CR-18: recording with OBS in the real composition and over the real client; OBS is a stand-in and everything is invented."""

from __future__ import annotations

import json
import logging
import time
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from eren.conversation.recording import RecordingWish, understand
from eren.core import web_composition
from eren.core.web_offers import offers
from eren.core import web_recording as w
from eren.core.contracts import ResultStatus
from eren.engines import recorder as engine
from eren.engines import recording_files as files_of
from eren.engines.recorder import ENGINE, START, Recorder
from eren.engines.recording_files import RecordingFiles
from eren.execution.registry import refused
from eren.planning.plan import Action
from integrations.obs.client import ObsClient, ObsLoggingUnsafe
from integrations.obs.line import ObsLine, ObsUnavailable
from integrations.obs.line import _key as obs_key
from shared.storage.recordings import Mark, Recording, RecordingStore
from tests.eren import test_m5_integration as m5
from tests.eren.ai.fake_ollama_server import stop_all, wait_for
from tests.eren.core.test_web_composition import guarded, paths  # noqa: F401 - fixtures
from tests.eren.fake_obs import FakeObs

SCENE = ", scene \"Quokka scene\""
HOW = "Press F10 to start, and F10 again to stop. It works in every program."
READY = w.READY.format(project=" \"Wombat film\"", scene=SCENE, how=HOW) + " F7 sets a mark. Careful: F9 starts a live stream in OBS."


class Key:
    """What ``integrations.windows.hotkey`` does; ``free``: no other program has the key."""

    def __init__(self) -> None:
        self.on, self.free, self.pressed, self.closed = False, True, None, False

    def begin(self) -> None:
        pass

    def turn(self, on: bool) -> bool:
        self.on = on and self.free
        return self.on

    def close(self) -> None:
        self.on, self.closed = False, True


@pytest.fixture
def made(guarded, paths, monkeypatch, tmp_path):  # noqa: F811
    obs, real = FakeObs(tmp_path / "videos"), m5.applications
    monkeypatch.setattr(m5, "applications", lambda settings, root, *names, on: real(settings, root, *names, "obs", on=on))
    monkeypatch.setattr(engine, "CALM_SECONDS", 0.05)
    monkeypatch.setattr(engine, "BUSY_SECONDS", 0.05)
    monkeypatch.setattr(engine, "CONFIRM_SECONDS", 0.6)
    monkeypatch.setattr(engine, "FILE_SECONDS", 0.6)
    monkeypatch.setattr(w, "OPEN_SECONDS", 0.6)
    store, key = {}, Key()
    monkeypatch.setattr(engine, "READY_SECONDS", 0.05)
    monkeypatch.setattr(web_composition, "create_recorder", lambda apps, file: store.setdefault("one", Recorder(apps, RecordingStore(file), obs.line(), key)))
    one = m5.Everything(monkeypatch, paths, tmp_path / "stand-ins")
    one.obs, one.file, one.key, one.told = obs, paths.recordings, key, []
    one.eren._recording.tell = lambda text, good: one.told.append((text, good))
    one.recorder = store["one"]
    one.waited, base = 0, datetime.now().astimezone()  # seconds of pauses
    one.recorder._now = lambda: base + timedelta(milliseconds=obs.milliseconds, seconds=one.waited)
    one.shown = []
    one.eren._recording._explorer = lambda folder: one.shown.append(folder) or "front"
    one.projects = one.eren._recording._projects
    one.eren.start()
    one.projects.add("Wombat film")  # the present project; without one EREN asks for it
    yield one
    stop_all([one.eren])


def ready(made) -> None:
    """OBS is ON for EREN and open."""
    made.apps.set_on("obs", True)
    made.programs.open("obs")


def go(made) -> None:
    """Record: everything is made ready, and then the user presses their own key, which OBS hears."""
    ready(made)
    assert made.say("start recording").message == READY
    made.obs.begin()
    assert wait_for(lambda: made.recorder.recording, 3)


def page(made, what: str = "show") -> dict:
    return made.eren.home("record " + what)


# -- starting ----------------------------------------------------------------------------------------------------------


def test_off_and_closed_is_asked_once_and_then_it_records(made):
    assert made.say("start recording").message == w.ASK_ON.format(open=", start it in the background") and not made.programs.started and not made.obs.active and made.obs.asked == []
    told = made.say("yes")
    assert told.kind == "recording" and told.message == READY and not made.obs.active and made.programs.started[0][1] == ["--minimize-to-tray"] and len(made.programs.started) == 1 and made.apps.is_on("obs")
    assert made.say("start recording").message == w.STARTED.format(scene=SCENE) and made.obs.active
    assert made.say("start recording").message == engine.ALREADY and made.obs.asked.count("StartRecord") == 1
    assert [one["what"] for one in made.eren.mission_list()["ended"]][:2] == [w.GOAL, "Start OBS Studio in the background"]


def test_a_no_changes_nothing(made):
    made.say("start recording")
    assert made.say("no").message == w.KEPT
    made.say("yes")
    assert not made.obs.active and not made.programs.started and not made.apps.is_on("obs")


def test_the_users_own_key_of_obs_starts_and_ends_it(made):
    go(made)
    assert not made.eren._recording.ready and len(made.recorder.recordings()) == 1 and "StartRecord" not in made.obs.asked
    made.obs.end()  # the same key
    assert wait_for(lambda: made.told, 3) and made.told[0][1] and made.told[0][0].startswith("The recording is saved: ") and "zebra" not in made.told[0][0]


def test_f7_marks_and_belongs_to_kyron_only_while_something_is_recorded(made):
    ready(made)
    made.say("start recording")
    assert not made.key.on
    made.obs.begin()
    assert wait_for(lambda: made.key.on, 3)
    made.key.pressed()  # as Windows reports it
    assert wait_for(lambda: len(made.recorder.recordings()[0].marks) == 1, 3)
    made.say("pause recording")
    assert made.key.on
    made.say("stop recording")
    assert wait_for(lambda: not made.key.on, 3)
    made.eren._recording.press()
    assert made.told == [(engine.NOT_RECORDING, False)]


@pytest.mark.parametrize("name", ["StartStreaming", "PauseRecording", "Transition"])
def test_a_key_that_obs_uses_itself_is_never_taken(made, name):
    made.obs.keys[name] = "F7"
    ready(made)
    told = made.say("start recording").message
    made.obs.begin()
    assert wait_for(lambda: made.recorder.recording, 3) and not made.key.on and "F7 sets a mark" not in told and page(made)["keys"]["mark"] == ""


def test_the_words_follow_the_keys_of_obs(made):
    made.obs.keys = {"StartRecording": "F5", "StopRecording": "F6"}
    ready(made)
    assert "Press F5 to start, and F6 to stop." in made.say("start recording").message
    made.obs.keys, made.obs.dead = {}, True
    made.recorder.look()
    made.recorder.look()
    made.say("cancel recording")
    told = made.say("start recording").message
    assert w.NO_KEY in told and "live stream" not in told and made.say("start recording").message.startswith("Recording now")


@pytest.mark.parametrize("value, words", [('{"bindings":[{"control":true,"shift":true,"key":"OBS_KEY_A"}]}', "Ctrl + Shift + A"), ('{"bindings":[{"key":"OBS_KEY_PAUSE"}]}', "Pause"), ('{"bindings":[]}', ""), ("{", ""), (None, ""), ("[]", "")])
def test_keys_as_words(value, words):
    assert obs_key(value) == words


def test_cancel_ends_being_ready(made):
    ready(made)
    made.say("start recording")
    assert made.say("cancel recording").message == w.NOT_READY and made.say("start recording").message == READY and not made.obs.active


def test_an_answer_that_is_cut_off_is_a_lost_connection(made, caplog):
    ready(made)
    assert wait_for(lambda: made.recorder.idle, 3)
    made.obs.cut_off = True
    assert made.say("are you recording").message == engine.NOT_REACHED and "failed" not in caplog.text
    made.obs.cut_off = False
    assert wait_for(lambda: made.recorder.idle, 3)


def test_the_preview_is_shown_but_not_in_gaming_mode(made, monkeypatch):
    assert made.eren.picture(0) == b""
    ready(made)
    assert wait_for(lambda: made.recorder.idle, 3) and made.eren.picture(0) == b"a picture"
    monkeypatch.setattr(made.eren, "mode", lambda: "gaming")
    assert made.eren.picture(0) == b""


def test_closing_kyron_gives_the_key_back_and_leaves_the_recording(made):
    go(made)
    assert wait_for(lambda: made.key.on, 2)
    stop_all([made.eren])
    assert made.key.closed and made.obs.active


def test_little_room_is_asked(made):
    ready(made)
    made.obs.free = 5 * 1024
    assert made.say("start recording").message == w.ASK_LITTLE.format(free="5.0 GB") and not made.obs.active
    assert made.say("yes").message == READY and not made.obs.active
    assert made.say("start recording").message.startswith("Recording now") and made.obs.active  # it is not asked again


@pytest.mark.parametrize("between", ["mute", "what a nice day", "stop", "is my pc safe", "show my notes", "open brave", "are you recording"])
def test_a_yes_to_something_else_starts_nothing(made, between):
    made.say("start recording")
    made.say(between)
    made.say("yes")
    assert not made.obs.active and "StartRecord" not in made.obs.asked


def test_what_did_not_begin_is_not_claimed(made):
    ready(made)
    made.say("start recording")
    made.obs.refuses = {"StartRecord"}
    assert made.say("start recording").message == engine.REFUSED and made.recorder.recordings() == ()
    made.obs.refuses, made.obs.late = set(), 10 ** 6
    assert made.say("start recording").message == engine.PERHAPS
    made.obs.late, made.obs.active, made.obs.password = 0, False, "another"
    made.obs.dead = True
    made.recorder.look(now=True)
    told = made.say("start recording")
    assert told.status is ResultStatus.UNSUPPORTED and told.message == engine.WRONG_PASSWORD and "secret-zebra" not in told.message


def test_the_executor_starts_nothing_without_a_yes(made):
    ready(made)
    for action in (Action(ENGINE, START), Action(ENGINE, "STREAM"), Action(ENGINE, START, (("name", "x"),))):
        assert made.recorder.executor.execute(action) == refused(engine.NOT_AGREED)
    made.recorder.executor.agree()
    made.recorder.executor.forget()
    assert made.recorder.executor.execute(Action(ENGINE, START)) == refused(engine.NOT_AGREED) and not made.obs.active


def test_while_obs_is_off_for_eren_it_is_not_even_asked(made):
    made.programs.open("obs")
    made.obs.begin()
    time.sleep(0.3)
    assert made.obs.asked == [] and not made.recorder.recording and made.say("are you recording").message == w.NOT_NOW_RECORDING


# -- while it records --------------------------------------------------------------------------------------------------


def test_marks_pause_and_stop(made):
    go(made)
    made.obs.milliseconds = 12_000
    assert made.say("mark this as great shot").message == "Marked at 0:12: great shot."
    made.obs.milliseconds = 61_000
    assert "It is only a mark" in made.say("private from here").message and made.say("private end").message == w.IS_PUBLIC.format(time="1:01")
    assert made.say("pause recording").message == w.PAUSED and made.obs.paused and made.say("pause recording").message == "The recording is paused already."
    assert made.say("are you recording").message == w.PAUSES.format(time="1 minute and 1 second")
    assert made.say("resume recording").message == w.GOES_ON and not made.obs.paused
    made.obs.milliseconds = 63_000
    wait_for(lambda: made.recorder._length == 63_000, 2)
    told = made.say("stop recording").message
    assert told.startswith("The recording is saved: 1 minute and 3 seconds, ") and ", 1 mark." in told and not made.obs.active
    one = made.recorder.recordings()[0]
    assert one.file == str(made.obs.file) and one.size == 3000 and [(mark.at, mark.kind, mark.note) for mark in one.marks] == [(12_000, "mark", "great shot"), (61_000, "private", ""), (61_000, "public", "")]
    assert made.say("stop recording").message == engine.NOT_RECORDING and made.say("mark this").message == engine.NOT_RECORDING
    assert "1 minute and 3 seconds, project \"Wombat film\", 1 mark" in made.say("show my recordings").message
    made.say("open the recording folder")
    assert made.shown == [made.obs.folder] and made.obs.file.read_bytes() == b"x" * 3000


def test_eren_is_silent_while_something_is_recorded(made):
    ready(made)
    speaking, alerts, said = made.eren._speaking, made.eren._alerts, []
    alerts.game_is_over = said.append
    speaking._on = True
    assert speaking._may_speak()
    made.say("start recording")
    assert speaking._may_speak()  # "ready for recording" is said aloud
    made.say("start recording")
    assert not speaking._may_speak() and alerts._gaming() and speaking.sound(1, 0) == b""
    made.say("pause recording")
    assert not speaking._may_speak()
    made.say("stop recording")
    assert speaking._may_speak() and not alerts._gaming() and wait_for(lambda: said == ["recording"], 2)


def test_a_recording_that_the_user_starts_and_ends_in_obs_is_seen(made):
    ready(made)
    made.obs.begin()
    assert wait_for(lambda: made.recorder.recording, 3)
    made.obs.milliseconds = 400
    assert made.say("mark this").message == "Marked at 0:00."
    made.obs.end()
    assert wait_for(lambda: made.recorder.recordings() and made.recorder.recordings()[0].state == "done", 3)
    assert made.recorder.recordings()[0].file == str(made.obs.file)


def test_a_long_pause_does_not_make_it_another_recording(made):
    go(made)
    made.obs.milliseconds = 5000
    made.say("mark this")
    made.say("pause recording")
    made.waited = 3600
    made.say("resume recording")
    made.obs.milliseconds = 9000
    made.say("mark this")
    made.say("stop recording")
    assert [[mark.at for mark in one.marks] for one in made.recorder.recordings()] == [[5000, 9000]]


def test_a_lost_connection_claims_nothing_and_comes_back(made):
    go(made)
    made.obs.there = False
    assert wait_for(lambda: not made.recorder.recording, 3) and made.say("are you recording").message == engine.NOT_REACHED
    made.obs.there = True
    assert wait_for(lambda: made.recorder.recording, 3) and len(made.recorder.recordings()) == 1
    made.obs.silent_stop = True  # OBS names no file: it is found by the time of its birth
    made.say("stop recording")
    assert made.recorder.recordings()[0].file == str(made.obs.file)


def test_a_missing_file_is_told(made):
    go(made)
    made.obs.file.unlink()
    assert "do not find its file" in made.say("stop recording").message and made.recorder.recordings()[0].state == "unknown" and page(made, "folder 1")["told"] == w.NO_FOLDER


def test_closing_kyron_leaves_the_recording(made):
    go(made)
    stop_all([made.eren])
    assert made.obs.active and "StopRecord" not in made.obs.asked and made.obs.connections == 0


def test_after_a_start_of_kyron_the_same_recording_goes_on(made, tmp_path):
    now, file = datetime.now().astimezone(), tmp_path / "list.json"
    RecordingStore(file).save((Recording(1, (now - timedelta(seconds=100)).isoformat(), marks=(Mark(5000),)),))
    made.apps.set_on("obs", True)
    made.programs.open("obs")
    made.obs.begin()
    made.obs.milliseconds = 100_000
    again = Recorder(made.apps, RecordingStore(file), made.obs.line())
    again.look()
    assert [one.number for one in again.recordings()] == [1]
    made.obs.milliseconds = 10  # another recording, started meanwhile
    again.look()
    assert [one.number for one in again.recordings()] == [2, 1]


# -- the page, privacy, the list ----------------------------------------------------------------------------------------


def test_the_page_can_do_everything_and_nothing_else(made):
    shown = page(made)
    assert not shown["on"] and not shown["open"] and shown["status"] is None and shown["recordings"] == []
    asked = page(made, "start")
    assert asked["ask"] == "open" and not made.obs.active
    shown = page(made, "start open")
    assert shown["ready"] and shown["keys"] == {"start": "F10", "stop": "F10", "stream": "F9", "mark": "F7"} and not made.obs.active and not page(made, "cancel")["ready"]
    page(made, "start")
    assert page(made, "start")["status"]["active"] and page(made, "mark a <b>note</b>")["marks"][0]["note"] == "a <b>note</b>"
    assert page(made, "pause")["status"]["paused"] and not page(made, "go on")["status"]["paused"] and page(made, "stop")["recordings"][0]["marks"] == 1
    assert "videos" not in json.dumps(page(made)) and "zebra" not in json.dumps(page(made)) and page(made, "folder 1")["told"] == w.FOLDER
    for bad in ("", "x", "start all please", "stream", "stop now", "folder x", "folder -1", "mark " + "x" * 300, "show all"):
        with pytest.raises(ValueError):
            page(made, bad)


def test_only_these_requests_can_reach_obs():
    text = "".join(Path(name).read_text(encoding="utf-8") for name in ("integrations/obs/line.py", "eren/engines/recorder.py"))
    for word in ("StartStream\"", "ToggleStream", "StreamService", "SetProfile", "SetStream", "SetProfile", "SetRecordDirectory", "TriggerHotkey", "CallVendor", ".unlink(", ".rename(", "shutil"):
        assert word not in text.replace("STREAM", ""), word


def test_nothing_private_is_in_the_log(made, caplog):
    caplog.set_level(logging.DEBUG)
    go(made)
    made.say("mark this as wombat dance")
    made.say("stop recording")
    text = caplog.text.casefold()
    assert "wombat" not in text.replace("wombat film", "") and "wombat film" not in text and "zebra" not in text and "quokka" not in text and str(made.obs.folder).casefold() not in text


def test_in_tests_the_real_obs_is_locked():
    with pytest.raises(ObsUnavailable):
        ObsLine().status()


def test_nothing_connects_while_the_library_would_log_the_password(tmp_path):
    obs, library = FakeObs(tmp_path), logging.getLogger("obsws_python")
    line, before = ObsLine(ObsClient(connect=obs.connect, password=lambda: "secret-zebra")), library.level
    try:
        library.setLevel(logging.INFO)
        with pytest.raises(ObsLoggingUnsafe):
            line.status()
        assert obs.connections == 0
    finally:
        library.setLevel(before)


@pytest.mark.parametrize("content", ["", "{}", '{"format": 1, "recordings": [{"number": 1}]}', '{"format": 1, "recordings": [{"number": 1, "started": "2026-01-01", "marks": []}]}'])
def test_an_unusable_list_is_set_aside(tmp_path, content):
    file = tmp_path / "recordings.json"
    file.write_text(content, encoding="utf-8")
    assert RecordingStore(file).load() == () and (tmp_path / "recordings.unusable-1.json").read_text(encoding="utf-8") == content


@pytest.mark.parametrize("words, wish", [("start recording", "start"), ("please start the recording", "start"), ("record my game", "start"), ("cancel the recording", "cancel"), ("stop the recording", "stop"), ("pause recording", "pause"), ("continue the recording", "go on"),
                                         ("private from here", "private"), ("private end", "public"), ("how long have we been recording?", "state"), ("show my last recordings", "list"), ("open the recording folder", "folder")])
def test_wishes(words, wish):
    assert understand(words) == RecordingWish(wish)


def test_a_mark_has_a_note():
    assert understand("mark this as boss fight won") == RecordingWish("mark", "boss fight won") and understand("mark this") == RecordingWish("mark")


@pytest.mark.parametrize("words", ["go to record", "stop", "pause", "record a video about my trip", "make a plan to record a video", "mark my words", "what is a recording", "mark step 2 as done", "stop the program", "i recorded a video yesterday"])
def test_no_wishes(words):
    assert understand(words) is None


# -- the project's name (CR-28 to CR-32) ---------------------------------------------------------------------------------


@pytest.fixture
def named(made, tmp_path):
    """The folder for recordings; OBS records right into it, as the Owner has set it up."""
    root = made.obs.folder
    made.recorder._files = RecordingFiles(root)
    ready(made)
    return root


def record(made, *marks: tuple[int, str]) -> str:
    """Make one recording; return what EREN says at the end."""
    made.say("start recording")
    made.obs.begin()
    assert wait_for(lambda: made.recorder.recording, 3)
    for at, words in marks:
        made.obs.milliseconds = at
        made.say(words)
    told = made.say("stop recording").message
    made.obs.milliseconds = 0
    return told


def tree(root: Path) -> list[str]:
    return sorted(path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file())


def test_the_first_lies_alone_and_from_the_second_on_there_is_a_folder(made, named):
    assert "Its name is \"Wombat film 1\"." in record(made, (3000, "mark this as great shot")) and tree(named) == ["Wombat film 1.mkv", "Wombat film 1.srt"]
    record(made)
    assert tree(named) == ["Wombat film/Wombat film 1.mkv", "Wombat film/Wombat film 1.srt", "Wombat film/Wombat film 2.mkv"]
    record(made)
    assert tree(named)[-1] == "Wombat film/Wombat film 3.mkv" and [one.name for one in made.recorder.recordings()] == ["Wombat film 3", "Wombat film 2", "Wombat film 1"]
    assert all(Path(one.file).is_file() for one in made.recorder.recordings()) and made.eren.home("projects show")["chosen"]["recordings"] == 3
    made.eren.home("record folder 1")
    assert made.shown == [named / "Wombat film"]
    assert "\"Wombat film 3\", " in made.say("show my recordings").message


def test_a_folder_behind_other_windows_is_told(made, named):
    record(made)
    made.eren._recording._explorer = lambda _: "behind"
    assert page(made, "folder 1")["told"] == w.FOLDER_BEHIND
    made.eren._recording._explorer = lambda _: ""
    assert page(made, "folder 1")["told"] == w.NO_FOLDER


def test_whether_the_folder_is_in_front_comes_from_windows(made, tmp_path, monkeypatch):
    files = made.space.files
    assert files.show_folder(tmp_path) == "front" and files.show_folder(tmp_path / "missing") == ""
    monkeypatch.setattr(files.windows, "bring_folder", lambda _: False)
    assert files.show_folder(tmp_path) == "behind"


def test_names_of_projects_are_not_in_the_log(made, named, caplog):
    caplog.set_level(logging.DEBUG)
    record(made)
    record(made)
    assert "wombat" not in caplog.text.casefold()


def test_the_own_key_of_obs_gives_the_name_too(made, named):
    go(made)
    made.obs.end()
    assert wait_for(lambda: made.told, 4) and "Wombat film 1" in made.told[0][0] and tree(named) == ["Wombat film 1.mkv"]


def test_other_files_are_never_touched(made, named):
    for name in ("Wombat film 1.mkv", "2026-12-28 01-00-00.mkv", "Wombat film 7 old.mkv", "holiday.mp4"):
        (named / name).write_bytes(b"the user's own")
    record(made)
    assert (named / "Wombat film 2.mkv").read_bytes() == b"x" * 3000 and not (named / "Wombat film").exists()
    assert all((named / name).read_bytes() == b"the user's own" for name in ("Wombat film 1.mkv", "2026-12-28 01-00-00.mkv", "Wombat film 7 old.mkv", "holiday.mp4"))


def test_without_an_open_project_eren_asks_for_the_name(made, named):
    made.projects.set_state(made.projects.present().number, "done")
    made.projects.remove(made.projects.present().number)
    made.projects.add("Snake game")
    made.projects._save(replace(made.projects._load(), present=0))
    asked = made.say("start recording")
    assert "say \"record for Snake game\"" in asked.message and not made.recorder.recordings() and offers(asked.message)[-1] == "Record without a project"
    assert made.say("the name is Emu tour").message.startswith("Ready for recording \"Emu tour\"") and made.projects.present().name == "Emu tour"
    made.obs.begin()
    assert wait_for(lambda: made.recorder.recording, 3)
    made.say("stop recording")
    assert tree(named) == ["Emu tour 1.mkv"]
    assert made.say("record for snake game").message.startswith("Ready for recording \"Snake game\"") and len(made.projects.cards()) == 2


@pytest.mark.parametrize("words", ["mute", "show my notes", "what is a good name?", "stop recording", "is my pc safe", "stop"])
def test_a_command_or_question_is_no_name(made, named, words):
    made.projects._save(replace(made.projects._load(), present=0))
    before = len(made.projects.cards())
    made.say("start recording")
    made.say(words)
    made.say("Emu tour")
    assert len(made.projects.cards()) == before and not made.eren._recording.ready


def test_without_a_project_obs_keeps_its_name_until_the_user_gives_one(made, named):
    made.projects._save(replace(made.projects._load(), present=0))
    made.say("start recording")
    assert made.say("record without a project").message.startswith("Ready for recording, scene")
    made.obs.begin()
    assert wait_for(lambda: made.recorder.recording, 3)
    assert w.AS_OBS in made.say("stop recording").message and tree(named) == [made.obs.file.name]
    assert w.WHICH[:20] in made.say("start recording").message  # it was for one recording only
    assert made.say("save the last recording as Emu tour").message == w.SAVED_AS.format(name="Emu tour 1") and tree(named) == ["Emu tour 1.mkv"]
    assert "has the name \"Emu tour 1\" already" in made.say("save the last recording as Snake").message


def test_what_does_not_work_keeps_the_old_name(made, named, monkeypatch):
    monkeypatch.setattr(files_of, "_folder", lambda _: (_ for _ in ()).throw(OSError("invented")))
    assert w.AS_OBS in record(made) and tree(named) == [made.obs.file.name]
    assert made.say("save the last recording as Wombat film").message == engine.NOT_NAMED


@pytest.mark.parametrize("project, name", [("..\\..\\x", "x"), ("a/b:c*?", "a b c"), ("CON", ""), ("...", ""), ("  Snake   game. ", "Snake game"), ("x" * 90, "x" * 64), ("\u0baa\u0bbe\u0bae\u0bcd\u0baa\u0bc1", "\u0baa\u0bbe\u0bae\u0bcd\u0baa\u0bc1")])
def test_a_name_never_leads_anywhere_else(project, name):
    assert files_of.safe_name(project) == name


def test_a_name_that_appears_at_the_last_moment_is_not_replaced(tmp_path, monkeypatch):
    for name in ("a.mkv", "Z 1.mkv"):
        (tmp_path / name).write_text(name, encoding="utf-8")
    monkeypatch.setattr(files_of.os, "listdir", lambda _: [])  # it was not there yet when the folder was looked at
    assert RecordingFiles(tmp_path).give_name(tmp_path / "a.mkv", "Z", [], (), 0)[0].name == "Z 2.mkv" and (tmp_path / "Z 1.mkv").read_text(encoding="utf-8") == "Z 1.mkv"


def test_another_drive_is_never_copied(tmp_path):
    (tmp_path / "a.mkv").write_bytes(b"1")
    other = "Q:" if tmp_path.drive.upper() != "Q:" else "R:"
    with pytest.raises(OSError, match="another drive"):
        RecordingFiles(Path(other + "\\Recordings")).give_name(tmp_path / "a.mkv", "Z", [], (), 0)
    assert (tmp_path / "a.mkv").is_file()


def test_a_link_is_no_folder_and_nothing_is_overwritten(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (root / "a.mkv").write_bytes(b"1")
    (root / "Z").mkdir()
    (root / "Z" / "Z 4.srt").write_text("kept", encoding="utf-8")
    place, moved = RecordingFiles(root).give_name(root / "a.mkv", "Z", [], (Mark(1000),), 5000)
    assert place == root / "Z" / "Z 5.mkv" and moved == {} and (root / "Z" / "Z 4.srt").read_text(encoding="utf-8") == "kept" and (root / "Z" / "Z 5.srt").is_file()
    with pytest.raises(OSError):
        RecordingFiles(None).give_name(place, "Z", [], (), 0)


def test_marks_as_subtitles_that_lumen_reads():
    text = files_of.subtitles((Mark(12_345, "mark", "great <shot>"), Mark(20_000, "private"), Mark(21_000), Mark(3_725_000, "public"), Mark(3_800_000, "private")), 3_900_000)
    assert text == ("1\n00:00:12,345 --> 00:00:14,345\nMark 1: great <shot>\n\n2\n00:00:20,000 --> 01:02:05,000\nPRIVATE\n\n3\n00:00:21,000 --> 00:00:23,000\nMark 2\n\n4\n01:03:20,000 --> 01:05:00,000\nPRIVATE\n")
    assert files_of.subtitles((), 5000) == ""


@pytest.mark.parametrize("words, wish", [("record for Snake game", RecordingWish("for", "Snake game")), ("record without a project", RecordingWish("without")), ("save the last recording as Emu tour", RecordingWish("save as", "Emu tour")),
                                         ("record in this project", RecordingWish("start")), ("record for five minutes", None), ("record for a while", None)])
def test_wishes_with_a_project(words, wish):
    assert understand(words) == wish


def test_an_old_list_is_still_read(tmp_path):
    (tmp_path / "r.json").write_text('{"format": 1, "recordings": [{"number": 1, "started": "2026-12-27T21:00:00+05:30", "state": "done", "file": "E:/x.mkv", "milliseconds": 5, "size": 5, "project": 1, "marks": [], "paused": false}]}', encoding="utf-8")
    assert RecordingStore(tmp_path / "r.json").load()[0].name == ""
