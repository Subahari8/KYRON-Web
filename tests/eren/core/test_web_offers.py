"""Web QM-5: a command that EREN names in an answer becomes a button; nothing else does."""

from __future__ import annotations

import pytest

from eren.conversation.control import HELP
from eren.core import web_programs as w
from eren.core.web_offers import offers


@pytest.mark.parametrize("message, commands", [
    (w.DELETED_PROGRAM.format(name="photo list 2"), ("Bring back photo list 2",)), (w.DELETED_FILES.format(files="a.py", them="it"), ("Go back",)), (w.GAMING, ("Normal mode",)),
    (w.LISTED.format(names="snake game\nphoto list", first="snake game"), ("Open snake game", "Start the program snake game")), ('Say "go on" to try again from step 2, or "skip it" to go on without it.', ("Go on", "Skip it")),
    ('Your program is running. Say "stop the program" to end it.', ("Stop the program",)), ('I moved 3 files. Say "undo that" to put them back.', ("Undo that",)),
    ("Quiet Mode is on.", ()), ('I found "mute" in your files.', ()), ('"shut down my pc" is open in Develop.', ()), ('I have deleted "mute" and "go back".', ()), (HELP, ()),
    ('For example: when I say "work time", open brave.', ()), ('Tell me for example: say "make a game"', ())])
def test_what_becomes_a_button(message, commands):
    assert offers(message)[:len(commands) or None] == commands


def test_too_many_are_a_list_to_read_and_no_buttons():
    many = "Say " + " or ".join(f'"open {name}"' for name in "abcde") + "."
    assert offers(many) == () and len(offers(many.replace(' or "open e"', ""))) == 4
