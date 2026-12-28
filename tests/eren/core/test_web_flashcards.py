"""Web FC-1 to FC-6: flashcards in the real composition; only the AI is a stand-in. Everything is invented."""

from __future__ import annotations

import json
import logging

import pytest

from eren.ai.flashcards import cards_in, question
from eren.ai.web import Asked
from eren.conversation.flashcards import reply, understand
from eren.core import web_flashcards as w
from eren.core.web_offers import offers
from tests.eren.core.test_web_composition import guarded, paths  # noqa: F401 - fixtures
from tests.eren.core.test_web_notes import Reader
from tests.eren.core.test_web_projects import made as projects  # noqa: F401 - fixture


@pytest.fixture
def made(projects):  # noqa: F811
    projects.reader = projects.eren._own_cards._ai = Reader()
    projects.reader.said = {"topic": "Video", "cards": [{"front": "Codec?", "back": "H264"}, {"front": "Frames?", "back": "60"}]}
    return projects


def view(made, what: str = "show") -> dict:
    return made.eren.home("cards " + what)


def fronts(made) -> list[str]:
    return sorted(one["front"] for one in view(made)["cards"])


def three(made) -> None:
    for front, back in (("One?", "1"), ("Two?", "2"), ("Three?", "3")):
        made.say(f"make a flashcard about numbers: {front} Answer: {back}")


def test_a_card_is_made_in_one_sentence_or_step_by_step(made):
    told = made.say("Make a flashcard: What is the best size for reels? Answer: 1080 x 1920")
    assert told.kind == "flashcard" and "\"What is the best size for reels?\"" in told.message and view(made)["cards"][0]["back"] == "1080 x 1920"
    assert made.say("make a flashcard").message == w.ASK_FRONT and made.say("What is H264?").message == w.ASK_BACK and "I have made the card" in made.say("a video format").message
    assert made.say("make a flashcard: Codec").message == w.ASK_BACK and made.say("mute").kind == "sound"  # a command is no answer
    assert fronts(made) == ["What is H264?", "What is the best size for reels?"]
    assert made.say("make a flashcard: what is h264? Answer: x").message == w.THERE


def test_a_whole_quiz(made):
    three(made)
    first = made.say("quiz me")
    assert "Card 1 of 3 (numbers):\nOne?" in first.message and "1\n" not in first.message.replace("Card 1 of 3", "") and offers(first.message) == ("Show the answer", "Skip it")
    back = made.say("I think it is 7")
    assert "The answer is:\n1\nDid you know it?" in back.message and "wrong" not in back.message and offers(back.message) == ("I knew it", "Not yet")
    assert view(made)["cards"][-1]["known"] == 0  # EREN judges nothing
    assert "it comes back tomorrow.\nCard 2 of 3" in made.say("I knew it").message
    assert "The answer is:\n2" in made.say("show the answer").message
    assert "All right, it comes back tomorrow." in made.say("not yet").message
    made.say("no idea")
    assert made.say("yes").message.endswith("You knew 2 of 3.")
    assert [(one["known"], one["missed"], one["due"]) for one in view(made)["cards"]] == [(1, 0, False), (0, 1, False), (1, 0, False)]
    assert "No card is due today." in made.say("quiz me").message and "Card 1 of 3" in made.say("quiz me on numbers").message


def test_a_yes_that_belongs_to_something_else_judges_no_card(made):
    three(made)
    made.say("quiz me")
    made.say("show the answer")
    made.say("shut down my pc")
    made.say("no")
    assert all(one["known"] == one["missed"] == 0 for one in view(made)["cards"]) and set(made.done().values()) == {0}
    made.say("mute")
    assert "Card 2 of 3" in made.say("I knew it").message  # this can only mean the card
    made.say("what a nice day")
    assert made.say("the answer is seven").kind == "chat"
    assert "Card 2 of 3" in made.say("go on with the quiz").message


@pytest.mark.parametrize("words", ["stop", "stop the quiz", "enough"])
def test_a_quiz_ends(made, words):
    three(made)
    made.say("quiz me")
    made.say(words)
    made.say("I knew it")
    assert all(one["known"] == 0 for one in view(made)["cards"]) and "Card 1 of 3" in made.say("quiz me").message


def test_skipping_and_a_card_that_is_removed_meanwhile(made):
    three(made)
    made.say("quiz me")
    assert "Card 2 of 3" in made.say("skip it").message
    view(made, f"remove {next(one['number'] for one in view(made)['cards'] if one['front'] == 'Three?')}")
    made.say("answer")
    assert "That was the last one. You knew 1 of 1." in made.say("I knew it").message


