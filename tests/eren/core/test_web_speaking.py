"""Web VO2: EREN's voice in KYRON Web's real composition, over a stand-in for the voice program."""

from __future__ import annotations

import http.client
import json
import logging
import time
from collections.abc import Iterator

import pytest

from eren.conversation.control import voice_wish
from eren.core import web_composition, web_facade
from eren.core.contracts import ErenRequest, ResultStatus
from eren.voice import speaking
from eren.engines.games import Short
from shared.storage.voice import VoiceSettingStore
from tests.eren.ai.fake_ollama_server import stop_all, wait_for
from tests.eren.core.test_web_composition import Results, guarded, paths  # noqa: F401 - fixtures
from tests.eren.test_m5_integration import Everything
from tests.eren.voice.fake_speech import FakeSpeaker
from webui import gate
from webui.gate import SignIn
from webui.messages import Messages
from webui.server import LocalServer


class Aloud(Everything):
    """KYRON Web with every stand-in, also for the voice program."""

    def __init__(self, monkeypatch, held, folder) -> None:  # noqa: F811
        self.voice = FakeSpeaker()
        monkeypatch.setattr(web_composition, "create_speaking", lambda folder, setting, gaming: speaking.Speaking(
            folder, VoiceSettingStore(setting), gaming=gaming, speaker=self.voice))  # type: ignore[arg-type]
        super().__init__(monkeypatch, held, folder)

    def begin(self) -> None:
        """Start as KYRON's command does."""
        self.eren.start()
        self.eren.start_is_complete()

    def spoken(self, text: str) -> list[str]:
        """Say ``text`` and return what is to be heard."""
        number, pieces = self.say(text).request_id, []
        while sound := self.eren.sound(number, len(pieces)):
            pieces.append(sound.decode("utf-16-le"))
        return pieces


@pytest.fixture
def made(guarded, paths, monkeypatch, tmp_path) -> Iterator[Aloud]:  # noqa: F811
    one = Aloud(monkeypatch, paths, tmp_path / "stand-ins")
    one.begin()
    yield one
    stop_all([one.eren])


def test_by_command_and_after_a_restart(made, guarded, paths, monkeypatch, tmp_path):  # noqa: F811
    assert made.spoken("mute") == [] and made.voice.starts == 0
    assert made.spoken("EREN, speak to me") == [speaking.ON] and made.eren.speaks()
    assert made.spoken("what is the volume")[0].startswith("Volume is")
    stop_all([made.eren])
    assert not made.voice.running
    again = Aloud(monkeypatch, paths, tmp_path / "again")
    again.begin()
    assert wait_for(lambda: again.voice.running)  # before the first message
    assert again.eren.speaks() and again.spoken("stop speaking to me") == [] and not again.eren.speaks()
    stop_all([again.eren])


def test_every_answer_is_told_and_nothing_of_it_is_logged(made, caplog):
    caplog.set_level(logging.DEBUG)
    made.say("speak to me")
    made.desk.add("brave", "Zebrafinch - Brave")
    made.space.add("c/zebrafinch.txt")
    made.space.add("e/zebrafinch.docx")
    made.arrivals.add("zebrafinch.png")
    made.arrivals.wait()
    named = 0
    for text in ("show my windows", "maximise brave", "close brave", "no", "find zebrafinch", "open 1", "open 2", "yes", "open zebrafinch.docx", "no",
                 "show my downloads", "organise my downloads", "yes", "what did you sort", "undo that", "shut down my pc", "no",
                 "show recent files and mute", "show notifications"):
        answer = made.say(text)
        before, pieces = len(made.voice.said), 0
        while made.eren.sound(answer.request_id, pieces):
            pieces += 1
        said = " ".join(made.voice.said[before:]).lower()
        assert said and "workspace\\" not in said and "(e workspace" not in said and "page" not in said, text
        named += "zebrafinch" in said
    assert named >= 6 and "zebrafinch" not in caplog.text.lower()


def test_a_card_from_the_experience_is_read_before_the_answer(made):
    made.say("speak to me")
    made.say("Remember this problem: Lumen makes no captions. Solution: transcribe first")
    number = made.eren.submit(ErenRequest("lumen makes no captions, what now"))
    assert wait_for(lambda: made.eren.sound(number, 0))
    for piece in range(1, 20):
        made.eren.sound(number, piece)
    said = " ".join(made.voice.said)
    assert "I know a similar problem: Lumen makes no captions" in said and said.index("What may help") < said.index(made.voice.said[-1])


