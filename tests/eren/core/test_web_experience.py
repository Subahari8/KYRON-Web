"""Web E1: what EREN learns from the user's words, in the real composition over stand-ins for Windows."""

from __future__ import annotations

import json
import logging
from collections.abc import Iterator

import pytest

from eren.core import web_experience
from eren.core.contracts import ResultStatus
from eren.core.web_experience import (
    BUILT_IN,
    DELETED,
    FULL,
    GONE,
    LENGTH,
    NOT_SAVED,
    SAVED,
    UNREADABLE,
    Experience,
    is_built_in,
    shown,
    steps_of,
)
from shared.storage.experience import MOST_CARDS, Card, ExperienceStore
from tests.eren.ai.fake_ollama_server import stop_all
from tests.eren.core.test_web_composition import guarded, paths  # noqa: F401 - fixtures
from tests.eren.test_m5_integration import Everything


@pytest.fixture
def made(guarded, paths, monkeypatch, tmp_path) -> Iterator[Everything]:  # noqa: F811
    one = Everything(monkeypatch, paths, tmp_path / "stand-ins")
    one.eren.start()
    one.eren.set_app("notepad", True)
    one.eren.set_app("brave", True)
    one.path = paths.experience
    yield one
    stop_all([one.eren])


def cards(made: Everything) -> list[tuple[str, str, str]]:
    return [(card["title"].strip('"'), card["fields"]["solution"], card["state"]) for card in made.eren.experience()["cards"]]


# -- which commands can be learned -----------------------------------------------------------------------------------


@pytest.mark.parametrize("command, steps", [
    ("open brave", 1), ("open brave and open notepad", 2), ("open notepad, mute and gaming mode", 3), ("set volume to 40", 1), ("open youtube", 1), ("search google for cats", 1),
    ("show recent files", 1), ("find budget", 1), ("open my E workspace", 1), ("take my shared files", 1), ("show my gameplay references", 1), ("creation mode", 1),
    ("show my windows", 1), ("minimise brave", 1), ("close brave", 1), ("organise my downloads", 1), ("quiet mode", 1), ("check your health", 1), ("scroll down in notepad", 1),
    ("shut down my pc", 0), ("open brave and shut down my pc", 0), ("sleep", 0), ("restart", 0), ("type hello in notepad", 0), ("open notepad and type hello", 0),
    ("remove 1", 0), ("rename 1 to x", 0), ("move 1 to gameplay", 0), ("describe 1 as x", 0), ("bring 1 back", 0), ("undo that", 0), ("open 2", 0), ("find budget, open 1", 0),
    ("minimise 2", 0), ("remove 1 from my games", 0), ("this is a game", 0), ("close everything", 0), ("write a poem", 0), ("delete everything", 0), ("work time", 0),
    ("", 0), ("remember my name is Ann", 0), ("mute, unmute, mute, unmute, mute, unmute", 0), ("open " + "x" * 400, 0)])
def test_which_commands_can_be_learned(command, steps):
    assert len(steps_of(command)) == steps


@pytest.mark.parametrize("said", ["open brave", "mute", "stop", "yes", "never mind", "help", "shut down my pc", "speak to me", "forget my name", "what did you learn", "gaming mode",
                                  "what was interrupted", "rename the file", "remind me of the milk", "open notepad and mute", "close the letter"])
def test_what_eren_understands_itself_can_never_be_learned(made, said):
    answer = made.say(f'when I say "{said}", open brave')
    assert answer.message == BUILT_IN.format(said=said) and cards(made) == [] and answer.status is ResultStatus.UNSUPPORTED


# -- teaching --------------------------------------------------------------------------------------------------------


def test_the_user_teaches_a_workflow_and_uses_it(made):
    answer = made.say('When I say "Work time!", open brave and open notepad.')
    assert (answer.kind, answer.status) == ("experience", ResultStatus.COMPLETED) and "work time" in answer.message
    assert cards(made) == [("work time", "open brave and open notepad", "unverified")] and set(made.done().values()) == {0}
    used = made.say("Eren, work time please")
    assert used.kind == "steps" and used.message.startswith("Step 1:") and len(made.programs.started) == 2
    assert cards(made)[0][2] == "verified" and made.eren.experience()["cards"][0]["rows"][-1] == ("Result", "Worked 1 of 1 time.")
    assert made.say("tell me about work time").kind != "steps"  # only the whole sentence counts


