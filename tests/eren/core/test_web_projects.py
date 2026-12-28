"""Web PR-1 to PR-6: the user's projects in the real composition. Everything is invented; no test changes a real folder."""

from __future__ import annotations

import json
import logging
import time
from dataclasses import replace
from pathlib import Path

import pytest

from eren.conversation.projects import ProjectWish, understand
from eren.core import web_composition
from eren.core.web_offers import offers
from eren.core import web_projects as w
from eren.core.contracts import ResultStatus
from eren.engines.knowledge import SystemKnowledge
from eren.engines.projects import UserProjects, kind_of
from eren.files.knowledge import Shelves
from shared.storage.plans import PlanStep
from shared.storage.user_projects import MOST_CARDS, Card, Cards, CardStore, Event
from tests.eren.ai.fake_ollama_server import stop_all
from tests.eren.core.test_web_knowledge import FakePreviews
from tests.eren.core.test_web_composition import guarded, paths  # noqa: F401 - fixtures
from tests.eren.core.test_web_plans import GOAL, Home
from tests.eren.core.test_web_programs import JOKE, pytestmark  # noqa: F401


@pytest.fixture
def made(guarded, paths, monkeypatch, tmp_path):  # noqa: F811
    monkeypatch.setattr(web_composition, "create_knowledge", lambda files: SystemKnowledge(files, Shelves(files.workspaces, None), FakePreviews()))
    one = Home(monkeypatch, paths, tmp_path / "stand-ins")
    yield one
    stop_all([one.eren, one.ollama])


def view(made, what: str = "show") -> dict:
    return made.eren.home("projects " + what)


def names(made) -> list[str]:
    return sorted(one["name"] for one in view(made)["projects"])


def everything(folder: Path) -> dict[str, bytes]:
    return {str(path): path.read_bytes() for path in folder.rglob("*") if path.is_file()}


@pytest.fixture
def file(made, tmp_path):
    """A picture in the galaxy, chosen on the page."""
    root = Path(next(one.path for one in made.eren._cards._files.workspaces if one.letter == "E"))
    (root / "Images").mkdir(parents=True, exist_ok=True)
    path = root / "Images" / "zebrafinch.png"
    path.write_bytes(b"\x89PNG\r\n\x1a\ninvented")
    look = made.eren.knowledge("Images")
    key = next(line["key"] for line in look["lines"] if line["name"] == path.name)
    made.eren.home("at " + json.dumps({"place": "learn", "tab": "galaxy", "folder": "Images", "item": key}))
    return path


def test_a_project_in_the_conversation(made):
    assert made.say("show my projects").message == w.NONE_YET and made.eren.place_to_go()[1] == "projects"
    assert made.say("new project").message == w.NAME_IT
    first = made.say("new project Snake video")
    assert first.kind == "project" and "\"Snake video\" is there now" in first.message
    made.say("new project Garden")
    assert "1. Garden (planning)\n2. Snake video (planning)" in made.say("show my projects").message
    assert "\"Snake video\" is your present project now." in made.say("open the snake project").message and view(made)["present"] == 1
    assert "It has no plan yet." in made.say("what is left in my project?").message
    assert "on hold" in made.say("put my project on hold").message and "is open again" in made.say("resume project snake").message
    assert "is finished now" in made.say("the snake project is finished").message and "It is finished." in made.say("how far is my project").message
    assert "is called \"Snake film\" now" in made.say("rename my project to Snake film").message
    assert "favourites" in made.say("mark project garden as favourite").message and [one["name"] for one in view(made)["projects"] if one["star"]] == ["Garden"]
    assert "no favourite" in made.say("project garden is no longer my favourite").message


def test_a_file_is_connected_and_never_touched(made, file):
    made.say("new project Birds")
    made.eren.home("at " + json.dumps({"place": "learn", "tab": "galaxy", "folder": "Images", "item": made.eren.knowledge("Images")["lines"][0]["key"]}))
    before = everything(file.parents[1])
    assert made.say("add this to my project").message == "I have added \"zebrafinch.png\" to \"Birds\". It stays where it is."
    assert "already" in made.say("add this picture to project birds").message
    chosen = view(made)["chosen"]
    assert [(one["name"], one["kind"], one["key"] > 0) for one in chosen["files"]] == [("zebrafinch.png", "Images", True)] and "invented" not in str(chosen)
    assert made.eren.open_item(chosen["files"][0]["key"], False) is not None
    made.say("remove project birds")
    assert names(made) == ["Birds"]  # not before the yes
    assert made.say("yes").message == w.REMOVED.format(name="Birds") and names(made) == [] and everything(file.parents[1]) == before


