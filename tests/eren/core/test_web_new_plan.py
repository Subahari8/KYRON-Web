"""Web IX-6: a new plan begins with its type, and EREN plans according to it; in the real composition, with clicks only after the name. Names are invented."""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from eren.core import web_composition
from eren.core import web_new_plan as n
from eren.core import web_plans as w
from eren.core import web_recording as r
from eren.engines.files import SystemFiles
from eren.files.finder import Finder, Workspace
from shared.storage.choices import Begun, ChoiceStore
from shared.storage.plans import PlanStep
from shared.storage.recordings import DONE, Mark, Recording
from tests.eren.ai.fake_ollama_server import stop_all
from tests.eren.core import test_web_plans, test_web_recording
from tests.eren.core.test_web_choices import at, click, coder, home, labels, lead, obs  # noqa: F401 - fixtures
from tests.eren.core.test_web_composition import guarded, paths  # noqa: F401 - fixtures


def steps(made) -> list[tuple[str, str]]:
    return [(one.what, one.where) for one in made.projects.present().steps]


def named(made, kind: str, name: str = "Emu tour"):
    """New plan, its type, and the name that the user writes."""
    click(made, "New plan")
    asked = click(made, kind)
    if "Is the plan for it?" in asked.message:
        click(made, "For a new project")
    return made.say(name)


def recorded(made, number: int, name: str, project: int = 0, folder: str = "") -> None:
    video = made.folder / "videos" / folder / f"{name}.mkv"
    video.parent.mkdir(parents=True, exist_ok=True)
    video.write_bytes(b"video")
    made.recorder._load()
    made.recorder._list = (*made.recorder._list, Recording(number, datetime.now().astimezone().isoformat(), DONE, str(video), 61_000, 5, project, (Mark(1000),), name=name))


def test_a_recording_with_clicks_only_after_the_name(lead):  # noqa: F811
    """The Owner's test of the plan."""
    assert "What do you want to record?" in named(lead, "Recording").message
    assert "How many" in click(lead, "Gameplay").message
    shown = click(lead, "One recording")
    assert shown.message.startswith("This is the plan for \"Emu tour\":\n1. \u2610 Get OBS and the scene ready (Record)\n2. \u2610 Record the gameplay, and set marks with F7 (Record)")
    assert labels(lead) == ["Keep it", "Change it", "Do not keep it"] and lead.projects.named("Emu tour") is None
    click(lead, "Keep it")
    card = lead.projects.present()
    assert card.name == "Emu tour" and card.kind == "recording" and [one.where for one in card.steps] == ["record"] * 3 and lead.eren._plans.new_plan.options() == ()
    click(lead, "Continue with the plan")
    at(lead, "record")
    assert labels(lead)[:2] == ["Get ready for recording", "Step 1 is done"]
    assert "Ready for recording \"Emu tour\"" in click(lead, "Get ready for recording").message
    click(lead, "Step 1 is done")
    assert [one.state for one in lead.projects.present().steps] == ["done", "open", "open"]
    click(lead, "Put it on hold")
    assert lead.projects.present().state == "hold"


def test_a_plan_for_the_open_project_needs_no_name(lead):  # noqa: F811
    click(lead, "New plan")
    assert click(lead, "Recording").message == n.FOR_WHICH.format(name="Wombat film")
    click(lead, "Yes, for this project")
    click(lead, "A tutorial")
    click(lead, "Several recordings")
    click(lead, "Keep it")
    assert lead.projects.present().name == "Wombat film" and "tutorial, part after part" in steps(lead)[1][0] and len(lead.projects.cards()) == 1


@pytest.mark.parametrize("words", ["make a plan", "new plan", "start recording", "new project Quokka", "write this down: feed the emu", "make a snake game", "what is a good name?"])
def test_a_wish_is_no_name(lead, words):  # noqa: F811
    lead.projects.set_plan(lead.projects.present().number, (PlanStep("Feed it", "home"),))
    click(lead, "New plan")
    assert click(lead, "Recording").message == n.NAME
    lead.say(words)
    begun = lead.eren._plans.new_plan._begun
    assert lead.projects.named(words) is None and (begun is None or begun.name != words)


