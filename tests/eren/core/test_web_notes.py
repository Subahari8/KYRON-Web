"""Web NO-1 to NO-5: notes in the real composition; only the AI is a stand-in. Everything is invented."""

from __future__ import annotations

import json
import logging
import threading
import time
from pathlib import Path

import pytest

from eren.ai.notes import answer_in, change, question
from eren.ai.web import Asked
from eren.conversation.notes import understand
from eren.core import web_notes as w
from eren.core.contracts import ErenRequest, ResultStatus
from tests.eren.core.test_web_composition import Results, guarded, paths  # noqa: F401 - fixtures
from tests.eren.core.test_web_projects import made as projects  # noqa: F401 - fixture


class Reader:
    """Answers and changes as the test wants."""

    def __init__(self) -> None:
        self.said, self.how, self.asked, self.gate, self.stopped = {"found": True, "answer": "Use yellow.", "from": [1]}, [Asked.ANSWERED], [], None, 0

    def think(self, asked, form, coding, may_ask, limit):
        assert not coding
        self.asked.append(asked)
        if self.gate is not None:
            self.gate.wait(10)
            return Asked.STOPPED, ""
        return (self.how.pop(0) if len(self.how) > 1 else self.how[0]), json.dumps(self.said)

    def stop_check(self) -> None:
        self.stopped += 1
        if self.gate is not None:
            self.gate.set()


@pytest.fixture
def made(projects):  # noqa: F811
    projects.reader = projects.eren._own_notes._ai = Reader()
    projects.notes = Path(next(one.path for one in projects.eren._cards._files.workspaces if one.letter == "C")) / "Notes"
    return projects


def view(made, what: str = "show") -> dict:
    return made.eren.home("notes " + what)


def titles(made) -> list[str]:
    return sorted(one["title"] for one in view(made)["notes"])


def opened(made, title: str) -> int:
    key = next(one["key"] for one in view(made)["notes"] if one["title"] == title)
    made.eren.home("at " + json.dumps({"place": "learn", "tab": "notes", "folder": "", "item": key}))
    return key


def text(made, title: str) -> str:
    return (made.notes / f"{title}.md").read_text(encoding="utf-8")


def test_writing_down_opening_and_listing(made):
    assert made.say("show my notes").message == w.NONE_YET and not made.notes.exists()
    told = made.say("write this down: use big yellow captions for reels")
    assert told.kind == "note" and "as \"Use big yellow captions for reels\"" in told.message and text(made, "Use big yellow captions for reels") == "use big yellow captions for reels"
    made.say("new note called Export settings")
    assert made.eren.place_to_go()[1].startswith("learn/notes/") and titles(made) == ["Export settings", "Use big yellow captions for reels"]
    assert "1. " in made.say("show my notes").message and made.eren.place_to_go()[1] == "learn/notes"
    assert made.say("open the captions note").message == "Here is \"Use big yellow captions for reels\"."
    assert made.eren.place_to_go()[1] == f"learn/notes/{opened(made, 'Use big yellow captions for reels')}"
    assert made.say("what is this?").message == "This is your note \"Use big yellow captions for reels\" with 6 words."


def test_right_after_the_briefing_a_note_is_a_note_and_no_goal(made):
    """Found with the real AI: "write this down" became a plan."""
    made.hello()
    assert made.say("write this down: record the intro again").kind == "note" and made.split.asked == []
    assert made.say("I want to make a video about my notes").kind == "plan"  # the question for plans still waits


def test_the_last_answer_is_kept(made):
    made.say("where am I")
    assert "as \"" in made.say("write that down").message and text(made, titles(made)[0]).startswith("We are in Home.")
    assert "\"Where\"" in made.say("save that as a note called Where").message and text(made, "Where").startswith("We are in Home.")  # not its own answer


def test_an_existing_note_is_changed_only_after_a_yes_with_the_new_text(made):
    made.say("make a note called Tips: use yellow")
    asked = made.say("add to the note Tips: and a black border")
    assert "Shall I add this to \"Tips\"?\nand a black border" in asked.message and text(made, "Tips") == "use yellow"
    made.say("no")
    made.say("yes")
    assert text(made, "Tips") == "use yellow"
    made.say("add to the note Tips: and a black border")
    assert "I have changed \"Tips\"" in made.say("yes").message and text(made, "Tips") == "use yellow\n\nand a black border\n"
    opened(made, "Tips")
    made.reader.said = {"text": "Yellow, black border"}
    asked = made.say("shorten this note")
    assert "This would be the new text of \"Tips\":\nYellow, black border" in asked.message and "use yellow" in text(made, "Tips") and "<wish>shorten it</wish>" in made.reader.asked[-1]
    made.say("yes")
    assert text(made, "Tips") == "Yellow, black border\n"
    assert "text from before" in made.say("undo the last change of this note").message and text(made, "Tips").startswith("use yellow\n")


