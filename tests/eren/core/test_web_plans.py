"""Web EH-2: the briefing on Home and the user's plan, in the real composition; only the AI is a stand-in. Everything is invented."""

from __future__ import annotations

import json
import logging
import re
import threading
import time
from collections.abc import Iterator

import pytest

from eren.ai.web import Asked
from eren.conversation.home import goal_in, no_plans, plan_wish
from eren.core import web_plans as w
from eren.core.contracts import ResultStatus
from eren.core.web_places import At
from shared.storage.user_projects import CardStore
from shared.storage.plans import Kept, PlanStep, PlanStore, UserPlan
from tests.eren.ai.fake_ollama_server import stop_all
from tests.eren.core.test_web_composition import Results, guarded, paths  # noqa: F401 - fixtures
from tests.eren.core.test_web_programs import JOKE, Writing, pytestmark  # noqa: F401

GOAL = "I want to make a zebrafinch game and a video about it"
STEPS = [("Make a small zebrafinch game", "develop"), ("Record the gameplay", "record"), ("Upload the video", "create")]


class Splitting:
    """Splits every goal as the test wants, and plans programs like the other stand-in."""

    def __init__(self, writer) -> None:
        self.writer, self.steps, self.how, self.asked, self.gate, self.stopped = writer, STEPS, [Asked.ANSWERED], [], None, 0

    def think(self, question, form, coding, may_ask, limit):
        assert not coding and limit == w.THINK_SECONDS
        self.asked.append(question)
        if self.gate is not None:
            self.gate.wait(10)
            return Asked.STOPPED, ""
        how = self.how.pop(0) if len(self.how) > 1 else self.how[0]
        return how, json.dumps({"name": "Zebrafinch video", "steps": [{"what": what, "where": where} for what, where in self.steps]}) if self.steps else "nonsense"

    def stop_check(self) -> None:
        self.stopped += 1
        if self.gate is not None:
            self.gate.set()


class Home(Writing):
    def __init__(self, monkeypatch, held, folder) -> None:  # noqa: F811
        super().__init__(monkeypatch, held, folder)
        self.plans, self.places = self.eren._plans, self.eren._places
        self.split = self.plans._ai = Splitting(self.ai)
        self.file, self.cards_file = held.plans, held.user_projects
        self.waiting = 0
        self.plans._shared = lambda: self.waiting

    def states(self) -> list[str]:
        card = self.card()
        return [one.state for one in card.steps] if card is not None else []

    def card(self):
        """The present project as it is on the disk."""
        kept = CardStore(self.cards_file).load()
        return next((one for one in kept.cards if one.number == kept.present), None)

    def planned(self):
        self.say("make a plan: " + GOAL)
        return self.say("yes")

    def hello(self) -> str:
        results = Results()
        self.eren.add_observer(results)
        self.eren._greeted = False
        number = self.eren.home("hello")["request"]
        assert [one.request_id for one in results.results] == [number] and number > 0
        return results.results[0].message


@pytest.fixture
def made(guarded, paths, monkeypatch, tmp_path) -> Iterator[Home]:  # noqa: F811
    one = Home(monkeypatch, paths, tmp_path / "stand-ins")
    yield one
    stop_all([one.eren, one.ollama])


