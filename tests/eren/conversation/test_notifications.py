"""Web M5-D: which sentences are requests about notifications."""

from __future__ import annotations

import pytest

from eren.conversation.notifications import understand


@pytest.mark.parametrize("text, what", [
    ("EREN, Quiet Mode", "quiet"), ("quiet mode on", "quiet"), ("turn on quiet mode", "quiet"), ("do not disturb", "quiet"),
    ("mute notifications", "quiet"), ("EREN, Normal Notifications.", "normal"), ("turn off quiet mode", "normal"),
    ("end quiet mode", "normal"), ("quiet mode off", "normal"), ("show notifications", "show"), ("What did I miss?", "show"),
    ("any new alerts?", "show"), ("show me my unread notifications", "show"), ("notifications", "show"),
    ("clear notifications", "clear"), ("delete all my notifications", "clear")])
def test_requests(text, what):
    assert understand(text) == what


@pytest.mark.parametrize("text", ["be quiet", "what is quiet mode", "how do notifications work", "I miss you", "mute", "normal mode",
                                  "gaming mode", "write a notification", "did I miss the train", "show my windows", ""])
def test_other_sentences(text):
    assert understand(text) is None
