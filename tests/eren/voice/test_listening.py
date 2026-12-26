"""Web VO1: from a recording to a text, over a stand-in for the speech program."""

from __future__ import annotations

import threading

import pytest

from eren.voice import listening as voice
from eren.voice.listening import AGAIN, BUSY, CHANGED, NOT_THERE, NOTHING, TOO_LONG, Heard
from eren.voice.words import with_digits
from integrations.speech.whisper import SpeechError
from tests.eren.ai.fake_ollama_server import wait_for
from tests.eren.voice.fake_speech import SILENT, SPOKEN, listening


@pytest.fixture
def made():
    one, fake = listening()
    yield one, fake
    one.close()


def test_the_program_starts_with_the_first_recording_and_stays(made):
    one, fake = made
    assert fake.starts == 0 and one.problem() == ""
    assert one.hear(SPOKEN) == one.hear(SPOKEN) == Heard("Mute.") and fake.starts == 1


@pytest.mark.parametrize("sound", [b"", SILENT, SPOKEN[:8000], b"\0" * 32000, b"\1"],
                         ids=["nothing", "quiet", "short", "zeros", "half"])
def test_silence_and_a_short_press_reach_no_program(made, sound):
    one, fake = made
    assert one.hear(sound) == Heard(problem=NOTHING) and fake.starts == 0


def test_a_word_between_much_silence_counts(made):
    one, _ = made
    assert one.hear(SILENT * 3 + SPOKEN[:12000] + SILENT * 3).text == "Mute."


def test_at_most_ten_seconds(made):
    one, fake = made
    assert one.hear(SPOKEN * 10).text and one.hear(SPOKEN * 11) == Heard(problem=TOO_LONG) and len(fake.heard) == 1


@pytest.mark.parametrize("said, text", [(" Open\n notepad. ", "Open notepad."), ("[BLANK_AUDIO]", ""), (" (music) ", ""), ("*clicks* Mute.", "Mute."),
                                        ("...", ""), ("Open two.", "Open 2."), ("set the volume to 40,", "set the volume to 40"),
                                        ("Set volume to forty -", "Set volume to 40"), ("Mute;", "Mute"), ("Open Brave, then mute.", "Open Brave, then mute."),
                                        ("What is the volume?", "What is the volume?"), ("a" * 900, "a" * 500)])
def test_what_the_program_says_becomes_a_clean_text(made, said, text):
    one, fake = made
    fake.says = [said]
    assert one.hear(SPOKEN) == (Heard(text) if text else Heard(problem=NOTHING))


def test_a_failure_leads_to_one_new_start(made):
    one, fake = made
    fake.says = [SpeechError("broken"), "Mute."]
    assert one.hear(SPOKEN).text == "Mute." and fake.starts == 2
    fake.says = [SpeechError("broken"), SpeechError("broken"), "Mute."]
    assert one.hear(SPOKEN) == Heard(problem=AGAIN) and fake.starts == 3 and one.hear(SPOKEN).text == "Mute."


def test_missing_and_changed_files_are_told(made):
    one, fake = made
    fake.missing = "missing"
    assert one.problem() == NOT_THERE
    fake.missing, fake.start_fails = "", "changed"
    assert one.hear(SPOKEN) == Heard(problem=CHANGED) and one.problem() == CHANGED and fake.starts == 0


def test_only_one_recording_at_a_time_and_a_game_does_not_break_it(made):
    one, fake = made
    fake.gate, results = threading.Event(), []
    thread = threading.Thread(target=lambda: results.append(one.hear(SPOKEN)))
    thread.start()
    assert wait_for(lambda: fake.heard)
    assert one.hear(SPOKEN) == Heard(problem=BUSY)
    one.rest()
    assert fake.running
    fake.gate.set()
    thread.join(5)
    assert results == [Heard("Mute.")]
    one.rest()
    assert not fake.running


@pytest.mark.parametrize("gaming, name", [(False, "IDLE_SECONDS"), (True, "IDLE_IN_A_GAME")])
def test_it_ends_after_a_while_without_use(monkeypatch, gaming, name):
    monkeypatch.setattr(voice, "IDLE_SECONDS", 60.0)
    monkeypatch.setattr(voice, "IDLE_IN_A_GAME", 60.0)
    monkeypatch.setattr(voice, name, 0.1)
    one, fake = listening(gaming=lambda: gaming)
    one.hear(SPOKEN)
    assert wait_for(lambda: not fake.running) and one.hear(SPOKEN).text and fake.starts == 2
    one.close()


def test_the_end_of_kyron_ends_a_recording_and_leaves_nothing(made):
    one, fake = made
    fake.gate, results = threading.Event(), []
    thread = threading.Thread(target=lambda: results.append(one.hear(SPOKEN)))
    thread.start()
    assert wait_for(lambda: fake.heard)
    one.close()
    thread.join(5)
    assert results == [Heard(problem=AGAIN)] and not fake.running and fake.starts == 1
    assert "eren-voice-rest" not in [each.name for each in threading.enumerate()]


def test_nothing_that_was_said_is_logged(made, caplog):
    caplog.set_level("DEBUG")
    one, fake = made
    fake.says = ["My pet is a zebrafinch.", SpeechError("broken"), "zebrafinch"]
    one.hear(SPOKEN)
    one.hear(SPOKEN)
    assert "Voice: understood" in caplog.text and "zebrafinch" not in caplog.text


@pytest.mark.parametrize("said, text", [
    ("Open two.", "Open 2."), ("set volume to forty", "set volume to 40"), ("Set volume to forty-five.", "Set volume to 45."),
    ("Set volume to one hundred.", "Set volume to 100."), ("Open Notepad and set volume to forty.", "Open Notepad and set volume to 40."),
    ("Remove one from my games.", "Remove 1 from my games."),
    ("Type two in Notepad.", "Type two in Notepad."), ("Tell me one story.", "Tell me one story."), ("I have two cats.", "I have two cats.")])
def test_number_words_become_digits_only_for_a_command(said, text):
    assert with_digits(said) == text