@pytest.mark.parametrize("name", ["", "...", "a" * 61, "\u200b"])
def test_what_is_no_name(lead, name):  # noqa: F811
    assert named(lead, "Recording", name or "\"\"").message == n.NO_NAME
    assert "What do you want to record?" in lead.say("Quokka").message


def test_a_name_that_is_there_already(lead):  # noqa: F811
    lead.projects.set_plan(lead.projects.present().number, (PlanStep("Feed it", "home"),))
    assert "has a plan, too" in named(lead, "Recording", "wombat FILM").message and labels(lead) == ["Another name"]
    lead.projects.add("Empty one")
    click(lead, "Another name")
    lead.say("empty one")
    click(lead, "Use this project")
    click(lead, "Gameplay")
    click(lead, "One recording")
    click(lead, "Keep it")
    assert lead.projects.present().name == "Empty one" and len(lead.projects.cards()) == 2


# -- editing ----------------------------------------------------------------------------------------------------------------


def test_editing_with_recordings_and_an_existing_video(lead, tmp_path):  # noqa: F811
    """The Owner on 2026-12-28: "add existing video in editing too"."""
    recorded(lead, 1, "Emu tour 1")
    recorded(lead, 2, "Emu tour 2")
    intro = lead.space.add("e/Videos/intro.mp4")
    lead.space.add("e/Videos/older clip.mp4", age=5)
    lead.space.add("e/Videos/notes.txt")
    named(lead, "Editing", "Emu film")
    assert labels(lead) == ["My newest recordings", "An existing video", "Pictures", "Music or sound", "I choose them later"]
    click(lead, "My newest recordings")
    assert labels(lead) == ["Emu tour 2", "Emu tour 1"] and lead.eren.options()["options"][0]["hint"] == "1 minute and 1 second, 1 mark"
    assert "Chosen: Emu tour 2." in click(lead, "Emu tour 2").message
    click(lead, "My newest recordings")
    assert labels(lead) == ["Emu tour 1"]  # what is chosen is not offered again
    click(lead, -1)
    click(lead, "An existing video")
    assert labels(lead) == ["intro.mp4", "older clip.mp4", "I write its name"]
    click(lead, "I write its name")
    lead.say("intro")
    click(lead, "intro.mp4")
    assert "Pictures" in labels(lead) and n.NOTHING_THERE in click(lead, "Pictures").message
    click(lead, "That is all")
    click(lead, "A short video")
    click(lead, "Keep it")
    card = lead.projects.present()
    assert steps(lead) == [("Bring in the files: Emu tour 2, intro.mp4", "create"), ("Edit the short video", "create"), ("Export the video", "create"), ("Watch the exported video once", "create")]
    assert card.footage == ("recording:2", str(intro)) and card.files == (("E", "Videos\\intro.mp4"),) and card.kind == "editing"
    click(lead, "Continue with the plan")
    at(lead, "create")
    assert labels(lead)[:4] == ["Open the folder with the files", "Editing Mode", "Show recent videos", "Step 1 is done"]
    assert click(lead, "Open the folder with the files").message == r.SEVERAL_FOLDERS and lead.shown == []
    assert labels(lead) == ["videos", "Videos"]  # both are there, although they have the same name
    click(lead, "Videos")
    assert lead.shown == [intro.parent]
    assert "Editing Mode is on" in click(lead, "Editing Mode").message and lead.eren.mode() == "creation"


def test_a_recording_that_was_moved_is_still_found(lead):  # noqa: F811
    recorded(lead, 1, "Emu tour 1")
    named(lead, "Editing", "Emu film")
    click(lead, "My newest recordings")
    click(lead, "Emu tour 1")
    click(lead, "That is all")
    click(lead, "A long video")
    click(lead, "Keep it")
    lead.recorder._list = ()
    recorded(lead, 1, "Emu tour 1", folder="Emu tour")
    assert lead.eren._plans.show_files(lead.projects.present().footage).message == r.FOLDER_OF and lead.shown[-1].name == "Emu tour"
    lead.recorder._list = ()
    assert lead.eren._plans.show_files(lead.projects.present().footage).message == r.FILES_GONE


