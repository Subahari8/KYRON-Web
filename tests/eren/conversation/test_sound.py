"""Web M5-B4: which sentences are requests about the system volume."""

from __future__ import annotations

import pytest

from eren.conversation import apps, windows
from eren.conversation.sound import SoundWish, understand


@pytest.mark.parametrize("text", [
    "What is my current volume?", "what's the volume", "EREN, tell me the volume", "volume", "current volume",
    "how loud is it", "Is my system muted?", "is the sound muted", "is it muted", "are the speakers muted"])
def test_reading(text):
    assert understand(text) == SoundWish("read")


@pytest.mark.parametrize("text, by", [
    ("Increase volume.", 10), ("Volume up.", 10), ("louder", 10), ("turn up the volume", 10), ("turn the volume up", 10),
    ("raise the system volume please", 10), ("Decrease volume.", -10), ("volume down", -10), ("quieter", -10),
    ("EREN, lower the sound", -10), ("Decrease volume by 5.", -5), ("increase volume by 25 percent", 25),
    ("turn the volume down by 3%", -3), ("volume up by 1", 1), ("increase the volume by 100", 100),
    ("reduce volume by 7 points", -7)])
def test_steps(text, by):
    assert understand(text) == SoundWish("change", by)


@pytest.mark.parametrize("percent", range(101))
def test_every_whole_percent(percent):
    for text in (f"Set volume to {percent} percent.", f"Volume {percent}%.", f"set the volume to {percent}"):
        assert understand(text) == SoundWish("set", percent)


@pytest.mark.parametrize("text", ["increase volume to 60", "turn the volume to 60", "set my volume at 60%", "volume 60"])
def test_a_named_volume_is_meant_exactly(text):
    assert understand(text) == SoundWish("set", 60)


@pytest.mark.parametrize("text", [
    "set volume to 101", "Set volume to 150%", "set volume to -5", "set volume to \u22125", "set volume to 40.5",
    "set volume to 40,5", "volume 1000000000000000000000", "volume -3", "set volume to abc", "set volume to maximum",
    "set volume to forty", "set volume to 4e1", "set volume to 0x10", "set volume to \u0664\u0660"])
def test_an_impossible_volume_is_a_request_that_is_refused(text):
    assert understand(text) == SoundWish("bad volume")


@pytest.mark.parametrize("text", ["increase volume by 0", "decrease volume by 101", "increase volume by 2.5",
                                  "increase volume by -5", "turn the volume up by lots"])
def test_an_impossible_step(text):
    assert understand(text) == SoundWish("bad step")


@pytest.mark.parametrize("text, what", [
    ("Mute.", "mute"), ("Mute system.", "mute"), ("mute the sound please", "mute"), ("turn off the sound", "mute"),
    ("turn the sound off", "mute"), ("Unmute.", "unmute"), ("unmute my computer", "unmute"), ("turn the sound on", "unmute")])
def test_mute_and_unmute(text, what):
    assert understand(text) == SoundWish(what)


@pytest.mark.parametrize("text", ["Mute Brave", "unmute discord", "mute my microphone", "set the volume of brave to 20",
                                  "set Brave's volume to 20", "turn down the volume of vlc", "mute this tab"])
def test_one_program_or_device_is_told_to_be_impossible(text):
    assert understand(text) == SoundWish("one")


@pytest.mark.parametrize("text", [
    "What is the volume of a sphere?", "what is volume", "set the volume of the cube to 3", "set volume to 0 in pygame",
    "increase the volume of the box by 3", "mute the discussion", "don't mute", "do not increase the volume", "turn it up",
    "turn up", "how do I mute a tab", "volume 3 of the book", "why is my volume so low", "volume 40 50", "open volume mixer",
    "what does unmute mean", "calculate the volume", "sound", "write a function that sets the volume", "I muted the system",
    "maximise Brave", "minimise this window", "close notepad", "open notepad", "maximise the volume"])
def test_other_sentences_are_left_alone(text):
    assert understand(text) is None


@pytest.mark.parametrize("text", ["increase volume", "volume 40%", "mute", "unmute", "what is my current volume", "mute brave"])
def test_the_rules_for_applications_and_windows_do_not_want_them(text):
    assert apps.understand(text) is None and windows.understand(text) is None
