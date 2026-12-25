"""Web M5-B2: which messages are requests to type into Notepad or to scroll it."""

from __future__ import annotations

import pytest

from eren.conversation.typing import TypingWish, understand


@pytest.mark.parametrize("text, words", [
    ("Type hello world in Notepad", "hello world"), ("type hello in notepad.", "hello"), ("EREN, please type Hi! into my Notepad", "Hi!"),
    ("type  two  spaces in notepad", " two  spaces"), ("type one\n\n  two in Notepad", "one\n\n  two"),
    ("Write 'hello' in Notepad", "hello"), ('write "it\'s 5 o\'clock" into a new notepad tab', "it's 5 o'clock"),
    ('type "  kept  " in notepad', "  kept  "), ('in notepad type "x y"', "x y"), ("write \u201chello\u201d in Notepad", "hello"),
    ('type "a" and "b" in notepad', 'a" and "b'), ("type open brave in notepad", "open brave"),
    ("type hello in brave in notepad", "hello in brave"), ("type my password is weak in notepad", "my password is weak")])
def test_exactly_the_words(text, words):
    assert understand(text) == TypingWish("type", words)


@pytest.mark.parametrize("text, pages", [("Scroll down in Notepad", 1), ("scroll up in notepad please", -1),
                                         ("scroll down a page in my notepad", 1), ("in notepad, scroll up", -1)])
def test_scrolling(text, pages):
    assert understand(text) == TypingWish("scroll", pages=pages)


@pytest.mark.parametrize("text, what", [
    ("write a poem in Notepad", "quotes"), ("put my address into notepad", "quotes"), ("in notepad write a letter", "quotes"),
    ("type hello in Brave", "elsewhere"), ("type hello in word", "elsewhere"), ("scroll down in brave", "elsewhere"),
    ("scroll down", "where"), ("type 'hello'", "where"), ("type my password", "secret"), ("Type my password in Notepad", "secret"),
    ("type 'my PIN' in notepad", "secret"), ("enter the passcode here", "secret"), ("type my bank password in brave", "secret"),
    ("press enter", "control"), ("press ctrl+s", "control"), ("press the delete key in notepad", "control"),
    ("click save", "control"), ("double click the icon", "control"), ("open the file menu", "control"),
    ("open the file menu in notepad", "control")])
def test_what_is_understood_but_not_possible(text, what):
    assert understand(text) == TypingWish(what)


@pytest.mark.parametrize("text", [
    "write a poem", "write a letter to my boss", "type 2 diabetes", "what type of file is this", "how do I type in notepad?",
    "enter the dungeon", "press release for my game", "what is a click rate", "clickbait examples", "how do I press enter?",
    "should I click save?", "open notepad", "open budget.pdf", "show recent files", "scroll", "type error in python",
    "type hello in the chat", "maximise notepad", "louder", ""])
def test_other_messages_are_left_alone(text):
    assert understand(text) is None
