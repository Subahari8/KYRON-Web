"""The user's own flashcards (Web FC-1, FC-2, FC-6): one file of private data, replaced as a whole.

A removed card stays in the file, so that it can come back. Nothing is logged. A file that cannot be used never stops KYRON: it is kept beside the new one.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from typing import Any

from shared.storage.safe_file import write_safely

FORMAT = 1
MOST_CARDS = 2000  # with the removed ones
LONGEST_FRONT, LONGEST_BACK, LONGEST_TOPIC = 500, 2000, 60
MOST_BOX = 6


@dataclass(frozen=True)
class Flashcard:
    """One card. ``box`` counts how often it was known one after another; ``due`` is the day on which it comes back."""

    number: int
    front: str
    back: str
    topic: str = ""
    box: int = 0
    due: str = ""  # YYYY-MM-DD; empty: at once
    known: int = 0
    missed: int = 0
    removed: bool = False


class FlashcardStore:
    """Loads and saves them."""

    def __init__(self, path: Path) -> None:
        """Use ``path``; nothing is read or written yet."""
        self._path = path

    def load(self) -> tuple[Flashcard, ...]:
        """Return all cards; an unusable file is set aside.

        Raises:
            OSError: If the file exists but cannot be read or set aside now.
        """
        try:
            content = self._path.read_bytes()
        except FileNotFoundError:
            return ()
        try:
            return _parse(json.loads(content.decode("utf-8")))
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
            os.rename(self._path, self._free_name())  # on Windows this never replaces a file
            return ()

    def save(self, cards: tuple[Flashcard, ...]) -> None:
        """Replace the file. Raises ``OSError`` if that fails; the file is then as it was."""
        write_safely(self._path, json.dumps({"format": FORMAT, "cards": [asdict(one) for one in cards]}, ensure_ascii=False, indent=1).encode("utf-8"))

    def _free_name(self) -> Path:
        number = 1
        while (path := self._path.with_name(f"{self._path.stem}.unusable-{number}.json")).exists():
            number += 1
        return path


def _parse(data: dict[str, Any]) -> tuple[Flashcard, ...]:
    if data["format"] != FORMAT or not isinstance(data["cards"], list) or len(data["cards"]) > MOST_CARDS:
        raise ValueError("another format")
    cards = tuple(Flashcard(**one) for one in data["cards"])
    for one in cards:
        texts = ((one.front, LONGEST_FRONT, 1), (one.back, LONGEST_BACK, 1), (one.topic, LONGEST_TOPIC, 0))
        if any(not isinstance(text, str) or not least <= len(text) <= most for text, most, least in texts) or any(type(number) is not int or number < 0 for number in (one.number, one.box, one.known, one.missed)):
            raise ValueError("no card")
        if one.box > MOST_BOX or type(one.removed) is not bool or not isinstance(one.due, str):
            raise ValueError("no card")
        if one.due:
            date.fromisoformat(one.due)
    if len({one.number for one in cards}) != len(cards):
        raise ValueError("no numbers")
    return cards