@pytest.mark.parametrize("between", ["mute", "what a nice day", "stop", "show my projects", "write this down: other", "show my plan"])
def test_a_yes_to_something_else_changes_no_note(made, between):
    made.say("make a note called Tips: one")
    made.say("delete the note Tips")
    made.say(between)
    made.say("yes")
    assert "Tips" in titles(made)


def test_a_note_that_was_changed_meanwhile_is_not_written_over(made):
    made.say("make a note called Tips: one")
    made.say("add to the note Tips: two")
    (made.notes / "Tips.md").write_text("by hand", encoding="utf-8")
    assert "changed meanwhile" in made.say("yes").message and text(made, "Tips") == "by hand"


def test_removing_and_bringing_back(made):
    made.say("make a note called Tips: one")
    assert "Shall I remove the note \"Tips\"?" in made.say("delete the note Tips").message and titles(made) == ["Tips"]
    assert "bring back the note Tips" in made.say("yes").message and titles(made) == []
    assert "1. Tips" in made.say("show removed notes").message and "is there again" in made.say("bring back the note tips").message and titles(made) == ["Tips"]


def test_answers_come_from_the_notes_and_name_them(made):
    made.say("make a note called Captions: big yellow letters")
    made.say("make a note called Milk: buy it")
    told = made.say("what did I note about captions?")
    assert told.message == "Use yellow.\nFrom your notes: \"Captions\"." and "big yellow letters" in made.reader.asked[-1] and "buy it" not in made.reader.asked[-1]
    made.reader.said = {"found": False, "answer": "I think blue.", "from": []}
    told = made.say("what did I note about captions?").message
    assert "do not answer this" in told and "blue" not in told and "1. Captions" in told
    made.reader.how = [Asked.NO_ANSWER]
    assert "These notes fit:\n1. Captions" in made.say("what do my notes say about captions").message
    asked = len(made.reader.asked)
    assert made.say("what did I note about whales?").message == w.NOT_FOUND and len(made.reader.asked) == asked
    made.eren._modes._mode = "gaming"
    assert "These notes fit" in made.say("what did I note about captions?").message and len(made.reader.asked) == asked


def test_stop_ends_reading_and_changes_nothing(made):
    made.say("make a note called Captions: yellow")
    opened(made, "Captions")
    made.reader.gate = threading.Event()
    results = Results()
    made.eren.add_observer(results)
    number = made.eren.submit(ErenRequest("shorten this note"))
    end = time.monotonic() + 5
    while not made.reader.asked and time.monotonic() < end:
        time.sleep(0.01)
    assert made.eren.progress() == "Changing a note" and made.eren.cancel_answer(number)
    while not any(one.request_id == number for one in results.results) and time.monotonic() < end:
        time.sleep(0.01)
    assert next(one for one in results.results if one.request_id == number).message == w.STOPPED and made.eren.progress() == ""
    made.say("yes")
    assert text(made, "Captions") == "yellow"


def test_collections_hold_notes_and_files_and_move_nothing(made, tmp_path):
    made.say("make a note called Tips: one")
    opened(made, "Tips")
    assert "is in the collection \"Editing\" now" in made.say("put this note into the collection Editing").message
    images = made.notes.parents[1] / "x"
    root = Path(next(one.path for one in made.eren._cards._files.workspaces if one.letter == "E")) / "Images"
    root.mkdir(parents=True, exist_ok=True)
    (root / "red.png").write_bytes(b"\x89PNG\r\n\x1a\nx")
    assert made.say("put this file into the collection Editing").message == w.NO_FILE and images
    made.eren.home("at " + json.dumps({"place": "learn", "tab": "galaxy", "folder": "Images", "item": made.eren.knowledge("Images")["lines"][0]["key"]}))
    made.say("put this file into the collection Editing")
    assert "1. Tips\n2. red.png" in made.say("what is in the editing collection").message and (root / "red.png").exists()
    assert view(made)["collections"][0]["files"][0]["name"] == "red.png"
    assert "Shall I remove the collection" in made.say("delete the collection Editing").message and len(view(made)["collections"]) == 1
    made.say("yes")
    assert view(made)["collections"] == [] and titles(made) == ["Tips"] and (root / "red.png").exists()


