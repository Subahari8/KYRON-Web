"""Whether EREN speaks its answers (Web VO2): one small file with one yes or no, replaced as a whole.

A file that cannot be used is kept beside the new one under another name, and the answer is then no. Without a file, whoever makes the store says what counts.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from shared.storage.safe_file import write_safely

FORMAT = 1


class VoiceSettingStore:
    """Loads and saves the setting."""

    def __init__(self, path: Path, *, otherwise: bool = False) -> None:
        """Use ``path``; nothing is read or written yet. ``otherwise`` counts until the user has chosen."""
        self._path, self._otherwise = path, otherwise

    def load(self) -> tuple[bool, bool]:
        """Return the setting, and whether an unusable file was set aside.

        Raises:
            OSError: If the file exists but cannot be read or set aside now.
        """
        try:
            content = self._path.read_bytes()
        except FileNotFoundError:
            return self._otherwise, False
        try:
            return parse(content), False
        except (ValueError, KeyError, TypeError, RecursionError):
            os.rename(self._path, self._free_name())  # on Windows this never replaces a file
            return False, True

    def save(self, speaks: bool) -> None:
        """Replace the file. Raises ``OSError`` if that fails; the file is then as it was."""
        write_safely(self._path, json.dumps({"format": FORMAT, "speaks": speaks}).encode("utf-8"))

    def _free_name(self) -> Path:
        number = 1
        while (path := self._path.with_name(f"{self._path.stem}.unusable-{number}.json")).exists():
            number += 1
        return path


def parse(content: bytes) -> bool:
    """Return the setting in ``content``. Raises ``ValueError`` and the like if anything in it is wrong."""
    data = json.loads(content.decode("utf-8"))
    if data["format"] != FORMAT or type(data["speaks"]) is not bool:
        raise ValueError("another format")
    return data["speaks"]
