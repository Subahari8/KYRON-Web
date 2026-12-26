"""Web M5-E1: which sentences are requests about downloads."""

from __future__ import annotations

import pytest

from eren.conversation.downloads import understand


@pytest.mark.parametrize("text, what", [
    ("Show my downloads", "show"), ("is my download finished?", "show"), ("open downloads folder", "show"), ("Organise my downloads", "organise"),
    ("EREN, sort my downloads please", "organise"), ("tidy up the downloads folder", "organise"), ("Undo that", "undo"), ("move them back", "undo"),
    ("Sort downloads automatically", "automatic on"), ("EREN, always sort my downloads", "automatic on"), ("turn on automatic sorting", "automatic on"),
    ("Stop sorting automatically", "automatic off"), ("don't sort my downloads automatically any more", "automatic off"),
    ("turn off automatic sorting", "automatic off"), ("stop automatic sorting", "automatic off"),
    ("Are downloads sorted automatically?", "automatic"), ("is automatic sorting on?", "automatic"),
    ("What did you sort?", "sorted"), ("what have you sorted", "sorted"), ("where did you put my downloads", "sorted"),
    ("Download Blender", "start"), ("download the new blender version", "start"),
    ("Download https://example.com/a.zip", "start"), ("download www.example.com/a", "start")])
def test_requests(text, what):
    assert understand(text) == what


@pytest.mark.parametrize("text", ["how do I download a video", "my download speed is slow", "download", "download manager", "undo the damage",
                                  "what is a download", "download speed", "open neat download manager", "sort a list", "sort a list automatically", "stop sorting", "where did you put the letter", "move on", ""])
def test_other_sentences(text):
    assert understand(text) is None