def test_stop_and_quiet_are_answered_in_silence(made):
    made.say("speak to me")
    assert made.spoken("stop") == [] and made.spoken("be quiet") == [] and made.eren.speaks()
    assert made.say("be quiet").message == web_facade.HUSH


def test_the_program_starts_with_a_message_and_ends_with_a_game(made):
    made.say("speak to me")
    made.voice.close()
    results = Results()
    made.eren.add_observer(results)
    made.eren.submit(ErenRequest("mute"))
    assert wait_for(lambda: made.voice.running) and wait_for(lambda: results.results)
    number = made.say("gaming mode").request_id
    assert wait_for(lambda: not made.voice.running) and made.eren.sound(number, 0) == b""


def test_eren_speaks_until_the_user_wants_silence(guarded, paths, monkeypatch, tmp_path):  # noqa: F811
    voice = FakeSpeaker()
    monkeypatch.setattr(speaking, "Speaker", lambda folder: voice)
    one = Everything(monkeypatch, paths, tmp_path / "stand-ins")
    one.eren.start()
    one.eren.start_is_complete()
    assert one.eren.speaks() and wait_for(lambda: voice.running) and not one.eren.speaks_alerts() and one.eren.sound(one.say("mute").request_id, 0)
    assert one.say("stop speaking to me").message == speaking.OFF
    stop_all([one.eren])
    again = Everything(monkeypatch, paths, tmp_path / "again")
    again.eren.start()
    assert not again.eren.speaks()  # the user's choice stays
    stop_all([again.eren])


def test_without_the_files_eren_writes_as_always(guarded, paths, monkeypatch, tmp_path):  # noqa: F811
    one = Everything(monkeypatch, paths, tmp_path / "stand-ins")
    one.eren.start()
    answer = one.say("speak to me")
    assert (answer.message, answer.status) == (speaking.NOT_THERE, ResultStatus.UNSUPPORTED) and one.eren.sound(answer.request_id, 0) == b""
    assert one.say("mute").kind == "sound" and one.eren.speaking_problem() == speaking.NOT_THERE
    stop_all([one.eren])


def test_an_unusable_setting_is_told(guarded, paths, monkeypatch, tmp_path):  # noqa: F811
    paths.voice_config.write_text("{damaged", encoding="utf-8")
    one = Aloud(monkeypatch, paths, tmp_path / "stand-ins")
    one.begin()
    assert not one.eren.speaks() and any("EREN's voice" in note["text"] for note in one.eren.notifications().view()["notes"])
    stop_all([one.eren])


def test_the_end_is_quick(made):
    made.say("speak to me")
    made.spoken("what is the volume")
    began = time.monotonic()
    made.eren.stop()
    assert time.monotonic() - began < 3 and not made.voice.running


def test_through_the_server(made, monkeypatch):
    messages, sign_in = Messages(made.eren), SignIn()
    server = LocalServer(messages, sign_in, lambda error: None, port=0)
    server.start()
    host = f"127.0.0.1:{server.address[1]}"
    monkeypatch.setattr(gate, "HOST", host)
    monkeypatch.setattr(gate, "ORIGIN", f"http://{host}")
    key = sign_in.exchange(sign_in.new_code())

    def send(what: str, content: object, used: str = key) -> tuple[int, str, bytes]:
        connection = http.client.HTTPConnection(host, timeout=20)
        connection.request("POST", f"/api/{what}", json.dumps(content), {"Origin": f"http://{host}", "Content-Type": "application/json", "X-KYRON-Key": used})
        answer = connection.getresponse()
        body = answer.read()
        connection.close()
        return answer.status, answer.headers["Content-Type"], body
    try:
        assert json.loads(send("speaks", {"mode": "on"})[2]) == {"speaks": True, "problem": ""} and messages.updates(0, 0).speaks
        number = made.say("what is the volume").request_id
        status, kind, sound = send("speak", {"piece": f"{number}/0"})
        assert (status, kind) == (200, "application/octet-stream") and sound.decode("utf-16-le").startswith("Volume is")
        assert send("speak", {"piece": f"{number}/50"})[::2] == send("speak", {"piece": "999/0"})[::2] == (200, b"")
        for wrong in ("hello", "1", "1/", "-1/0", "1/0 ", "1/0/0", "9999999999/0", "\u0661/0", "1/\u0660"):
            assert send("speak", {"piece": wrong})[0] == 400, wrong
        assert send("speak", {"piece": "a1/0"})[::2] == (200, b"") and send("speak", {"piece": "b1/0"})[0] == 400
        assert json.loads(send("speaks-alerts", {"mode": "on"})[2]) == {"speaks": True, "problem": ""} and send("speaks-alerts", {"mode": "x"})[0] == 400
        made.eren.notifications().download_ready(1)
        assert send("speak", {"piece": "a1/0"})[2].decode("utf-16-le") == "A download is ready." and send("speak", {"piece": "a1/0"})[2] == b""
        assert send("speak", {"piece": f"{number}/0"}, "invented")[0] == 401 and send("speaks", {"mode": "loud"})[0] == 400
        assert json.loads(send("speaks", {"mode": "off"})[2])["speaks"] is False and send("speak", {"piece": f"{number}/0"})[2] == b""
    finally:
        server.stop()


