"""The folders behind the stars of the Knowledge Galaxy (Web K1): which star is which folder, and what lies in it.

* Everything is one of the fixed places below or lies inside one of the three spaces. No path comes from the page.
* It looks at the disk every time, reads names, sizes and dates only, and changes nothing. Links are not followed.
* ``planned`` is the list of folders that KYRON may make; ``eren.engines.knowledge`` makes them.
"""

from __future__ import annotations

import os
import re
import stat
import time
from collections.abc import Callable
from dataclasses import dataclass

from eren.files.finder import _NOT_SHOWN, Found, Workspace, _inside, _is_there, _marked, _same
from eren.files.scanner import ScanReport, scan
from shared.contracts.files import FileRecord

RECORDINGS = ("OBS Recording", "Kyron Lumen Recording")  # below it: videos that stay there and are not taken over (Web CR-28)
SHARED = Workspace("Shared", r"E:\Shared Workspace")  # where the Owner puts files for EREN; EREN only reads it
MOST_SHOWN = 500
MOST_COUNTED = 20_000
COUNT_SECONDS = 2.0

COLLECTIONS = ("Gameplay", "Self content")  # Owner decision RA-1
_BEGINS = re.compile(r"(?:(game ?play)|self[ _-]?content)(?![a-z])", re.IGNORECASE)
KINDS = ("Videos", "Pictures", "Documents", "Other files")
INSIDE: dict[str, tuple[str, ...]] = {  # the fixed places and the fixed folders in them; all lie in the E workspace
    "References": COLLECTIONS,
    **{f"References/{one}": KINDS for one in COLLECTIONS},
    **{f"References/{one}/{kind}": () for one in COLLECTIONS for kind in KINDS},
    "Videos": (), "Images": (),
    "Resources": ("Documents", "Links", "Other files"),
    **{f"Resources/{one}": () for one in ("Documents", "Links", "Other files")},
}
SPACES = "Folders"  # this star shows the spaces themselves
STARS = ("References", *(f"References/{one}" for one in COLLECTIONS), "Videos", "Images", "Resources", SPACES)


@dataclass(frozen=True)
class Entry:
    """One line in a place: a file, a folder, or a fixed folder that does not exist yet (``found`` is then ``None``)."""

    name: str
    found: Found | None
    place: str = ""  # of a fixed folder
    files: int | None = None  # how many a folder holds, if that is known


@dataclass(frozen=True)
class Shelf:
    """What a place holds."""

    names: tuple[str, ...]  # from the star down to this folder
    found: Found | None  # the folder itself, if it exists
    entries: tuple[Entry, ...] = ()
    total: int = 0
    unreadable: bool = False