def test_videos_of_the_shared_workspace_but_not_twice_the_recordings(lead, tmp_path):  # noqa: F811
    shared = tmp_path / "shared"
    for name in ("phone.mp4", "OBS Recording/Emu tour 1.mkv", "Kyron Lumen Export/old film.mp4"):
        (shared / name).parent.mkdir(parents=True, exist_ok=True)
        (shared / name).write_bytes(b"x")
    find = web_composition._finding(lead.space.files, SystemFiles(Finder((Workspace("Shared", str(shared)),)), lead.space.files.windows))
    assert {one.name for one in find("", "Videos")} == {"phone.mp4", "old film.mp4"} and all(one.found is None for one in find("", "Videos"))


def test_recording_and_editing_is_one_plan(lead):  # noqa: F811
    named(lead, "Recording and editing")
    for answer in ("My screen", "One recording", "A long video", "Keep it"):
        click(lead, answer)
    assert [where for _, where in steps(lead)] == ["record"] * 2 + ["create"] * 4 and steps(lead)[2][0] == "Bring in the recording and its marks"


# -- coding -----------------------------------------------------------------------------------------------------------------


def cards(made):
    return made.eren._cards._projects


def test_a_new_program_from_the_plan(coder):  # noqa: F811
    click(coder, "New plan")
    click(coder, "Coding")
    assert "What shall we do?" in coder.say("Joke club").message
    click(coder, "Make a new program or game")
    coder.say("open a window and show a joke")  # it begins like a command and is none
    click(coder, "Keep it")
    card = cards(coder).present()
    assert card.name == "Joke club" and [one.what for one in card.steps] == ["Write a program: open a window and show a joke", "Try it and tell me what should be different"]
    click(coder, "Continue with the plan")
    plan = coder.say("yes")  # "Shall I begin with it?"
    assert "Shall I write it?" in plan.message and plan.kind == "code" and labels(coder) == ["Confirm", "Cancel"] or labels(coder) == ["Yes", "No"]
    written = coder.say("yes")
    assert "Is step 1 of your plan done with this?" in written.message and labels(coder) == ["Yes", "No"]
    click(coder, "Yes")
    assert cards(coder).present().steps[0].state == "done"


def test_changing_a_program_offers_the_programs(coder):  # noqa: F811
    coder.written()
    cards(coder).cards()
    click(coder, "New plan")
    click(coder, "Coding")
    coder.say("Better jokes")
    click(coder, "Change one of your programs")
    assert labels(coder) == ["joke box"]
    click(coder, "joke box")
    coder.say("tell two jokes")
    click(coder, "Keep it")
    assert cards(coder).present().steps[0].what == "Change joke box: tell two jokes"
    click(coder, "Continue with the plan")
    assert "Begin with it" in labels(coder)
    assert "joke box" in click(coder, "Begin with it").message


def test_without_programs_it_can_only_be_a_new_one(coder):  # noqa: F811
    click(coder, "New plan")
    click(coder, "Coding")
    coder.say("Better jokes")
    assert click(coder, "Fix a mistake in one of your programs").message == f"{n.NO_PROGRAMS}\n{n.WHAT_PROGRAM}"


def test_something_else_is_split_by_the_ai_and_keeps_the_name(coder):  # noqa: F811
    coder.split.steps = [("Read about zebrafinches", "learn"), ("Write a text", "home")]
    click(coder, "New plan")
    click(coder, "Something else")
    assert coder.say("Finch week").message == n.WHAT_ELSE
    shown = coder.say("learn about zebrafinches")
    assert "This is the plan for \"Finch week\":" in shown.message and labels(coder) == ["Keep it", "Change it", "Do not keep it"]
    assert coder.say("yes").kind == "plan" and cards(coder).present().name == "Finch week" and len(coder.split.asked) == 1


def test_only_that_type_asks_the_ai(coder):  # noqa: F811
    for kind, answers in (("Recording", ("Gameplay", "One recording")), ("Editing", ("I choose them later", "A long video"))):
        click(coder, "New plan")
        asked = click(coder, kind)
        if "Is the plan for it?" in asked.message:
            click(coder, "For a new project")
        coder.say(f"{kind} week")
        for answer in answers:
            click(coder, answer)
        click(coder, "Keep it")
    assert coder.split.asked == []


# -- changing ---------------------------------------------------------------------------------------------------------------


