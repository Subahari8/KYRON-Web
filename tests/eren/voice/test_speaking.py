"""Web VO2: EREN's voice on and off, sentence by sentence, over a stand-in for the voice program."""

from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest

from eren.core.contracts import ErenResult, ResultStatus
from eren.voice import speaking as voice
from eren.voice.speaking import CHANGED, KEPT, NOT_SAVED, NOT_THERE, OFF, OFF_ALREADY, ON, ON_ALREADY, Speaking
from shared.storage.voice import VoiceSettingStore
from tests.eren.ai.fake_ollama_server import wait_for
from tests.eren.voice.fake_speech import FakeSpeaker


def answer(number: int = 1, text: str = "One. Two.") -> ErenResult:
    return ErenResult(number, ResultStatus.COMPLETED, "chat", text, "ok")


def make(folder: Path, **more: object) -> tuple[Speaking, FakeSpeaker]:
    fake = FakeSpeaker()
    one = Speaking(folder, VoiceSettingStore(folder / "voice.json"), speaker=fake, **more)  # type: ignore[arg-type]
    assert one.begin()
    one.open()
    return one, fake


@pytest.fixture
def made(tmp_path):
    one, fake = make(tmp_path)
    yield one, fake
    one.close()


@pytest.fixture
def on(made):
    assert made[0].turn(True) == (True, ON)
    return made


def said(sound: bytes) -> str:
    return sound.decode("utf-16-le")


def test_off_until_the_user_wants_it_and_it_stays(made, tmp_path):
    one, fake = made
    one.keep(answer())
    one.prepare()
    assert one._answers == {}  # no text is kept while the voice is off
    assert not one.on and one.sound(1, 0) == b"" and fake.starts == 0 and not (tmp_path / "voice.json").exists()
    assert one.turn(False) == (True, OFF_ALREADY) and one.turn(True) == (True, ON) and one.turn(True) == (True, ON_ALREADY)
    again, _ = make(tmp_path)
    assert again.on and again.turn(False) == (True, OFF) and not make(tmp_path)[0].on


def test_one_sentence_after_another_until_the_end(on):
    one, fake = on
    one.keep(answer())
    assert [said(one.sound(1, piece)) for piece in range(4)] == ["One.", "Two.", "", ""] and fake.starts == 1
    assert one.sound(2, 0) == b"" and fake.said == ["One.", "Two."]


def test_only_the_last_answers_and_none_from_before(made):
    one, _ = made
    one.keep(answer())
    one.turn(True)
    assert one.sound(1, 0) == b""  # it was given while the voice was off
    for number in range(1, KEPT + 2):
        one.keep(answer(number))
    assert one.sound(1, 0) == b"" and said(one.sound(2, 0)) == "One."
    one.turn(False)
    assert one.sound(2, 0) == b"" and one._answers == {}


def test_in_gaming_mode_it_is_silent(tmp_path):
    games: list[int] = []
    one, fake = make(tmp_path, gaming=lambda: bool(games))
    one.turn(True)
    assert wait_for(lambda: fake.running)  # started early
    one.keep(answer())
    games.append(1)
    one.rest()
    one.prepare()
    one.keep(answer(2))
    assert one.sound(1, 0) == one.sound(2, 0) == b"" and fake.starts == 1 and not fake.running and fake.said == []
    one.close()


def test_it_is_started_early_and_ends_without_use(made, monkeypatch):
    one, fake = made
    monkeypatch.setattr(voice, "IDLE_SECONDS", 0.2)
    one.turn(True)
    assert wait_for(lambda: fake.starts == 1) and wait_for(lambda: not fake.running)
    one.prepare()
    assert wait_for(lambda: fake.starts == 2) and wait_for(lambda: not fake.running)


def test_a_failure_leads_to_one_new_start(on):
    one, fake = on
    one.keep(answer())
    fake.fails = ["broken"]
    assert said(one.sound(1, 0)) == "One." and fake.starts == 2
    fake.fails = ["broken", "broken"]
    assert one.sound(1, 0) == b"" and one.problem() == ""


