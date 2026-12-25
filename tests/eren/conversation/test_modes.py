"""Web M5-F1: which sentences are about modes and measurements."""

from __future__ import annotations

import pytest

from eren.conversation.modes import understand
from eren.core.web_steps import judge

KNOWN = {
    "gaming": ["EREN, Gaming Mode", "gaming mode", "start gaming mode", "switch to gaming mode", "turn on game mode",
               "go to gaming mode please", "turn gaming mode on"],
    "creation": ["EREN, Creation Mode", "start creative mode", "switch to creation mode"],
    "normal": ["EREN, Normal Mode.", "back to normal mode", "go back to normal mode"],
    "end": ["turn gaming mode off", "stop gaming mode", "leave creation mode", "gaming mode off"],
    "which": ["what mode am I in?", "which mode is on", "what's the current mode", "current mode"],
    "values": ["How is my PC doing?", "how's my computer", "system status", "how busy is my pc"],
    "memory": ["How much memory is used?", "ram usage", "how much ram is free", "how full is my memory"],
    "processor": ["cpu usage", "what is my cpu usage", "how busy is the cpu"],
    "graphics": ["gpu usage", "how much video memory is free", "how much vram is used"],
    "temperature": ["gpu temperature", "how hot is my gpu", "what is the cpu temperature"],
    "disk": ["disk usage", "how busy is my disk"],
    "game": ["is a game running", "am I playing a game"],
}


@pytest.mark.parametrize("what, text", [(what, text) for what, texts in KNOWN.items() for text in texts])
def test_requests_are_understood(what, text):
    assert understand(text) == what
    assert judge(text) == ("no" if what == "game" else "yes")


@pytest.mark.parametrize("text", [
    "memory", "ram", "cpu", "graphics", "what is ram", "what is a cpu", "what is the temperature in Berlin", "temperature",
    "how much is the gpu", "how much memory does python use", "what is a good gaming mode for my TV",
    "what is normal mode in vim", "quiet mode", "sleep mode", "normal notifications", "what is the difference between "
    "gaming mode and normal mode", "remember that I like gaming mode", "performance", ""])
def test_everything_else_is_not(text):
    assert understand(text) is None
