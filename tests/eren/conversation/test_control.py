"""Web M5-C: stop, dividing a message into steps, help, hints and what is not possible."""

from __future__ import annotations

import pytest

from eren.conversation.control import MOST_PARTS, divide, help_wanted, hint, impossible, is_stop
from eren.core.web_steps import judge


def steps(text: str) -> tuple[tuple[str, ...], str]:
    return divide(text, lambda step: judge(step) in ("yes", "last"))


@pytest.mark.parametrize("text", ["stop", "EREN, stop.", "Stop!", "cancel", "stop it now please", "abort", "cancel shutdown",
                                  "stop typing", "stop the search", "stop everything", "please stop"])
def test_stop(text):
    assert is_stop(text)


@pytest.mark.parametrize("text", ["stop the music", "stop kyron", "don't stop", "stop talking so much", "how do I stop a program",
                                  "the bus stop", "type stop in notepad", "cancel my order", "yes", ""])
def test_no_stop(text):
    assert not is_stop(text)


@pytest.mark.parametrize("text, wanted", [
    ("Open Notepad and type KYRON is running", ("Open Notepad", "type KYRON is running in Notepad")),
    ("EREN, open notepad, type bread and butter", ("open notepad", "type bread and butter in Notepad")),
    ("open brave, then mute and show recent files", ("open brave", "mute", "show recent files")),
    ('open notepad and type "hello" and mute', ("open notepad", 'type "hello" in Notepad', "mute")),
    ('open notepad and type "stop, then mute"', ("open notepad", 'type "stop, then mute" in Notepad')),
    ("open brave and search for blender tutorials", ("open brave", "search google for blender tutorials")),
    ("open notepad and brave", ("open notepad", "open brave")), ("open youtube and mute", ("open youtube", "mute")),
    ("open notepad and scroll down", ("open notepad", "scroll down in Notepad")),
    ("minimise brave and open notepad", ("minimise brave", "open notepad")),
    ("show my windows and then minimise 1", ("show my windows", "minimise 1")),
    ("mute and shut down my pc", ("mute", "shut down my pc")),
    ("set volume to 40, open 2; type done in notepad", ("set volume to 40", "open 2", "type done in notepad"))])
def test_dividing(text, wanted):
    assert steps(text) == (wanted, "")


@pytest.mark.parametrize("text", ["type a and b in notepad", "type one, two, then three in Notepad", "search google for cats and dogs",
                                  "write 'a and b' in notepad", "mute", "open notepad"])
def test_one_step_stays_one(text):
    assert steps(text) == ((text,), "")


@pytest.mark.parametrize("text, before, unknown", [
    ("open notepad and delete budget.pdf", ("open notepad",), "delete budget.pdf"),
    ("mute, fly to the moon and open notepad", ("mute",), "fly to the moon"), ("I like cats and dogs", (), "I like cats"),
    ("and", (), "and"), ("mute and", (), "mute and")])
def test_the_part_that_is_not_understood(text, before, unknown):
    assert steps(text) == (before, unknown)


def test_a_very_long_sentence_is_not_divided():
    text = " and ".join(["mute"] * (MOST_PARTS + 1))
    assert steps(text) == ((), text)


@pytest.mark.parametrize("text", ["What can you do?", "help", "show me your commands", "what commands do you know", "How can you help me?"])
def test_help(text):
    assert help_wanted(text) and not help_wanted(text + " with python")


@pytest.mark.parametrize("text, command", [("Turn it up", "increase volume"), ("it's too loud", "decrease volume"),
                                           ("my files", "show recent files"), ("what's open?", "show my windows"),
                                           ("close it", "close this window"), ("Open budget", "find budget"),
                                           ("open holiday photos 2026", "find holiday photos 2026")])
def test_hints_are_commands(text, command):
    assert hint(text) == command and judge(command) == "yes" and not impossible(text)


@pytest.mark.parametrize("text", ["open the door", "open up", "open it again", "open a new file", "open source", "tell me a story", "how loud is a whale",
                                  "turn it into a poem", "close to you"])
def test_no_hint(text):
    assert hint(text) is None


@pytest.mark.parametrize("text", ["delete 2", "delete budget.pdf", "rename budget.pdf to plan.pdf", "copy the file to E",
                                  "remind me at 5 to eat", "set a timer", "take a screenshot", "send an email to my boss", "save the note"])
def test_what_does_not_exist(text):
    assert impossible(text)


@pytest.mark.parametrize("text", ["copy that", "move on", "rename a variable in python", "delete a row in sql", "save me", "send help",
                                  "remind yourself", "write a poem", "delete the file in python"])
def test_other_sentences_are_left_to_the_conversation(text):
    assert impossible(text) is None
