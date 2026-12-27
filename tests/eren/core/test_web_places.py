"""Web EH-1: EREN knows where the user is in KYRON and goes elsewhere, in the real composition. All files are invented."""

from __future__ import annotations

import json
import logging

import pytest

from eren.conversation.home import place_wish
from eren.core import web_places as p
from eren.core.contracts import ResultStatus
from tests.eren.core.test_web_composition import guarded, paths  # noqa: F401 - fixtures
from tests.eren.core.test_web_knowledge import made  # noqa: F401 - fixture


def at(made, place="learn", tab="galaxy", folder="", item=0) -> None:  # noqa: F811
    made.eren.home("at " + json.dumps({"place": place, "tab": tab, "folder": folder, "item": item}))


@pytest.fixture
def shelf(made):  # noqa: F811
    """The folder Images with one picture and one folder in it."""
    root = made.eren._knowledge._knowledge._shelves.root
    from pathlib import Path
    folder = Path(root.path) / "Images"
    (folder / "Trips").mkdir(parents=True, exist_ok=True)
    (folder / "zebrafinch.png").write_bytes(b"\x89PNG\r\n\x1a\ninvented")
    look = made.eren.knowledge("Images")
    return look, {line["name"]: line["key"] for line in look["lines"]}


def test_eren_goes_to_every_place_and_the_page_is_told(made):  # noqa: F811
    for number, (words, to, name) in enumerate((("go to Learn", "learn", "Learn"), ("open develop", "develop", "Develop"), ("take me to record", "record", "Record"), ("open the notes", "learn/notes", "Notes"),
                                                ("go home", "home", "Home"), ("open mission center", "missions", "Mission Center")), 1):
        told = made.say(words)
        assert name in told.message and told.kind == "place" and told.status is ResultStatus.COMPLETED and made.eren.place_to_go() == (number, to)
    assert made.say("go home").message == "We are in Home already."
    assert "Learn" in made.say("go to learn and show my windows").message and made.eren.place_to_go()[1] == "learn"


def test_where_and_what_for(made):  # noqa: F811
    at(made, "record")
    assert made.say("where am I?").message.startswith("We are in Record.") and "not connected yet" in made.say("what can I do here").message
    at(made, tab="notes")
    assert made.say("which workspace is this").message.startswith("We are in Learn, at Notes.")
    at(made, "home")
    assert made.say("what is this?").kind != "place"  # it belongs to the conversation


def test_this_is_the_open_folder_or_the_chosen_file(made, shelf):  # noqa: F811
    look, keys = shelf
    at(made, folder="Images")
    assert "The folder" in made.say("where am I").message and "Images" in made.say("where am I").message
    assert made.say("what is this?").message.endswith("It holds one folder and one file.")
    at(made, folder="Images", item=keys["zebrafinch.png"])
    told = made.say("what is this?").message
    assert told.startswith("This is \"zebrafinch.png\", a picture of 16 bytes in ") and "open this" in told
    opened = made.say("open this")
    assert opened.kind == "place" and opened.reason in ("opened", "question: program")
    at(made, folder=str(keys["Trips"]))
    assert "Trips" in made.say("what is this?").message and "It is empty." in made.say("what is this?").message


def test_a_program_that_eren_does_not_expect_needs_a_yes(made, monkeypatch):  # noqa: F811
    opened = []
    monkeypatch.setattr(made.eren._places._knowledge, "open", lambda key, agreed: opened.append((key, agreed)) or ({"told": "Open now.", "ask": ""} if agreed else {"told": "", "ask": "Invented"}))
    at(made, folder="Images", item=7)
    assert made.say("open this").message == "Shall I open it with Invented? Please answer yes or no."
    assert made.say("no").message == p.NOT_OPENED and opened == [(7, False)]
    made.say("open it")
    made.say("mute")
    made.say("yes")
    assert (7, True) not in opened
    made.say("open this file")
    assert made.say("yes").message == "Open now." and opened[-1] == (7, True)


def test_nothing_is_chosen_or_it_has_gone(made, shelf):  # noqa: F811
    at(made)
    assert made.say("open this").message == p.NOTHING_CHOSEN
    at(made, folder="Images", item=987654)
    assert made.say("what is this").message == p.GONE and made.say("open this").status is not None
    at(made, folder="Notes")
    assert "not connected yet" in made.say("what is this").message


def test_the_stars_of_the_galaxy(made):  # noqa: F811
    at(made, "home")
    before = made.eren.place_to_show()[0]
    assert "Images" in made.say("open images in the galaxy").message and made.eren.place_to_show() == (before + 1, "Images")
    assert made.eren._places.at.folder == "Images"
    at(made, "home")
    assert made.say("open images").kind != "place"
    at(made)
    assert made.say("open videos").kind == "place"
    assert made.say("show my references").kind == "file"  # as before: it lists them


@pytest.mark.parametrize("content", ["", "[]", "{}", '{"place": "moon", "tab": "galaxy", "folder": "", "item": 0}', '{"place": "learn", "tab": "x", "folder": "", "item": 0}',
                                     '{"place": "learn", "tab": "galaxy", "folder": "C:\\\\Windows", "item": 0}', '{"place": "learn", "tab": "galaxy", "folder": "../x", "item": 0}',
                                     '{"place": "learn", "tab": "galaxy", "folder": "", "item": -1}', '{"place": "learn", "tab": "galaxy", "folder": "", "item": true}',
                                     '{"place": ["learn"], "tab": "galaxy", "folder": "", "item": 0}'])
def test_the_page_can_only_tell_known_places(made, content):  # noqa: F811
    before = made.eren._places.at
    with pytest.raises(ValueError):
        made.eren.home("at " + content)
    assert made.eren._places.at == before


def test_no_name_is_in_the_log(made, shelf, caplog):  # noqa: F811
    caplog.set_level(logging.DEBUG)
    at(made, folder="Images", item=shelf[1]["zebrafinch.png"])
    made.say("what is this?")
    made.say("open this")
    assert "zebrafinch" not in caplog.text


@pytest.mark.parametrize("words", ["switch to brave", "open notepad", "go back", "open my e workspace", "record", "open the record file", "show my programs", "open", "home"])
def test_no_place(words):
    assert place_wish(words) is None
