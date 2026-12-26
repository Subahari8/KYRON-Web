"""Web L1: whether two texts describe the same problem. All problems are invented."""

from __future__ import annotations

import pytest

from eren.learning.matching import about, category_of, fit, important, looks_secret, programs_in, sounds_like_a_problem

PYTHON, CAPTIONS = "Python says module not found", "Caption generation in Lumen fails because there is no transcript"
OBS, QUIET, NUMPY = "OBS shows a black screen when recording a game", "The volume is too quiet in the headset", "ModuleNotFoundError: No module named numpy"
UPDATE, BLENDER, GIT = "Access denied error 0x80070005 when updating", "Blender crashes while rendering", "git push is rejected"
EXPORT, CUTS = "Video export in Lumen stops at 99 percent", "Removing pauses in Lumen cuts off spoken words"
ALL = (PYTHON, CAPTIONS, OBS, QUIET, NUMPY, UPDATE, BLENDER, GIT, EXPORT, CUTS)


@pytest.mark.parametrize("text, problem", [
    ("python cannot find the module numpy", PYTHON), ("Python can\u2019t find my module", PYTHON), ("I get a ModuleNotFoundError in my script", NUMPY), ("why do I get modulenotfounderror and ModuleNotFoundError", NUMPY),
    ("lumen can't make captions, no transcript", CAPTIONS), ("Subtitles fail in Lumen: no transcript", CAPTIONS), ("the obs recording is black in my game", OBS), ("OBS records only a black screen", OBS),
    ("blender crashed when I rendered", BLENDER), ("Blender keeps crashing during a render", BLENDER), ("windows update error 0x80070005", UPDATE), ("0x80070005", UPDATE),
    ("my git push was rejected", GIT), ("the headset volume is too quiet", QUIET), ("exporting a video in lumen is stuck", EXPORT), ("lumen cuts spoken words when it removes pauses, that is wrong", CUTS)])
def test_the_same_problem_in_other_words(text, problem):
    fits = {one: fit(one, text) for one in ALL}
    assert max(fits, key=fits.get) == problem and fits[problem] > 0


@pytest.mark.parametrize("text", [
    "find a good python tutorial", "write a poem about a black cat", "I do not like black screens", "what is a module in python", "my game does not start", "it does not work", "why is the sky not green",
    "I did not sleep well", "python is slow", "blender is not free, right?", "I can't find my keys", "no video today", "the recording has no sound", "hello", "", "that did not help",
    "premiere fails to make captions, no transcript", "davinci stops exporting my video", "lumen does not start", "tell me a story about a git", "is OBS better than Lumen?", "error", "I have a problem"])
def test_other_messages_never_show_a_card(text):
    assert [one for one in ALL if fit(one, text)] == []


def test_another_program_is_another_problem():
    assert fit("Export fails in Lumen, codec missing", "export fails in blender, codec missing") == 0 < fit("Export fails in Lumen, codec missing", "export fails, codec missing")


@pytest.mark.parametrize("text, is_one", [("the export crashed", True), ("no sound in my video", True), ("Lumen makes no captions", True), ("no thanks", False), ("no, that is fine", False), ("no idea", False), ("TypeError in line 5", True), ("what a nice day", False), ("open the door", False), ("I know nothing about it", False)])
def test_what_sounds_like_a_problem(text, is_one):
    assert sounds_like_a_problem(text) is is_one


def test_names_and_codes_count_most():
    words = important("The ModuleNotFoundError says E0425 and file_not_found")
    assert words["modulenotfounderror"] == words["e0425"] == words["file_not_found"] == 3 and words["modul"] == 1 and "the" not in words


@pytest.mark.parametrize("text, category", [
    (PYTHON, "Development"), (CAPTIONS, "Video editing"), (BLENDER, "Blender"), (QUIET, "Sound"), (GIT, "Development"), ("My PC does not start any more", "Windows"), ("A folder cannot be renamed", "Files"),
    ("The coffee is cold", "Other"), ("blender python script fails with an error", "Blender"), ("driver update fails", "Windows")])
def test_the_category(text, category):
    assert category_of(text) == category


def test_programs():
    assert programs_in("VS Code and python in Blender") == ("vscode", "python", "blender") and about("obs is black") == "OBS Studio" and about("lumen fails") == "Lumen" and about("no idea") == ""
    assert programs_in("my browser and my camera and an epic day") == ()


@pytest.mark.parametrize("text, secret", [
    ("the password is hunter2", True), ("Password: abc", True), ("my api key = 5", True), ("PIN: 1234", True), ("use Bearer abcdefgh123", True), ("AIzaSyD4k3Fj2Lq9XcV7bN1mQ8wE", True), ("-----BEGIN KEY", True),
    ("I forgot my password", False), ("error 0x80070005", False), ("C:/Users/me/Documents/Projects2/File", False), ("ModuleNotFoundErrorInTheMainProgram", False), ("the token expired", False),
    ("press the key F5", False)])
def test_what_looks_like_a_password_or_key(text, secret):
    assert looks_secret(text) is secret


def test_a_problem_with_one_important_word():
    assert fit("No sound", "there is no sound in my video") > 0 and fit("No sound", "why is there no sound?") > 0
    assert fit("No sound", "the sound of the sea in the film of my friend was not nice") == 0 == fit("No sound", "no picture")
    assert fit("It does not work", "it does not work") == 0  # nothing important is said


def test_one_word_of_several_is_not_enough():
    assert fit("Volume slider missing", "volume is wrong") == 0 == fit("Push rejected", "someone rejected my cake")


def test_every_problem_is_found_by_its_own_words():
    for problem in (*ALL, "Lumen makes no captions", "OBS has no microphone", "No picture in the preview", "The render has no colours"):
        assert fit(problem, problem) > 0, problem