def test_from_the_briefing_to_a_plan_and_through_the_workspaces(made):
    first = made.hello()
    assert re.match(r"Good (morning|afternoon|evening)\. KYRON is ready\.\nNothing is unfinished\.\nWhat are your plans for today\?$", first)
    plan = made.say(GOAL)
    assert plan.kind == "plan" and "1. \u2610 Make a small zebrafinch game (Develop)" in plan.message and "3. \u2610 Upload the video (outside of KYRON)" in plan.message
    assert plan.message.endswith("Please answer yes or no, or tell me what should be different.") and made.card() is None
    kept = made.say("yes")
    assert made.states() == ["open"] * 3 and "Can we switch to Develop for step 1: Make a small zebrafinch game? Please answer yes or no." in kept.message
    assert made.eren.place_to_go() == (0, "")  # nothing moves before the yes
    there = made.say("yes")
    assert made.eren.place_to_go() == (1, "develop") and there.message.startswith("We are in Develop now. Step 1: Make a small zebrafinch game.") and "Shall I begin with it?" in there.message
    program = made.say("yes")  # EREN's usual plan for a program, which needs its own yes
    assert "It shows a joke." in program.message and "Shall I write it?" in program.message and made.ai.told == [] and program.kind == "code"
    written = made.say("yes")
    assert made.text() == JOKE + "\n" and written.message.endswith("Is step 1 of your plan done with this? Please try it first, and then answer yes or no.")
    assert made.states() == ["open"] * 3  # only the user can say so
    assert "Can we switch to Record for step 2" in made.say("yes").message and made.states() == ["done", "open", "open"]
    record = made.say("yes")
    assert made.eren.place_to_go() == (2, "record") and "start recording" in record.message and "step done" in record.message
    outside = made.say("step done")
    assert "Shall we go on with step 3: Upload the video?" in outside.message and made.states() == ["done", "done", "open"]
    assert "outside of KYRON" in made.say("yes").message and made.eren.place_to_go() == (2, "record")
    asked = made.say("done")
    assert "All steps of \"Zebrafinch video\" are done. Is the project finished?" in asked.message and made.card().state == "active"
    assert "\"Zebrafinch video\" is finished, well done." in made.say("yes").message and made.card().state == "done" and made.card().programs == ("joke box",)
    assert [one.text for one in made.card().history][:3] == ["Project begun", "Program added: joke box", "Step done: Make a small zebrafinch game"]


def test_the_next_start_goes_on_where_it_was(made):
    made.planned()
    made.say("no")
    made.say("step 1 is done")
    made.waiting = 2
    told = made.hello()
    assert "2 new files wait in the Shared Workspace. Say \"take my shared files\"." in told and "1 of 3 steps is done." in told
    assert told.endswith("Can we switch to Record for step 2: Record the gameplay? Please answer yes or no.")
    assert "We are in Record now." in made.say("yes").message and made.eren.place_to_go()[1] == "record"


def test_the_briefing_is_given_once_and_only_while_eren_runs(made):
    assert made.eren.home("hello")["request"] > 0 and made.eren.home("hello")["request"] == 0
    with pytest.raises(ValueError):
        made.eren.home("goodbye")
    made.eren.stop()
    made.eren._greeted = False
    assert made.eren.home("hello")["request"] == 0


@pytest.mark.parametrize("words", ["what a nice day", "mute", "go to learn", "show my programs"])
def test_a_yes_after_something_else_does_nothing_of_the_plan(made, words):
    made.say("make a plan: " + GOAL)
    made.say(words)
    before = made.eren.place_to_go()
    made.say("yes")
    assert made.states() == [] and made.eren.place_to_go() == before


def test_stop_is_a_no(made):
    made.planned()
    made.say("stop")
    made.say("yes")
    assert made.eren.place_to_go() == (0, "")


def test_a_question_of_another_part_is_over_when_a_plan_asks(made):
    made.say("shut down my pc")
    made.say("make a plan: " + GOAL)
    assert "I have kept the plan." in made.say("yes").message and set(made.done().values()) == {0}
    made.say("write a program that shows a joke")
    asked = made.say("show my plan")
    assert "Can we switch to Develop" in asked.message
    assert "We are in Develop now." in made.say("yes").message and made.ai.told == []


def test_no_and_another_wish_for_the_plan(made):
    made.say("make a plan: " + GOAL)
    made.say("without the upload")
    assert "without the upload" in made.split.asked[-1] and GOAL in made.split.asked[-1] and made.states() == []
    assert made.say("no").message == w.NOT_KEPT and made.states() == []