def kept(made) -> None:
    made.projects.set_plan(made.projects.present().number, (PlanStep("One", "home", "done"), PlanStep("Two", "record"), PlanStep("Three", "create")))
    at(made, "home")


def test_a_kept_plan_is_changed_with_clicks(lead):  # noqa: F811
    kept(lead)
    click(lead, "Change the plan")
    click(lead, "Leave out a step")
    assert labels(lead) == ["One", "Two", "Three"]
    click(lead, "Two")
    click(lead, "Change it")
    click(lead, "Add a step")
    lead.say("open the window")  # a step may sound like a command
    click(lead, "Outside of KYRON")
    click(lead, "Change it")
    click(lead, "Move a step")
    click(lead, "open the window")
    click(lead, "Before: Three")
    assert [one.what for one in lead.projects.present().steps] == ["One", "Two", "Three"]  # nothing changes before the yes
    click(lead, "Keep it")
    assert [(one.what, one.where, one.state) for one in lead.projects.present().steps] == [("One", "home", "done"), ("open the window", "outside", "open"), ("Three", "create", "open")]


def test_leaving_a_kept_plan_as_it_was(lead):  # noqa: F811
    kept(lead)
    click(lead, "Change the plan")
    click(lead, "Leave out a step")
    click(lead, "One")
    assert click(lead, "Leave it as it was").message == n.AS_BEFORE and len(lead.projects.present().steps) == 3
    lead.say("change my plan")
    assert labels(lead)[0] == "Leave out a step"


def test_the_last_step_stays_and_seven_are_too_many(lead):  # noqa: F811
    number = lead.projects.present().number
    lead.projects.set_plan(number, (PlanStep("One", "home"),))
    at(lead, "home")
    click(lead, "Change the plan")
    click(lead, "Leave out a step")
    assert click(lead, "One").message.startswith(n.LAST)
    lead.projects.set_plan(number, tuple(PlanStep(f"Step {at_}", "home") for at_ in range(6)))
    lead.say("change my plan")
    assert click(lead, "Add a step").message.startswith(n.TOO_MANY)


# -- after a restart -----------------------------------------------------------------------------------------------------------


def test_an_unfinished_plan_goes_on_also_after_a_restart(lead, paths):  # noqa: F811
    lead.projects.set_plan(lead.projects.present().number, (PlanStep("Feed it", "home"),))
    named(lead, "Recording", "Emu tour")
    click(lead, "Gameplay")
    lead.say("mute")  # something else in between
    assert labels(lead)[0] == "Go on with the new recording plan" or "Go on with the new recording plan" in labels(lead)
    assert ChoiceStore(paths.choices).load() == Begun("recording", ("gameplay",), 0)
    lead.eren._plans.new_plan._begun = None  # KYRON has started again: only the file is left
    at(lead, "projects")
    asked = click(lead, "Go on with the new recording plan")
    assert asked.message == n.NAME  # the name is on no disk, so it is asked again
    assert "How many" in lead.say("Emu tour").message  # and what was answered is not
    click(lead, "One recording")
    click(lead, "Do not keep it")
    assert ChoiceStore(paths.choices).load() == Begun() and "Go on with the new recording plan" not in labels(lead)


def test_a_saved_kind_that_is_none_is_ignored(lead, paths):  # noqa: F811
    ChoiceStore(paths.choices).save(Begun("wombats", ("gameplay",), 7))
    assert lead.eren._plans.new_plan.options() == ()
    ChoiceStore(paths.choices).save(Begun("recording", ("wombats", "one"), 7))
    option, = lead.eren._plans.new_plan.options()
    assert option.label == "Go on with the new recording plan" and "What do you want" not in option.hint


def test_old_projects_stay_readable(tmp_path):
    from shared.storage.user_projects import Card, Cards, CardStore
    store = CardStore(tmp_path / "cards.json")
    store.save(Cards((Card(1, "Emu tour"),), 1, 1))
    data = json.loads((tmp_path / "cards.json").read_text(encoding="utf-8"))
    for later in ("kind", "footage"):
        del data["cards"][0][later]
    (tmp_path / "cards.json").write_text(json.dumps(data), encoding="utf-8")
    assert store.load().cards == (Card(1, "Emu tour"),)
    assert stop_all and test_web_plans and test_web_recording and w
