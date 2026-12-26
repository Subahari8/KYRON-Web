"""Web E1: the sentences about what EREN has learned."""

from __future__ import annotations

import pytest

from eren.conversation.experience import ExperienceWish, divisions, plain, sounds_like_a_command, understand


@pytest.mark.parametrize("text", [
    'when I say "work time", open brave and open notepad', "When I say 'work time' open brave and open notepad", "Eren, whenever I say \u201cwork time\u201d then open brave and open notepad",
    'from now on when i say "work time": please open brave and open notepad', 'Remember this: when I say "work time", you should open brave and open notepad',
    "if I say \u2018work time\u2019, do this: open brave and open notepad", 'every time I say "work time" do open brave and open notepad'])
def test_a_marked_sentence_is_taken_exactly(text):
    assert understand(text) == ExperienceWish("teach", "work time", "open brave and open notepad")


def test_a_sentence_with_an_apostrophe():
    assert understand("when I say 'let's go', open brave") == ExperienceWish("teach", "let's go", "open brave")


def test_without_marks_every_division_is_possible():
    wish = understand("When I say work time, open brave")
    assert (wish.what, wish.said, wish.rest) == ("teach", "", "work time, open brave")
    assert divisions("work time, then open brave") == (("work", "time, then open brave"), ("work time,", "open brave"), ("work time, then", "open brave"),
                                                       ("work time, then open", "brave"))


@pytest.mark.parametrize("text, what, said", [
    ("what have you learned?", "list", ""), ("What did you learn so far", "list", ""), ("show your experience", "list", ""), ("show me eren's experience", "list", ""),
    ("open flashcards", "list", ""), ("show what you learned", "list", ""), ("what do you know about OBS?", "about", "OBS"),
    ("what have you learned about brave", "about", "brave"), ('forget the words "work time"', "forget", "work time"), ("unlearn the sentence work time", "forget", "work time")])
def test_other_requests(text, what, said):
    wish = understand(text)
    assert (wish.what, wish.said) == (what, said)


@pytest.mark.parametrize("text", [
    "what did I say", "forget my name", "forget it", "what do you remember", "tell me about your experience with people", "I say when", 'type "when I say x, open brave" in notepad',
    "what is experience", "remember that my name is Ann", "learn python with me", "the words are nice", ""])
def test_everything_else_is_not_about_it(text):
    assert understand(text) is None


@pytest.mark.parametrize("text", ["Work Time!", "  work   time ", "eren, work time please", "Hey Eren, work, time.", "please work time", "\u201cwork time\u201d"])
def test_one_sentence_in_many_forms(text):
    assert plain(text) == "work time"


@pytest.mark.parametrize("text, is_one", [
    ("get my editor ready", True), ("start streaming", True), ("Play some music!", True), ("stream time", False), ("hello", False), ("play", False),
    ("show me how to cook", False), ("start again?", False), ("write a poem", False), ("make a cake", False), ("get a very long list of all the things in it", False),
    ("set x", True), ("run " + "a" * 80, False)])
def test_what_sounds_like_a_command(text, is_one):
    assert sounds_like_a_command(text) is is_one