def test_a_changed_plan_keeps_what_is_done_and_a_new_one_is_a_project_of_its_own(made):
    made.planned()
    made.say("step 1 is done")
    asked = made.say("change the plan: without the upload")
    assert "new project" not in asked.message and "1. \u2611 Make a small zebrafinch game" in asked.message
    made.say("no")
    assert made.states() == ["done", "open", "open"]
    made.split.steps = STEPS[:2]
    made.say("change the plan: without the upload")
    assert w.KEPT_CHANGED in made.say("yes").message and made.states() == ["done", "open"] and len(CardStore(made.cards_file).load().cards) == 1
    asked = made.say("make a plan: " + GOAL)
    assert "It becomes a new project. \"Zebrafinch video\" stays as it is." in asked.message and "\u2611" not in asked.message
    made.say("yes")
    kept = CardStore(made.cards_file).load()
    assert [one.name for one in kept.cards] == ["Zebrafinch video", "Zebrafinch video 2"] and made.states() == ["open", "open"] and kept.cards[0].steps[0].state == "done"
    assert "Also open: Zebrafinch video. Say for example \"open project Zebrafinch video\"." in made.hello()


def test_a_question_belongs_to_its_project_also_if_the_page_shows_another_one(made):
    made.planned()
    first = made.card().number
    made.say("show my plan")
    made.eren.home("projects new Other")
    assert made.card().number != first
    made.say("yes")
    assert made.card().number == first and made.eren.place_to_go()[1] == "develop"


def test_the_one_plan_from_before_is_taken_over_once(made):
    made.cards_file.unlink(missing_ok=True)
    PlanStore(made.file).save(Kept(UserPlan("Old plan", "goal", (PlanStep("One", "home", "done"), PlanStep("Two", "record"))), None, 1.0))
    made.plans._projects._known = None
    assert "Your plan \"Old plan\": 1 of 2 steps is done." in made.hello() and PlanStore(made.file).load().plan is None
    made.plans._projects._known = None
    assert made.card().name == "Old plan" and len(CardStore(made.cards_file).load().cards) == 1


def test_steps_are_left_out_opened_again_and_the_plan_is_deleted_after_a_yes(made):
    made.planned()
    assert "Step 2 is left out." in made.say("skip step 2").message and made.states() == ["open", "skipped", "open"]
    assert "Step 2 is open again." in made.say("step 2 is not done").message and made.states() == ["open"] * 3
    assert made.say("step 9 is done").message == "Your plan has no step 9."
    assert "2. \u2610 Record the gameplay (Record)" in made.say("show my plan").message
    assert "Shall I delete the plan of" in made.say("delete my plan").message and made.states() == ["open"] * 3
    made.say("no")
    assert made.states() == ["open"] * 3
    made.say("delete my plan")
    assert made.say("yes").message == w.DELETED and made.states() == []


def test_next_asks_first_whether_the_present_step_is_done(made):
    made.planned()
    made.say("yes")  # in Develop, at step 1
    assert made.say("next step").message == "Is step 1 done: Make a small zebrafinch game? Please answer yes or no."
    assert "stays open" in made.say("no").message and made.states() == ["open"] * 3
    made.say("next step")
    made.say("yes")
    assert made.states() == ["done", "open", "open"]


@pytest.mark.parametrize("step", ["Shut down my PC", "Delete the file budget.txt", "Open notepad", "Close this window"])
def test_a_step_is_never_done_as_a_command(made, step):
    made.split.steps = [(step, "system")]
    made.planned()
    told = made.say("yes")
    assert "Shall" not in told.message and set(made.done().values()) == {0}
    made.say("yes")
    assert set(made.done().values()) == {0}


def test_without_a_plan(made):
    for words in ("show my plan", "go on with my plan", "delete my plan"):
        assert made.say(words).message == w.NO_PLAN
    assert made.say("done").kind != "plan" and made.say("next step").kind != "plan"
    assert made.say("new plan").message == w.WHAT_GOAL
    assert "Shall I keep it?" in made.say(GOAL).message


