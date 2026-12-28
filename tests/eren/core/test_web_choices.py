"""Web IX-1 to IX-10: EREN leads with options, in the real composition. OBS and the AI are stand-ins; names are invented."""

from __future__ import annotations

import json
import logging
import time

import pytest

from eren.core import web_facade as f
from eren.core import web_new_plan as n
from eren.core import web_projects as p
from eren.core.contracts import ErenRequest, ResultStatus
from eren.core.web_choices import BACK, CANCEL, Choices, Menu, Option, without_the_words, yes_or_no
from eren.core.web_offers import is_command
from eren.core.web_places import At
from eren.engines.projects import NotSaved
from shared.storage.choices import Begun, ChoiceStore
from shared.storage.plans import PlanStep
from tests.eren.ai.fake_ollama_server import wait_for
from tests.eren.core import test_web_plans, test_web_recording
from tests.eren.core.test_web_composition import Results, guarded, paths  # noqa: F401 - fixtures

obs = test_web_recording.made  # with OBS and the present project "Wombat film"
home = test_web_plans.made  # with the AI and programs


def labels(made) -> list[str]:
    return [one["label"] for one in made.eren.options()["options"]]


def told(made, request):
    results = Results()
    made.eren.add_observer(results)
    number = made.eren.submit(request)
    assert wait_for(lambda: any(one.request_id == number for one in results.results), 30)
    return next(one for one in results.results if one.request_id == number)


def click(made, label: str | int):
    now = made.eren.options()
    at = label if isinstance(label, int) else labels(made).index(label)
    return told(made, made.eren.click(now["number"], at))


def at(made, place: str) -> None:
    """The page is there now."""
    made.eren.home("at " + json.dumps({"place": place, "tab": "galaxy", "folder": "", "item": 0}))
    assert wait_for(lambda: {one.casefold() for one in labels(made)} >= {one.label.casefold() for one in made.eren._main_options()}, 5)


@pytest.fixture
def lead(obs):
    """EREN leads, as for the user."""
    obs.eren.talk(False)
    obs.eren._plans.new_plan = obs.new_plan
    test_web_recording.ready(obs)
    obs.eren._choices.renew()
    return obs


@pytest.fixture
def coder(home):
    home.eren.talk(False)
    home.eren._plans.new_plan = home.new_plan
    home.eren._choices.renew()
    return home


# -- the Owner's three sentences ----------------------------------------------------------------------------------------


def test_new_record_plan_test_1(lead):
    asked = lead.say("New record plan Test 1")
    assert labels(lead) == ["New recording plan \"Test 1\"", "Record for \"Test 1\""] and asked.message == f.NOT_SURE
    assert "What do you want to record?" in click(lead, 0).message and lead.projects.named("Test 1") is None  # nothing is made yet


def test_record_snake_game_2_keeps_its_name(lead):
    """The Owner's test: this made a recording for the project that was open."""
    lead.say("Record snake game  2")
    assert labels(lead)[0] == "Record for \"snake game 2\"" and lead.projects.present().name == "Wombat film"
    ready = click(lead, 0)
    assert ready.message.startswith("Ready for recording \"snake game 2\"") and lead.projects.present().name == "snake game 2" and not lead.obs.active


def test_a_known_project_is_not_asked_about(lead):
    lead.projects.add("Snake game")
    lead.projects.add("Emu tour")
    assert lead.say("record snake game").message.startswith("Ready for recording \"Snake game\"")


def test_lets_plan_a_recording(lead):
    lead.projects.set_plan(lead.projects.present().number, (PlanStep("Feed it", "home"),))
    assert lead.say("lets plan a recording").message == n.NAME and lead.eren.options()["field"] == "The name of the project"


def test_what_was_learned_wrongly_does_not_forget_the_name(lead):
    lead.eren._experience.experience.learn("record snake game 2", "start recording", worked=True)
    lead.say("record snake game 2")
    assert "Record for \"snake game 2\"" in labels(lead)
    assert not any("snake game 2" in one["title"] and one["state"] == "declined" for one in lead.eren.experience()["cards"])


# -- own words -----------------------------------------------------------------------------------------------------------


def test_own_words_lead_to_options_and_a_good_one_is_learned(home):
    made = home
    made.eren.talk(False)
    asked = []

    class Model:
        def think(self, question, form, coding, may_ask, limit):
            asked.append(question)
            known = [line.partition(". ")[2].partition(" (")[0] for line in question.splitlines() if line[:1].isdigit()]
            from eren.ai.web import Asked
            return Asked.ANSWERED, json.dumps({"numbers": [known.index("mute") + 1, 999, known.index("decrease volume") + 1, True]})

        def stop_check(self):
            pass
    made.eren._guesser._ai = Model()
    said = made.say("my ears hurt")
    assert said.kind == "control" and labels(made) == ["Mute", "Decrease volume", "Ask the local AI"] and len(asked) == 1 and not made.speakers.device.silent
    done = click(made, "Mute")
    assert done.kind == "sound" and made.speakers.device.silent and "Next time I do this at once when you say \"my ears hurt\"." in done.message
    made.say("unmute")
    assert made.say("my ears hurt").kind == "sound" and len(asked) == 1


