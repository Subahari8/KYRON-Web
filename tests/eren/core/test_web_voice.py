"""Web VO1: voice in KYRON Web's real composition, over a stand-in for the speech program."""

from __future__ import annotations

import http.client
import json
import threading
from collections.abc import Iterator

import pytest

from eren.core import web_composition
from eren.core.web_facade import NO_VOICE, WebFacade
from eren.voice.listening import NOT_THERE, NOTHING, Heard
from tests.eren.ai.fake_ollama_server import stop_all, wait_for
from tests.eren.core.test_web_composition import guarded, paths  # noqa: F401 - fixtures
from tests.eren.test_m5_integration import Everything
from tests.eren.voice.fake_speech import SILENT, SPOKEN, FakeSpeech, listening
from webui import gate
from webui.gate import SignIn
from webui.messages import Messages
from webui.server import LocalServer


class Talking(Everything):
    """KYRON Web with every stand-in, also for the speech program."""

    speech: FakeSpeech

    def __init__(self, monkeypatch, held, folder) -> None:  # noqa: F811
        def voice(folder, gaming):
            made, self.speech = listening(gaming=gaming)
            return made
        monkeypatch.setattr(web_composition, "create_voice", voice)
        super().__init__(monkeypatch, held, folder)


@pytest.fixture
def made(guarded, paths, monkeypatch, tmp_path) -> Iterator[Talking]:  # noqa: F811
    one = Talking(monkeypatch, paths, tmp_path / "stand-ins")
    one.eren.start()
    yield one
    stop_all([one.eren])


def test_a_recording_is_no_message_and_does_nothing(made):
    made.speech.says = ["Mute.", "Yes."]
    made.desk.add("brave", "Mail - Brave")
    made.say("close brave")
    assert made.eren.hear(SPOKEN) == Heard("Mute.") and made.eren.hear(SPOKEN) == Heard("Yes.")
    assert set(made.done().values()) == {0} and made.eren.missions().history == ()
    assert made.say("yes").kind == "window"  # the question still waits for the user's own message


def test_gaming_mode_and_the_end_of_kyron_end_the_program(made):
    made.eren.hear(SPOKEN)
    assert made.speech.running
    made.say("gaming mode")
    assert wait_for(lambda: not made.speech.running)
    assert made.eren.hear(SPOKEN).text == "Mute." and made.speech.running
    made.say("which mode is on")
    assert made.speech.running  # it is ended when the mode begins, not again and again
    made.eren.stop()
    assert not made.speech.running and "eren-voice-rest" not in [thread.name for thread in threading.enumerate()]


def test_nothing_of_it_is_kept_or_logged(made, paths, caplog):  # noqa: F811
    caplog.set_level("DEBUG")
    made.speech.says = ["My pet is a zebrafinch."]
    before = {path for path in paths.runtime.rglob("*") if path.is_file()}
    made.eren.hear(SPOKEN)
    assert {path for path in paths.runtime.rglob("*") if path.is_file()} == before
    kept = b"".join(path.read_bytes() for path in before if path.name != "instance.lock")
    assert b"zebrafinch" not in kept and "zebrafinch" not in caplog.text


def test_without_the_files_only_voice_is_missing(guarded, paths, monkeypatch, tmp_path):  # noqa: F811
    one = Everything(monkeypatch, paths, tmp_path / "stand-ins")
    one.eren.start()
    assert one.eren.voice_problem() == NOT_THERE and one.eren.hear(SPOKEN).problem
    assert one.say("mute").kind == "sound"
    stop_all([one.eren])


def test_a_facade_without_voice(made):
    bare = WebFacade.__new__(WebFacade)
    bare._voice = None
    assert bare.voice_problem() == NO_VOICE and bare.hear(SPOKEN) == Heard(problem=NO_VOICE)


def test_through_the_server(made, monkeypatch):
    messages, sign_in = Messages(made.eren), SignIn()
    server = LocalServer(messages, sign_in, lambda error: None, port=0)
    server.start()
    host = f"127.0.0.1:{server.address[1]}"
    monkeypatch.setattr(gate, "HOST", host)
    monkeypatch.setattr(gate, "ORIGIN", f"http://{host}")
    key = sign_in.exchange(sign_in.new_code())

    def send(sound: bytes, **changed: str) -> tuple[int, dict]:
        connection = http.client.HTTPConnection(host, timeout=20)
        connection.request("POST", "/api/voice", sound, {"Origin": f"http://{host}", "Content-Type": "application/octet-stream",
                                                         "X-KYRON-Key": key, **changed})
        answer = connection.getresponse()
        content = json.loads(answer.read())
        connection.close()
        return answer.status, content
    try:
        assert send(SPOKEN * 10) == (200, {"text": "Mute.", "problem": ""})
        assert send(SILENT) == (200, {"text": "", "problem": NOTHING})
        assert send(SPOKEN, **{"X-KYRON-Key": "invented"})[0] == 401 and send(SPOKEN + b"x")[0] == 400
        assert len(made.speech.heard) == 1 and messages.updates(0, 0).voice == ""
    finally:
        server.stop()
