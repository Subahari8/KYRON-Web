"""EREN keeps its own space: it takes over copies from the Shared Workspace, and moves, renames and removes there (Web K2).

Owner decisions KN-1 to KN-8. The only part of KYRON that writes into the two workspaces, apart from sorted downloads.

* **The Shared Workspace is only read.** The Owner's originals always stay as they are.
* **A copy counts only when it was compared.** It is written under a hidden name, read again, and gets its real name last. A stop, an
  error or a changed original leaves nothing behind.
* **Nothing is overwritten and nothing is deleted.** "Remove" moves a file into the folder ``Removed`` of its workspace, from where it can
  be brought back; so does undoing a copy. Only EREN's own unfinished copies are deleted.
* Every path is built here from a fixed place and a cleaned name, and is checked again directly before it is used.
* **Privacy.** A mission holds a number. Names and descriptions go into EREN's answers and into the knowledge file, never into the log.
"""

from __future__ import annotations

import hashlib
import itertools
import logging
import os
import re
import shutil
import threading
from collections.abc import Callable
from dataclasses import dataclass, replace

from eren.engines.downloads import _TEMPORARY, _told
from eren.execution.registry import ActionResult, ExecutorMetadata, refused
from eren.files.finder import Found, Mark, Workspace, _is_there, _mark, _same
from eren.files.kinds import HEAD, category_of, fits
from eren.files.knowledge import COLLECTIONS, RECORDINGS, SHARED, Shelves, _children, _folder, collection_of, file_at, path_of
from eren.planning.plan import Action
from integrations.windows.downloads import Scan, WindowsDownloads
from shared.storage.knowledge import MOST_WORDS, Card, KnowledgeStore

_LOGGER = logging.getLogger(__name__)

ENGINE = "KEEPER"
TAKE, CHANGE, UNDO = "TAKE", "CHANGE", "UNDO"
REMOVED = "Removed"
MOST_FILES = 50
PIECE = 4 * 1024 * 1024
RESERVE = 5 * 1024 ** 3  # that stays free on the drive
MOST_NAME = 60
PLAIN = "no reference"
_STAY = frozenset(name.casefold() for name in RECORDINGS)
KIND_FOLDERS = {"Images": "Pictures", "Videos": "Videos", "Documents": "Documents", "Audio": "Other files"}  # inside a collection
PLAIN_PLACES = {"Images": "Images", "Videos": "Videos", "Documents": "Resources/Documents", "Audio": "Resources/Other files"}
_UNFINISHED = re.compile(r"\.kyron-[0-9]+-[0-9]+\.part")
_NOT_A_NAME = re.compile(r"^(?:con|prn|aux|nul|com[0-9]|lpt[0-9])$", re.IGNORECASE)

UNKNOWN_KIND = "I do not take over this kind of file"
BUSY = "another program still writes to it"
WRONG_CONTENT = "its content does not fit its ending"
NOT_CLEAR = "Defender did not clearly find it clean"
CHANGED = "it changed meanwhile"
NOT_READABLE = "it cannot be read now"
THERE_ALREADY = "I have it already"
NO_ROOM = "there is not enough free space"
NOT_THE_SAME = "the copy was not the same as the original, so I threw the copy away"
REFUSED = "Windows refused it"


@dataclass(frozen=True)
class Item:
    """One file that can be taken over."""

    path: str
    mark: Mark
    category: str
    collection: str  # one of the collections, ``PLAIN``, or empty: nobody knows yet
    name: str  # the new one, without its ending
    words: str = ""
    shape: str = ""
    keeps_name: bool = False  # the user has named it after a collection

    @property
    def was(self) -> str:
        """Its name in the Shared Workspace."""
        return os.path.basename(self.path)


@dataclass(frozen=True)
class Waiting:
    """What lies in the Shared Workspace and was not taken over yet."""

    there: bool
    files: tuple[Item, ...] = ()
    stays: tuple[tuple[str, str], ...] = ()  # name, and why
    more: int = 0