@pytest.mark.parametrize("text, wish", [
    ("Speak to me", "on"), ("EREN, turn your voice on please", "on"), ("read your answers aloud", "on"), ("voice on", "on"), ("Stop speaking to me", "off"),
    ("don't speak to me any more", "off"), ("turn off your voice", "off"), ("be quiet", "hush"), ("Stop talking.", "hush"),
    ("speak to me about rivers", None), ("what is a voice", None), ("stop", None), ("quiet mode", None)])
def test_the_commands(text, wish):
    assert voice_wish(text) == wish


# -- alerts (Web VO3) ----------------------------------------------------------------------------------------------------


def alert(made: Aloud, number: int | None = None) -> str:
    pieces, number = [], number or made.eren.alert()
    while sound := made.eren.alert_sound(number, len(pieces)):
        pieces.append(sound.decode("utf-16-le"))
    return " ".join(pieces)


def test_alerts_by_command_beside_the_voice_for_answers(made, guarded, paths, monkeypatch, tmp_path):  # noqa: F811
    assert made.spoken("speak alerts") == [] and made.eren.speaks_alerts() and not made.eren.speaks()
    made.eren.notifications().download_ready(1)
    assert made.eren.alert() == 1 and alert(made) == "A download is ready."
    made.say("speak to me")
    made.say("stop speaking to me")
    assert made.eren.speaks_alerts()
    stop_all([made.eren])
    made.eren.notifications().download_unclear()
    assert made.eren.alert() == 1  # nothing new after the end
    again = Aloud(monkeypatch, paths, tmp_path / "again")
    again.begin()
    assert again.eren.speaks_alerts() and not again.eren.speaks() and again.say("stop speaking alerts").message and not again.eren.speaks_alerts()
    stop_all([again.eren])


def test_a_sorted_download_is_said_without_its_name(made):
    made.say("speak alerts")
    made.say("sort downloads automatically")
    made.arrivals.downloads.notice()
    made.arrivals.add("zebrafinch.png")
    for _ in range(3):
        made.arrivals.downloads.notice()
        made.arrivals.now += 11
    assert wait_for(lambda: made.eren.alert() == 1) and alert(made) == "1 download was sorted into your E workspace."
    assert "zebrafinch" not in " ".join(made.voice.said)


def test_a_game_silences_alerts_and_its_end_sums_them_up(made):
    made.say("speak alerts")
    made.say("gaming mode")
    made.eren.notifications().short_of(Short.MEMORY)
    assert made.eren.alert() == 0
    made.say("normal mode")
    assert alert(made).startswith("During your game, one important notification came.")


def test_an_unusable_setting_for_alerts_is_told(guarded, paths, monkeypatch, tmp_path):  # noqa: F811
    paths.alerts_config.write_text("[]", encoding="utf-8")
    one = Aloud(monkeypatch, paths, tmp_path / "stand-ins")
    one.begin()
    assert not one.eren.speaks_alerts() and any("spoken alerts" in note["text"] for note in one.eren.notifications().view()["notes"])
    stop_all([one.eren])


def test_pages_hear_of_an_alert_at_once(made):
    messages = Messages(made.eren)
    assert messages.set_alerts(True) == {"speaks": True, "problem": ""}
    before = messages.updates(0, 0)
    made.eren.notifications().download_ready(1)
    after = messages.updates(before.latest, 2)
    assert before.speaks_alerts and (before.alert, after.alert) == (0, 1)
    assert messages.alert_sound(1, 0) and messages.alert_sound(1, 0) == b"" and messages.set_alerts(False)["speaks"] is False
    messages.close()


@pytest.mark.parametrize("text, wish", [
    ("Speak alerts", "alerts on"), ("say my notifications aloud", "alerts on"), ("turn on spoken alerts", "alerts on"), ("stop speaking alerts", "alerts off"),
    ("don't speak my alerts any more", "alerts off"), ("spoken alerts off", "alerts off"), ("show alerts", None), ("read notifications", None)])
def test_the_commands_for_alerts(text, wish):
    assert voice_wish(text) == wish