def test_without_marks_eren_asks_first(made):
    answer = made.say("when I say work time open brave and mute")
    assert '"work time"' in answer.message and "open brave and mute?" in answer.message and cards(made) == []
    assert "I have learned" in made.say("yes").message
    assert cards(made) == [("work time", "open brave and mute", "unverified")]
    made.say("when I say play time open brave")
    assert made.say("no").message == web_experience.NOT_LEARNED and len(cards(made)) == 1


@pytest.mark.parametrize("text", ['when I say "bye", shut down my pc', "when I say bye shut down my pc", 'when I say "x1y", type hello in notepad', 'when I say "clean", remove 1',
                                  "when I say hello what will you answer"])
def test_what_cannot_be_learned_is_said_and_never_given_to_the_model(made, text):
    answer = made.say(text)
    assert answer.kind == "experience" and "Nothing was learned" in answer.message and cards(made) == []
    made.say("yes")
    assert set(made.done().values()) == {0} and cards(made) == []


def test_the_same_words_again_change_the_card(made):
    made.say('when I say "work time", open brave')
    assert "I know that already" in made.say('when I say "work time", open brave').message
    assert "I have changed it" in made.say('when I say "WORK time", mute').message
    assert cards(made) == [("work time", "mute", "unverified")]


@pytest.mark.parametrize("said", ["ab", "x" * 81])
def test_words_that_are_too_short_or_too_long(made, said):
    assert made.say(f'when I say "{said}", mute').message == LENGTH


# -- every question and permission stays ------------------------------------------------------------------------------


def test_an_application_that_is_off_is_still_asked_for(made):
    made.eren.set_app("brave", False)
    made.say('when I say "work time", open brave')
    assert "OFF" in made.say("work time").message and not made.programs.started
    assert cards(made)[0][2] == "unverified"
    made.say("yes")
    assert len(made.programs.started) == 1 and cards(made)[0][2] == "verified"


def test_a_no_to_that_question_is_no_failure(made):
    made.eren.set_app("brave", False)
    made.say('when I say "work time", open brave')
    made.say("work time")
    made.say("no")
    assert not made.programs.started and len(made.eren.experience()["cards"][0]["history"]) == 1


def test_a_teaching_ends_a_question_of_another_part(made):
    made.say("shut down my pc")
    made.say('when I say "work time", mute')
    made.say("yes")
    made.eren.set_app("brave", False)
    made.say("open brave")
    made.say("what have you learned")
    made.say("yes")
    assert made.pc.asked == [] and not made.programs.started


def test_eren_never_takes_a_yes_for_an_older_question(made):
    made.say("when I say work time open brave")
    made.say("mute")
    made.say("yes")
    assert cards(made) == []


def test_stop_is_a_no(made):
    made.say("when I say work time open brave")
    made.say("stop")
    made.say("yes")
    assert cards(made) == []


def test_a_question_does_not_wait_for_ever(made):
    clock = [0.0]
    made.eren._experience._clock = lambda: clock[0]
    made.say("when I say work time open brave")
    clock[0] = web_experience.QUESTION_SECONDS
    made.say("yes")
    assert cards(made) == []


def test_a_card_that_was_changed_outside_can_do_nothing_forbidden(made):
    made.eren._experience.experience._cards = (Card(1, "words", "bye all", "shut down my pc", category="Your words", state="verified", made=1.0, changed=1.0), Card(2, "words", "mute", "open brave", category="Your words", state="verified", made=1.0, changed=1.0),
                                               Card(3, "words", "work time", "bye all", category="Your words", state="verified", made=1.0, changed=1.0))
    assert "cannot do this any more" in made.say("bye all").message
    assert "cannot do this any more" in made.say("work time").message  # and no card leads to another one
    made.say("yes")
    assert made.pc.asked == []
    assert made.say("mute").kind == "sound" and not made.programs.started  # EREN's own meaning comes first


@pytest.mark.parametrize("said", ["speak to me", "help", "what was interrupted", "what is my name", "forget my name", "rename the file", "restart"])
def test_what_eren_understands_later_counts_more_than_a_card(made, said):
    made.eren._experience.experience._cards = (Card(1, "words", said, "open brave", category="Your words", state="verified"),)
    made.say(said)
    assert not made.programs.started and made.eren.experience()["cards"][0]["history"] == []


