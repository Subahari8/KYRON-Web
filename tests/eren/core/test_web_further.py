"""Web L2: "look further", in the real composition over stand-ins for Windows and for the AI model."""

from __future__ import annotations

import json
import logging
from collections.abc import Iterator

import pytest

from eren.ai.web import Asked
from eren.core import web_experience as w
from tests.eren.ai.fake_ollama_server import stop_all
from tests.eren.core.test_web_composition import guarded, paths  # noqa: F401 - fixtures
from tests.eren.test_m5_integration import Everything

PROBLEM = "python cannot find the module zebrafinch"


class Model:
    """Answers with ``ideas``; ``asked`` holds every question and whether the coding model was wanted."""

    def __init__(self) -> None:
        self.asked, self.ideas, self.how, self.stopped = [], ["Check the environment.", "Install the module with pip."], Asked.ANSWERED, 0

    def think(self, question, form, coding, may_ask):
        self.asked.append((question, coding))
        if not may_ask():
            return Asked.NOT_ASKED, ""
        return self.how, json.dumps({"ideas": self.ideas}) if self.how is Asked.ANSWERED else ""

    def stop_check(self) -> None:
        self.stopped += 1


@pytest.fixture
def made(guarded, paths, monkeypatch, tmp_path) -> Iterator[Everything]:  # noqa: F811
    one = Everything(monkeypatch, paths, tmp_path / "stand-ins")
    one.model = Model()
    one.eren._experience._research._ai = one.model
    one.eren.start()
    one.eren.set_app("brave", True)
    yield one
    stop_all([one.eren])


def cards(made: Everything) -> list[dict]:
    return made.eren.experience()["cards"]


def opened(made: Everything) -> list[str]:
    return [arguments[-1] for _, arguments in made.programs.started if arguments]


def test_one_source_after_the_other_and_then_an_honest_end(made):
    made.say(PROBLEM)
    made.say("restarting did not help")
    answer = made.say("look further")
    assert "1. Check the environment.\n2. Install the module with pip." in answer.message and "not proven" in answer.message and "help page of Python" in answer.message
    question, coding = made.model.asked[0]
    assert coding and PROBLEM in question and "restarting" in question
    card, = cards(made)
    assert card["state"] == "unresolved" and ("Ideas, not proven", "Check the environment.\nInstall the module with pip.") in card["rows"] and ("Did not help", "restarting") in card["rows"]
    assert "official help page of Python" in made.say("look further").message and opened(made) == []
    made.say("yes")
    assert opened(made) == ["https://docs.python.org/3/"]
    assert f'"{PROBLEM}"' in made.say("look further").message and len(opened(made)) == 1
    assert "nothing was opened" in made.say("no").message and len(opened(made)) == 1
    end = made.say("look further").message
    assert "What did not help: restarting" in end and "the cause is not proven" in end and "I solved it by" in end
    assert len(cards(made)) == 1 and len(made.model.asked) == 1  # nothing was asked twice
    made.model.ideas = ["Check the version."]
    assert "1. Check the version." in made.say("look further").message  # now it begins again, and knows what was said before
    assert "Check the environment." in made.model.asked[1][0]


def test_how_long_something_takes_is_no_solution_for_a_problem(made):
    from shared.storage.experience import Card
    made.eren._experience.experience.put(Card(0, "own", "How long Blender needs to open", "Usually 6 seconds", about="Blender", category="Blender", key="APPS|OPEN|blender|performance", state="verified"))
    made.say("blender needs too long to open")
    assert "similar problem" not in str(made.model.asked) and made.eren._experience._card is None


def test_a_new_problem_takes_the_place_of_the_old_one(made):
    made.say(PROBLEM)
    made.say("look further")
    made.say("lumen export stops at 99 percent, that is wrong")
    assert made.say("idea 1 worked").kind != "experience"
    assert "lumen export stops" in made.say("look further").message and "lumen export stops" in made.model.asked[-1][0]
    assert len(cards(made)) == 2


def test_a_yes_to_the_search_opens_exactly_the_words_that_were_shown(made):
    made.eren._experience._research._ai = None
    made.say("Lumen export stops for zebrafinch.mp4 with error 0x80070005")
    answer = made.say("look further")
    assert '"Lumen export stops for with error 0x80070005"' in answer.message and "leave this computer" in answer.message
    made.say("yes")
    assert opened(made) == ["https://www.google.com/search?q=Lumen+export+stops+for+with+error+0x80070005"]


def test_brave_that_is_off_is_asked_for_as_always(made):
    made.eren.set_app("brave", False)
    made.eren._experience._research._ai = None
    made.say(PROBLEM)
    made.say("look further")
    assert "OFF" in made.say("yes").message and opened(made) == []
    made.say("yes")
    assert opened(made) == ["https://docs.python.org/3/"]


