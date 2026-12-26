"""Web VO3: which notifications EREN says aloud, when, and to which page; over stand-ins."""

from __future__ import annotations

from pathlib import Path

import pytest

from eren.core.web_notifications import CRITICAL, INFORMATION, WARNING, Notifications
from eren.voice.alerts import AT_ONCE, OFF, OFF_ALREADY, ON, ON_ALREADY, RECOVERY, SEVERAL, SPOKEN_WITHIN, Alerts
from eren.voice.speaking import NOT_SAVED, NOT_THERE, Speaking
from shared.storage.notifications import NotificationStore
from shared.storage.voice import VoiceSettingStore
from tests.eren.ai.fake_ollama_server import wait_for
from tests.eren.voice.fake_speech import FakeSpeaker


class Room:
    """The real centre, rules and voice over a stand-in for the voice program, with a clock of the test."""

    def __init__(self, folder: Path) -> None:
        self.now, self.game, self.told = 0.0, False, 0
        self.voice = FakeSpeaker()
        self.centre = Notifications(NotificationStore(folder / "notes.json"))
        self.centre.begin()
        self.speaking = Speaking(folder, VoiceSettingStore(folder / "voice.json"), speaker=self.voice, gaming=lambda: self.game)  # type: ignore[arg-type]
        self.speaking.begin()
        self.speaking.open()
        self.alerts = Alerts(self.centre, VoiceSettingStore(folder / "alerts.json"), self.speaking, gaming=lambda: self.game, changed=self.changed,
                             clock=lambda: self.now)
        self.usable = self.alerts.begin()

    def changed(self) -> None:
        self.told += 1

    def heard(self, number: int | None = None) -> str:
        """Ask for an alert as a page does; the newest one if none is named."""
        pieces, number = [], number or self.alerts.newest
        while sound := self.alerts.sound(number, len(pieces)):
            pieces.append(sound.decode("utf-16-le"))
        return " ".join(pieces)


@pytest.fixture
def make(tmp_path):
    made: list[Room] = []

    def one() -> Room:
        made.append(Room(tmp_path))
        return made[-1]
    yield one
    for each in made:
        each.alerts.close()
        each.speaking.close()


@pytest.fixture
def room(make) -> Room:
    return make()


@pytest.fixture
def on(room) -> Room:
    assert room.alerts.turn(True) == (True, ON)
    return room


def test_off_until_the_user_wants_it_and_it_stays(room, make, tmp_path):
    room.centre.download_ready(1)
    assert room.alerts.newest == 0 and room.voice.starts == 0 and not (tmp_path / "alerts.json").exists()
    assert room.alerts.turn(False) == (True, OFF_ALREADY) and room.alerts.turn(True) == (True, ON) and room.alerts.turn(True) == (True, ON_ALREADY)
    again = make()
    assert again.alerts.on and again.alerts.newest == 0
    again.centre.add(CRITICAL, "Downloads", "New.")
    assert again.alerts.newest == 1 and again.heard() == "New."  # the old notification is no news
    assert again.alerts.turn(False) == (True, OFF) and not make().alerts.on


def test_it_works_without_the_voice_for_answers_and_the_program_stays_for_a_while(on):
    on.centre.download_ready(1)
    assert not on.speaking.on and on.told == 1 and wait_for(lambda: on.voice.running)
    assert on.heard() == "A download is ready." and on.voice.running


@pytest.mark.parametrize("level, source, text, said", [
    (INFORMATION, "Downloads", "A download is ready. 3 finished files are in E:\\Downloads now.",
     "A download is ready. 3 finished files are in your downloads folder now."),
    (WARNING, "AI model", "The AI model is not available.", "The AI model is not available."),
    (CRITICAL, "Downloads", "It stays in E:\\Downloads.", "It stays in your downloads folder."),
    (CRITICAL, "Recovery", "A file is kept as C:\\Invented\\zebrafinch.json.", RECOVERY),
    (WARNING, "Applications", "See C:\\Invented\\zebrafinch.json now.", "See a folder now."),
    (INFORMATION, "Gaming Mode", "A game was recognised.", ""), (INFORMATION, "Quiet Mode", "Quiet Mode was turned on.", ""),
    (INFORMATION, "EREN", "The AI model's answer is ready, after 20 seconds.", ""), (WARNING, "EREN", "Work with files did not succeed.", "")])
