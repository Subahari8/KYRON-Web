"""The user's collections (Web NO-4): names that hold notes and files of the galaxy together. One file of private data, replaced as a whole.

Nothing on the disk belongs to a collection, and nothing of it is logged. A file that cannot be used never stops KYRON: it is kept beside the new one.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from shared.storage.safe_file import write_safely

FORMAT = 1
MOST_COLLECTIONS = 50
MOST_IN_ONE = 200  # notes, and files
LONGEST_NAME = 60


@dataclass(frozen=True)
class Collection:
    """``notes`` are names of notes, ``files`` are (letter of the workspace, way below it)."""

    number: int
    name: str
    notes: tuple[str, ...] = ()
    files: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class Collections:
    """All of them, and the highest number that was given."""

    all: tuple[Collection, ...] = ()
    last: int = 0


class CollectionStore:
    """Loads and saves them."""

    def __init__(self, path: Path) -> None:
        """Use ``path``; nothing is read or written yet."""
        self._path = path

    def load(self) -> Collections:
        """Return what is kept; an unusable file is set aside.

        Raises:
            OSError: If the file exists but cannot be read or set aside now.
        """
        try:
            content = self._path.read_bytes()
        except FileNotFoundError:
            return Collections()
        try:
            return _parse(json.loads(content.decode("utf-8")))
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
            os.rename(self._path, self._free_name())  # on Windows this never replaces a file
            return Collections()

    def save(self, kept: Collections) -> None:
        """Replace the file. Raises ``OSError`` if that fails; the file is then as it was."""
        write_safely(self._path, json.dumps({"format": FORMAT, **asdict(kept)}, ensure_ascii=False, indent=1).encode("utf-8"))

    def _free_name(self) -> Path:
        number = 1
        while (path := self._path.with_name(f"{self._path.stem}.unusable-{number}.json")).exists():
            number += 1
        return path


def _parse(data: dict[str, Any]) -> Collections:
    if data["format"] != FORMAT or not isinstance(data["all"], list) or len(data["all"]) > MOST_COLLECTIONS or type(data["last"]) is not int:
        raise ValueError("another format")
    found = []
    for one in data["all"]:
        files = tuple((letter, way) for letter, way in one["files"])
        texts = [one["name"], *one["notes"], *(part for file in files for part in file)]
        if (type(one["number"]) is not int or not 0 < one["number"] <= data["last"] or not isinstance(one["notes"], list) or len(one["name"]) > LONGEST_NAME
                or not all(isinstance(text, str) and 0 < len(text) <= 1000 for text in texts) or max(len(one["notes"]), len(files)) > MOST_IN_ONE):
            raise ValueError("no collection")
        found.append(Collection(one["number"], one["name"], tuple(one["notes"]), files))
    if len({one.number for one in found}) != len(found):
        raise ValueError("no numbers")
    return Collections(tuple(found), data["last"])
