"""Web V3: which sentences mean that EREN shall write, change, start or bring back a program."""

from __future__ import annotations

import pytest

from eren.conversation.programs import ProgramWish, more_about_it, perhaps_a_change, understand
from eren.core.web_steps import judge


@pytest.mark.parametrize("text", [
    "Make a calculator with a window and buttons.", "EREN, write a program that shows a random joke", "create a simple to-do list app", "Make a snake game with a window. I steer with the arrow keys.",
    "can you write me a small python program that renames photos", "write code for a calculator", "i need a tool that sorts my files by kind", "build me a quiz about planets",
    "Roll two dice 1000 times: write a program for it that shows how often every sum came."])
def test_a_wish_for_a_program(text):
    wish = understand(text)
    assert wish is not None and wish.what == "new" and wish.text in text and judge(text) == ""


@pytest.mark.parametrize("text", [
    "write a poem about a game", "make a video", "write a python function that adds two numbers", "explain this program", "make a folder", "write a script for my video about snakes",
    "create a website with a quiz", "make it shorter", "give me ideas for a game", "what is a good game", "open the calculator", "make a list of games", "write a game review of a samurai game",
    "write a story about a clock", "give me a good app for editing", "run it", "run the program", "undo that", "switch back", "", "```python\nprint(1)\n```", "make a game " + "x" * 2000])
def test_what_is_none(text):
    assert understand(text) is None


@pytest.mark.parametrize("text, wish", [
    ("change it: make the text bigger", ProgramWish("change", "make the text bigger")), ("change the game so that the snake is slower", ProgramWish("change", "the snake is slower")),
    ("in the game the food is never reached", ProgramWish("change", "the food is never reached")), ("fix it", ProgramWish("fix")), ("please fix the error in the program", ProgramWish("fix")),
    ("go back", ProgramWish("back")), ("undo the last change", ProgramWish("back")), ("the old version was better", ProgramWish("back")),
    ("show my programs", ProgramWish("list")), ("what programs have you written?", ProgramWish("list")), ("start the program snake", ProgramWish("start", "snake"))])
def test_what_can_be_said_about_a_program(text, wish):
    assert understand(text) == wish


@pytest.mark.parametrize("text, about", [
    ("the snake never gets the food", True), ("it does not start", True), ("make the buttons red", True), ("add a pause button", True), ("when i press the button nothing happens", True),
    ("i love music", False), ("thanks", False), ("it is raining today", False), ("why is the button red?", False), ("good night", False)])
def test_what_could_be_a_complaint(text, about):
    assert perhaps_a_change(text) is about


@pytest.mark.parametrize("text, more", [("yes but with four colours", "four colours"), ("no, make it blue", "make it blue"), ("yes please", ""), ("ok go ahead please", ""), ("yes", ""), ("mute", "")])
def test_what_is_added_to_a_plan(text, more):
    assert more_about_it(text) == more
