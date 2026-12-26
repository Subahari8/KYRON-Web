"""Which code projects the user has chosen, and the files opened last (Web V1): one small file, replaced as a whole.

It holds folder and file names, so it belongs to KYRON's private data. A file that cannot be used never stops KYRON: it is
kept beside the new one, and the list starts empty. Nothing is logged here.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from shared.storage.safe_file import write_safely

FORMAT = 1
MOST_PROJECTS = 30
MOST_RECENT = 8  # files for every project


@dataclass(frozen=True)
class Project:
    """One chosen folder. The list has the one used last at its beginning."""

    folder: str
    recent: tuple[str, ...] = ()  # ways below the folder, the newest first
    runs: bool = False  # whether the user has agreed that its code is carried out


class ProjectStore:
    """Loads and saves the projects."""

    def __init__(self, path: Path) -> None:
        """Use ``path``; nothing is read or written yet."""
        self._path = path

    def load(self) -> tuple[Project, ...]:
        """Return the projects; an unusable file is set aside.

        Raises:
            OSError: If the file exists but cannot be read or set aside now.
        """
        try:
            content = self._path.read_bytes()
        except FileNotFoundError:
            return ()
        try:
            return parse(content)
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
            os.rename(self._path, self._free_name())  # on Windows this never replaces a file
            return ()

    def save(self, projects: tuple[Project, ...]) -> None:
        """Replace the file. Raises ``OSError`` if that fails; the file is then as it was."""
        write_safely(self._path, json.dumps({"format": FORMAT, "projects": [asdict(one) for one in projects]},
                                            ensure_ascii=False, indent=1).encode("utf-8"))

    def _free_name(self) -> Path:
        number = 1
        while (path := self._path.with_name(f"{self._path.stem}.unusable-{number}.json")).exists():
            number += 1
        return path


def parse(content: bytes) -> tuple[Project, ...]:
    """Return the projects in ``content``. Raises ``ValueError`` and the like if anything in it is wrong."""
    data = json.loads(content.decode("utf-8"))
    if data["format"] != FORMAT or not isinstance(data["projects"], list) or len(data["projects"]) > MOST_PROJECTS:
        raise ValueError("another format")
    found = []
    for one in data["projects"]:
        folder, recent, runs = one["folder"], one["recent"], one.get("runs", False)  # since Web V2
        if not isinstance(folder, str) or not folder or type(runs) is not bool or not isinstance(recent, list) or len(recent) > MOST_RECENT or not all(
                isinstance(way, str) and way for way in recent):
            raise ValueError("not a project")
        found.append(Project(folder, tuple(recent), runs))
    return tuple(found)