def test_the_ai_answers_only_when_it_was_chosen_and_until_the_talk_ends(coder):
    first = coder.say("what is a black hole")
    assert first.kind == "control" and first.message == f.NO_COMMAND and labels(coder)[0] == "Ask the local AI"
    assert click(coder, 0).kind == "chat"
    assert labels(coder)[:2] == ["End talk", "Write that down"] and coder.say("and a white one").kind == "chat"  # the talk goes on
    assert coder.say("mute").kind == "sound" and labels(coder)[0] == "End talk"
    assert click(coder, "End talk").message == f.TALK_ENDED and coder.say("and a red one").kind == "control"


# -- back, cancel, confirm, and what is old -----------------------------------------------------------------------------


def test_back_shows_the_menu_before_and_undoes_nothing(lead):
    at(lead, "projects")
    click(lead, "Put it on hold")
    assert lead.projects.present().state == "hold"
    click(lead, "New plan")
    assert labels(lead) == ["Coding", "Recording", "Editing", "Recording and editing", "Something else"] and lead.eren.options()["cancel"] and not lead.eren.options()["back"]
    click(lead, "Recording")
    assert click(lead, BACK).message == n.WHICH_KIND and labels(lead)[0] == "Coding"
    click(lead, "Editing")
    assert lead.say("BACK").message == n.WHICH_KIND and lead.say("back").message == f.BACK_TO_THE_START
    assert "Open it again" in labels(lead) and lead.projects.present().state == "hold"  # what was done stays


@pytest.mark.parametrize("way", ["click", "cancel", "no", "never mind"])
def test_cancel(lead, way):
    click(lead, "New plan")
    assert (click(lead, CANCEL) if way == "click" else lead.say(way)).message == f.CANCELLED
    assert "New plan" in labels(lead) and not lead.eren.options()["asks"] and lead.say("stop").message == f.NOTHING_RUNNING


def test_old_options_do_nothing(lead):
    at(lead, "projects")
    now = lead.eren.options()
    hold = lead.eren.click(now["number"], labels(lead).index("Put it on hold"))
    lead.say("mute")
    lead.say("show my recordings")  # other options now
    click(lead, "New plan")
    assert told(lead, hold).message == f.OLD_OPTIONS and lead.projects.present().state == "active"
    assert labels(lead)[0] == "Coding" and lead.eren.click(now["number"], 0) is None and lead.eren.click(lead.eren.options()["number"], 99) is None


def test_a_dangerous_question_is_asked_with_confirm_and_a_harmless_one_with_yes(lead):
    asked = lead.say("shut down my pc")
    assert labels(lead) == ["Confirm", "Cancel"] and "answer yes or no" in asked.message and "answer yes or no" not in without_the_words(asked.message)
    click(lead, "Cancel")
    assert lead.pc.asked == [] and lead.say("confirm").message != "" and lead.pc.asked == []
    assert [one.label for one in yes_or_no("Shall I run it?", "question: hint").options] == ["Yes", "No"] and [one.label for one in yes_or_no("?", "something new").options] == ["Confirm", "Cancel"]


def test_confirm_as_a_word_is_the_yes_and_counts_once(lead):
    lead.say("delete my plan")
    lead.projects.set_plan(lead.projects.present().number, (PlanStep("Feed it", "home"),))
    lead.say("delete my plan")
    assert labels(lead) == ["Confirm", "Cancel"]
    lead.say("CONFIRM")
    assert lead.projects.present().steps == ()


def test_a_question_that_is_over_is_not_given_to_the_ai(lead):
    lead.say("shut down my pc")
    lead.eren._power._clock = lambda: time.monotonic() + 100_000
    assert click(lead, "Confirm").message == f.QUESTION_OVER and lead.pc.asked == []


def test_a_command_works_in_the_middle_of_a_menu(lead):
    click(lead, "New plan")
    assert lead.say("mute").kind == "sound" and not lead.eren.options()["asks"]


