"""Web VO2: what is said aloud: what is necessary of an answer (Owner decision VO-26)."""

from __future__ import annotations

import pytest

from eren.conversation.control import HELP
from eren.core.contracts import ErenResult, ResultStatus
from eren.voice.aloud import CODE, LONGEST, MOST_SENTENCES, aloud


def say(kind: str, text: str, reason: str = "x", status: ResultStatus = ResultStatus.COMPLETED) -> tuple[str, ...]:
    return aloud(ErenResult(1, status, kind, text, reason))


FILES = """Changed last:
1. Self Content Ref 1.mp4 (E workspace\\References\\Self content\\Videos, 2026-12-26 17:40, 4.7 MB)
2. Self Content 3.mp4 (E workspace\\References\\Self content\\Videos, 2026-12-26 17:40, 4.3 MB)
3. 360_F_1873520773_r6Os7DODSQvAIz1H88rrKDVbeYJaGqIW.jpg (E workspace\\Images, 2026-12-26 09:27, 48.6 KB)
4. beautiful-nature-mountain.jpg (E workspace\\Images, 2026-12-26 09:27, 44.3 KB)
5. Gameplay Ref 1.mp4 (E workspace\\References\\Gameplay\\Videos, 2026-12-26 17:40, 3.2 MB)
Say for example "open 1" or "open the folder of 1"."""


def test_the_owners_two_examples():
    assert say("file", FILES) == ("Changed last: Self Content Ref 1, Self Content 3, beautiful nature mountain and 2 more.",)
    assert say("steps", "Step 1: Notepad is in front now.\nStep 2: Calculator is open.\nStep 3: Volume is 100%. The system is not muted. Device: Speakers (Realtek(R) Audio).") == (
        "Notepad is in front now.", "Calculator is open.", "Volume is 100%.")


def test_a_question_is_always_read():
    assert say("steps", "Step 1: Notepad is open.\nStep 2: Calculator is OFF for me. Shall I turn it ON and open it?\n(After that: 1 more step.)", "question: enable") == (
        "Notepad is open.", "Calculator is OFF for me.", "Shall I turn it ON and open it?")
    assert say("file", "x. " * 20 + "Which one?")[-1] == "Which one?"
    assert say("window", "Which one do you mean?\n1. Brave: Mail (minimised)\n2. Brave: News") == ("Which one do you mean?", "Brave: Mail, Brave: News.")


def test_a_list_without_numbers():
    assert say("downloads", "I would move them into your E workspace:\na.png - Images\nb.pdf - Documents\nc.mp4 - Videos\nd.zip - Other\nShall I move 4 files?") == (
        "I would move them into your E workspace: a.png Images, b.pdf Documents, c.mp4 Videos and 1 more.", "Shall I move 4 files?")


def test_what_matters_is_not_left_out():
    assert say("sound", "Volume is 40%. The system is muted, so you hear nothing. Device: A.") == ("Volume is 40%.", "The system is muted, so you hear nothing.")
    assert "Say \"go on\" to try again from step 2" in " ".join(say("steps", 'Step 1: It failed.\n1 later step was not started. Say "go on" to try again from step 2, or "skip it" to go on without it.'))
    assert say("mode", "Processor: 5% busy.\nMemory: 8 of 16 GB used, 8 GB free.") == ("Processor: 5% busy.", "Memory: 8 of 16 GB used, 8 GB free.")
    assert say("sound", "The system is not muted.") == ("The system is not muted.",)  # it was all that was asked


def test_a_card_is_read_without_its_numbers():
    said = say("card", 'I know a similar problem: No captions\nWhat helped: transcribe first\nVerified. Worked 2 of 3 times. Tell me "that worked" or "that did not help".')
    assert said == ("I know a similar problem: No captions", "What helped: transcribe first")


def test_names_that_only_a_computer_makes_are_counted():
    assert say("file", "Found:\n1. 20261226_174011_00001.png\n2. IMG_20261226_1740.jpg") == ("Found: 2 entries.",)


def test_the_help_is_not_read_to_its_end():
    said = say("control", HELP)
    assert said[0] == "I understand fixed commands." and len(said) <= MOST_SENTENCES + 1


@pytest.mark.parametrize("reason", ["stop", "nothing to stop", "hush"])
def test_whoever_says_stop_gets_silence(reason):
    assert say("control", "I stopped what I was doing.", reason) == ()


def test_five_sentences_of_the_ai_model():
    text = " ".join(f"This is sentence {number}." for number in range(5))
    assert " ".join(say("chat", text)) == text == " ".join(say("chat", text + " One more. And why?"))
    assert say("chat", "Version 3.5 costs 2.50 dollars.") == ("Version 3.5 costs 2.50 dollars.",)


def test_marks_code_and_addresses_are_not_read():
    said = say("chat", "## Title\n**Bold** and `code`, see [this](https://a.example/x) or https://b.example/y now.\n```python\nsecret = 1\n```\nThat is all.")
    assert said == ("Title", "Bold and code , see this or an address now.", "That is all.", CODE)
    assert say("chat", "```\nonly = 1") == (CODE,) and say("chat", "Look:\n    a = 1\n    b = 2\nDone.") == ("Look:", "Done.", CODE)
    assert say("chat", "It is in C:\\Invented\\zebrafinch.txt now.") == ("It is in a folder now.",)
    assert say("chat", "1. One\n    - inside\n    2. two") == ("One", "inside", "two")  # indented, but no code


def test_a_very_long_sentence_is_divided_and_nothing_is_lost():
    text = " ".join(f"word{number}," if number % 9 == 0 else f"word{number}" for number in range(200)) + "."
    said = say("chat", text)
    assert " ".join(said) == text and max(map(len, said)) <= LONGEST and min(map(len, said[:-1])) > 50
    assert "".join(say("chat", "a" * 700)) == "a" * 700


@pytest.mark.parametrize("text", ["", "  \n ", "...", "***"])
def test_nothing_to_say(text):
    assert say("chat", text) == ()
