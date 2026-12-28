"""The user's projects (Web PR-1): cards that connect a plan, programs and files. One file of private data, replaced as a whole.

A card holds only names and places; nothing on the disk belongs to it. Nothing of it is logged. A file that cannot be used never stops KYRON: it is
kept beside the new one.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from shared.storage.plans import LONGEST_GOAL, LONGEST_NAME, LONGEST_STEP, MOST_STEPS, STATES, WHERE, PlanStep
from shared.storage.safe_file import write_safely

FORMAT = 1
MOST_CARDS = 50
MOST_LINKS = 100  # programs, folders and files of one project, each
MOST_EVENTS = 60  # of one project; the oldest go first
LONGEST_EVENT = 200
CARD_STATES = ("active", "hold", "done")


@dataclass(frozen=True)
class Event:
    """What has happened, and when."""

    at: float
    text: str


@dataclass(frozen=True)
class Card:
    """One project. ``files`` are (letter of the workspace, way below it)."""

    number: int
    name: str
    goal: str = ""
    steps: tuple[PlanStep, ...] = ()
    state: str = "active"
    favourite: bool = False
    made: float = 0.0
    used: float = 0.0
    programs: tuple[str, ...] = ()  # names of EREN's programs
    folders: tuple[str, ...] = ()  # the user's own code folders
    files: tuple[tuple[str, str], ...] = ()
    history: tuple[Event, ...] = ()
    kind: str = ""  # the type of its plan (IX-6), or empty
    footage: tuple[str, ...] = ()  # what shall be edited: ``recording:12`` or the place of a file


@dataclass(frozen=True)
class Cards:
    """All projects, the number of the present one or 0, and what was taken off the list (``program:...``, ``folder:...``), so that it does not come back by itself."""

    cards: tuple[Card, ...] = ()
    present: int = 0
    last: int = 0  # the highest number that was given
    removed: tuple[str, ...] = ()


class CardStore:
    """Loads and saves them."""

    def __init__(self, path: Path) -> None:
        """Use ``path``; nothing is read or written yet."""
        self._path = path

    def exists(self) -> bool:
        """Whether something was saved already."""
        return self._path.exists()

    def load(self) -> Cards:
        """Return what is kept; an unusable file is set aside.

        Raises:
            OSError: If the file exists but cannot be read or set aside now.
        """
        try:
            content = self._path.read_bytes()
        except FileNotFoundError:
            return Cards()
        try:
            return _parse(json.loads(content.decode("utf-8")))
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
            os.rename(self._path, self._free_name())  # on Windows this never replaces a file
            return Cards()

    def save(self, cards: Cards) -> None:
        """Replace the file. Raises ``OSError`` if that fails; the file is then as it was."""
        write_safely(self._path, json.dumps({"format": FORMAT, **asdict(cards)}, ensure_ascii=False, indent=1).encode("utf-8"))

    def _free_name(self) -> Path:
        number = 1
        while (path := self._path.with_name(f"{self._path.stem}.unusable-{number}.json")).exists():
            number += 1
        return path


def _texts(data: Any, longest: int, most: int = MOST_LINKS) -> tuple[str, ...]:
    if not isinstance(data, list) or len(data) > most or not all(isinstance(one, str) and 0 < len(one) <= longest for one in data):
        raise ValueError("no texts")
    return tuple(data)


def _parse(data: dict[str, Any]) -> Cards:
    if data["format"] != FORMAT or not isinstance(data["cards"], list) or len(data["cards"]) > MOST_CARDS:
        raise ValueError("another format")
    cards = tuple(_card(one) for one in data["cards"])
    numbers = [one.number for one in cards]
    if type(data["present"]) is not int or type(data["last"]) is not int or len(set(numbers)) != len(numbers) or max(numbers, default=0) > data["last"]:
        raise ValueError("no numbers")
    return Cards(cards, data["present"] if data["present"] in numbers else 0, data["last"], _texts(data["removed"], 1000, 1000))


def _card(data: dict[str, Any]) -> Card:
    steps = tuple(PlanStep(**one) for one in data["steps"])
    if len(steps) > MOST_STEPS or any(not isinstance(one.what, str) or not 0 < len(one.what) <= LONGEST_STEP or one.where not in WHERE or one.state not in STATES for one in steps):
        raise ValueError("no steps")
    files = tuple((letter, way) for letter, way in data["files"])
    history = tuple(Event(float(one["at"]), one["text"]) for one in data["history"])
    _texts([one.text for one in history], LONGEST_EVENT, MOST_EVENTS)
    _texts([part for one in files for part in one], 1000, 2 * MOST_LINKS)
    card = Card(data["number"], data["name"], data["goal"], steps, data["state"], data["favourite"], float(data["made"]), float(data["used"]),
                _texts(data["programs"], 200), _texts(data["folders"], 1000), files, history, data.get("kind", ""), _texts(data.get("footage", []), 1000))  # both came later
    if (type(card.number) is not int or card.number < 1 or not isinstance(card.name, str) or not 0 < len(card.name) <= LONGEST_NAME or not isinstance(card.goal, str)
            or len(card.goal) > LONGEST_GOAL or card.state not in CARD_STATES or type(card.favourite) is not bool or not isinstance(card.kind, str) or len(card.kind) > 20):
        raise ValueError("no project")
    return card