@dataclass(frozen=True)
class _Step:
    """One move inside a workspace."""

    source: str
    target: str
    mark: Mark
    space: Workspace


class Keeper:
    """Prepares and does. Safe to use from several threads; the changes happen on the mission worker only."""

    def __init__(self, shelves: Shelves, store: KnowledgeStore, windows: WindowsDownloads | None = None, *,
                 free: Callable[[str], int] | None = None) -> None:
        """Nothing is read yet."""
        self._shelves, self._store = shelves, store
        self._windows = windows if windows is not None else WindowsDownloads()
        self._free = free if free is not None else lambda path: shutil.disk_usage(path).free
        self._lock = threading.RLock()
        self._cards: dict[str, Card] = {}
        self._numbers = itertools.count(1)
        self._plans: dict[int, tuple[Item, ...] | tuple[_Step, ...]] = {}  # never more than one
        self._last: tuple[int, tuple[_Step, ...]] = (0, ())  # the batch, and the steps that undo it
        self.report: tuple[str, ...] = ()  # lines for the answer: what is where, and what did not work
        self.done_at = 0.0  # when something was last changed
        self.save_failed = False
        self.executor = KeeperExecutor(self)

    def begin(self) -> bool:
        """KYRON starts: read the cards; return whether they could be used."""
        try:
            cards, unusable = self._store.load()
        except OSError as error:
            _LOGGER.error("The knowledge file cannot be read (%s).", type(error).__name__)
            self._store = None  # type: ignore[assignment]  # it is not overwritten
            return False
        with self._lock:
            self._cards = {card.place.casefold(): card for card in cards}
        return not unusable

    # -- what is known --------------------------------------------------------------------------------------------------

    def card(self, found: Found) -> Card | None:
        """Return what is known about a file."""
        with self._lock:
            card = self._cards.get(_place(found.record.path, found.workspace).casefold())
        return card if card is not None and card.size == found.record.size else None

    def describe(self, found: Found, words: str) -> bool:
        """Keep the user's own ``words`` about a file of the workspaces; return whether they are saved."""
        place = _place(found.record.path, found.workspace)
        with self._lock:
            card = self._cards.get(place.casefold()) or Card(place, found.record.size)
            self._cards[place.casefold()] = replace(card, size=found.record.size, own=clean_words(words))
            return self._save()

    def is_own(self, found: Found) -> bool:
        """Whether EREN may change this file: it lies in one of its two workspaces."""
        return any(_same(one.path, found.workspace.path) for one in self._shelves.own)

    # -- the Shared Workspace ---------------------------------------------------------------------------------------------

    def waiting(self, stopped: Callable[[], bool] = lambda: False) -> Waiting:
        """Look what can be taken over. The name of a file decides its collection,
        or that of the folder in which it lies."""
        shared = self._shelves.shared
        root = _folder(shared.path, shared) if shared is not None and _is_there(shared.path) else None
        if root is None:
            return Waiting(False)
        with self._lock:
            taken = {card.source for card in self._cards.values() if card.source and not card.removed_from}
        files: list[Item] = []
        stays: list[tuple[str, str]] = []
        places = [(root, "")]
        for one in _children(root)[0]:
            if one.record.is_directory and one.record.name.casefold() not in _STAY:
                places.append((one, collection_of(one.record.name)))
        for folder, collection in places:
            for one in _children(folder)[0]:
                if stopped():
                    break
                if one.record.is_directory or _source(one.mark) in taken:
                    continue
                category = category_of(one.record.extension)
                why = UNKNOWN_KIND if category not in KIND_FOLDERS else self._busy(one)
                if why:
                    stays.append((one.record.name, why))
                else:
                    files.append(self._item(one, category, collection))
        return Waiting(True, tuple(files[:MOST_FILES]), tuple(stays), max(0, len(files) - MOST_FILES))

    @staticmethod
    def _item(found: Found, category: str, collection: str) -> Item:
        named = collection_of(found.record.name)
        return Item(found.record.path, found.mark, category, named or collection, clean_name(os.path.splitext(found.record.name)[0]), keeps_name=bool(named))

    def _busy(self, found: Found) -> str:
        if _TEMPORARY.search(found.record.name) or not found.record.size:
            return BUSY
        try:
            return BUSY if self._windows.is_busy(found.record.path) else ""
        except OSError:
            return NOT_READABLE

    def check(self, item: Item, stopped: Callable[[], bool]) -> str:
        """Check the content and let Defender look; return why the file stays, or an empty text."""
        try:
            with open(item.path, "rb") as file:
                head = file.read(HEAD)
        except OSError:
            return NOT_READABLE
        if not fits(os.path.splitext(item.path)[1], head):
            return WRONG_CONTENT
        if self._windows.scan(item.path, stopped) is not Scan.NOTHING_FOUND:
            return NOT_CLEAR
        return "" if _mark(item.path, is_directory=False) == item.mark else CHANGED

    # -- plans ----------------------------------------------------------------------------------------------------------------

    def plan_take(self, items: tuple[Item, ...]) -> int:
        """Remember what shall be taken over; return the number for the mission."""
        if not all(item.collection for item in items):
            raise ValueError("nobody knows yet where it belongs")
        return self._plan(items)

    def plan_move(self, found: Found, place: str) -> tuple[int, str]:
        """Plan to move a file to a collection or a plain place; return the number, or why not."""
        root, category = self._shelves.root, category_of(found.record.extension)
        if root is None or not _same(root.path, found.workspace.path):
            return 0, "I can move files only inside the E workspace"
        fixed = f"References/{place}/{KIND_FOLDERS.get(category, 'Other files')}" if place in COLLECTIONS else PLAIN_PLACES.get(category, "Resources/Other files")
        folder = path_of(root, fixed)
        if _same(folder, found.record.parent):
            return 0, "it is there already"
        return self._plan((_Step(found.record.path, os.path.join(folder, found.record.name), found.mark, root),)), ""

    def plan_rename(self, found: Found, name: str) -> tuple[int, str]:
        """Plan another name; the ending stays."""
        stem, ending = clean_name(name), os.path.splitext(found.record.name)[1]
        if ending and stem.casefold().endswith(ending.casefold()):
            stem = stem[:-len(ending)].rstrip(" .")
        if not stem:
            return 0, "this name is not possible"
        if stem + ending == found.record.name:
            return 0, "it has this name already"
        return self._plan((_Step(found.record.path, os.path.join(found.record.parent, stem + ending), found.mark, found.workspace),)), ""

    def plan_remove(self, found: Found) -> tuple[int, str]:
        """Plan to put a file into ``Removed``."""
        folder = os.path.join(found.workspace.path, REMOVED)
        if _same(folder, found.record.parent):
            return 0, "it is removed already"
        return self._plan((_Step(found.record.path, os.path.join(folder, found.record.name), found.mark, found.workspace),)), ""

    def plan_bring_back(self, found: Found) -> tuple[int, str]:
        """Plan to bring a removed file back to where it was."""
        card = self.card(found)
        if card is None or not card.removed_from:
            return 0, "I do not know where it was"
        way = card.removed_from.partition(":")[2]
        return self._plan((_Step(found.record.path, os.path.join(found.workspace.path, way), found.mark, found.workspace),)), ""

    def _plan(self, what: tuple[Item, ...] | tuple[_Step, ...]) -> int:
        number = next(self._numbers)
        with self._lock:
            self._plans = {number: what}
        return number

    def forget(self, number: int) -> None:
        """There was no yes: nothing of it is done."""
        with self._lock:
            self._plans.pop(number, None)

    def pop(self, number: int) -> tuple[Item, ...] | tuple[_Step, ...]:
        """Return the plan ``number``; it counts once."""
        with self._lock:
            return self._plans.pop(number, ())

    def can_undo(self) -> int:
        """Return how many files the last change touched."""
        with self._lock:
            return len(self._last[1])

    # -- changes, on the mission worker ---------------------------------------------------------------------------------------

    def take(self, items: tuple[Item, ...], stopped: Callable[[], bool], batch: int) -> tuple[int, int]:
        """Copy ``items`` one by one; return how many were taken over, and how many were left out because of a stop."""
        root, lines, undo, left = self._shelves.root, [], [], 0
        if root is not None:
            self._tidy(root)
        for at, item in enumerate(items):
            if stopped():
                left = len(items) - at
                break
            target, checksum, why = self._copy(item, root, stopped) if root is not None and _is_there(root.path) else ("", "", "the E workspace is not there")
            if why == "stopped":
                left = len(items) - at
                break
            if why:
                lines.append(f"{shown(item.was)}: {why}")
                continue
            assert root is not None
            mark = _mark(target, is_directory=False)
            card = Card(_place(target, root), item.mark.size, clean_words(item.words), "", item.shape, item.was, _source(item.mark), checksum)
            with self._lock:
                self._cards[card.place.casefold()] = card
            lines.append(f"{shown(item.was)} -> {shown(os.path.basename(target))}, in {where(card.place)}")
            if mark is not None:
                undo.append(_Step(target, os.path.join(root.path, REMOVED, os.path.basename(target)), mark, root))
        with self._lock:
            before = self._last[1] if self._last[0] == batch else ()  # the same takeover, after a question
            if undo:
                self._last = (batch, (*before, *undo))
            self.report = tuple(lines)
            self._save()
        return len(undo), left

    def change(self, steps: tuple[_Step, ...], *, undoable: bool = True) -> int:
        """Move files inside their workspace; return how many were moved."""
        lines, undo = [], []
        for step in steps:
            target, why = self._move(step)
            name = shown(os.path.basename(step.source))
            if why:
                lines.append(f"{name}: {why}")
                continue
            self._carry(step, target)
            lines.append(f"{name} -> {shown(os.path.basename(target))}, in {where(_place(target, step.space))}")
            mark = _mark(target, is_directory=False)
            if mark is not None:
                undo.append(_Step(target, step.source, mark, step.space))
        with self._lock:
            if undoable:
                self._last = (0, tuple(undo))
            self.report = tuple(lines)
            self._save()
        return len(undo)

    def undo(self) -> tuple[int, int]:
        """Take the last change back; return how many files were moved back, and how many could not be."""
        with self._lock:
            steps, self._last = self._last[1], (0, ())
        done = self.change(tuple(reversed(steps)), undoable=False)
        return done, len(steps) - done

    def _copy(self, item: Item, root: Workspace, stopped: Callable[[], bool]) -> tuple[str, str, str]:
        """Copy one file and compare; return the new path, its checksum, and why not."""
        place = f"References/{item.collection}/{KIND_FOLDERS[item.category]}" if item.collection in COLLECTIONS else PLAIN_PLACES[item.category]
        folder = path_of(root, place)
        part = os.path.join(folder, f".kyron-{os.getpid()}-{next(self._numbers)}.part")
        try:
            if not _make(folder, root):
                return "", "", "the destination is a link or a file is in the way"
            if self._free(folder) - item.mark.size < RESERVE:
                return "", "", NO_ROOM
            checksum = hashlib.sha256()
            with open(item.path, "rb") as source, open(part, "xb") as copy:
                while piece := source.read(PIECE):
                    if stopped():
                        return "", "", "stopped"
                    checksum.update(piece)
                    copy.write(piece)
                copy.flush()
                os.fsync(copy.fileno())
            total = checksum.hexdigest()
            if _mark(item.path, is_directory=False) != item.mark:
                return "", "", CHANGED
            if (known := self._known(total, root)) is not None:
                return "", "", f"{THERE_ALREADY}: {shown(known)}"
            with open(part, "rb") as copy:
                if hashlib.file_digest(copy, "sha256").hexdigest() != total:
                    return "", "", NOT_THE_SAME
            if self._windows.has_mark(item.path):
                self._windows.add_mark(part)  # "from the internet" stays with the copy
            target = _rename(part, os.path.join(folder, item.name + os.path.splitext(item.path)[1].lower()))
            return target, total, ""
        except OSError as error:
            _LOGGER.warning("A shared file could not be copied (%s).", type(error).__name__)
            return "", "", REFUSED
        finally:
            _throw_away(part)

    def _known(self, checksum: str, root: Workspace) -> str | None:
        """Return the name of an identical file that EREN has taken over before and that is still there."""
        with self._lock:
            cards = [card for card in self._cards.values() if card.checksum == checksum and not card.removed_from]
        for card in cards:
            found = file_at(root, card.place.partition(":")[2])
            if found is not None and found.record.size == card.size:
                return found.record.name
        return None

    def _move(self, step: _Step) -> tuple[str, str]:
        root, folder = step.space, os.path.dirname(step.target)
        try:
            if not _is_there(root.path) or not _make(folder, root):
                return "", "the destination is a link or a file is in the way"
            source = file_at(root, step.source[len(root.path):].strip("\\/"))
            if source is None or source.mark != step.mark or self._windows.is_busy(step.source):
                return "", CHANGED
            if _same(step.source, step.target):  # only capital letters differ
                os.rename(step.source, step.target)
                return step.target, ""
            return _rename(step.source, step.target), ""
        except OSError as error:
            _LOGGER.warning("A file could not be moved in EREN's space (%s).", type(error).__name__)
            return "", REFUSED

    def _carry(self, step: _Step, target: str) -> None:
        """The card goes with its file."""
        before, now = _place(step.source, step.space), _place(target, step.space)
        with self._lock:
            card = self._cards.pop(before.casefold(), None) or Card(before, step.mark.size)
            gone, is_removed = card.removed_from, now.partition(":")[2].startswith(REMOVED + "\\")
            self._cards[now.casefold()] = replace(card, place=now, size=step.mark.size, removed_from=(gone or before) if is_removed else "")

    def _tidy(self, root: Workspace) -> None:
        """Throw away unfinished copies that a crash has left; only EREN's own, by their exact name."""
        for place in (*(f"References/{one}/{kind}" for one in COLLECTIONS for kind in KIND_FOLDERS.values()), *PLAIN_PLACES.values()):
            folder = path_of(root, place)
            try:
                if _is_there(folder):
                    for name in os.listdir(folder):
                        if _UNFINISHED.fullmatch(name):
                            _throw_away(os.path.join(folder, name))
            except OSError:
                continue

    def _save(self) -> bool:
        with self._lock:
            cards = tuple(self._cards.values())
            try:
                if self._store is None:
                    raise OSError("not readable at the start")
                self._store.save(cards)
                self.save_failed = False
            except OSError as error:
                _LOGGER.error("The knowledge file cannot be saved (%s).", type(error).__name__)
                self.save_failed = True
            return not self.save_failed


