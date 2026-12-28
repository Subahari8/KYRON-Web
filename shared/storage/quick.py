"""The message buttons of every workspace (Web QM-1, QM-4): one small file, replaced as a whole.

Only what the user has changed is kept; for every other workspace the first buttons count, which are made here. They are the user's own
words, so nothing of them is logged. A file that cannot be used never stops KYRON: it is kept beside the new one.
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from pathlib import Path

from shared.storage.safe_file import write_safely

FORMAT = 2
PLACES = 9  # Alt+1 to Alt+9; an empty text is a place without a button
LONGEST = 200  # characters
FIRST: dict[str, tuple[str, ...]] = {  # what makes sense there, and only what EREN really can do
    "home": ("What is unfinished?", "Show my plan", "Check your health", "Show recent files", "Show my downloads", "Show my programs", "Gaming mode", "Normal mode", "Mute"),
    "create": ("Show recent videos", "Show recent images", "Show my recordings", "Show my references", "Open my E workspace", "Editing mode"),
    "develop": ("Run it", "Stop the program", "What is wrong here?", "Go back", "Which files are open", "Show my programs"),
    "record": ("Start recording", "Mark this", "Pause recording", "Resume recording", "Stop recording", "Show my recordings", "Open OBS", "Quiet mode"),
    "learn": ("Quiz me", "Show my flashcards", "Show my notes", "New note", "Show my collections", "Show my references", "Take my shared files", "What have you learned?", "Open the galaxy"),
    "projects": ("Show my projects", "Show my plan", "Go on with my plan", "Show my programs", "Show recent files", "Open my C workspace", "Open my E workspace"),
    "system": ("Check your health", "How busy is my computer?", "Show my windows", "Organise my downloads", "Which mode is on", "How much space is free?", "Show my startup apps", "Shut down my PC"),
}


class QuickStore:
    """Loads and saves the messages."""

    def __init__(self, path: Path) -> None:
        """Use ``path``; nothing is read or written yet."""
        self._path = path

    def load(self) -> dict[str, tuple[str, ...]]:
        """Return the messages of the workspaces that the user has changed; an unusable file is set aside.

        Raises:
            OSError: If the file exists but cannot be read or set aside now.
        """
        try:
            content = self._path.read_bytes()
        except FileNotFoundError:
            return {}
        try:
            data = json.loads(content.decode("utf-8"))
            if data["format"] == 1:  # until QM-4 the same six stood everywhere; now they are those of Home
                old = checked([*data["messages"], *[""] * (PLACES - len(data["messages"]))])
                return {"home": old}
            if data["format"] != FORMAT or not isinstance(data["places"], dict) or not set(data["places"]) <= set(FIRST):
                raise ValueError("another format")
            return {place: checked(messages) for place, messages in data["places"].items()}
        except (ValueError, KeyError, TypeError, RecursionError):
            os.rename(self._path, self._free_name())  # on Windows this never replaces a file
            return {}

    def save(self, places: Mapping[str, tuple[str, ...]]) -> None:
        """Replace the file. Raises ``OSError`` if that fails; the file is then as it was."""
        write_safely(self._path, json.dumps({"format": FORMAT, "places": dict(places)}, ensure_ascii=False, indent=1).encode("utf-8"))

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


def filled(messages: tuple[str, ...]) -> tuple[str, ...]:
    """Return ``messages`` with an empty text for every place without a button."""
    return (*messages, *[""] * (PLACES - len(messages)))
