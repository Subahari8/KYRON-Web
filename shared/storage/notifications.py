"""The saved notification history of KYRON Web (Web M5-D): one small file, replaced as a whole.

A file that cannot be used never stops KYRON: it is kept beside the new one under another name, and the history starts
empty. Nothing is logged here.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from shared.storage.safe_file import write_safely

FORMAT = 1
LEVELS = ("information", "warning", "critical")
MOST_TEXT = 500  # characters of one text


@dataclass(frozen=True)
class Note:
    """One notification."""

    number: int
    time: datetime  # with its time zone
    level: str
    source: str
    text: str
    read: bool = False


@dataclass(frozen=True)
class History:
    """Everything that is saved."""

    notes: tuple[Note, ...] = ()  # the oldest first
    last: int = 0  # the highest number that was ever given
    quiet_since: datetime | None = None  # Quiet Mode, or ``None``


class NotificationStore:
    """Loads and saves the history."""

    def __init__(self, path: Path) -> None:
        """Use ``path``; nothing is read or written yet."""
        self._path = path

    def load(self) -> tuple[History, bool]:
        """Return the history, and whether an unusable file was set aside.

        Raises:
            OSError: If the file exists but cannot be read or set aside now.
        """
        try:
            content = self._path.read_bytes()
        except FileNotFoundError:
            return History(), False
        try:
            return parse(content), False
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError, OverflowError):
            os.rename(self._path, self._free_name())  # on Windows this never replaces a file
            return History(), True

    def save(self, history: History) -> None:
        """Replace the file. Raises ``OSError`` if that fails; the file is then as it was."""
        data = {"format": FORMAT, "last": history.last,
                "quiet_since": history.quiet_since.isoformat() if history.quiet_since else None,
                "notes": [{**asdict(note), "time": note.time.isoformat()} for note in history.notes]}
        write_safely(self._path, json.dumps(data, ensure_ascii=False, indent=1).encode("utf-8"))

    def _free_name(self) -> Path:
        number = 1
        while (path := self._path.with_name(f"{self._path.stem}.unusable-{number}.json")).exists():
            number += 1
        return path


def parse(content: bytes) -> History:
    """Return the history in ``content``. Raises ``ValueError`` and the like if anything in it is wrong."""
    data = json.loads(content.decode("utf-8"))
    if data["format"] != FORMAT or type(data["last"]) is not int:
        raise ValueError("another format")
    notes = tuple(_note(one) for one in data["notes"])
    numbers = [note.number for note in notes]
    if numbers != sorted(set(numbers)) or (numbers and (numbers[0] < 1 or numbers[-1] > data["last"])):
        raise ValueError("wrong numbers")
    return History(notes, data["last"], _time(data["quiet_since"]) if data["quiet_since"] is not None else None)


def _note(data: dict[str, object]) -> Note:
    note = Note(data["number"], _time(data["time"]), data["level"], data["source"], data["text"], data["read"])  # type: ignore
    if type(note.number) is not int or note.level not in LEVELS or type(note.read) is not bool or not (
            isinstance(note.source, str) and isinstance(note.text, str) and len(note.text) <= MOST_TEXT):
        raise ValueError("not a notification")
    return note


def _time(text: object) -> datetime:
    time = datetime.fromisoformat(text)  # type: ignore[arg-type]
    if time.tzinfo is None:
        raise ValueError("a time without its zone")
    return time.astimezone(timezone.utc)
