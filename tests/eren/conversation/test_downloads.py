"""Web M5-E1: which sentences are requests about downloads."""

from __future__ import annotations

import pytest

from eren.conversation.downloads import understand


@pytest.mark.parametrize("text, what", [
    ("Show my downloads", "show"), ("is my download finished?", "show"), ("open downloads folder", "show"), ("Organise my downloads", "organise"),
    ("EREN, sort my downloads please", "organise"), ("tidy up the downloads folder", "organise"), ("Undo that", "undo"), ("move them back", "undo"),
    ("Download Blender", "start"), ("download the new blender version", "start"),
    ("Download https://example.com/a.zip", "start"), ("download www.example.com/a", "start")])
def test_requests(text, what):
    assert understand(text) == what


@pytest.mark.parametrize("text", ["how do I download a video", "my download speed is slow", "download", "download manager", "undo the damage",
                                  "what is a download", "download speed", "open neat download manager", "sort a list", "move on", ""])
def test_other_sentences(text):
    assert understand(text) is None