def test_missing_and_changed_files(made):
    one, fake = made
    fake.missing = "missing"
    assert one.turn(True) == (False, NOT_THERE) and not one.on
    fake.missing, fake.start_fails = "", "changed"
    one.turn(True)
    one.keep(answer())
    assert one.sound(1, 0) == b"" and one.problem() == CHANGED and fake.starts == 0


@pytest.mark.parametrize("content", ["{damaged", '{"format": 1, "speaks": "yes"}'])
def test_an_unusable_setting_means_off(tmp_path, content):
    (tmp_path / "voice.json").write_text(content, encoding="utf-8")
    one = Speaking(tmp_path, VoiceSettingStore(tmp_path / "voice.json"), speaker=FakeSpeaker())  # type: ignore[arg-type]
    assert not one.begin() and not one.on and (tmp_path / "voice.unusable-1.json").read_text(encoding="utf-8") == content
    assert one.turn(True)[0] and json.loads((tmp_path / "voice.json").read_text()) == {"format": 1, "speaks": True}
    one.close()


def test_a_setting_that_cannot_be_saved_changes_nothing(made, monkeypatch):
    def full(*_: object) -> None:
        raise OSError(28, "disk full")
    monkeypatch.setattr("shared.storage.voice.write_safely", full)
    assert made[0].turn(True) == (False, NOT_SAVED) and not made[0].on


@pytest.mark.parametrize("how", ["off", "rest", "close"])
def test_silence_during_a_sentence(on, how):
    one, fake = on
    fake.gate, results = threading.Event(), []
    one.keep(answer())
    thread = threading.Thread(target=lambda: results.append(one.sound(1, 0)))
    thread.start()
    assert wait_for(lambda: fake.said)
    if how == "rest":
        one._gaming = lambda: True
    {"off": lambda: one.turn(False), "rest": one.rest, "close": one.close}[how]()
    thread.join(5)
    assert results == [b""] and not fake.running
    one.close()
    assert wait_for(lambda: not [each for each in threading.enumerate() if each.name.startswith("eren-speaker")], 2)


def test_a_start_that_is_still_running_leaves_nothing_after_the_end(tmp_path):
    """The program is started on a thread of its own, and KYRON may stop meanwhile."""
    one, fake = make(tmp_path)
    begun, go, real = threading.Event(), threading.Event(), fake.start

    def slow() -> None:
        begun.set()
        go.wait(5)
        real()
    fake.start = slow  # type: ignore[method-assign]
    one.turn(True)
    assert begun.wait(5)
    one.close()
    go.set()
    assert wait_for(lambda: fake.starts == 1) and wait_for(lambda: not fake.running)
    assert wait_for(lambda: not [each for each in threading.enumerate() if each.name.startswith("eren-speaker")], 2)


def test_nothing_begins_before_the_start_is_complete(tmp_path):
    """KYRON stopped itself on 2026-12-26, because the thread that loads the voice had begun during the start."""
    VoiceSettingStore(tmp_path / "voice.json").save(True)
    fake = FakeSpeaker()
    one = Speaking(tmp_path, VoiceSettingStore(tmp_path / "voice.json"), speaker=fake)  # type: ignore[arg-type]
    before = threading.enumerate()
    assert one.begin() and one.on
    one.prepare()
    one.prepare(alert=True)
    assert threading.enumerate() == before and fake.starts == 0
    one.open()
    assert wait_for(lambda: fake.starts == 1)
    one.close()


def test_nothing_that_is_said_is_logged(on, caplog):
    caplog.set_level("DEBUG")
    one, fake = on
    one.keep(answer(1, "My pet is a zebrafinch."))
    fake.fails = ["broken"]
    one.sound(1, 0)
    assert "zebrafinch" in fake.said[0] and "zebrafinch" not in caplog.text and "voice program failed" in caplog.text