class KeeperExecutor:
    """Takes over, changes and undoes, on the mission worker. Without a plan of exactly this number it refuses."""

    def __init__(self, keeper: Keeper) -> None:
        self._keeper = keeper
        self._agreed = (0, 0)
        self._stop, self._closing = threading.Event(), threading.Event()

    @property
    def metadata(self) -> ExecutorMetadata:
        return ExecutorMetadata(engine=ENGINE, name="EREN's own space", contract_version="1", action_timeout=3600.0)

    @property
    def capabilities(self) -> frozenset[str]:
        return frozenset({TAKE, CHANGE, UNDO})

    def next_stop(self) -> threading.Event:
        """Return the sign that ends the next run."""
        self._stop = threading.Event()
        return self._stop

    def stopped(self) -> bool:
        """Whether the user or the end of KYRON has stopped the present one."""
        return self._stop.is_set() or self._closing.is_set()

    def agree(self, number: int, batch: int = 0) -> None:
        """Exactly this plan is wanted; it counts once. ``batch``: undone together."""
        self._agreed = (number, batch)

    def close(self) -> None:
        """KYRON stops: begin no further file."""
        self._closing.set()

    def execute(self, action: Action) -> ActionResult:
        """Do what was planned."""
        stop, (agreed, batch), self._agreed = self._stop, self._agreed, (0, 0)
        details = dict(action.details)

        def stopped() -> bool:
            return stop.is_set() or self._closing.is_set()
        if action.action == UNDO and not details:
            back, not_back = self._keeper.undo()
            return _told(f"Taken back: {_files(back)}.", back, not_back)
        number = details.get("plan")
        if action.action not in (TAKE, CHANGE) or set(details) != {"plan"} or type(number) is not int or not number or number != agreed:
            return refused("That is not planned, so nothing was changed.")
        plan = self._keeper.pop(number)
        wanted = Item if action.action == TAKE else _Step
        if not plan or not all(isinstance(one, wanted) for one in plan):
            return refused("That plan is not valid any more, so nothing was changed. Please ask again.")
        if action.action == TAKE:
            done, left = self._keeper.take(plan, stopped, batch)  # type: ignore[arg-type]
            _LOGGER.info("Taken over from the Shared Workspace: %d of %d.", done, len(plan))
            text = f"Taken over: {done} of {_files(len(plan))}." + (f" You stopped me; {left} were not taken over." if left else "")
        else:
            done = self._keeper.change(plan)  # type: ignore[arg-type]
            _LOGGER.info("Changed in EREN's own space: %d of %d.", done, len(plan))
            text = f"Done: {_files(done)}." if done else "Nothing was changed."
        return _told(text, done, len(plan) - done)

    def shutdown(self) -> None:
        """Nothing to stop."""


