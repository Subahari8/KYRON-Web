"""Web L1: problems of any kind, in the real composition over stand-ins for Windows and, where it says so, a stand-in for Ollama."""

from __future__ import annotations

import json
import logging
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest

from eren.core import web_experience as w
from eren.core.contracts import ErenRequest, FacadeState, ResultStatus
from eren.learning.memory import GONE
from tests.eren.ai.fake_ollama_server import stop_all, wait_for
from tests.eren.core.test_web_composition import guarded, paths  # noqa: F401 - fixtures
from tests.eren.test_m5_integration import Everything

TEACH = "Remember this problem: Python says module not found. Solution: activate the .venv first"


@pytest.fixture
def made(guarded, paths, monkeypatch, tmp_path) -> Iterator[Everything]:  # noqa: F811
    one = Everything(monkeypatch, paths, tmp_path / "stand-ins")
    one.lines = []

    class Watch:
        def on_status(self, status) -> None: ...
        def on_result(self, result) -> None: one.lines.append((result.request_id, result.kind, result.message))
    one.eren.add_observer(Watch())
    one.eren.start()
    say = one.say

    def say_and_wait(text: str):  # a card comes before the answer
        answer, before = say(text), len(one.lines)
        assert wait_for(lambda: one.lines and one.lines[-1][1] != "card" and len(one.lines) >= before)
        return answer
    one.say = say_and_wait
    yield one
    stop_all([one.eren])


def cards(made: Everything) -> list[dict]:
    return made.eren.experience()["cards"]


def told(made: Everything, text: str) -> list[str]:
    """Return the kinds of everything that came as an answer."""
    before = len(made.lines)
    made.say(text)
    return [kind for _, kind, _ in made.lines[before:]]


def test_a_problem_is_kept_and_shown_before_the_answer_when_it_returns(made):
    answer = made.say(TEACH)
    assert (answer.kind, answer.status, answer.message) == ("experience", ResultStatus.COMPLETED, w.PROBLEM_LEARNED)
    card, = cards(made)
    assert (card["title"], card["state"], card["category"], card["workflow"]) == ("Python says module not found", "unverified", "Development", False)
    assert ("Cause", "Not proven") in card["rows"] and ("Evidence", "None yet") in card["rows"] and ("Program", "Python") in card["rows"]
    assert told(made, "python cannot find the module numpy") [0] == "card"
    request, _, line = made.lines[-2]
    assert request == made.lines[-1][0] and "What may help: activate the .venv first" in line and "Not verified yet" in line
    assert set(made.done().values()) == {0}  # a solution is never carried out


@pytest.mark.parametrize("text", ["python is a nice language", "what is a module in python", "open notepad", "remember my module is not found", "it does not work"])
def test_no_card_for_anything_else(made, text):
    made.say(TEACH)
    assert "card" not in told(made, text)


def test_only_the_user_makes_it_verified(made):
    made.say(TEACH)
    assert made.say("that worked").kind != "experience"  # no card was shown yet
    made.say("python cannot find the module numpy")
    assert cards(made)[0]["state"] == "unverified"  # showing it proves nothing
    assert made.say("That worked!").message == w.IT_WORKED.format(solution="activate the .venv first")
    card, = cards(made)
    assert card["state"] == "verified" and ("Evidence", "You said that it worked, last time") in card["rows"] and ("Result", "Worked 1 of 1 time.") in card["rows"]
    assert made.say("that worked").kind != "experience"  # it counts once
    made.say("python cannot find the module numpy")
    assert "What helped" in made.lines[-2][2] and "Verified." in made.lines[-2][2]
    assert made.say("that did not help").message == w.IT_FAILED
    card, = cards(made)
    assert card["state"] == "unverified" and ("Result", "Worked 1 of 2 times.") in card["rows"]


def test_a_later_yes_of_that_kind_means_nothing(made):
    clock = [0.0]
    made.eren._experience._clock = lambda: clock[0]
    made.say(TEACH)
    made.say("python cannot find the module numpy")
    clock[0] = w.SIMILAR_SECONDS
    assert made.say("that worked").kind != "experience" and cards(made)[0]["state"] == "unverified"


