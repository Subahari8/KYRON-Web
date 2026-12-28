"""What KYRON remembers about recordings (Web CR-14, CR-18): one file of private data, replaced as a whole.

The recordings themselves stay where OBS has put them; KYRON never moves, renames or deletes one. Nothing is logged. A file that cannot be used never stops
KYRON: it is kept beside the new one.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from shared.storage.safe_file import write_safely

FORMAT = 1
MOST_RECORDINGS = 500
MOST_MARKS = 500
LONGEST_NOTE = 100
MARK, PRIVATE, PUBLIC = "mark", "private", "public"  # a good moment; from here nobody may see it; from here everybody may
RUNNING, DONE, UNKNOWN = "running", "done", "unknown"  # unknown: KYRON did not see where the file is


@dataclass(frozen=True)
class Mark:
    """One mark, at a time of the recording in milliseconds."""

    at: int
    kind: str = MARK
    note: str = ""


@dataclass(frozen=True)
class Recording:
    """One recording."""

    number: int
    started: str  # with the time zone
    state: str = RUNNING
    file: str = ""
    milliseconds: int = 0
    size: int = 0
    project: int = 0  # the number of the user's project; 0: none
    marks: tuple[Mark, ...] = ()
    paused: bool = False  # whether it was ever paused
    name: str = ""  # with the project's name and a number, once KYRON has given it (CR-30)


class RecordingStore:
    """Loads and saves them."""

    def __init__(self, path: Path) -> None:
        """Use ``path``; nothing is read or written yet."""
        self._path = path

    def load(self) -> tuple[Recording, ...]:
        """Return all, the oldest first; an unusable file is set aside.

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

    def save(self, recordings: tuple[Recording, ...]) -> None:
        """Replace the file; only the newest are kept in the list. Raises ``OSError`` if that fails; the file is then as it was."""
        write_safely(self._path, json.dumps({"format": FORMAT, "recordings": [asdict(one) for one in recordings[-MOST_RECORDINGS:]]}, ensure_ascii=False, indent=1).encode("utf-8"))

    def _free_name(self) -> Path:
        number = 1
        while (path := self._path.with_name(f"{self._path.stem}.unusable-{number}.json")).exists():
            number += 1
        return path


def _parse(data: Any) -> tuple[Recording, ...]:
    if data["format"] != FORMAT or not isinstance(data["recordings"], list) or len(data["recordings"]) > MOST_RECORDINGS:
        raise ValueError("another format")
    found = []
    for one in data["recordings"]:
        marks = one["marks"]
        if not isinstance(marks, list) or len(marks) > MOST_MARKS:
            raise ValueError("not a list of marks")
        recording = Recording(**{**one, "marks": tuple(Mark(**mark) for mark in marks)})
        if any(type(value) is not int or value < 0 for value in (recording.number, recording.milliseconds, recording.size, recording.project, *(mark.at for mark in recording.marks))):
            raise ValueError("not a number")
        if recording.state not in (RUNNING, DONE, UNKNOWN) or type(recording.paused) is not bool or not isinstance(recording.file, str) or not isinstance(recording.name, str) or datetime.fromisoformat(recording.started).tzinfo is None:
            raise ValueError("not a recording")
        if any(mark.kind not in (MARK, PRIVATE, PUBLIC) or not isinstance(mark.note, str) or len(mark.note) > LONGEST_NOTE for mark in recording.marks):
            raise ValueError("not a mark")
        found.append(recording)
    if len({one.number for one in found}) != len(found):
        raise ValueError("a number twice")
    return tuple(found)
