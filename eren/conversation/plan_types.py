"""The types of plans (Web IX-6): what EREN asks for each, and the steps that follow. Only data and fixed words; no model has a part in it."""

from __future__ import annotations

from dataclasses import dataclass

from eren.conversation.programs import understand
from shared.storage.plans import LONGEST_STEP, PlanStep

CODING, RECORDING, EDITING, BOTH, OTHER = "coding", "recording", "editing", "both", "other"


@dataclass(frozen=True)
class Answer:
    """One answer: ``word`` is what is kept."""

    word: str
    label: str
    hint: str = ""


@dataclass(frozen=True)
class Question:
    """``key`` names it; ``files`` and ``text`` are no lists of answers but asked by EREN in their own way."""

    key: str
    text: str
    answers: tuple[Answer, ...] = ()


KINDS = (Answer(CODING, "Coding", "A program or a game"), Answer(RECORDING, "Recording", "Record gameplay or the screen"), Answer(EDITING, "Editing", "Make a video from recordings or existing videos"),
         Answer(BOTH, "Recording and editing", "A whole video, from the recording to the export"), Answer(OTHER, "Something else", "Learning, sorting files and so on"))
NAMES = {CODING: "coding plan", RECORDING: "recording plan", EDITING: "editing plan", BOTH: "plan for recording and editing", OTHER: "plan"}
_WHAT = Question("what", "What do you want to record?", (Answer("gameplay", "Gameplay"), Answer("screen", "My screen", "A program or a page"), Answer("tutorial", "A tutorial", "I show and explain something")))
_MANY = Question("many", "How many recordings will it be?", (Answer("one", "One recording"), Answer("several", "Several recordings", "Part after part")))
_LENGTH = Question("length", "What shall the video become?", (Answer("long", "A long video", "Wide, for example for YouTube"), Answer("short", "A short video", "Upright, up to about a minute")))
_WORK = Question("work", "What shall we do?", (Answer("new", "Make a new program or game"), Answer("change", "Change one of your programs"), Answer("fix", "Fix a mistake in one of your programs")))
QUESTIONS = {CODING: (_WORK,), RECORDING: (_WHAT, _MANY), EDITING: (Question("files", ""), _LENGTH), BOTH: (_WHAT, _MANY, _LENGTH), OTHER: ()}
WORDS = frozenset(one.word for questions in QUESTIONS.values() for question in questions for one in question.answers)
_RECORD = {"gameplay": "the gameplay", "screen": "the screen", "tutorial": "the tutorial"}


def steps_for(kind: str, answers: dict[str, str], *, text: str = "", program: str = "", files: tuple[str, ...] = ()) -> tuple[PlanStep, ...]:
    """Return the steps of a plan of this type."""
    if kind == CODING:
        first = {"new": program_wish(text), "change": f"Change {program}: {text}", "fix": f"Fix the mistake in {program}" + (f": {text}" if text else "")}[answers["work"]]
        return (PlanStep(_short(first), "develop"), PlanStep("Try it and tell me what should be different", "develop"))
    steps: list[PlanStep] = []
    if kind in (RECORDING, BOTH):
        steps += [PlanStep("Get OBS and the scene ready", "record"),
                  PlanStep(f"Record {_RECORD[answers['what']]}{', part after part' if answers['many'] == 'several' else ''}, and set marks with F7", "record")]
    if kind == RECORDING:
        steps.append(PlanStep("Look at the recording and its marks", "record"))
    if kind in (EDITING, BOTH):
        named = _short("Bring in the files: " + ", ".join(files)) if files else "Bring in the recording and its marks" if kind == BOTH else "Bring in the files"
        steps += [PlanStep(named, "create"), PlanStep(f"Edit the {'short' if answers['length'] == 'short' else 'long'} video", "create"),
                  PlanStep("Export the video", "create"), PlanStep("Watch the exported video once", "create")]
    return tuple(steps)


def program_wish(text: str) -> str:
    """Return ``text`` as a request for a program."""
    wish = understand(text)
    return text if wish is not None and wish.what == "new" else f"Write a program: {text}"


def kind_in(words: str) -> str:
    """Return the type that the user has named in their own words, or an empty text."""
    plain = f" {words.casefold()} "
    records, edits = any(f" {one}" in plain for one in ("record", "film")), any(f" {one}" in plain for one in ("edit", "cut "))
    if records or edits:
        return BOTH if records and edits else RECORDING if records else EDITING
    wish = understand(words)
    return CODING if wish is not None and wish.what == "new" or f" {words.strip().casefold()} " in (" coding ", " code ", " programming ") else ""


def _short(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= LONGEST_STEP else text[:LONGEST_STEP - 3].rpartition(" ")[0] + "..."
