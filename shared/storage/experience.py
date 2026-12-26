"""What EREN has learned (Web E1): one small file with cards, replaced as a whole.

A card holds the user's own words, so it belongs to KYRON's private data. A file that cannot be used never stops KYRON: it is
kept beside the new one, and the list starts empty. Nothing is logged here.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from shared.storage.safe_file import write_safely

FORMAT = 1
MOST_CARDS = 500
MOST_WORDS = 300  # characters of one text
MOST_HISTORY = 20  # the newest ones
WORDS = "words"  # the kind of a card about the user's own words
VERIFIED, UNVERIFIED, DECLINED = "verified", "unverified", "declined"  # declined: the user did not want it, so it is not asked again
KINDS, STATES = frozenset({WORDS}), frozenset({VERIFIED, UNVERIFIED, DECLINED})
MADE, WORKED, FAILED, CORRECTED = "made", "worked", "failed", "corrected"
EVENTS = frozenset({MADE, WORKED, FAILED, CORRECTED})


@dataclass(frozen=True)
class Card:
    """One thing that EREN has learned."""

    number: int
    kind: str
    said: str  # the user's sentence, in its plain form
    does: str  # the commands it stands for, as the user would write them
    state: str
    made: float
    changed: float
    helped: int = 0  # how often it has worked since
    history: tuple[tuple[float, str], ...] = ()  # when, and one of ``EVENTS``


class ExperienceStore:
    """Loads and saves the cards."""

    def __init__(self, path: Path) -> None:
        """Use ``path``; nothing is read or written yet."""
        self._path = path

    def load(self) -> tuple[tuple[Card, ...], bool]:
        """Return the cards, and whether an unusable file was set aside.

        Raises:
            OSError: If the file exists but cannot be read or set aside now.
        """
        try:
            content = self._path.read_bytes()
        except FileNotFoundError:
            return (), False
        try:
            return parse(content), False
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
            os.rename(self._path, self._free_name())  # on Windows this never replaces a file
            return (), True

    def save(self, cards: tuple[Card, ...]) -> None:
        """Replace the file. Raises ``OSError`` if that fails; the file is then as it was."""
        write_safely(self._path, json.dumps({"format": FORMAT, "cards": [asdict(card) for card in cards]},
                                            ensure_ascii=False, indent=1).encode("utf-8"))

    def _free_name(self) -> Path:
        number = 1
        while (path := self._path.with_name(f"{self._path.stem}.unusable-{number}.json")).exists():
            number += 1
        return path


def _is_time(value: object) -> bool:
    return type(value) in (int, float) and 0 <= value < 1e11  # type: ignore[operator]


def parse(content: bytes) -> tuple[Card, ...]:
    """Return the cards in ``content``. Raises ``ValueError`` and the like if anything in it is wrong."""
    data = json.loads(content.decode("utf-8"))
    if data["format"] != FORMAT or not isinstance(data["cards"], list) or len(data["cards"]) > MOST_CARDS:
        raise ValueError("another format")
    names = {field.name for field in fields(Card)}
    cards = []
    for one in data["cards"]:
        if set(one) != names or one["kind"] not in KINDS or one["state"] not in STATES:
            raise ValueError("not a card")
        if not all(type(one[name]) is int and one[name] >= 0 for name in ("number", "helped")) or not all(_is_time(one[name]) for name in ("made", "changed")):
            raise ValueError("not a card")
        if not all(isinstance(one[name], str) and len(one[name]) <= MOST_WORDS for name in ("said", "does")) or not one["said"]:
            raise ValueError("not a card")
        history = tuple((when, what) for when, what in one["history"])
        if len(history) > MOST_HISTORY or not all(_is_time(when) and what in EVENTS for when, what in history):
            raise ValueError("not a card")
        cards.append(Card(**{**one, "history": history}))
    if len({card.number for card in cards}) != len(cards) or len({(card.kind, card.said) for card in cards}) != len(cards):
        raise ValueError("two cards for one thing")
    return tuple(cards)
