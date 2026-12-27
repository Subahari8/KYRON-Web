"""EREN's own space: what the Knowledge Galaxy shows, small pictures, and the making of its folders (Web K1).

* The page gets numbers for files and folders (``SystemFiles.behind``), never a path.
* The only change here is ``MAKE_FOLDERS``: it makes the fixed folders of ``eren.files.knowledge``, and only after the Owner's yes.
  It overwrites and removes nothing; what is in the way stays.
* A small picture is made only of a picture or video whose first bytes fit its ending, and only while it is unchanged.
* **Privacy.** No name and no path goes into a mission or the log.
"""

from __future__ import annotations

import logging
import os
import threading
from collections import OrderedDict
from dataclasses import dataclass

from eren.engines.files import SystemFiles
from eren.execution.registry import ActionResult, ExecutorMetadata, completed, refused
from eren.files.finder import Found, Mark, _is_there
from eren.files.kinds import HEAD, category_of, fits
from eren.files.knowledge import MOST_COUNTED, STARS, Shelf, Shelves, _is_shown, file_at, folder_at, path_of
from eren.files.scanner import ScanReport, scan
from eren.planning.plan import Action
from integrations.windows.previews import Previews

_LOGGER = logging.getLogger(__name__)

ENGINE = "KNOWLEDGE"
MAKE_FOLDERS = "MAKE_FOLDERS"
AT_ONCE = 3
MOST_KEPT = 300  # small pictures in memory
WAIT_SECONDS = 5.0
LARGE = 640  # pixels for the longer side of a picture that the local model looks at


@dataclass(frozen=True)
class Line:
    """One file or folder, as the page may know it."""

    key: int  # 0: a fixed folder that does not exist yet
    name: str
    place: str  # of a fixed folder
    folder: bool
    kind: str = ""  # Videos, Images, Documents ...
    ending: str = ""
    size: int = 0
    changed: float = 0.0
    files: int | None = None


@dataclass(frozen=True)
class Look:
    """What a place holds, as the page may know it."""

    names: tuple[str, ...]
    key: int  # of the folder itself, 0 if it does not exist
    lines: tuple[Line, ...]
    total: int
    unreadable: bool


class KnowledgeExecutor:
    """Makes the fixed folders, on the mission worker."""

    def __init__(self, shelves: Shelves) -> None:
        self._shelves, self._agreed, self._closed = shelves, False, False

    @property
    def metadata(self) -> ExecutorMetadata:
        return ExecutorMetadata(engine=ENGINE, name="Knowledge", contract_version="1", action_timeout=30.0)

    @property
    def capabilities(self) -> frozenset[str]:
        return frozenset({MAKE_FOLDERS})

    def agree(self) -> None:
        """The Owner has said yes to making the folders; it counts once."""
        self._agreed = True

    def close(self) -> None:
        self._closed = True

    def execute(self, action: Action) -> ActionResult:
        agreed, self._agreed = self._agreed, False
        if action.action != MAKE_FOLDERS or action.details or not agreed or self._closed:
            return refused("That needs a clear yes first, so nothing was done.")
        root = self._shelves.root
        if root is None or not _is_there(root.path):
            return refused("The E workspace is not there now, so nothing was changed.")
        made = failed = 0
        for place in self._shelves.missing():
            path = path_of(root, place)
            try:
                if os.path.normcase(os.path.realpath(os.path.dirname(path), strict=True)) != os.path.normcase(os.path.dirname(path)):
                    raise OSError("a link")  # it would lie somewhere else
                os.mkdir(path)
                made += 1
            except OSError as error:
                failed += 1
                _LOGGER.warning("A folder for the galaxy could not be made: %s.", type(error).__name__)
        _LOGGER.info("Folders for the galaxy: %d made, %d failed.", made, failed)
        if failed:
            return refused(f"{made} folders were made, but {failed} could not be made. Please look whether something with the same name is in the way.") if not made \
                else completed(f"{made} folders were made. {failed} could not be made.")
        return completed(f"{made} folders were made." if made else "All folders are there already.")

    def shutdown(self) -> None:
        """Nothing to stop."""


