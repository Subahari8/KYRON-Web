"""Web M5-A: which sentences are requests to open an application."""

from __future__ import annotations

import pytest

from eren.conversation.apps import _NAMES, Wish, WishKind, understand
from eren.engines.apps import APPS


def test_every_name_leads_to_approved_applications_and_every_application_has_one():
    assert {app for apps in _NAMES.values() for app in apps} == set(APPS)
    assert all(understand(f"open {name}") == Wish(WishKind.OPEN, (app,)) for app, name in APPS.items())


@pytest.mark.parametrize("text, app", [
    ("Open Notepad.", "notepad"), ("Launch Brave.", "brave"), ("Open Steam", "steam"), ("Open OBS.", "obs"),
    ("EREN, open Notepad please", "notepad"), ("hey eren, could you open the calculator for me?", "calculator"),
    ("please start VLC", "vlc"), ("open up task manager", "taskmanager"), ("I want to open Visual Studio Code", "vscode"),
    ("run vs code now", "vscode"), ("bring up the file explorer", "explorer"), ("open my browser", "brave"),
    ("open windows settings", "settings"), ("open the camera app", "camera"), ("open camera app", "camera"), ("launch epic games", "epic"),
    ("open neat download manager", "ndm"), ("open open shot", "openshot"), ("OPEN   BLENDER!", "blender"),
    ("open my video editor", "openshot"), ("open the media player", "vlc")])
def test_a_named_application_is_understood(text, app):
    assert understand(text) == Wish(WishKind.OPEN, (app,))


@pytest.mark.parametrize("text, apps", [
    ("open my editor", ("notepad", "vscode", "openshot")), ("open a text editor", ("notepad", "vscode")),
    ("open the game launcher", ("steam", "epic")), ("launch my screen recorder", ("openshot", "obs"))])
def test_a_general_name_leaves_the_choice_to_the_user(text, apps):
    assert understand(text) == Wish(WishKind.OPEN, apps)


@pytest.mark.parametrize("text", [
    "start recording", "Start recording.", "EREN, start recording", "begin recording please", "record my screen",
    "prepare a recording", "start recording a tutorial", "start recording my screen", "begin recording my voice",
    "start recording the game", "start recording in openshot"])
def test_a_recording_is_prepared_in_openshot(text):
    assert understand(text) == Wish(WishKind.RECORD, ("openshot",))


@pytest.mark.parametrize("text", ["Start recording my thoughts", "start recording my expenses in a spreadsheet",
                                  "begin recording family history", "start recording minecraft", "start recording data"])
def test_what_may_be_a_recording_leads_to_a_question(text):
    assert understand(text) == Wish(WishKind.PERHAPS_RECORD, ("openshot",))


@pytest.mark.parametrize("text", [
    "Run my Python program", "run my program", "run this program", "start writing a program", "start a new python application",
    "open a new python application", "run the unit tests", "start debugging my application", "run my script again",
    "start recording errors in python", "open a json file", "launch a flask application", "run the build program",
    "start a fitness program", "open source software", "open source", "open questions", "open relationship advice",
    "launch angle", "open files", "open report.pdf", "run epic", "start neat", "start the launcher", "open the app"])
def test_programming_and_ordinary_sentences_are_left_alone(text):
    """D1 of the audit: these were taken away from the conversation and from the coding model."""
    assert understand(text) is None


@pytest.mark.parametrize("text", [
    "how do I open a door", "can you explain how to open notepad", "don't open notepad", "do not start recording",
    "never start recording", "start recording in obs", "stop recording", "start a story about a dragon", "open it again",
    "open a discussion about music", "run", "open", "start", "what is steam", "I opened notepad yesterday", "close notepad",
    "tell me about blender", "start with the first step", "run it", "open that", "open a file in python",
    "create a cube in blender", "notepad", "start over", "run the numbers for me", "open notepad.exe & calc.exe | cmd"])
def test_other_sentences_are_left_alone(text):
    assert understand(text) is None


@pytest.mark.parametrize("text", [
    "open photoshop", "launch google chrome", "open cmd", "open powershell", "launch regedit", "open the banking app", "open notepad++", "open google chrome", "launch spotify", r"launch D:\\tools\\x.bat",
    "start the telegram program", r"open C:\Windows\System32\cmd.exe", "open notepad.exe", "open calc.exe /c"])
def test_an_unknown_program_is_told_and_leads_to_no_application(text):
    assert understand(text) == Wish(WishKind.UNKNOWN)


@pytest.mark.parametrize("text", ["open notepad and type hello", "Open Notepad, then the calculator", "open brave and steam"])
def test_two_things_at_once_are_told(text):
    assert understand(text).kind is WishKind.SEVERAL