def clean_name(text: str) -> str:
    """Return ``text`` as a name that Windows takes and people can read, without an ending; empty if nothing is left."""
    text = re.sub(r"[^\w\s().,'&+-]|_", " ", text, flags=re.UNICODE)
    text = " ".join(text.split())[:MOST_NAME].strip(" .,-")
    return f"{text} file" if _NOT_A_NAME.match(text) else text


def clean_words(text: str) -> str:
    """Return a description on one line, not longer than allowed."""
    return " ".join("".join(sign if sign.isprintable() else " " for sign in text).split())[:MOST_WORDS].strip()


def shown(name: str) -> str:
    """Return a name without signs that cannot be seen."""
    return "".join(sign if sign.isprintable() else " " for sign in name).strip()


def where(place: str) -> str:
    """Say where a card lies: "Reels and Shorts, Videos"."""
    space, _, way = place.partition(":")
    parts = [part for part in way.split("\\")[:-1] if part != "References"]
    return ", ".join(parts) if parts else f"the {space} workspace"


def _files(number: int) -> str:
    return f"{number} file{'s' if number != 1 else ''}"


def _source(mark: Mark) -> tuple[int, ...]:
    return (mark.volume, mark.number, mark.size, mark.changed)


def _place(path: str, space: Workspace) -> str:
    return f"{space.letter}:{path[len(space.path):].strip(chr(92) + '/')}"


def _make(folder: str, root: Workspace) -> bool:
    """Make ``folder`` below ``root`` where it is missing; return whether it is a real folder there, and no part of the way is a link."""
    missing = []
    while not os.path.lexists(folder):
        missing.append(folder)
        folder = os.path.dirname(folder)
        if len(folder) < len(root.path):
            return False
    for one in (folder, *reversed(missing)):
        if one in missing:
            os.mkdir(one)
        if _folder(one, root) is None:
            return False
    return True


def _rename(source: str, target: str) -> str:
    """Give ``source`` the name ``target``, or with "(2)" and so on if that is taken; return the real one."""
    stem, ending = os.path.splitext(target)
    for number in range(1, 1000):
        path = target if number == 1 else f"{stem} ({number}){ending}"
        try:
            os.rename(source, path)  # on Windows it never replaces a file
            return path
        except FileExistsError:
            continue
    raise OSError("no free name")


def _throw_away(part: str) -> None:
    """Delete an unfinished copy of EREN's own."""
    try:
        if _UNFINISHED.fullmatch(os.path.basename(part)):
            os.remove(part)
    except OSError:
        pass  # it was finished, or never begun


assert SHARED.letter not in ("C", "E")  # its files must never count as EREN's own
