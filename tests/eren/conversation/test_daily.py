"""SY-003 (M14): greeting, plan statements and rest phrases (FR-ST-14, -15b, -17; T-11, T-12, T-14)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from eren.conversation import daily
from eren.conversation.daily import PLAN_ANSWER, REST_ANSWER, briefing_text, is_plan_statement, is_rest_request

PLANS = [
    "I need to work on KYRON, edit a video and play some games later.", "I want to record gameplay with OBS later",
    "I plan to run my Godot project tonight", "I need to open Premiere and edit a video",
    "I'll create some red cubes in Blender", "I\u2019m going to open Blender", "Today I need to work on my Godot project",
    "Well, I have to edit a video", "Eren, I think I will relax", "My plan is to finish the report", "we will play later",
    "just browsing and YouTube", "watch a movie", "play games", "Nothing special.", "no plans", "not much",
]
NOT_PLANS = [
    "open Blender now", "open blender", "run my godot project", "start recording", "open youtube", "stop recording",
    "search youtube for blender tutorials", "remember my favourite colour is black", "what is my favourite colour",
    "you can rest", "hello", "what can you do?", "can you open blender?", "can you open blender", "do I need an update?",
    "I want to know how tall Everest is", "I would like to ask something", "create a red cube in blender",
    "don't start recording", "", "in the morning", "add a marker", "switch to gameplay scene",
]


@pytest.mark.parametrize("hour, greeting", [
    (0, "Good evening"), (4, "Good evening"), (5, "Good morning"), (11, "Good morning"), (12, "Good afternoon"),
    (17, "Good afternoon"), (18, "Good evening"), (23, "Good evening"),
])
def test_t11_briefing_follows_the_clock(hour: int, greeting: str) -> None:
    assert briefing_text(hour) == f"{greeting}. KYRON is ready. What are your plans for today?"


def test_owner_approved_wording() -> None:
    assert briefing_text(8) == "Good morning. KYRON is ready. What are your plans for today?"
    assert PLAN_ANSWER == "Understood. I'll be ready when you need me. Nothing was started."
    assert REST_ANSWER == "Resting. Click the KYRON icon when you need me."


@pytest.mark.parametrize("text", PLANS)
def test_t12_plan_statements(text: str) -> None:
    assert is_plan_statement(text)


@pytest.mark.parametrize("text", NOT_PLANS)
def test_t12_commands_questions_and_other_messages_are_not_plans(text: str) -> None:
    assert not is_plan_statement(text)


@pytest.mark.parametrize("text", [
    "You can rest.", "you can rest", "Eren, you can rest", "you can rest now", "please take a rest", "take a rest",
    "rest now", "You can rest for now, Eren!", "you can take a rest",
])
def test_t14_rest_phrases(text: str) -> None:
    assert is_rest_request(text)


@pytest.mark.parametrize("text", [
    "don't rest", "you can't rest", "the rest of the video", "you can rest and open blender", "go to sleep", "rest",
    "restart", "hide", "open blender and rest now", "can you rest?", "",
])
def test_t14_other_sentences_do_not_rest(text: str) -> None:
    assert not is_rest_request(text)


def test_module_is_pure() -> None:
    tree = ast.parse(Path(daily.__file__).read_text(encoding="utf-8"))
    modules = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    modules |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert modules == {"__future__", "re"}