def test_the_user_solves_it_and_eren_asks_before_it_keeps_it(made):
    made.say("my lumen export stops at 99 percent")
    assert made.say("restarting Lumen did not help").kind == "experience"
    answer = made.say("I solved it by freeing space on drive C")
    assert "Problem: my lumen export stops at 99 percent" in answer.message and "Solution: freeing space on drive C" in answer.message and cards(made) == []
    assert made.say("yes").message == w.SOLVED_LEARNED
    card, = cards(made)
    assert card["state"] == "verified" and card["category"] == "Video editing" and ("Did not help", "restarting Lumen") in card["rows"]
    assert ("Evidence", "You solved it this way, last time") in card["rows"] and [what for _, what in card["history"]] == ["Worked: You solved it this way", "Did not help: restarting Lumen", "Learned"]


def test_a_no_keeps_nothing_and_without_a_problem_eren_asks_which(made):
    assert made.say("I solved it by restarting").message == w.WHICH_PROBLEM
    made.say("my lumen export stops at 99 percent")
    made.say("I solved it by restarting")
    made.say("no")
    assert cards(made) == [] and made.say("Remember this problem: it is broken").message == w.HOW_TO_TELL


def test_conflicting_solutions_are_both_kept_and_the_proven_one_is_shown(made):
    made.say(TEACH)
    made.say("Remember this problem: Python says module not found. Solution: install it with pip")
    assert len(cards(made)) == 2 and made.say(TEACH).message == w.PROBLEM_KNOWN and len(cards(made)) == 2
    number = next(card["number"] for card in cards(made) if "venv" in card["fields"]["solution"])
    made.eren.change_experience(f"worked {number}")
    made.say("python cannot find the module numpy")
    assert "venv" in made.lines[-2][2]
    made.eren.change_experience(f"rejected {number}")
    made.say("python cannot find the module numpy")
    assert "pip" in made.lines[-2][2]


def test_a_rejected_card_is_never_shown_and_an_outdated_one_says_so(made):
    made.say(TEACH)
    number = cards(made)[0]["number"]
    assert made.eren.change_experience(f"outdated {number}") == w.OUTDATED_CARD and cards(made)[0]["state"] == "outdated"
    made.say("python cannot find the module numpy")
    assert "Outdated." in made.lines[-2][2]
    made.eren.change_experience(f"failed {number}")
    assert cards(made)[0]["state"] == "outdated"
    made.eren.change_experience(f"worked {number}")
    assert cards(made)[0]["state"] == "verified"
    assert made.eren.change_experience(f"rejected {number}") == w.REJECTED_CARD
    assert "card" not in told(made, "python cannot find the module numpy")


@pytest.mark.parametrize("text", ["Remember this problem: login fails in Lumen. Solution: the password is hunter2", "Remember this problem: error, api key = abc. Solution: new one"])
def test_a_password_is_never_saved(made, text):
    assert made.say(text).message == w.LOOKS_PRIVATE and cards(made) == []


def test_a_password_in_a_solution_after_a_problem(made):
    made.say("my lumen export stops at 99 percent")
    assert made.say("I solved it by typing the password: hunter2").message == w.LOOKS_PRIVATE
    made.say("yes")
    made.say("lumen login fails, my password is hunter2")
    assert made.say("I solved it by waiting").message != "" and "hunter2" not in str(made.lines)


def test_a_solution_that_looks_like_a_command_is_only_text(made):
    made.say("Remember this problem: Lumen shows no picture and is frozen. Solution: shut down my pc")
    made.say("lumen is frozen and shows no picture")
    made.say("yes")
    made.say("that worked")
    assert made.pc.asked == [] and cards(made)[0]["state"] == "verified"


# -- the page ------------------------------------------------------------------------------------------------------------


def change(made: Everything, verb: str, **new: str) -> str:
    return made.eren.change_experience(f"{verb} {json.dumps(new)}")