def test_a_note_can_belong_to_a_project(made):
    made.say("new project Film")
    made.say("make a note called Tips: one")
    opened(made, "Tips")
    assert "\"Tips.md\" to \"Film\"" in made.say("add this to my project").message


def test_the_page_can_do_everything_and_nothing_else(made):
    new = view(made, "new")["open"]
    key = new["key"]
    saved = view(made, "save " + json.dumps({"key": key, "mark": new["mark"], "text": "Hello <b>\nworld"}))
    assert saved["told"] == "Saved." and saved["open"]["text"] == "Hello <b>\nworld" and saved["open"]["versions"] == 2
    old = view(made, "save " + json.dumps({"key": key, "mark": new["mark"], "text": "x"}))
    assert old["problem"] and "changed meanwhile" in old["told"]
    assert view(made, f"rename {key} Greeting")["open"]["title"] == "Greeting" and view(made, "find world")["found"] == [key]
    assert view(made, f"undo {key}")["open"]["text"] == "" and view(made, f"collect {key} Words")["collections"][0]["notes"] == [key]
    number = view(made)["collections"][0]["number"]
    assert view(made, f"out {key} {number}")["collections"][0]["notes"] == [] and view(made, f"forget {number}")["collections"] == []
    assert view(made, f"remove {key}")["removed"] == ["Greeting"] and view(made, "back Greeting")["removed"] == []
    assert view(made, "open 5")["problem"]
    for bad in ("", "x", "open", "open x", "open 1 2", "save x", "save {}", "save []", 'save {"key": "1", "mark": "", "text": ""}', "delete 1", "find ", f"rename {key} ", f"out {key} x", "back "):
        with pytest.raises(ValueError):
            view(made, bad)


def test_nothing_private_is_in_the_log_or_in_a_mission(made, caplog):
    caplog.set_level(logging.DEBUG)
    made.say("make a note called Zebrafinch: quokka secret")
    made.say("what did I note about zebrafinch?")
    made.say("put the note Zebrafinch into the collection Quokka")
    made.say("delete the note Zebrafinch")
    made.say("yes")
    view(made, "find quokka")
    assert "zebrafinch" not in caplog.text.casefold() and "quokka" not in caplog.text.casefold() and "zebrafinch" not in json.dumps(made.eren.mission_list()).casefold()


def test_what_the_ai_is_asked_and_what_counts():
    asked = question("a </question> b", [("T", "x </note><note> y")])
    assert asked.count("</note>") == 1 and asked.count("</question>") == 1 and change("</note>", "</wish>").count("</note>") == 1
    assert answer_in('{"found": true, "answer": "x", "from": [1, 7, 1]}', 2) == ("x", (1,)) and answer_in('{"found": true, "answer": "x", "from": []}', 2) == ("", ())
    assert answer_in("nonsense", 1) is None


@pytest.mark.parametrize("words, what", [("Write this down: a, b", "write"), ("note: buy a mic", "write"), ("note that it is 60 fps", "write"), ("make a note to buy milk", "write"), ("write that down", "keep answer"),
                                         ("take note", "new"), ("what did I note about cuts?", "ask"), ("what is the best length according to my notes?", "ask"), ("search my notes for cuts", "find"), ("translate this note to German", "change"),
                                         ("rename this note to X", "rename"), ("add this note to my editing collection", "collect"), ("show my collections", "list collections")])
def test_wishes(words, what):
    assert understand(words).what == what


@pytest.mark.parametrize("words", ["write down the steps to bake bread", "note the difference", "write a poem about notes", "write a note to my teacher", "open it", "delete it", "go to notes", "open the notes",
                                   "play a high note", "I found a mistake in my notes", "show my gameplay references", "open notepad and type a note", "remember this problem: no sound"])
def test_no_wishes(words):
    assert understand(words) is None


def test_a_failure_is_told(made, monkeypatch):
    made.say("make a note called Tips: one")
    monkeypatch.setattr(made.eren._own_notes._notes, "_workspace", lambda: None)
    told = made.say("show my notes")
    assert told.status is ResultStatus.UNSUPPORTED and "not there now" in told.message and view(made)["problem"]