class SystemKnowledge:
    """The galaxy for the core. It hands out no path and nothing of the integrations."""

    def __init__(self, files: SystemFiles, shelves: Shelves | None = None, previews: Previews | None = None) -> None:
        """Nothing is read yet. A test hands over all three."""
        self._files = files
        self._shelves = shelves if shelves is not None else Shelves((), None) if os.environ.get("KYRON_TEST_NO_PROGRAMS") else Shelves(files.workspaces)
        self._previews = previews if previews is not None else Previews()
        self._executor = KnowledgeExecutor(self._shelves)
        self._places = threading.Semaphore(AT_ONCE)
        self._guard = threading.Lock()
        self._kept: OrderedDict[tuple[str, Mark], bytes] = OrderedDict()

    @property
    def shelves(self) -> Shelves:
        """The places, for ``eren.engines.keeper``."""
        return self._shelves

    @property
    def executor(self) -> KnowledgeExecutor:
        """For the registry of the Mission Manager."""
        return self._executor

    def close(self) -> None:
        """KYRON stops: forget everything."""
        self._executor.close()
        with self._guard:
            self._kept.clear()

    def agree(self) -> None:
        """The Owner has said yes to making the folders."""
        self._executor.agree()

    def incomplete(self) -> bool:
        """Whether fixed folders are missing that could be made now."""
        return bool(self._shelves.missing())

    def counts(self) -> dict[str, int]:
        """Return how many files every star holds."""
        return {star: self._shelves.count(star) for star in STARS}

    def look(self, place: str = "", key: int = 0) -> Look | None:
        """Look into a fixed ``place``, or into the folder ``key`` that was shown before; ``None`` if it is not there."""
        if not key:
            shelf = self._shelves.place(place)
            return self._told(shelf) if shelf is not None else None
        found = self._files.behind(key)
        if found is None or not found.record.is_directory or not self._files.is_unchanged(found):
            return None
        return self._told(self._shelves.folder(found))

    def about(self, key: int) -> tuple[Line, tuple[str, ...]] | None:
        """Return what the page may know of the file ``key`` that was shown, and the names of the folders in which it lies; ``None`` if it has changed or gone."""
        found = self._files.behind(key)
        if found is None or found.record.is_directory or not self._files.is_unchanged(found):
            return None
        file, ending = self._files.offer(found), found.record.extension.lower()
        way = os.path.relpath(os.path.dirname(found.record.path), found.workspace.path)
        return (Line(file.key, file.name, "", False, category_of(ending), ending.lstrip("."), file.size, file.changed),
                (f"{found.workspace.letter} workspace", *(one for one in way.split(os.sep) if one != ".")))

    def picture(self, key: int) -> bytes:
        """Return a small PNG picture of the file ``key``, or nothing. It may take a moment."""
        found = self._files.behind(key)
        if found is None or found.record.is_directory or category_of(found.record.extension) not in ("Images", "Videos"):
            return b""
        name = (found.record.path, found.mark)
        with self._guard:
            if name in self._kept:
                self._kept.move_to_end(name)
                return self._kept[name]
        if not self._places.acquire(timeout=WAIT_SECONDS):
            return b""
        try:
            if not self._files.is_unchanged(found) or not _is_what_it_says(found):
                return b""
            made = self._previews.picture(found.record.path)
        except OSError as error:
            _LOGGER.warning("A small picture could not be made: %s.", type(error).__name__)
            return b""
        finally:
            self._places.release()
        with self._guard:
            self._kept[name] = made
            while len(self._kept) > MOST_KEPT:
                self._kept.popitem(last=False)
        return made

    def large_picture(self, path: str) -> bytes:
        """Return a larger PNG picture of a file that lies in one of the three spaces, for the local model; or nothing."""
        spaces = [one for one in (*self._shelves.own, self._shelves.shared) if one is not None]
        if not any(file_at(one, os.path.relpath(path, one.path)) is not None for one in spaces if path[:2].casefold() == one.path[:2].casefold()):
            return b""
        try:
            return self._previews.picture(path, LARGE)
        except OSError:
            return b""

    def files_in(self, place: str) -> list[Found]:
        """Return the files below a fixed place, or in ``Removed``, the newest first."""
        found = []
        for space in self._shelves.own if place == "Removed" else filter(None, (self._shelves.root,)):
            folder = folder_at(space, place.replace("/", os.sep))
            if folder is None:
                continue
            for record in scan(folder.record.path, limit=MOST_COUNTED, report=ScanReport(), should_stop=lambda: False):
                if not record.is_directory and _is_shown(record.name) and (one := file_at(space, os.path.relpath(record.path, space.path))) is not None:
                    found.append(one)
        return sorted(found, key=lambda one: (-one.record.modified_time, one.record.path))

    def _told(self, shelf: Shelf) -> Look:
        lines = []
        for entry in shelf.entries:
            if entry.found is None:
                lines.append(Line(0, entry.name, entry.place, True))
                continue
            file = self._files.offer(entry.found)
            ending = entry.found.record.extension.lower()
            lines.append(Line(file.key, entry.name if entry.place or entry.found.record.path == entry.found.workspace.path else file.name, entry.place, file.is_folder,
                              category_of(ending), ending.lstrip("."), file.size, file.changed, entry.files))
        key = self._files.offer(shelf.found).key if shelf.found is not None else 0
        return Look(shelf.names, key, tuple(lines), shelf.total, shelf.unreadable)


def _is_what_it_says(found: Found) -> bool:
    with open(found.record.path, "rb") as file:
        return fits(found.record.extension, file.read(HEAD))
