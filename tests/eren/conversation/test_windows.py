"""Web M5-B1: which sentences are requests about open windows."""

from __future__ import annotations

import pytest

from eren.conversation import apps
from eren.conversation.windows import Target, WindowWish, number_in, understand


@pytest.mark.parametrize("text", [
    "EREN, show my open windows.", "open windows", "list all windows", "what windows are open", "which windows do I have open",
    "show me all my open windows please"])
def test_all_windows_are_listed(text):
    assert understand(text) == WindowWish("list", says_window=True)


@pytest.mark.parametrize("text", ["Open windows in Brave", "show my Brave windows", "what windows are open in brave",
                                  "list the windows of Brave"])
def test_the_windows_of_one_application_are_listed_and_nothing_is_opened(text):
    wish = understand(text)
    assert (wish.what, wish.text.lower()) == ("list", "brave") and apps.understand(text) is None


@pytest.mark.parametrize("text, what", [
    ("Minimise this window.", "minimise"), ("maximize the current window", "maximise"), ("restore this window", "restore"),
    ("close the window I was using", "close"), ("go back to my previous window", "switch"), ("switch back", "switch"),
    ("switch to the last window", "switch"), ("EREN, what window am I using?", "active"), ("which window is active", "active")])
def test_the_window_before_kyron(text, what):
    wish = understand(text)
    assert (wish.what, wish.target) == (what, Target.THIS)


@pytest.mark.parametrize("text, what, name", [
    ("Minimise Notepad.", "minimise", "Notepad"), ("minimize the calculator window", "minimise", "calculator"),
    ("Maximise Brave", "maximise", "Brave"), ("Restore Notepad", "restore", "Notepad"), ("close Claude", "close", "Claude"),
    ("Switch to Notepad.", "switch", "Notepad"), ("Bring Brave to the front.", "switch", "Brave"),
    ("could you please close the VLC window for me", "close", "VLC"), ("switch to obs", "switch", "obs")])
def test_a_named_window(text, what, name):
    wish = understand(text)
    assert (wish.what, wish.target, wish.text) == (what, Target.NAMED, name)


@pytest.mark.parametrize("text, number", [
    ("2", 2), ("number 3", 3), ("the second one", 2), ("window 12", 12), ("The first.", 1), ("0", 0), ("100", 0), ("two", 0),
    ("2 windows", 0), ("", 0)])
def test_numbers(text, number):
    assert number_in(text) == number


def test_a_number_of_the_last_list_and_too_much_at_once():
    assert understand("close number 2") == WindowWish("close", Target.NUMBER, number=2)
    assert understand("close all windows").target is Target.ALL is understand("minimise everything").target
    assert understand("close notepad and brave").target is Target.SEVERAL


@pytest.mark.parametrize("text", [
    "don't close notepad", "how do I close a window", "why is my window minimised", "open windows settings", "open notepad",
    "show windows updates", "windows", "close", "go back", "switch to gameplay scene", "I closed the window",
    "what is a window function in sql", "tell me about windows 11", "type hello in notepad", "click save", "scroll down",
    "press enter", "shut down windows", "restart"])
def test_other_sentences_are_left_alone(text):
    assert understand(text) is None
