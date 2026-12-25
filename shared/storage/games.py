"""The user's own list of games (Web M5-F2): one small file with paths of programs, replaced as a whole.

A file that cannot be used is kept beside the new one under another name, and the list starts empty. Nothing is logged.
"""

from __future__ import annotations

import json
import os
from pathlib import Path, PureWindowsPath

from shared.storage.safe_file import write_safely

FORMAT = 1
MOST = 200


class GameListStore:
    """Loads and saves the list."""

    def __init__(self, path: Path) -> None:
        """Use ``path``; nothing is read or written yet."""
        self._path = path

    def load(self) -> tuple[tuple[str, ...], bool]:
        """Return the paths, and whether an unusable file was set aside.

        Raises:
            OSError: If the file exists but cannot be read or set aside now.
        """
        try:
            content = self._path.read_bytes()
        except FileNotFoundError:
            return (), False
        try:
            return parse(content), False
        except (ValueError, KeyError, TypeError, RecursionError):
            os.rename(self._path, self._free_name())  # on Windows this never replaces a file
            return (), True

    def save(self, programs: tuple[str, ...]) -> None:
        """Replace the file. Raises ``OSError`` if that fails; the file is then as it was."""
        write_safely(self._path, json.dumps({"format": FORMAT, "programs": programs}, ensure_ascii=False, indent=1).encode("utf-8"))

    def _free_name(self) -> Path:
        number = 1
        while (path := self._path.with_name(f"{self._path.stem}.unusable-{number}.json")).exists():
            number += 1
        return path


def parse(content: bytes) -> tuple[str, ...]:
    """Return the paths in ``content``. Raises ``ValueError`` and the like if anything in it is wrong."""
    data = json.loads(content.decode("utf-8"))
    programs = data["programs"]
    if data["format"] != FORMAT or not isinstance(programs, list) or len(programs) > MOST:
        raise ValueError("another format")
    if not all(isinstance(one, str) and PureWindowsPath(one).is_absolute() and one.lower().endswith(".exe") for one in programs):
        raise ValueError("not a program")
    return tuple(programs)