class Shelves:
    """Looks into the places. It keeps nothing."""

    def __init__(self, workspaces: tuple[Workspace, ...], shared: Workspace | None = SHARED, *,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._own, self._shared, self._clock = workspaces, shared, clock

    @property
    def own(self) -> tuple[Workspace, ...]:
        """EREN's own spaces."""
        return self._own

    @property
    def shared(self) -> Workspace | None:
        """Where the Owner puts files for EREN."""
        return self._shared

    @property
    def root(self) -> Workspace | None:
        """The space that holds the fixed places."""
        return next((one for one in self._own if one.letter == "E"), None)

    def missing(self) -> tuple[str, ...]:
        """Return the fixed places whose folder does not exist, those above before those below."""
        root = self.root
        if root is None or not _is_there(root.path):
            return ()
        return tuple(place for place in INSIDE if not os.path.lexists(path_of(root, place)))

    def place(self, place: str) -> Shelf | None:
        """Look into a star or a fixed folder below it; ``None`` if there is no such place."""
        if place == SPACES:
            spaces = [one for one in (*self._own, self._shared) if one is not None]
            entries = tuple(Entry(_space_name(one), _folder(one.path, one), files=None) for one in spaces if _is_there(one.path))
            return Shelf((SPACES,), None, self._counted(entries), len(entries))
        if place not in INSIDE:
            return None
        names, root = tuple(place.split("/")), self.root
        found = _folder(path_of(root, place), root) if root is not None and _is_there(root.path) else None
        fixed = INSIDE[place]
        if found is None:
            return Shelf(names, None, tuple(Entry(name, None, f"{place}/{name}") for name in fixed))
        return self._shelf(names, found, place, fixed)

    def folder(self, found: Found) -> Shelf:
        """Look into any other folder that was shown before."""
        root = found.workspace.path
        below = found.record.path[len(root):].strip("\\/").replace("/", "\\").split("\\") if not _same(found.record.path, root) else []
        return self._shelf((SPACES, _space_name(found.workspace), *below), found, "", ())

    def count(self, place: str) -> int:
        """Return how many files a place holds, at most ``MOST_COUNTED``."""
        shelf = self.place(place)
        if shelf is None:
            return 0
        if place == SPACES:
            return sum(entry.files or 0 for entry in shelf.entries)
        return self._files_in(shelf.found, self._clock() + COUNT_SECONDS) if shelf.found is not None else 0

    def _shelf(self, names: tuple[str, ...], found: Found, place: str, fixed: tuple[str, ...]) -> Shelf:
        shown, unreadable = _children(found)
        by_name = {one.record.name.casefold(): one for one in shown if one.record.is_directory}
        first = [Entry(name, by_name.get(name.casefold()), f"{place}/{name}") for name in fixed]
        taken = {entry.found.record.path for entry in first if entry.found is not None}
        others = [Entry(one.record.name, one) for one in shown if one.record.path not in taken]
        others.sort(key=lambda one: (not one.found.record.is_directory, -one.found.record.modified_time if not one.found.record.is_directory  # type: ignore[union-attr]
                                     else 0, one.name.casefold()))
        entries = (*first, *others)
        return Shelf(names, found, self._counted(entries[:MOST_SHOWN]), len(entries), unreadable)

    def _counted(self, entries: tuple[Entry, ...]) -> tuple[Entry, ...]:
        end = self._clock() + COUNT_SECONDS
        return tuple(Entry(one.name, one.found, one.place, self._files_in(one.found, end) if one.found is not None and self._clock() < end else None)
                     if one.found is None or one.found.record.is_directory else one for one in entries)

    def _files_in(self, found: Found, end: float) -> int:
        report = ScanReport()
        return sum(1 for record in scan(found.record.path, limit=MOST_COUNTED, report=report, should_stop=lambda: self._clock() >= end)
                   if not record.is_directory and _is_shown(record.name))


def collection_of(name: str) -> str:
    """Return the collection with which the name of a file or folder begins ("Gameplay Ref 1.mp4"), or an empty text."""
    match = _BEGINS.match(name.strip())
    return "" if match is None else COLLECTIONS[0] if match[1] else COLLECTIONS[1]


def path_of(root: Workspace, place: str) -> str:
    """Return where the fixed ``place`` lies."""
    if place not in INSIDE:
        raise ValueError("not a fixed place")
    return os.path.join(root.path, *place.split("/"))


def _space_name(space: Workspace) -> str:
    return "Shared Workspace" if space.letter == SHARED.letter else f"{space.letter} workspace"


def _folder(path: str, space: Workspace) -> Found | None:
    """Return the folder at ``path`` if it really lies in ``space`` and no part of its path is a link."""
    try:
        if not (_same(path, space.path) or _inside(path, space.path)) or not _same(os.path.realpath(path, strict=True), path):
            return None
    except (OSError, ValueError):
        return None
    return _marked(FileRecord(os.path.basename(path), path, os.path.dirname(path), "", 0, 0.0, True), space)


def folder_at(space: Workspace, way: str) -> Found | None:
    """Return the folder at ``way`` below ``space`` in the same way as ``file_at``."""
    return _folder(os.path.join(space.path, way), space)


def file_at(space: Workspace, way: str) -> Found | None:
    """Return the file at ``way`` below ``space`` if it really lies there and no part of its path is a link."""
    path = os.path.join(space.path, way)
    try:
        if not _inside(path, space.path) or not _same(os.path.realpath(path, strict=True), path):
            return None
        facts = os.lstat(path)
    except (OSError, ValueError):
        return None
    name = os.path.basename(path)
    return _marked(FileRecord(name, path, os.path.dirname(path), os.path.splitext(name)[1], facts.st_size, facts.st_mtime, False), space)


def _is_shown(name: str) -> bool:
    return not name.startswith((".", "~$")) and name.casefold() not in _NOT_SHOWN


def _children(folder: Found) -> tuple[list[Found], bool]:
    """Return what lies directly in ``folder``, and whether something could not be read."""
    found, unreadable = [], False
    try:
        with os.scandir(folder.record.path) as entries:
            for entry in entries:
                try:
                    if not _is_shown(entry.name) or entry.stat(follow_symlinks=False).st_file_attributes & (
                            stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_SYSTEM):
                        continue
                    is_folder, facts = entry.is_dir(follow_symlinks=False), entry.stat(follow_symlinks=False)
                    record = FileRecord(entry.name, entry.path, folder.record.path, "" if is_folder else os.path.splitext(entry.name)[1],
                                        0 if is_folder else facts.st_size, facts.st_mtime, is_folder)
                except OSError:
                    unreadable = True
                    continue
                if (one := _marked(record, folder.workspace)) is not None:
                    found.append(one)
    except OSError:
        return [], True
    return found, unreadable