def test_what_does_not_work_is_not_verified_any_more(made):
    made.say('when I say "work time", open brave')
    made.say("work time")
    assert cards(made)[0][2] == "verified"
    made.say('when I say "tool time", maximise blender')
    answer = made.say("tool time")
    assert answer.status is ResultStatus.UNSUPPORTED and cards(made)[0] == ("tool time", "maximise blender", "unverified")
    assert made.eren.experience()["cards"][0]["history"][0][1] == "Did not work"


# -- EREN notices it by itself ----------------------------------------------------------------------------------------


def test_eren_offers_to_learn_after_the_right_command(made):
    made.say("get my browser going")
    answer = made.say("open brave")
    assert answer.kind == "app" and 'when you say "get my browser going", I do this: open brave?' in answer.message
    made.say("yes")
    assert cards(made) == [("get my browser going", "open brave", "verified")]  # it has just worked


def test_the_offer_also_comes_after_a_question(made):
    made.eren.set_app("brave", False)
    made.say("get my browser going")
    assert "Shall I remember" not in made.say("open brave").message
    assert 'I do this: open brave?' in made.say("yes").message
    made.say("yes")
    assert cards(made) == [("get my browser going", "open brave", "verified")]


def test_a_step_that_was_not_understood_counts_too(made):
    assert "do not understand this step" in made.say("mute and start streaming now").message
    assert "Shall I remember" in made.say("mute and open brave").message
    made.say("yes")
    assert "Brave is open already" in made.say("mute and start streaming now").message


def test_after_a_no_eren_does_not_ask_again_but_the_user_may_teach_it(made):
    for asked in (True, False):
        made.say("get my browser going")
        assert ("Shall I remember" in made.say("mute").message) is asked
        made.say("no")
    assert cards(made) == [] and made.say("get my browser going").kind != "sound"
    made.say('when I say "get my browser going", mute')
    assert cards(made) == [("get my browser going", "mute", "unverified")]


@pytest.mark.parametrize("between", [["what a day"], ["mute"], ["stop"], ["what have you learned"]])
def test_only_the_very_next_command_is_offered(made, between):
    made.say("get my browser going")
    for text in between:
        made.say(text)
        made.say("no")
    assert "Shall I remember" not in made.say("open brave").message


@pytest.mark.parametrize("first, second", [
    ("what a day", "open brave"), ("write a poem", "open brave"), ("get my browser going", "maximise blender"), ("get my browser going", "type hello in notepad"),
    ("get my browser going", "open 7")])
def test_there_is_no_offer(made, first, second):
    made.say(first)
    assert "Shall I remember" not in made.say(second).message


def test_there_is_no_offer_for_a_shutdown(made):
    made.say("get to bed now")
    made.say("shut down my pc")
    assert "Shall I remember" not in made.say("no").message and made.pc.asked == []


def test_too_late_is_no_offer(made):
    clock = [0.0]
    made.eren._experience._clock = lambda: clock[0]
    made.say("get my browser going")
    clock[0] = web_experience.MISSED_SECONDS
    assert "Shall I remember" not in made.say("open brave").message


# -- asking, forgetting, correcting -----------------------------------------------------------------------------------


def test_eren_tells_what_it_has_learned_and_shows_the_cards(made):
    assert "nothing yet" in made.say("what have you learned?").message and made.eren.place_to_show() == (0, "")
    made.say('when I say "work time", open brave and open notepad')
    made.say('when I say "quiet please now", mute')
    everything = made.say("show your experience").message
    assert '"work time": open brave and open notepad (not verified)' in everything and "mute" in everything
    assert made.eren.place_to_show() == (1, "EREN experience")
    about = made.say("what do you know about brave").message
    assert "work time" in about and "mute" not in about
    assert "nothing about Blender" in made.say("what do you know about blender").message
    assert "work time" in made.say("what have you learned about work").message
    assert made.say("what do you know about cats").kind != "experience"


def test_forgetting_asks_first(made):
    made.say('when I say "work time", mute')
    assert "not learned" in made.say('forget the words "play time"').message
    made.say('forget the words "work time"')
    assert made.say("no").message == web_experience.KEPT and len(cards(made)) == 1
    made.say('forget the words "work time"')
    assert made.say("yes").message == web_experience.FORGOTTEN and cards(made) == []
    assert made.say("work time").kind != "sound"