def test_the_question_for_plans_waits_only_for_the_next_talk(made):
    made.hello()
    made.say("mute")  # a command in between
    assert made.say("no plans yet").message == w.REST
    made.hello()
    made.say("how are you")
    assert made.say(GOAL).kind != "plan" and made.split.asked == []


def test_the_ai_is_busy_away_or_answers_nonsense(made):
    made.split.how = [Asked.BUSY, Asked.ANSWERED]
    assert "Shall I keep it?" in made.say("make a plan: " + GOAL).message and len(made.split.asked) == 2
    made.split.how = [Asked.NO_ANSWER]
    assert made.say("make a plan: " + GOAL).message == w.NO_AI
    made.split.how, made.split.steps = [Asked.ANSWERED], None
    assert made.say("make a plan: " + GOAL).message == w.NO_USE
    made.eren._modes._mode = "gaming"
    asked = len(made.split.asked)
    assert made.say("make a plan: " + GOAL).message == w.GAMING and len(made.split.asked) == asked


def test_stop_ends_making_a_plan_and_commands_go_on_meanwhile(made):
    from eren.core.contracts import ErenRequest
    made.split.gate = threading.Event()
    results = Results()
    made.eren.add_observer(results)
    number = made.eren.submit(ErenRequest("make a plan: " + GOAL))
    end = time.monotonic() + 5
    while not made.split.asked and time.monotonic() < end:
        time.sleep(0.01)
    assert made.eren.progress() == "Making a plan"
    assert made.say("where am I").kind == "place"
    assert made.eren.cancel_answer(number)
    while not any(one.request_id == number for one in results.results) and time.monotonic() < end:
        time.sleep(0.01)
    assert next(one for one in results.results if one.request_id == number).message == w.STOPPED and made.eren.progress() == ""
    made.say("yes")
    assert made.states() == []


def test_a_program_that_could_not_be_finished_is_told_once_and_can_be_tried_again(made):
    made.written("raise ValueError('invented')")
    assert "The program \"joke box\" is not finished. Say \"try joke box again\"." in made.hello()
    assert "not finished" not in PlanStore(made.file).load().__repr__() and PlanStore(made.file).load().program is None
    made.ai.codes = [JOKE]
    assert "Shall I write it?" in made.say("try joke box again").message
    made.say("yes")
    assert made.text() == JOKE + "\n" and "not finished" not in made.hello()


def test_a_program_is_unfinished_while_it_is_written_but_not_after_stop(made):
    made.say("write a program that shows a joke")
    made.ai.gate = threading.Event()
    from eren.core.contracts import ErenRequest
    made.eren.submit(ErenRequest("yes"))
    end = time.monotonic() + 5
    while PlanStore(made.file).load().program is None and time.monotonic() < end:
        time.sleep(0.01)
    assert PlanStore(made.file).load().program == ("joke box", "write a program that shows a joke")  # KYRON could end now
    made.eren._writer.cancel()
    made.ai.gate.set()
    while PlanStore(made.file).load().program is not None and time.monotonic() < end:
        time.sleep(0.01)
    assert PlanStore(made.file).load().program is None


def test_failed_work_is_told_until_it_has_worked(made):
    now = time.time()

    class Missions:
        def view(self, limit):
            return None
    ended = [{"what": "Open a file", "result": "done", "began": now - 10}, {"what": "Open a folder", "result": "failed", "began": now - 20},
             {"what": "Open a file", "result": "failed", "began": now - 30}, {"what": "Move downloads", "result": "failed", "began": now - 9 * w.DAY}]
    made.plans._missions, before = Missions(), w.shown
    w.shown = lambda view: {"ended": ended}
    try:
        assert "This did not work: Open a folder. Mission Center shows why." in made.hello()
        assert "This did not work" not in made.hello()  # told already
        assert "This did not work: Open a folder." in made.say("what is unfinished").message
    finally:
        w.shown = before