def test_what_is_said(on, level, source, text, said):
    on.centre.add(level, source, text)
    assert on.heard() == said and on.alerts.newest == bool(said)


def test_in_quiet_mode_only_what_is_critical(on):
    on.centre.set_quiet(True)
    on.centre.download_ready(1)
    on.centre.add(WARNING, "AI model", "Invented.")
    assert on.alerts.newest == 0
    on.centre.add(CRITICAL, "Downloads", "Critical.")
    assert on.heard() == "Critical."


@pytest.mark.parametrize("important, said", [
    (0, ""), (1, "During your game, one important notification came. You see it under Notifications."),
    (2, "During your game, 2 important notifications came. You see them under Notifications.")])
def test_silent_during_a_game_and_one_sentence_afterwards(on, important, said):
    on.game = True
    on.centre.download_ready(1)
    for number in range(important):
        on.centre.add((WARNING, CRITICAL)[number % 2], "Gaming Mode", f"Invented {number}.")
    assert on.alerts.newest == 0 and not on.voice.running and on.voice.said == []
    on.game = False
    on.alerts.game_is_over()
    assert on.heard() == said
    on.alerts.game_is_over()
    assert on.alerts.newest == bool(said)  # only once


def test_an_alert_that_waits_when_a_game_begins_is_not_said(on):
    on.centre.download_ready(1)
    on.game = True
    assert on.heard() == "" and on.voice.said == []


def test_only_the_first_page_gets_it(on):
    on.centre.add(CRITICAL, "Downloads", "One. Two.")
    assert on.alerts.sound(1, 1) == b""  # nobody has begun yet
    assert on.alerts.sound(1, 0) and on.alerts.sound(1, 0) == b"" and on.alerts.sound(1, 1) and on.alerts.sound(1, 2) == b""
    assert on.alerts.sound(2, 0) == on.alerts.sound(0, 0) == b""


def test_after_a_minute_it_is_only_on_the_page(on):
    on.centre.add(CRITICAL, "Downloads", "One. Two.")
    on.centre.add(CRITICAL, "Downloads", "Three. Four.")
    on.now = SPOKEN_WITHIN - 1
    assert on.alerts.sound(1, 0)
    on.now = SPOKEN_WITHIN + 1
    assert on.alerts.sound(1, 1) and on.alerts.sound(2, 0) == b""  # what has begun is finished


def test_many_at_once_become_one_sentence(on):
    for number in range(AT_ONCE + 5):
        on.centre.add(CRITICAL, "Downloads", f"Number {number}.")
    assert on.alerts.newest == AT_ONCE + 1
    assert [on.heard(number) for number in range(1, AT_ONCE + 2)] == ["Number 0.", "Number 1.", "Number 2.", SEVERAL]
    on.now = SPOKEN_WITHIN + 1
    on.centre.add(CRITICAL, "Downloads", "Later.")
    assert on.heard() == "Later."


def test_off_forgets_what_waits(on):
    on.centre.download_ready(1)
    on.alerts.turn(False)
    on.alerts.turn(True)
    assert on.alerts.sound(1, 0) == b""


def test_missing_files_and_a_full_disk(room, monkeypatch):
    room.voice.missing = "missing"
    assert room.alerts.turn(True) == (False, NOT_THERE) and not room.alerts.on
    room.voice.missing = ""

    def full(*_: object) -> None:
        raise OSError(28, "disk full")
    monkeypatch.setattr("shared.storage.voice.write_safely", full)
    assert room.alerts.turn(True) == (False, NOT_SAVED) and not room.alerts.on


def test_an_unusable_setting_means_off(make, tmp_path):
    (tmp_path / "alerts.json").write_text("{damaged", encoding="utf-8")
    room = make()
    assert not room.usable and not room.alerts.on and (tmp_path / "alerts.unusable-1.json").exists()


def test_after_the_end_nothing_is_said(on):
    on.centre.download_ready(1)
    on.alerts.close()
    on.centre.add(CRITICAL, "Downloads", "Late.")
    assert on.alerts.newest == 1 and on.heard() == ""


def test_nothing_is_logged(on, caplog):
    caplog.set_level("DEBUG")
    on.centre.add(CRITICAL, "Downloads", "Zebrafinch.")
    assert on.heard() == "Zebrafinch." and "zebrafinch" not in caplog.text.lower()