def test_a_file_that_has_gone_stays_in_the_list_without_a_way_to_open_it(made, file):
    made.eren.home("projects new Birds")
    made.say("add this to my project")
    file.unlink()
    assert [(one["name"], one["key"]) for one in view(made)["chosen"]["files"]] == [("zebrafinch.png", 0)]
    out = view(made, "unlink 1 0")
    assert out["chosen"]["files"] == [] and out["out"] and out["told"] == w.TAKEN_OUT.format(what="zebrafinch.png", name="Birds") and view(made, "unlink 1 5")["told"] == w.GONE
    back = view(made, "back 1")
    assert [one["name"] for one in back["chosen"]["files"]] == ["zebrafinch.png"] and not back["out"] and view(made, "back 1")["told"] == w.GONE


def test_a_file_is_added_by_its_number_and_no_button_is_offered_that_cannot_work(made, file):
    """The Owner's test of 2026-12-27: after "show them" the button "Add this to my project" could only fail."""
    made.eren.home("projects new Birds")
    made.eren.home("at " + json.dumps({"place": "projects", "tab": "galaxy", "folder": "", "item": 0}))
    for words in ("show them", "add this to my project"):
        assert offers(made.say(words).message) == ("Go to learn",)
    key = made.eren.knowledge("Images")["lines"][0]["key"]
    assert "I have added \"zebrafinch.png\"" in view(made, f"link 1 {key}")["told"] and "already" in view(made, f"link 1 {key}")["told"]
    assert view(made, "link 1 999999")["told"] == w.NOTHING_CHOSEN
    for what in ("link 1", "link 1 C:\\Windows", "link 1 -5", "back 1 x"):
        with pytest.raises(ValueError):
            view(made, what)


def test_programs_appear_by_themselves_and_stay_away_when_they_were_taken_off(made):
    made.written(JOKE)
    shown = view(made)
    assert [(one["name"], one["kind"], one["state"]) for one in shown["projects"]] == [("joke box", "Code", "in progress")] and "Program written" in [one["text"] for one in shown["events"]]
    before = everything(made.place)
    view(made, f"remove {shown['projects'][0]['number']}")
    assert names(made) == [] and everything(made.place) == before
    made.eren._cards._projects._known = None
    assert names(made) == []
    made.ai.codes = [JOKE.replace("Why", "WHY")]
    made.say("change it: say it louder")
    assert names(made) == ["joke box"] and "Changed: say it louder" in [one["text"] for one in view(made)["events"]]


def test_a_program_that_is_deleted_goes_and_comes_back_with_its_card(made):
    made.written(JOKE)
    made.say("delete the program joke box")
    made.say("yes")
    assert names(made) == []
    made.say("bring back joke box")
    assert names(made) == ["joke box"]


def test_a_program_becomes_a_part_of_a_larger_project(made):
    made.written(JOKE)
    made.say("new project Show")
    made.eren._cards._explorer = lambda path: made.shown.append(path) or True
    made.eren.home("at " + json.dumps({"place": "develop", "tab": "galaxy", "folder": "", "item": 0}))
    assert "\"joke box\" to \"Show\"" in made.say("add this to my project").message and names(made) == ["Show"]
    assert "Develop now, with the program of \"Show\"" in made.say("open the program of the show project").message
    assert made.say("open the folder of my project").status is ResultStatus.COMPLETED and [path.name for path in made.shown] == ["joke box"]


def test_the_page_can_do_everything_and_nothing_else(made):
    made.planned()
    shown = view(made)
    number = shown["present"]
    assert shown["chosen"]["steps"][0] == {"what": "Make a small zebrafinch game", "where": "develop", "state": "open"} and shown["projects"][0]["steps"] == 3
    assert view(made, f"step {number} 1 done")["projects"][0]["done"] == 1 and made.states() == ["done", "open", "open"]
    assert view(made, f"hold {number}")["projects"][0]["state"] == "on hold" and view(made, f"rename {number} Bird")["projects"][0]["name"] == "Bird"
    assert view(made, f"star {number}")["projects"][0]["star"] and not view(made, f"unstar {number}")["projects"][0]["star"]
    assert view(made, "use 999")["told"] == w.GONE and view(made, f"develop {number}")["told"] == w.NO_CODE.format(name="Bird") and view(made, f"folder {number}")["told"] == w.NO_FOLDER.format(name="Bird")
    assert view(made, f"rename {number} <>")["told"] == w.NO_NAME
    for what in ("", "x", "use", "use a", "new ", "delete 1", f"step {number} 1 gone", f"step {number} a done", f"use {number} more", f"unlink {number} x", "use -1", f"remove {number} yes"):
        with pytest.raises(ValueError):
            view(made, what)
    assert names(made) == ["Bird"]


