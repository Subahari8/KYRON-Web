"""Web IX-4 and IX-7: back, cancel and confirm, and the name in a sentence that nobody understood. Invented names, and the Owner's three sentences of 2026-12-28."""

from __future__ import annotations

import pytest

from eren.conversation.choices import choice_word, loses_the_name, own_words


@pytest.mark.parametrize("text, word", [("BACK", "back"), ("go back", "back"), ("Cancel.", "cancel"), ("CONFIRM", "confirm"), ("EREN, confirm", "confirm"),
                                        ("back to work", ""), ("cancel my recording", ""), ("yes", ""), ("", "")])
def test_the_three_words(text, word):
    assert choice_word(text) == word


@pytest.mark.parametrize("text, about, name", [
    ("New record plan Test 1", {"record", "plan"}, "Test 1"), ("record new video title New test 1", {"record"}, "New test 1"), ("Record snake game  2", {"record"}, "snake game 2"),
    ("lets plan a recording", {"record", "plan"}, ""), ("please edit the video called My Trip", {"edit"}, "My Trip"), ("new project Zebrafinch", {"project"}, "Zebrafinch"),
    ("record", {"record"}, ""), ("record my screen", {"record"}, ""), ("EREN, record a video for Wombat film.", {"record"}, "Wombat film"), ("code named plan b", {"code"}, "plan b")])
def test_a_name_arrives_as_it_was_written(text, about, name):
    own = own_words(text)
    assert (own.about, own.name) == (about, name)


@pytest.mark.parametrize("text", ["what is a black hole", "music is too loud", "hello", "recorder music is nice", "should I record it?", "record " + "word " * 9, "record " + "x" * 80, "", "snake game 2"])
def test_other_sentences_have_no_name(text):
    assert own_words(text).name == ""


def test_what_a_command_would_forget():
    assert loses_the_name("record snake game 2", "start recording") and loses_the_name("record new video title new test 1", "start recording")
    assert not loses_the_name("record snake game 2", "record for snake game 2") and not loses_the_name("music is too loud", "decrease volume") and not loses_the_name("record my screen", "start recording")
