"""Web CR-10 to CR-18: recording with OBS in the real composition and over the real client; OBS is a stand-in and everything is invented."""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from eren.conversation.recording import RecordingWish, understand
from eren.core import web_composition
from eren.core import web_recording as w
from eren.core.contracts import ResultStatus
from eren.engines import recorder as engine
from eren.engines.recorder import ENGINE, START, Recorder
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
READY = w.READY.format(scene=SCENE, how=HOW) + " F7 sets a mark. Careful: F9 starts a live stream in OBS."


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
    one.eren._recording._explorer = lambda folder: one.shown.append(folder) or True
    one.eren.start()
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
    assert "1 minute and 3 seconds, 1 mark" in made.say("show my recordings").message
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
    assert "wombat" not in text and "zebra" not in text and "quokka" not in text and str(made.obs.folder).casefold() not in text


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