@pytest.mark.parametrize("between", ["mute", "what a nice day", "show my projects", "stop", "shut down my pc", "make a plan: " + GOAL])
def test_a_yes_to_something_else_takes_nothing_off_the_list(made, between):
    made.say("new project Garden")
    made.say("remove my project")
    made.say(between)
    if "shut" in between:
        made.say("no")
    made.say("yes")
    assert "Garden" in names(made)


def test_the_question_of_another_part_is_over(made):
    made.say("new project Garden")
    made.say("shut down my pc")
    made.say("remove my project")
    made.say("no")
    made.say("yes")
    assert set(made.done().values()) == {0} and names(made) == ["Garden"]


def test_the_plan_for_a_new_empty_project_goes_into_it(made):
    made.say("new project Garden")
    asked = made.say("make a plan: " + GOAL)
    assert "This is my plan for \"Garden\"" in asked.message and "new project" not in asked.message
    assert "I have kept the plan." in made.say("yes").message and names(made) == ["Garden"] and made.states() == ["open"] * 3
    made.say("make a plan: " + GOAL)  # now it has one, so this is another project
    made.say("yes")
    assert len(names(made)) == 2


def test_opening_never_changes_a_program(made):
    """The Owner's test of 2026-12-27: this became a change of the program "snake game"."""
    made.ai.plan["name"] = "snake game"
    made.written(JOKE)
    made.say("new project Record snake game")
    before, asked = everything(made.place), len(made.ai.told)
    for words in ("open project and Record snake game", "open project Record snake game", "open Record snake game", "open project recrd snake gmae", "open the record snake game project"):
        told = made.say(words)
        assert "\"Record snake game\" is your present project now." in told.message, (words, told)
    for words in ("open project blue whale", "open snake game and record it", "show project snake game and record", "work on snake game", "open project"):
        made.say(words)
        made.say("no")
    assert everything(made.place) == before and len(made.ai.told) == asked
    assert offers(made.say("show my projects").message) == ("Open project Record snake game", "Open project snake game")
    assert "Your projects:" in made.say("open project").message


def test_a_name_that_is_nearly_right_is_opened_but_nothing_is_removed(made):
    for name in ("Holiday video", "Garden book"):
        made.say("new project " + name)
    assert "\"Holiday video\" is your present" in made.say("open project holliday vidoe").message
    told = made.say("remove project holliday")
    assert "Did you mean another one? Say for example \"open project Holiday video\"." in told.message and "yes or no" not in told.message
    made.say("yes")
    assert names(made) == ["Garden book", "Holiday video"]


def test_what_the_buttons_do_can_also_be_said(made, file):
    """The Owner's test of 2026-12-27: "open in develop" only went to Develop, and "show them" became conversation."""
    made.written(JOKE)
    made.eren.home("at " + json.dumps({"place": "home", "tab": "galaxy", "folder": "", "item": 0}))
    for words in ("open in develop", "show them"):
        assert made.say(words).kind != "project"  # the talk was about something else
    made.say("open project joke box")
    for words in ("open in develop", "Open it in Develop", "open the joke box project in develop", "press open in develop"):
        before = made.eren.code("results")["show"]["number"]
        told = made.say(words)
        assert told.kind == "project" and "Develop now, with the program of" in told.message and made.eren.place_to_go()[1] == f"develop/{made.eren._writer._store.key('joke box')}", words
        assert made.eren.code("results")["show"]["number"] == before + 1
    made.eren.home("projects new Birds")
    assert made.say("show them").message == w.IT_HAS_NOTHING.format(name="Birds")
    made.eren.home("at " + json.dumps({"place": "learn", "tab": "galaxy", "folder": "Images", "item": made.eren.knowledge("Images")["lines"][0]["key"]}))
    made.say("add this to my project")
    for words in ("show them", "what is in my project?", "show the files of the birds project", "what does project birds have"):
        assert "1. zebrafinch.png" in made.say(words).message and made.eren.place_to_go()[1] == "projects/files", words
    assert "1. joke box (program)" in made.say("show the files of project joke box").message and view(made)["chosen"]["programs"][0]["name"] == "joke box"


