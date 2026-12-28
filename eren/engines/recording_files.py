"""Give a finished recording the name of its project (Web CR-28 to CR-32).

``Snake game 1.mkv`` lies in the folder for recordings; from the second one on, all of the project lie in ``Snake game``. Marks are written beside the video as
``.srt``, which editing programs open. This is the only place where KYRON writes into the Shared Workspace, and only in this one folder.

* Only recordings are touched that KYRON has seen being made; the caller hands them over.
* Nothing is overwritten (``os.rename`` never replaces a file on Windows) and nothing is deleted. After every single step each file has a whole name.
* A video on another drive stays where it is: moving it would copy gigabytes.
* Names go to the caller only, never into the log.
"""

from __future__ import annotations

import logging
import os
import re
import time
from collections.abc import Callable, Iterable
from pathlib import Path

from shared.storage.recordings import MARK, PRIVATE, PUBLIC, Mark
from shared.storage.safe_file import write_safely

_LOGGER = logging.getLogger(__name__)
LONGEST_NAME = 64
MARK_MILLISECONDS = 2000
BUSY_SECONDS = 5.0  # OBS may still hold the file for a moment
VIDEOS = (".mkv", ".mp4", ".mov", ".flv", ".ts", ".m4v")
_NOT_IN_NAMES = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_DEVICES = frozenset(("CON", "PRN", "AUX", "NUL", *(f"COM{number}" for number in range(1, 10)), *(f"LPT{number}" for number in range(1, 10))))


class RecordingFiles:
    """The folder for recordings. Called by one thread at a time."""

    def __init__(self, root: Path | None, *, clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep) -> None:
        """``root``: the folder; ``None``: every recording stays as it is."""
        self._root, self._clock, self._sleep = root, clock, sleep

    def give_name(self, video: Path, project: str, earlier: Iterable[Path], marks: tuple[Mark, ...], length: int) -> tuple[Path, dict[Path, Path]]:
        """Name ``video`` after ``project``; return its new place, and where ``earlier`` ones of the project are now.

        Args:
            video: A finished recording.
            project: The name of the project.
            earlier: The files of its other recordings; only those with a name of ours in the folder itself are moved.
            marks: What was marked.
            length: The length of the recording in milliseconds.

        Raises:
            OSError: If it did not work; the video has its old name then.
        """
        name, root = safe_name(project), self._root
        if root is None or not name:
            raise OSError("no folder or no usable name")
        if os.path.splitdrive(video)[0].casefold() != os.path.splitdrive(root)[0].casefold():
            raise OSError("another drive")
        if video.is_symlink() or not video.is_file():
            raise OSError("no file")
        _folder(root)
        own, moved = root / name, {}
        ours = [one for one in earlier if one.parent == root and _number(one.name, name) and one.is_file() and one != video]
        if ours or own.is_dir():
            _folder(own)
            for one in ours:
                try:
                    os.rename(one, own / one.name)
                except OSError:
                    continue  # in use or taken: it stays as it is, and the next recording tries again
                moved[one] = own / one.name
                if (beside := one.with_suffix(".srt")).is_file():
                    try:
                        os.rename(beside, own / beside.name)
                    except OSError:
                        _LOGGER.warning("A file with marks could not be moved beside its video.")
        place = own if own.is_dir() else root
        number = max((_number(one, name) for folder in {root, place} for one in os.listdir(folder)), default=0) + 1
        target = self._rename(video, place, name, number)
        self.write_marks(target, marks, length)
        _LOGGER.info("A recording got the name of its project.")
        return target, moved

    def _rename(self, video: Path, place: Path, name: str, number: int) -> Path:
        end = self._clock() + BUSY_SECONDS
        while True:
            target = place / f"{name} {number}{video.suffix.lower()}"
            try:
                os.rename(video, target)
                return target
            except FileExistsError:
                number += 1
            except PermissionError:
                if self._clock() >= end:
                    raise
                self._sleep(0.25)

    @staticmethod
    def write_marks(video: Path, marks: tuple[Mark, ...], length: int) -> bool:
        """Write the marks beside ``video``, unless there are none or a file is there already; return whether they are there now."""
        content, beside = subtitles(marks, length), video.with_suffix(".srt")
        if not content or beside.exists():
            return False
        try:
            write_safely(beside, content.encode("utf-8"))
        except OSError as error:
            _LOGGER.warning("The marks could not be written beside the video (%s).", type(error).__name__)
            return False
        return True


def safe_name(project: str) -> str:
    """Return ``project`` as the name of a file, or an empty text if nothing usable is in it."""
    name = " ".join(_NOT_IN_NAMES.sub(" ", "".join(sign if sign.isprintable() else " " for sign in project)).split())[:LONGEST_NAME].strip(" .")
    return "" if name.split(".")[0].upper().strip() in _DEVICES else name


def subtitles(marks: tuple[Mark, ...], length: int) -> str:
    """Return the marks as SubRip text: a mark for two seconds, a private part from its beginning to its end."""
    lines: list[tuple[int, int, str]] = []
    count, private = 0, None
    for one in sorted(marks, key=lambda mark: mark.at):
        if one.kind == MARK:
            count += 1
            lines.append((one.at, one.at + MARK_MILLISECONDS, f"Mark {count}{f': {one.note}' if one.note else ''}"))
        elif one.kind == PRIVATE and private is None:
            private = one.at
        elif one.kind == PUBLIC and private is not None:
            lines.append((private, max(one.at, private + 1), "PRIVATE"))
            private = None
    if private is not None:
        lines.append((private, max(length, private + MARK_MILLISECONDS), "PRIVATE"))
    return "\n".join(f"{number}\n{_time(start)} --> {_time(end)}\n{text}\n" for number, (start, end, text) in enumerate(sorted(lines), 1))


def _time(milliseconds: int) -> str:
    seconds, rest = divmod(milliseconds, 1000)
    return f"{seconds // 3600:02}:{seconds % 3600 // 60:02}:{seconds % 60:02},{rest:03}"


def _number(file: str, name: str) -> int:
    """Return 3 for "Snake game 3.mkv" if ``name`` is "Snake game", else 0."""
    match = re.fullmatch(rf"{re.escape(name)} ([1-9][0-9]{{0,5}})\.[^.]+", file, re.IGNORECASE)
    return int(match[1]) if match else 0


def _folder(folder: Path) -> None:
    """Make ``folder`` if it is missing; it must be a real one and no link to another place."""
    folder.mkdir(exist_ok=True)
    if folder.is_symlink() or folder.is_junction() or not folder.is_dir():
        raise OSError("no real folder")