# -- every option works ----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["Wombat film", "project", "on hold", "2", "Quokka's \"best\" clips", "new project", "mute", "x in develop"])
def test_every_option_of_the_main_menus_is_understood(lead, name):
    number = lead.projects.present().number
    lead.projects.rename(number, name)
    lead.projects.add("Another")
    lead.projects.use(number)
    kept = lead.projects.card(number).name
    for place in ("home", "projects", "record", "create", "develop", "learn", "system"):
        at(lead, place)
        for one in lead.eren._choices._shown:
            assert (one.do is None) != (one.says == ""), one
            if one.says and one.says != "Stop the program":
                assert is_command(one.says) or one.says in ("cancel recording", "What have you learned?", "New note", "write that down") or lead.eren._writer is not None, one
        assert "Another workspace" in labels(lead) and 3 <= len(labels(lead)) <= 20
    at(lead, "projects")
    click(lead, "Another project")
    click(lead, "Another")
    assert lead.projects.present().name == "Another"
    click(lead, "Another project")
    click(lead, kept)
    assert lead.projects.present().number == number


def test_the_menu_of_record_follows_the_recording(lead):
    at(lead, "record")
    assert labels(lead)[0] == "Get ready for recording"
    assert click(lead, 0).message == test_web_recording.READY and labels(lead)[:2] == ["Start now", "Not now"] and not lead.obs.active  # only the user starts it
    lead.obs.begin()  # with their own key
    assert wait_for(lambda: labels(lead)[:1] == ["Set a mark"], 5)
    assert labels(lead)[:4] == ["Set a mark", "Private part begins", "Pause", "Stop the recording"]
    click(lead, "Set a mark")
    click(lead, "Private part begins")
    assert "Private part ends" in labels(lead)
    click(lead, "Pause")
    assert wait_for(lambda: "Go on" in labels(lead), 5)
    click(lead, "Go on")
    assert "is saved" in click(lead, "Stop the recording").message and not lead.obs.active and "Show my recordings" in labels(lead)


def test_no_project_is_open(lead):
    lead.projects.remove(lead.projects.present().number)
    lead.projects.add("Emu tour")
    lead.projects.remove(lead.projects.present().number)
    lead.projects.add("Quokka")
    lead.projects._known = lead.projects._known.__class__(lead.projects._known.cards, 0, lead.projects._known.last)
    asked = lead.say("start recording")
    assert labels(lead) == ["Quokka", "Without a project"] and lead.eren.options()["field"] and "What is the name" in asked.message
    assert lead.say("Zebra day").message.startswith("Ready for recording \"Zebra day\"")


def test_shortcuts_and_workspaces(lead):
    at(lead, "home")
    click(lead, "My shortcuts")
    assert "Check your health" in labels(lead)
    assert click(lead, BACK).message == f.BACK_TO_THE_START
    click(lead, "Another workspace")
    click(lead, "Record")
    assert lead.eren.place_to_go()[1] == "record"


def test_a_failure_to_save_is_told(lead, monkeypatch):
    def broken(*_a, **_k):
        raise NotSaved("x")
    monkeypatch.setattr(lead.projects, "set_state", broken)
    said = click(lead, "Put it on hold")
    assert said.message == f.NOT_SAVED and said.status is ResultStatus.UNSUPPORTED


# -- off the list, by the exact name (IX-5) ---------------------------------------------------------------------------------


def test_only_the_exact_name_takes_a_project_off_the_list(lead):
    at(lead, "projects")
    asked = click(lead, "Take a project off the list")
    assert "\u2022 Wombat film" in asked.message and "cannot come back" in asked.message
    for nearly in ("wombat film", "Wombat", "yes please do", "confirm it", "Wombat film 2"):
        assert lead.say(nearly).message.startswith("You have no project with exactly this name") and lead.projects.named("Wombat film")
    assert lead.say("Wombat film").message == p.REMOVED.format(name="Wombat film") and lead.projects.named("Wombat film") is None


@pytest.mark.parametrize("words", ["no", "cancel", "back"])
def test_nothing_is_taken_off_after_a_no(lead, words):
    at(lead, "projects")
    click(lead, "Take a project off the list")
    lead.say(words)
    lead.say("Wombat film")
    assert lead.projects.named("Wombat film") is not None


def test_new_project_without_a_plan(lead):
    at(lead, "projects")
    click(lead, "New project")
    assert "already" in lead.say("wombat film").message
    assert lead.say("Emu \u00fc tour").message == p.MADE_NOW.format(name="Emu \u00fc tour") and lead.projects.present().name == "Emu \u00fc tour"


# -- the briefing ------------------------------------------------------------------------------------------------------------


def test_the_briefing_leads_to_what_can_be_done(lead):
    number = lead.projects.present().number
    lead.projects.set_plan(number, (PlanStep("Get OBS ready", "record"), PlanStep("Look at it", "record")))
    lead.eren._greeted = False
    results = Results()
    lead.eren.add_observer(results)
    lead.eren.home("hello")
    assert "Can we switch to Record" in results.results[-1].message
    assert labels(lead)[:4] == ["Continue with the plan", "Not now", "Change the plan", "New plan"] and "Put it on hold" in labels(lead)
    there = click(lead, "Continue with the plan")
    assert "We are in Record now. Step 1: Get OBS ready." in there.message and labels(lead)[:2] == ["Get ready for recording", "Step 1 is done"]
    assert "Shall we go on with step 2" in click(lead, "Step 1 is done").message or lead.projects.card(number).steps[0].state == "done"


