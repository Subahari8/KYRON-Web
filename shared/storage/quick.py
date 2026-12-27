"""The user's own quick messages, the buttons of the conversation (Web QM-1): one small file, replaced as a whole.

They are the user's own words, so nothing of them is logged. A file that cannot be used never stops KYRON: it is kept beside
the new one, and the first messages count again.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from shared.storage.safe_file import write_safely

FORMAT = 1
PLACES = 6  # Alt+1 to Alt+6; an empty text is a place without a button
LONGEST = 200  # characters
FIRST = ("Check your health", "Show recent files", "Show my downloads", "Gaming mode", "Normal mode", "Mute")


class QuickStore:
    """Loads and saves the messages."""

    def __init__(self, path: Path) -> None:
        """Use ``path``; nothing is read or written yet."""
        self._path = path

    def load(self) -> tuple[str, ...]:
        """Return the messages; an unusable file is set aside.

        Raises:
            OSError: If the file exists but cannot be read or set aside now.
        """
        try:
            content = self._path.read_bytes()
        except FileNotFoundError:
            return FIRST
        try:
            data = json.loads(content.decode("utf-8"))
            if data["format"] != FORMAT:
                raise ValueError("another format")
            return checked(data["messages"])
        except (ValueError, KeyError, TypeError, RecursionError):
            os.rename(self._path, self._free_name())  # on Windows this never replaces a file
            return FIRST

    def save(self, messages: tuple[str, ...]) -> None:
        """Replace the file. Raises ``OSError`` if that fails; the file is then as it was."""
        write_safely(self._path, json.dumps({"format": FORMAT, "messages": messages}, ensure_ascii=False, indent=1).encode("utf-8"))

    def _free_name(self) -> Path:
        number = 1
        while (path := self._path.with_name(f"{self._path.stem}.unusable-{number}.json")).exists():
            number += 1
        return path


def checked(messages: object) -> tuple[str, ...]:
    """Return ``messages`` in one line each. Raises ``ValueError`` if they are not ``PLACES`` texts that are short enough."""
    if not isinstance(messages, list) or len(messages) != PLACES or not all(isinstance(one, str) for one in messages):
        raise ValueError("not the messages")
    found = tuple(" ".join(one.split()) for one in messages)
    if any(len(one) > LONGEST for one in found):
        raise ValueError("too long")
    return found