def test_the_page_corrects_and_deletes(made):
    made.say('when I say "work time", open brave')
    made.say("work time")
    def change(verb: str, number: int, **new: str) -> str:
        return made.eren.change_experience(f"{verb} {number}" + (f" {json.dumps(new)}" if new else ""))
    number, news = made.eren.experience()["cards"][0]["number"], made.eren.experience_news()
    assert "Nothing was learned" in change("correct", number, solution="shut down my pc") and cards(made)[0] == ("work time", "open brave", "verified")
    assert change("correct", number, solution="mute.") == SAVED and cards(made) == [("work time", "mute", "unverified")]
    assert made.eren.experience_news() == news + 1
    assert change("correct", 99, solution="mute") == GONE == change("delete", 99)
    assert change("delete", number) == DELETED and cards(made) == []


# -- saving, and what is never written down ----------------------------------------------------------------------------


def test_the_words_are_in_no_log_mission_or_notification(made, caplog):
    caplog.set_level(logging.DEBUG)
    made.say('when I say "zebra picnic", open brave and mute')
    made.say("zebra picnic")
    made.say("start the zebra show")
    made.say("open brave")
    made.say('forget the words "zebra picnic"')
    everything = caplog.text + str(made.eren.mission_list()) + str(made.eren.notifications().view())
    assert "zebra" not in everything.lower() and b"zebra picnic" in made.path.read_bytes()


def store_with(tmp_path, *more: Card) -> Experience:
    ExperienceStore(tmp_path / "e.sqlite3").save(more)
    return store_again(tmp_path)


def store_again(tmp_path) -> Experience:
    one = Experience(ExperienceStore(tmp_path / "e.sqlite3"))
    assert one.begin(lambda: None)
    return one


def test_cards_are_there_after_a_restart_with_new_numbers(tmp_path):
    first = store_with(tmp_path, Card(7, "words", "work time", "mute", category="Your words", state="verified", made=1.0, changed=2.0))
    first.learn("play time", "open brave", worked=True)
    second = Experience(ExperienceStore(tmp_path / "e.sqlite3"))
    assert second.begin(lambda: None) and second.cards() == first.cards() and [card.number for card in second.cards()] == [8, 7]


def test_what_cannot_be_read_is_not_overwritten(tmp_path, monkeypatch):
    path = tmp_path / "e.sqlite3"
    path.write_bytes(b"something")
    monkeypatch.setattr(ExperienceStore, "load", lambda self: (_ for _ in ()).throw(PermissionError()))
    one = Experience(ExperienceStore(path))
    assert not one.begin(lambda: None) and one.learn("work time", "mute", False) == UNREADABLE and not one.usable
    one.decline("play time")
    assert one.happened(1, "worked", "x") == GONE == one.delete(1) and path.read_bytes() == b"something"
    assert one.keep_problem("a problem", "a solution") == UNREADABLE and shown(one)["cards"] == [] and not shown(one)["usable"]


def test_what_cannot_be_saved_is_not_claimed(tmp_path, monkeypatch):
    one = store_with(tmp_path, Card(1, "words", "work time", "mute", category="Your words", state="verified", made=1.0, changed=2.0))

    def fails(self, changed, gone=()):
        raise OSError
    monkeypatch.setattr(ExperienceStore, "save", fails)
    assert one.learn("play time", "mute", False) == NOT_SAVED == one.delete(1) == one.correct(1, {"solution": "open brave"})
    assert [(card.said, card.solution) for card in one.cards()] == [("work time", "mute")]


def test_a_full_list_drops_only_what_was_declined(tmp_path):
    many = tuple(Card(at, "words", f"words {at}", "mute", category="Your words", state="verified", made=1.0, changed=2.0) for at in range(1, MOST_CARDS))
    one = store_with(tmp_path, *many, Card(MOST_CARDS, "words", "not this", "", category="Your words", state="declined", made=1.0, changed=1.0))
    assert "I have learned" in one.learn("work time", "mute", False) and one.learn("play time", "mute", False) == FULL
    assert len(one.cards()) == MOST_CARDS


def test_the_history_keeps_the_newest(tmp_path):
    one = store_with(tmp_path, Card(1, "words", "work time", "mute", category="Your words", state="verified", made=1.0, changed=2.0))
    for at in range(30):
        one.happened(1, "worked" if at != 29 else "failed", "I saw it")
    card = one.cards()[0]
    assert len(card.events) == 30 and card.events[-1].what == "failed" and (card.worked, card.failed) == (29, 1) and card.state == "unverified"
    for _ in range(30):
        one.happened(1, "used")
    assert len(one.cards()[0].events) == 40 and store_again(tmp_path).cards() == one.cards()


def test_built_in_and_learnable_never_overlap():
    from eren.conversation.mistakes import commands
    for command in commands():
        assert is_built_in(command), command