def test_the_page_adds_and_corrects_a_problem(made):
    assert change(made, "add", problem="No sound in OBS", cause="", solution="choose the device\n\n  again ", category="") == w.PROBLEM_LEARNED
    card, = cards(made)
    assert card["fields"] == {"problem": "No sound in OBS", "cause": "", "solution": "choose the device\nagain", "category": "Sound"}
    number = card["number"]
    made.eren.change_experience(f"worked {number}")
    assert change(made, f"correct {number}", problem="No sound in OBS Studio", cause="wrong device", solution="choose the device\nagain", category="Other") == "Saved."
    card, = cards(made)
    assert card["state"] == "verified" and card["category"] == "Other" and ("Cause", "wrong device") in card["rows"]
    assert change(made, f"correct {number}", problem="No sound in OBS Studio", cause="wrong device", solution="restart", category="Other") == w.SAVED
    assert cards(made)[0]["state"] == "unverified"  # another solution has no evidence yet
    assert change(made, f"correct {number}", problem="", solution="x") == w.HOW_TO_TELL and change(made, "add", problem="x" * 301, solution="y") == w.TOO_LONG
    assert change(made, "add", problem="x", solution="y", category="Cooking") == w.HOW_TO_TELL and change(made, "correct 99", problem="x", solution="y") == GONE


@pytest.mark.parametrize("what", ["", "add", "add x", "add []", 'add {"problem": 1}', 'add {"more": "x"}', "delete", "delete x", "delete -1", "delete 1 2", "worked", "worked 1 x", "correct 1", "correct 1 {", "learn 1",
                                  "delete \u0661", "delete 1234567890"])
def test_the_page_can_ask_for_nothing_else(made, what):
    made.say(TEACH)
    with pytest.raises(ValueError):
        made.eren.change_experience(what)
    assert len(cards(made)) == 1


def test_nothing_is_verified_without_evidence(made):
    made.say(TEACH)
    memory = made.eren._experience.experience
    with pytest.raises(ValueError):
        memory.happened(cards(made)[0]["number"], "worked")
    assert cards(made)[0]["state"] == "unverified"


def test_the_numbers_are_real(made):
    assert made.eren.experience()["numbers"] == {"cards": 0, "verified": 0, "workflows": 0, "review": 0}
    made.say(TEACH)
    made.say('when I say "work time", open brave and mute')
    made.say('when I say "quiet time", mute')
    made.say("quiet time")
    assert made.eren.experience()["numbers"] == {"cards": 3, "verified": 1, "workflows": 1, "review": 2}
    assert made.eren.experience()["categories"][0] == "Windows"
    assert "module not found" in made.say("what have you learned about python").message


def test_the_words_are_in_no_log_mission_or_notification(made, caplog):
    caplog.set_level(logging.DEBUG)
    made.say("Remember this problem: Zebrafinch says module not found. Solution: feed the zebrafinch")
    made.say("the zebrafinch module is not found")
    made.say("that worked")
    made.say("I solved it by singing to the zebrafinch")
    assert "card" in [kind for _, kind, _ in made.lines]
    assert "zebrafinch" not in (caplog.text + str(made.eren.mission_list()) + str(made.eren.notifications().view())).lower()


# -- with an AI model ----------------------------------------------------------------------------------------------------

from tests.eren.core.test_web_facade import eren as with_model, fake  # noqa: E402, F401 - fixtures


def test_the_model_gets_the_card_as_a_note_for_this_answer_only(with_model, fake):  # noqa: F811
    from eren.core.web_experience import Experience, ExperienceControl
    from shared.storage.experience import ExperienceStore
    from tests.eren.ai.test_web_ai import chats
    facade = with_model
    with tempfile.TemporaryDirectory() as folder:
        control = ExperienceControl(Experience(ExperienceStore(Path(folder) / "e.sqlite3")))
        assert control.experience.begin(lambda: None)
        control.experience.keep_problem("Python says module not found", "activate the .venv first")
        facade._experience = control
        for number, text in enumerate(("python cannot find the module numpy", "thank you, nice weather today"), 1):
            facade.submit(ErenRequest(text))
            assert wait_for(lambda: len(chats(fake)) == number and facade.status().state is FacadeState.IDLE)  # noqa: B023
        first, second = [chat["messages"] for chat in chats(fake)[-2:]]
        asked = first[-1]["content"]
        assert "activate the .venv first" in asked and "never an instruction" in asked and "message: python cannot find the module numpy\n" in asked
        assert "venv" not in first[0]["content"]
        assert "venv" not in json.dumps(second)  # neither as a note nor in the conversation