def test_names_that_are_unclear_or_unknown(made):
    for name in ("Snake video", "Snake game"):
        made.say("new project " + name)
    assert made.say("open the snake project").message == "Which project do you mean? Say for example \"open project Snake game\", or \"open project Snake video\"."
    assert "no project with the name \"moon\"" in made.say("remove project moon").message
    assert "no project with the name \"moon\"" in made.say("open project moon").message and made.say("add this to project snake game").message == w.NOTHING_CHOSEN


def test_the_size_is_measured_beside_and_nothing_is_followed(made, file):
    made.written(JOKE + "\n# " + "long " * 80)
    made.say("new project Show")
    made.eren.home("at " + json.dumps({"place": "learn", "tab": "galaxy", "folder": "Images", "item": made.eren.knowledge("Images")["lines"][0]["key"]}))
    made.say("add this to my project")
    end = time.monotonic() + 5
    while time.monotonic() < end and any(one["size"] is None for one in view(made)["projects"]):
        time.sleep(0.02)
    sizes = {one["name"]: one["size"] for one in view(made)["projects"]}
    assert sizes["Show"]["images"] == file.stat().st_size and sizes["Show"]["code"] == 0 and sizes["joke box"]["code"] >= 300 and sizes["joke box"]["complete"]


def test_too_many_and_not_saved(made, monkeypatch):
    for number in range(MOST_CARDS):
        view(made, f"new P{number}")
    assert view(made, "new more")["told"] == w.TOO_MANY and made.say("new project more").message == w.TOO_MANY and len(names(made)) == MOST_CARDS
    monkeypatch.setattr(CardStore, "save", lambda self, cards: (_ for _ in ()).throw(OSError("full")))
    assert made.say("rename my project to Other").message == w.NOT_SAVED and "Other" not in names(made)


def test_nothing_private_is_in_the_log(made, file, caplog):
    caplog.set_level(logging.DEBUG)
    made.say("new project Quokka")
    made.say("add this to my project")
    made.say("remove project quokka")
    made.say("yes")
    view(made, "new Quokka")
    assert "quokka" not in caplog.text.casefold() and "zebrafinch" not in caplog.text.casefold()


def test_the_store(tmp_path):
    store = CardStore(tmp_path / "p.json")
    card = Card(3, "Caf\u00e9", "goal", (PlanStep("One", "record", "done"),), "hold", True, 1.5, 2.5, ("a",), ("C:\\x",), (("E", "Images\\a.png"),), (Event(1.0, "Begun"),))
    kept = Cards((card,), 3, 4, ("program:b",))
    assert store.load() == Cards()
    store.save(kept)
    assert store.load() == kept
    good = json.loads((tmp_path / "p.json").read_text(encoding="utf-8"))
    one = good["cards"][0]
    for bad in ({"format": 2}, {"last": 1}, {"cards": [one, one]}, {"cards": [{**one, "name": ""}]}, {"cards": [{**one, "state": "x"}]}, {"cards": [{**one, "files": [["E"]]}]}, {"removed": [5]}):
        (tmp_path / "p.json").write_text(json.dumps({**good, **bad}), encoding="utf-8")
        assert store.load() == Cards(), bad
    assert len(list(tmp_path.glob("p.unusable-*.json"))) == 7


def test_kinds():
    card = Card(1, "x")
    assert [kind_of(card, ["a.mp4"]), kind_of(replace(card, programs=("a",))), kind_of(card), kind_of(replace(card, steps=(PlanStep("a", "learn"),)))] == ["Video", "Code", "Other", "Learning"]
    assert UserProjects is not None


@pytest.mark.parametrize("words, wish", [("put my project on hold", ProjectWish("state", "", "hold")), ("mark project snake as done", ProjectWish("state", "snake", "done")), ("reopen the snake project", ProjectWish("state", "snake", "active")),
                                         ("add this file to the snake project", ProjectWish("add", "snake")), ("take my project off the list", ProjectWish("remove"))])
def test_wishes(words, wish):
    assert understand(words) == wish


@pytest.mark.parametrize("words", ["go to projects", "is the project finished?", "I need to finish my school project about volcanoes", "delete all my projects", "make a project plan", "what is a project"])
def test_no_wishes(words):
    assert understand(words) is None
