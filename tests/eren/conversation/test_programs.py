"""Web V3: which sentences mean that EREN shall write, change, start or bring back a program."""

from __future__ import annotations

import pytest

from eren.conversation.programs import ProgramWish, about_existing, more_about_it, named_things, perhaps_a_change, understand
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


NAMES = ("snake game", "snake game 2", "photo list", "calculator")


@pytest.mark.parametrize("text, name", [
    ("make a New Game button in snake game", "snake game"), ("add new game button in Snake Game", "snake game"), ("in snake game 2 add a new game button", "snake game 2"), ("the snake game is too fast", "snake game"),
    ("i need a new game button for the snake game", "snake game"), ("open snake game and add new game button", "snake game"), ("change the snake game: add a button", "snake game"),
    ("create a pause button for the calculator", "calculator"), ("create new game button for this game", ""), ("can you add a new game button to the game", ""), ("add a restart button to main.py", ""),
    ("the game needs a new game button", ""), ("update main.py with a new game button", ""), ("add a button in this file", ""), ("this file needs a title", "")])
def test_a_program_that_is_there_already_is_changed_and_no_new_one_is_made(text, name):
    assert about_existing(text, NAMES) == (name, text) and judge(text) == ""


@pytest.mark.parametrize("text", ["make a snake game", "make a new snake game with two players", "make another snake game", "make a calculator with a clear button", "make a game that has a pause button", "make a new game"])
def test_a_new_one_stays_a_new_one(text):
    assert about_existing(text, NAMES) is None and understand(text).what == "new"


@pytest.mark.parametrize("text", ["open the calculator", "start the program snake game", "how do i play the snake game", "what is in this file", "make a video about the snake game", "write a poem about this game",
                                  "show my files", "i love this game", "mute", "delete the snake game", "is the snake game good?", "open the app", "open snake game folder", ""])
def test_what_changes_nothing(text):
    assert about_existing(text, NAMES) is None


@pytest.mark.parametrize("text", ["add new game button", "make a new game button", "create a new game button", "i want a restart button"])
def test_a_part_alone_is_no_program_but_must_be_asked(text):
    assert understand(text) is None and about_existing(text, NAMES) is None and perhaps_a_change(text)


@pytest.mark.parametrize("text, wish", [
    ("delete this file", ProgramWish("delete this", "file")), ("delete the open tab", ProgramWish("delete this", "tab")), ("please delete it", ProgramWish("delete this", "")), ("delete this game", ProgramWish("delete this", "game")),
    ("delete snake game 2", ProgramWish("delete", "snake game 2")), ("delete the program snake game 2", ProgramWish("delete", "snake game 2")), ("remove words.py from this project", ProgramWish("delete", "words.py")),
    ("delete a.py, b.py and c.py", ProgramWish("delete", "a.py, b.py and c.py")), ("bring back snake game 2", ProgramWish("restore", "snake game 2")), ("bring back the old version", ProgramWish("back")),
    ("which files are open?", ProgramWish("which")), ("what is open in develop", ProgramWish("which")), ("show me the files of this project", ProgramWish("which")), ("which file is open", ProgramWish("which"))])
def test_files_and_programs_can_be_named(text, wish):
    assert understand(text) == wish


def test_single_names():
    assert named_things('a.py, "b c.py" and the d.py') == ("a.py", "b c.py", "d.py")