# -- the engine alone ---------------------------------------------------------------------------------------------------------


def test_an_answer_beside_does_not_take_a_question_away():
    one = Choices()
    one.main = lambda: (Option("Main", "main"),)
    asked = Menu("?", (Option("Yes", "yes"),))
    one.present(asked)
    number = one.number
    one.present(None, beside=True)
    one.renew()
    assert one.menu is asked and one.number == number
    one.present(None)
    assert [each["label"] for each in one.view()["options"]] == ["Main"]


def test_the_number_changes_exactly_with_what_the_user_sees():
    one, calls = Choices(), []
    now = [Option("A", "a", do=None)]
    one.main, one.changed = lambda: tuple(now), lambda: calls.append(1)
    one.renew()
    first = one.number
    one.renew()
    assert one.number == first and len(calls) == 1
    now[0] = Option("A", "a", hint="for another project")
    one.renew()
    assert one.number == first + 1 and len(calls) == 2
    now.append(Option("a", "twice"))
    one.renew()
    assert one.number == first + 1


def test_a_part_that_fails_leaves_no_options_and_no_harm(caplog):
    one = Choices()

    def broken():
        raise RuntimeError("Wombat secret")
    one.main = broken
    with caplog.at_level(logging.ERROR):
        one.renew()
    assert one.view()["options"] == [] and "Wombat" not in caplog.text


# -- private --------------------------------------------------------------------------------------------------------------------


def test_no_name_is_logged_or_kept(lead, caplog, paths):  # noqa: F811
    with caplog.at_level(logging.DEBUG):
        lead.say("record Zebrafinch secret")
        click(lead, 0)
        lead.say("new recording plan Quokka secret")
        click(lead, 0)
        click(lead, "Gameplay")
    assert "ecret" not in caplog.text and "ecret" not in paths.choices.read_text(encoding="utf-8")
    assert json.loads(paths.choices.read_text(encoding="utf-8")) == {"format": 1, "kind": "recording", "answers": ["gameplay"], "project": 0}


@pytest.mark.parametrize("content", ["", "{}", "[]", '{"format": 1, "kind": "Wombat film", "answers": [], "project": 0}', '{"format": 9, "kind": "coding", "answers": [], "project": 0}', '{"format": 1, "kind": "coding", "answers": ["a", 2], "project": 0}'])
def test_an_unusable_file_counts_as_none(tmp_path, content):
    (tmp_path / "choices.json").write_text(content, encoding="utf-8")
    assert ChoiceStore(tmp_path / "choices.json").load() == Begun()


def test_only_fixed_words_are_saved(tmp_path):
    for wrong in (Begun("My film"), Begun("coding", ("a b",)), Begun("coding", (), -1), Begun("coding", ("a",) * 9)):
        with pytest.raises(ValueError):
            ChoiceStore(tmp_path / "choices.json").save(wrong)
    assert not (tmp_path / "choices.json").exists()
    ChoiceStore(tmp_path / "choices.json").save(Begun("coding", ("new",), 3))
    assert ChoiceStore(tmp_path / "choices.json").load() == Begun("coding", ("new",), 3)
    assert At().place == "home" and ErenRequest("x").text == "x"


@pytest.mark.parametrize("way", [BACK, CANCEL, "back"])
def test_a_question_is_over_after_back_or_cancel(lead, way):
    at(lead, "home")
    if way == CANCEL:
        lead.projects.remove(lead.projects.present().number)
        lead.say("start recording")  # asks for the name of a project
        click(lead, CANCEL)
        lead.say("Zebra day")
        assert lead.projects.named("Zebra day") is None
        return
    click(lead, "My shortcuts")
    assert "Shall I prepare recording" in click(lead, "Gaming mode").message
    (click(lead, way) if way == BACK else lead.say(way))
    assert "Check your health" in labels(lead)
    assert "Ready for recording" not in lead.say("yes").message and not lead.eren._recording.ready


def test_while_the_ai_works_the_answered_menu_is_gone(coder):
    import threading
    coder.split.gate = threading.Event()
    click(coder, "New plan")
    click(coder, "Something else")
    coder.say("Finch week")
    coder.eren.submit(ErenRequest("learn about zebrafinches"))
    assert wait_for(lambda: len(coder.split.asked) == 1, 10)
    assert not coder.eren.options()["asks"] and "New plan" in labels(coder)
    coder.split.gate.set()