def test_an_idea_is_no_proof_until_the_user_says_which_one_worked(made):
    made.say(PROBLEM)
    made.say("look further")
    assert made.say("that worked").message == w.WHICH_IDEA and cards(made)[0]["state"] == "unresolved"
    assert "did not help" in made.say("idea 1 did not help").message and ("Did not help", "Check the environment.") in cards(made)[0]["rows"]
    made.say("the second idea worked")
    card, = cards(made)
    assert card["state"] == "verified" and card["fields"]["solution"] == "Install the module with pip." and not any(name.startswith("Ideas") for name, _ in card["rows"])
    assert made.say("idea 1 worked").kind != "experience"


def test_ideas_are_never_carried_out(made):
    made.model.ideas = ["Shut down my PC.", "Open notepad.", "Open brave."]
    made.say(PROBLEM)
    made.say("look further")
    made.say("yes")
    assert made.pc.asked == [] and made.programs.started == []


@pytest.mark.parametrize("how, words, again", [(Asked.BUSY, "answering something else", True), (Asked.STOPPED, "I stopped", True), (Asked.LATE, "too long", False),
                                               (Asked.NO_ANSWER, "no usable idea", False), (Asked.NOT_ASKED, "not available", False)])
def test_without_an_answer_eren_says_so(made, how, words, again):
    made.model.how = how
    made.say(PROBLEM)
    assert words in made.say("look further").message
    made.model.how = Asked.ANSWERED
    assert ("1. Check" in made.say("look further").message) is again


def test_only_harmful_ideas_are_none(made):
    made.model.ideas = ["Delete everything.", "Turn off the firewall."]
    made.say(PROBLEM)
    assert "no usable idea" in made.say("look further").message and "Delete" not in str(cards(made))


def test_a_stop_ends_the_thinking(made):
    think = made.model.think

    def slowly(*arguments):
        assert made.eren._experience.cancel()
        return think(*arguments)
    made.model.think = slowly
    made.say(PROBLEM)
    made.say("look further")
    assert made.model.stopped == 1 and not made.eren._experience.cancel()


def test_it_works_for_a_failure_of_eren_itself_and_for_a_card_by_its_number(made):
    made.programs.shows = False
    made.say("open brave")
    assert "Brave shows no window" in made.say("look further").message
    question, coding = made.model.asked[0]
    assert not coding and "look longer for its window" in question
    number = cards(made)[0]["number"]
    made.say("tell me about rivers")
    assert "help page of Brave" in made.say(f"look further with card {number}").message


@pytest.mark.parametrize("text, answered", [("look further", True), ("look further with card 99", True), ("give me some ideas", False), ("find a solution", False)])
def test_without_a_problem(made, text, answered):
    assert (made.say(text).message == w.WHICH_FURTHER) is answered and made.model.asked == []


def test_nothing_of_it_is_logged(made, caplog):
    caplog.set_level(logging.DEBUG)
    made.model.ideas = ["Feed the zebrafinch well."]
    made.say(PROBLEM)
    for text in ("look further", "look further", "yes", "look further", "yes"):
        made.say(text)
    assert "zebrafinch" not in caplog.text.lower() and "zebrafinch" not in str(made.eren.mission_list()).lower() + str(made.eren.notifications().view()).lower()


# -- habits ----------------------------------------------------------------------------------------------------------------


def three_days(made: Everything, *commands: str, first: int = 0) -> str:
    memory, last = made.eren._experience.experience, ""
    for day in range(first, first + 3):
        memory._now = lambda day=day: 1_790_000_000.0 + day * 86400
        made.programs.shown.clear()
        for command in commands:
            last = made.say(command).message
    return last


def test_eren_offers_to_make_one_command_of_a_habit(made):
    assert "You have done this on three days: open brave and set volume to 40" in three_days(made, "open brave", "set the volume to 40")
    assert made.say("yes").message == w.WHICH_WORDS
    assert "I have learned" in made.say("Start my day").message
    card, = cards(made)
    assert (card["title"], card["fields"]["solution"], card["workflow"]) == ('"start my day"', "open brave and set volume to 40", True)
    assert "three days" not in three_days(made, "open brave", "set volume to 40", first=10)


def test_after_a_no_it_is_never_offered_again(made):
    three_days(made, "open brave", "mute")
    assert made.say("no").message == w.NOT_LEARNED and cards(made) == []
    assert "three days" not in three_days(made, "open brave", "mute", first=10)


@pytest.mark.parametrize("words", ["open brave", "what is the weather?", "I would like to tell you a long story now"])
def test_something_else_instead_of_the_words_is_not_taken(made, words):
    three_days(made, "open brave", "mute")
    made.say("yes")
    made.say(words)
    assert cards(made) == []


def test_searches_and_names_are_never_noted(made):
    three_days(made, "search google for zebrafinch", "find zebrafinch")
    path = made.eren._experience.experience._store._path
    assert not path.exists()  # nothing at all was written
    made.say("mute")
    made.say("find zebrafinch")
    assert path.exists() and b"zebrafinch" not in path.read_bytes()
