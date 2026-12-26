"""What EREN knows about the files in its own space (Web K2): one small file, replaced as a whole.

It holds names, descriptions and where a file came from, so it belongs to KYRON's private data. A file that cannot be used never
stops KYRON: it is kept beside the new one, and the list starts empty. Nothing is logged here.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from shared.storage.safe_file import write_safely

FORMAT = 1
MOST_WORDS = 300  # characters of one description
MOST_CARDS = 20_000


@dataclass(frozen=True)
class Card:
    """What is known about one file."""

    place: str  # its space and the way below it: "E:References\\Reels and Shorts\\Videos\\a.mp4"
    size: int
    words: str = ""  # what the local model saw
    own: str = ""  # what the user wrote; it counts more
    shape: str = ""  # vertical, landscape or square; measured
    was: str = ""  # its name in the Shared Workspace
    source: tuple[int, ...] = ()  # which file it was copied from: volume, number, size, time
    checksum: str = ""
    removed_from: str = ""  # its place before it was removed


class KnowledgeStore:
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


def parse(content: bytes) -> tuple[Card, ...]:
    """Return the cards in ``content``. Raises ``ValueError`` and the like if anything in it is wrong."""
    data = json.loads(content.decode("utf-8"))
    if data["format"] != FORMAT or not isinstance(data["cards"], list) or len(data["cards"]) > MOST_CARDS:
        raise ValueError("another format")
    names = {field.name for field in fields(Card)}
    cards = []
    for one in data["cards"]:
        if set(one) != names or type(one["size"]) is not int or not all(type(number) is int for number in one["source"]):
            raise ValueError("not a card")
        if not all(isinstance(one[name], str) for name in names - {"size", "source"}) or max(len(one["words"]), len(one["own"])) > MOST_WORDS:
            raise ValueError("not a card")
        cards.append(Card(**{**one, "source": tuple(one["source"])}))
    if len({card.place.casefold() for card in cards}) != len(cards):
        raise ValueError("two cards for one file")
    return tuple(cards)
