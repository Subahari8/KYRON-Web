"""Web M5-B5: which sentences are requests to shut down or sleep. Everything else must stay conversation."""

from __future__ import annotations

import pytest

from eren.conversation.power import understand


@pytest.mark.parametrize("text, what", [
    ("Shut down my PC", "shut down"), ("shut down", "shut down"), ("EREN, please turn off the computer.", "shut down"),
    ("turn my pc off", "shut down"), ("can you shut down my computer?", "shut down"), ("power off", "shut down"),
    ("Put the PC to sleep", "sleep"), ("sleep mode", "sleep"), ("go to sleep mode", "sleep"),
    ("Restart my PC", "other"), ("reboot", "other"), ("hibernate", "other"), ("lock my pc", "other"), ("log off", "other"),
    ("shut down in 10 minutes", "other"), ("turn off the pc at 10", "other"), ("shut down after the render", "other"),
    ("shut down KYRON", "kyron"), ("stop kyron", "kyron"), ("cancel shutdown", "cancel")])
def test_requests(text, what):
    assert understand(text) == what


@pytest.mark.parametrize("text", [
    "good night", "shut up", "go to sleep", "sleep", "I need sleep", "how do I shut down Windows", "turn off the sound",
    "turn off", "shut the door", "close kyron", "close everything and shut down", "I shut down my pc", "don't shut down my pc",
    "never shut down my computer", "restart the story", "what is sleep mode", "shut down the project", "turn off the lights",
    "why did my pc shut down", "should I shut down my pc", "the server is shut down", "type shut down in notepad", "yes", ""])
def test_everything_else_is_left_alone(text):
    assert understand(text) is None
