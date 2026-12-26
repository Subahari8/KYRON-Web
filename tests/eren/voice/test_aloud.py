"""Web VO2: what is said aloud, and what never is."""

from __future__ import annotations

import pytest

from eren.conversation.control import HELP
from eren.core import web_downloads, web_files, web_windows
from eren.core.contracts import ErenResult, ResultStatus
from eren.voice.aloud import CODE, DONE, LIST, LONGEST, NOT_DONE, QUESTION, REST, aloud


def say(kind: str, text: str, reason: str = "x", status: ResultStatus = ResultStatus.COMPLETED) -> tuple[str, ...]:
    return aloud(ErenResult(1, status, kind, text, reason))


def test_a_short_answer_is_said_without_the_device():
    assert say("sound", "Volume is 40%. The system is not muted. Device: Speakers (Invented).") == ("Volume is 40%.", "The system is not muted.")
    assert say("app", "Notepad is open.") == ("Notepad is open.",)


@pytest.mark.parametrize("kind", ["file", "window", "downloads", "steps", "power"])
@pytest.mark.parametrize("text", ["zebrafinch.pdf is open in Word now.", "Zebrafinch - Brave is minimised now.", "Found: 2\n1. zebrafinch.pdf\n2. b.txt",
                                  "zebrafinch\nzebrafinch", "All right, nothing was done. zebrafinch", "Step 1: zebrafinch is open.\nStep 2: Mute."])
@pytest.mark.parametrize("reason, status", [("completed", ResultStatus.COMPLETED), ("question: open", ResultStatus.COMPLETED), ("no", ResultStatus.UNSUPPORTED)])
def test_a_name_is_never_said(kind, text, reason, status):
    said = say(kind, text, reason, status)
    assert said in ((QUESTION,), (LIST,), (DONE,), (NOT_DONE,))


@pytest.mark.parametrize("reason", ["game", "games", "add game", "remove game", "question: game"])
def test_the_name_of_a_game_is_never_said(reason):
    assert "zebrafinch" not in " ".join(say("mode", "Yes, a game is running: zebrafinch.", reason)).lower()


@pytest.mark.parametrize("kind, text", [("file", web_files.NONE_FOUND), ("window", web_windows.DECLINED), ("downloads", web_downloads.ON),
                                        ("downloads", web_downloads.DECLINED)])
def test_erens_own_fixed_sentences_are_said(kind, text):
    said = " ".join(say(kind, text))
    assert said == text.replace("E:\\Downloads", "your downloads folder")


def test_every_measurement_is_said_but_a_list_is_not():
    assert say("mode", "Processor: 5% busy.\nMemory: 8 of 16 GB used, 8 GB free.") == ("Processor: 5% busy.", "Memory: 8 of 16 GB used, 8 GB free.")
    assert say("control", HELP) == ("I understand fixed commands.", LIST)
    assert say("notifications", "Unread: 1 warning.\n2026-01-01 WARNING: Invented.") == ("Unread: 1 warning.", LIST)


@pytest.mark.parametrize("reason", ["stop", "nothing to stop", "hush"])
def test_whoever_says_stop_gets_silence(reason):
    assert say("control", "I stopped what I was doing.", reason) == ()


def test_three_sentences_of_the_ai_model():
    assert say("chat", "One. Two! Three?") == ("One.", "Two!", "Three?")
    assert say("chat", "One. Two! Three? Four.") == ("One.", "Two!", "Three?", REST)
    assert say("chat", "Version 3.5 costs 2.50 dollars.") == ("Version 3.5 costs 2.50 dollars.",)


def test_marks_code_and_addresses_of_the_ai_model():
    said = say("chat", "## Title\n**Bold** and `code`, see [this](https://a.example/x) or https://b.example/y now.\n```python\nsecret = 1\n```")
    assert said == ("Title", "Bold and code , see this or an address now.", CODE)
    assert say("chat", "```\nonly = 1") == (CODE,) and say("chat", "It is in C:\\Invented\\zebrafinch.txt now.") == ("It is in a folder now.",)
    assert say("chat", "- One\n- Two\n3. Three\n- Four") == ("One", "Two", "Three", REST)


def test_a_very_long_sentence_is_divided_and_nothing_is_lost():
    text = " ".join(f"word{number}," if number % 9 == 0 else f"word{number}" for number in range(200)) + "."
    said = say("chat", text)
    assert " ".join(said) == text and max(map(len, said)) <= LONGEST and min(map(len, said[:-1])) > 50
    assert "".join(say("chat", "a" * 700)) == "a" * 700


@pytest.mark.parametrize("text", ["", "  \n ", "...", "***"])
def test_nothing_to_say(text):
    assert say("chat", text) == ()
