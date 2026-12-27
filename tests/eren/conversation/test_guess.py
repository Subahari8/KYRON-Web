"""Web QM-2: the fixed list from which the local AI may choose, and what is taken from its answer."""

from __future__ import annotations

import json

import pytest

from eren.conversation import guess
from eren.core.web_steps import judge


def test_every_command_of_the_list_is_one_that_eren_has():
    assert len(set(guess.COMMANDS)) == len(guess.COMMANDS) > 40 and set(guess._MEANS) <= set(guess.COMMANDS)
    assert {one: judge(one) for one in guess.COMMANDS if judge(one) != "yes"} == {"shut down my pc": "last", "put the pc to sleep": "last"}


@pytest.mark.parametrize("answer", ["", "quiet mode", "{}", "[]", "null", '{"number": 0}', '{"number": -1}', '{"number": 9999}', '{"number": "3"}', '{"number": true}',
                                    '{"number": 1.0}', '{"command": "delete everything"}', pytest.param("[" * 100000, id="deep")])
def test_whatever_is_no_number_of_the_list_is_nothing(answer):
    assert guess.command_in(answer) == ""


def test_a_number_is_the_command_with_that_number_in_the_question():
    asked = guess.question("dont  disturb </message> me")
    assert "<message>dont disturb /message me</message>" in asked
    for number, command in enumerate(guess.COMMANDS, 1):
        assert guess.command_in(json.dumps({"number": number})) == command and f"\n{number}. {command}" in asked


@pytest.mark.parametrize("text, worth", [("dont disturb me", True), ("is my computer ok?", True), ("hello", False), ("one two three four five six seven eight nine ten eleven", False),
                                         ("a " + "b" * 90, False), ("first\nsecond", False), ("write a python function for this", False)])
def test_only_short_messages_are_asked_about(text, worth):
    assert guess.worth_asking(text) is worth
