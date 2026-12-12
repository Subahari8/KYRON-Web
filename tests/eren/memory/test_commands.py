"""MM-004 command recognition (FR-MM-01 to FR-MM-05; AA-M1): T-03, T-06, T-07 and the parser side of T-04, T-05."""

from __future__ import annotations

import pytest

from eren.memory.commands import CommandKind, MemoryCommand, normalize_key, normalize_request, parse

REMEMBER, RECALL, FORGET, LIST, HELP = (CommandKind.REMEMBER, CommandKind.RECALL, CommandKind.FORGET,
                                        CommandKind.LIST, CommandKind.HELP)


@pytest.mark.parametrize("text, expected", [
    ("remember my favourite colour is black", MemoryCommand(REMEMBER, "favourite colour", "black")),
    ("remember that my favourite colour is black", MemoryCommand(REMEMBER, "favourite colour", "black")),
    ("  REMEMBER   My Favourite\tColour  is  Black!!  ", MemoryCommand(REMEMBER, "favourite colour", "Black")),
    ("remember my answer is yes is final", MemoryCommand(REMEMBER, "answer", "yes is final")),
    ("remember my birthday party is tomorrow.", MemoryCommand(REMEMBER, "birthday party", "tomorrow")),
    ("what is my favourite colour?", MemoryCommand(RECALL, "favourite colour")),
    ("What's my Favourite Colour", MemoryCommand(RECALL, "favourite colour")),
    ("what’s my favourite colour", MemoryCommand(RECALL, "favourite colour")),
    ("forget my favourite colour.", MemoryCommand(FORGET, "favourite colour")),
    ("what do you remember?", MemoryCommand(LIST)),
    ("What do you remember about me", MemoryCommand(LIST)),
])
def test_t03_valid_forms_are_recognized(text: str, expected: MemoryCommand) -> None:
    assert parse(text) == expected


@pytest.mark.parametrize("text", [
    "remember my colour is", "remember my is black", "remember that my is black", "remember my is black is grey",
])
def test_t06_invalid_grammar_gets_remember_help(text: str) -> None:
    assert parse(text) == MemoryCommand(HELP, help_for=REMEMBER)


@pytest.mark.parametrize("text, help_for", [
    ("remember my", REMEMBER), ("remember that my", REMEMBER), ("Remember my.", REMEMBER),
    ("what is my", RECALL), ("what's my?", RECALL), ("forget my", FORGET), ("forget my!", FORGET),
])
def test_t07_empty_arguments_get_help(text: str, help_for: CommandKind) -> None:
    assert parse(text) == MemoryCommand(HELP, help_for=help_for)


@pytest.mark.parametrize("text", [
    # FR-MM-04: ordinary language is not a memory command (T-04, T-05; AA-M1).
    "remember when we talked", "remember to call mum", "Remember to open Godot tomorrow.", "remember this conversation",
    "remember my colour", "remember my birthday party was fun", "remember", "remember me",
    "forget it", "forget about it", "forget", "recall my birthday", "recall",
    "what do you remember about saturn", "do you remember my colour", "please remember my colour is black",
    "what is your name", "hello there", "",
])
def test_t04_t05_ordinary_language_is_not_a_memory_command(text: str) -> None:
    assert parse(text) is None


def test_normalization_rules() -> None:
    assert normalize_request("  a \n b\t c ?!. ") == "a b c"
    assert normalize_request("hi . ?") == "hi ."  # one trailing run only
    assert normalize_key("  Favourite   COLOUR ") == "favourite colour"


def test_no_recall_keyword_and_no_forget_all() -> None:
    assert parse("recall my favourite colour") is None
    assert parse("forget everything") is None
    assert parse("forget all") is None