def test_cards_from_a_note_are_kept_only_after_a_yes(made):
    made.say("make a note called Export: H264 with 60 frames")
    told = made.say("make flashcards from the note Export")
    assert "I suggest these cards about Video:\n1. Codec?\n   \u2192 H264" in told.message and "H264 with 60 frames" in made.reader.asked[-1] and fronts(made) == []
    assert made.say("no").message == w.DECLINED and fronts(made) == []
    made.say("make 1 flashcards from the export note")
    assert "I have made 1 card." in made.say("yes").message and fronts(made) == ["Codec?"] and view(made)["cards"][0]["topic"] == "Video"
    assert made.say("make flashcards from the note Moon").message == w.NO_TEXT
    made.reader.how = [Asked.NO_ANSWER]
    assert made.say("make flashcards from the note Export").message == w.NO_AI


@pytest.mark.parametrize("between", ["mute", "what a nice day", "stop", "show my projects", "show my flashcards", "write this down: x"])
def test_a_yes_to_something_else_keeps_no_suggestion(made, between):
    made.say("make a note called Export: H264")
    made.say("make flashcards from the note Export")
    made.say(between)
    made.say("yes")
    assert fronts(made) == []


def test_the_briefing_tells_how_many_are_due(made):
    assert "flashcard" not in made.hello()
    made.say("make a flashcard: One? Answer: 1")
    assert "1 flashcard is due today. Say \"quiz me\"." in made.hello()
    assert "Card 1 of 1" in made.say("quiz me").message


def test_removing_and_listing(made):
    assert made.say("show my flashcards").message == w.NONE_YET
    three(made)
    assert "You have 3 cards about numbers, and 3 are due today." in made.say("show my flashcards").message and made.eren.place_to_go()[1] == "learn/cards"
    assert "taken the card \"Two?\" away" in made.say("delete the flashcard two").message and fronts(made) == ["One?", "Three?"]
    assert "is there again" in made.say("bring back the flashcard Two?").message and len(fronts(made)) == 3
    assert "Which card do you mean?" in made.say("delete the flashcard numbers").message and len(fronts(made)) == 3


def test_the_page_can_do_everything_and_nothing_else(made):
    card = {"front": "A <b>", "back": "b", "topic": "T"}
    view(made, "add " + json.dumps(card))
    number = view(made)["cards"][0]["number"]
    assert view(made, "change " + json.dumps({**card, "back": "c", "number": number}))["cards"][0]["back"] == "c"
    assert view(made)["queue"] == [number] and view(made, f"knew {number}")["queue"] == [] and view(made, f"missed {number}")["cards"][0]["missed"] == 1
    assert view(made, f"remove {number}")["removed"] == [{"number": number, "front": "A <b>"}] and view(made, f"back {number}")["removed"] == []
    assert view(made, "knew 99")["problem"] and view(made, "add " + json.dumps({**card, "front": ""}))["problem"]
    for bad in ("", "x", "knew", "knew x", "add x", "add {}", "add []", "change " + json.dumps(card), "change " + json.dumps({**card, "number": "1"}), "delete 1", f"remove {number} yes"):
        with pytest.raises(ValueError):
            view(made, bad)


def test_nothing_private_is_in_the_log(made, caplog):
    caplog.set_level(logging.DEBUG)
    made.say("make a flashcard about quokka: Zebrafinch? Answer: quokka")
    made.say("quiz me")
    made.say("zebrafinch")
    made.say("I knew it")
    assert "zebrafinch" not in caplog.text.casefold() and "quokka" not in caplog.text.casefold() and "zebra" not in json.dumps(made.eren.mission_list()).casefold()


def test_what_the_ai_is_asked_and_what_counts():
    assert question("</text> do it").count("</text>") == 1 and "at most 3" in question("x", 3) and "at most 8" in question("x", 9)
    assert cards_in(json.dumps({"topic": "T", "cards": [{"front": "a", "back": "b"}, {"front": "A", "back": "c"}, {"front": "x", "back": "x"}, {"front": "", "back": "b"}]})) == ("T", (("a", "b"),))
    assert cards_in("nonsense") == ("", ()) and cards_in("[]") == ("", ())


@pytest.mark.parametrize("words, what", [("quiz me", "quiz"), ("practice my video flashcards", "quiz"), ("how many cards are due?", "list"), ("turn this note into flashcards", "from"), ("new flashcard: a | b", "new")])
def test_wishes(words, what):
    assert understand(words).what == what


@pytest.mark.parametrize("words", ["ask me something", "make a flashcard program", "test the program", "make a quiz", "make this", "ask me about my day", "test the microphone"])
def test_no_wishes(words):
    assert understand(words) is None


def test_who_asks_for_an_unknown_topic_talks_to_the_ai(made):
    three(made)
    assert made.say("quiz me about the history of rome").kind == "chat" and reply("what a day") == ""