def test_a_file_that_cannot_be_used_or_saved(made, monkeypatch):
    made.planned()
    made.cards_file.write_text('{"format": 1, "cards": [{"name": 5}]}', encoding="utf-8")
    made.plans._projects._known = None
    assert made.say("show my plan").message == w.NO_PLAN and (made.file.parent / "user_projects.unusable-1.json").exists()
    made.say("make a plan: " + GOAL)
    monkeypatch.setattr(CardStore, "save", lambda self, kept: (_ for _ in ()).throw(OSError("full")))
    assert made.say("yes").message == w.NOT_SAVED
    made.plans._projects._known = None
    monkeypatch.setattr(CardStore, "load", lambda self: (_ for _ in ()).throw(OSError("locked")))
    assert made.say("show my plan").message == w.UNREADABLE and "What are your plans" in made.hello()


def test_nothing_private_is_in_the_log_or_in_a_mission(made, caplog):
    caplog.set_level(logging.DEBUG)
    made.planned()
    made.say("yes")
    made.say("yes")
    made.say("yes")
    made.hello()
    assert "zebrafinch" not in caplog.text.casefold() and "joke" not in caplog.text.casefold()
    assert "zebrafinch" not in json.dumps(made.eren.mission_list()).casefold()


def test_the_store_keeps_everything_and_refuses_what_is_no_plan(tmp_path):
    store = PlanStore(tmp_path / "plans.json")
    kept = Kept(UserPlan("Caf\u00e9", "goal", (PlanStep("One", "outside", "done"), PlanStep("Two", "home"))), ("a", "b"), 12.5)
    assert store.load() == Kept()
    store.save(kept)
    assert store.load() == kept
    good = json.loads((tmp_path / "plans.json").read_text(encoding="utf-8"))
    for change in ({"format": 2}, {"told": "now"}, {"program": ["a"]}, {"plan": {**good["plan"], "steps": []}}, {"plan": {**good["plan"], "steps": [{"what": "x", "where": "moon"}]}},
                   {"plan": {**good["plan"], "steps": good["plan"]["steps"] * 4}}):
        (tmp_path / "plans.json").write_text(json.dumps({**good, **change}), encoding="utf-8")
        assert store.load() == Kept()
    assert len(list(tmp_path.glob("plans.unusable-*.json"))) == 6


@pytest.mark.parametrize("words, what", [("Show my plan", "show"), ("what is unfinished?", "brief"), ("Go on with my plan", "go on"), ("what's next?", "next"), ("I finished step 2", "done"),
                                         ("step 2 is not done yet", "not done"), ("skip step 2", "skip"), ("cancel my plan", "delete"), ("eren, new plan", "new")])
def test_wishes(words, what):
    assert plan_wish(words).what == what


@pytest.mark.parametrize("words", ["go on", "plan b was better", "make a business plan for my shop", "how do planes fly", "delete the file plan.txt", "what a step", "I am done with this world, what now"])
def test_no_wishes(words):
    assert plan_wish(words) is None


def test_goals():
    assert goal_in("record a gameplay and edit it") and goal_in("I'd like to sort my photos") and no_plans("nothing today")
    for words in ("I'm tired", "I want to know why the sky is blue", "what should I do?", "hello there", "make coffee"):
        assert goal_in(words) == "" and not no_plans(words)


def test_the_program_part_is_not_told_when_no_step_was_begun(made):
    made.planned()
    made.places._at = At("develop")
    assert "Is step" not in made.written(JOKE).message


@pytest.mark.parametrize("between", ["show my plan", "make a plan: " + GOAL, "what is unfinished"])
def test_an_old_question_about_shutting_down_does_not_come_back(made, between):
    assert "yes" in made.say("shut down my pc").message
    made.say(between)
    made.say("no")
    made.say("yes")
    made.say("yes")
    assert set(made.done().values()) == {0}
