"""The user's notes (Web NO-1 to NO-4): normal text files in the folder ``Notes`` of the C workspace, and collections that hold them together.

Everything stays inside this one folder: only files with the ending ``.md`` that lie directly in it, never a link, never a path from outside. Removing moves
a note to ``Notes\\Removed``, and every version before a change is kept in ``Notes\\.earlier``. Nothing is ever deleted.
"""

from __future__ import annotations

import hashlib
import os
import re
import secrets
import stat
import threading
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from eren.engines.code import CodeProblem, good_name
from eren.engines.history import History, TooMany
from eren.files.finder import Found
from shared.storage.collections import LONGEST_NAME, MOST_COLLECTIONS, MOST_IN_ONE, Collection, Collections, CollectionStore

ENDING = ".md"
MOST_NOTES = 2000
MOST_CHARACTERS = 50_000  # of one note
LONGEST_TITLE = 80
REMOVED, EARLIER = "Removed", ".earlier"
_WAY = "note.md"  # what a version calls the file, so that another name of the note does not matter
_BAD = re.compile(r'[\x00-\x1f<>:"/\\|?*`#]+')
_NOT_TEXT = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_COMMON = frozenset("a an and are as at be but by can did do does for from had has have how i if in into is it its me my not note noted notes of on or our say says so that the their them then there these "
                    "they this to use used was we what when where which who why will with you your about tell show find write wrote written".split())
NOT_THERE = "Your workspace on drive C is not there now, so I cannot reach your notes."
GONE = "This note is not there any more."
CHANGED = "This note was changed meanwhile, so nothing was saved. Your text is still here. Please open the note again and compare."
TOO_LONG = f"A note can have at most {MOST_CHARACTERS:,} characters."
NO_TITLE = "This cannot be the name of a note."
NOT_SAVED = "Windows did not let me save this note. It is as before."


class NoteProblem(Exception):
    """Something is not possible; the text is for the user."""


@dataclass(frozen=True)
class Note:
    """One note as a list shows it."""

    key: int
    title: str
    changed: float
    size: int
    begins: str  # its first words


@dataclass(frozen=True)
class NoteText:
    """An opened note. ``mark`` tells whether it is still the same later."""

    key: int
    title: str
    text: str
    mark: str
    changed: float
    versions: int


class Notes:
    """All notes. Safe to use from several threads. Raises ``NoteProblem`` with words for the user."""

    def __init__(self, workspace: Callable[[], Path | None], store: CollectionStore) -> None:
        """``workspace`` returns the C workspace, or ``None`` if it is not there."""
        self._workspace, self._store = workspace, store
        self._guard = threading.RLock()
        self._keys: dict[int, str] = {}  # number: the title
        self._next = secrets.randbelow(400_000_000) + 1  # so that a page from before a restart never means another note
        self._texts: dict[str, tuple[int, int, str]] = {}  # title: when changed, size, text
        self._known: Collections | None = None
        self.changed: Callable[[], None] = lambda: None
        self.news = 0

    # -- looking -------------------------------------------------------------------------------------------------------

    def all(self) -> tuple[Note, ...]:
        """Return all notes, the one changed last first."""
        with self._guard:
            found = []
            for title, entry in self._entries(self._folder()):
                text = self._text(title, entry)
                found.append(Note(self.number(title), title, entry.stat().st_mtime, entry.stat().st_size, _begin(text)))
            return tuple(sorted(found, key=lambda one: -one.changed))

    def read(self, key: int) -> NoteText:
        """Return a note with its whole text."""
        with self._guard:
            title = self.title(key)
            path = self._path(title)
            content = _content(path)
            return NoteText(key, title, _as_text(content), _mark(content), path.stat().st_mtime, len(self._history(title).record().versions))

    def title(self, key: int) -> str:
        """Return the title of a note by its number."""
        with self._guard:
            title = self._keys.get(key)
            if title is None or not self._path(title).is_file():
                raise NoteProblem(GONE)
            return title

    def number(self, title: str) -> int:
        """Return the number that the page may use for a note."""
        with self._guard:
            for key, name in self._keys.items():
                if name.casefold() == title.casefold():
                    return key
            self._next += 1
            self._keys[self._next] = title
            return self._next

    def path(self, key: int) -> Path:
        """Return the file of a note."""
        return self._path(self.title(key))

    def named(self, words: str) -> tuple[Note, ...]:
        """Return the note with this title, or all whose title holds every word."""
        notes, wanted = self.all(), " ".join(words.split()).casefold()
        exact = tuple(one for one in notes if one.title.casefold() == wanted)
        parts = set(re.findall(r"\w+", wanted))
        return exact or tuple(one for one in notes if parts and parts <= set(re.findall(r"\w+", one.title.casefold())))

    def find(self, words: str, most: int = 20) -> tuple[Note, ...]:
        """Return the notes that fit ``words`` best."""
        wanted = _stems(words)
        if not wanted:
            return ()
        scored = []
        for note in self.all():
            text = _stems(self._texts[note.title][2])
            title = _stems(note.title)
            hits = sum(1 for one in wanted if one in text or one in title)
            if hits:
                scored.append((-(hits / len(wanted) + 0.5 * sum(one in title for one in wanted) / len(wanted) + min(0.2, 0.02 * sum(text[one] for one in wanted))), -note.changed, note))
        return tuple(note for _, _, note in sorted(scored, key=lambda one: one[:2])[:most])

    def related(self, key: int, most: int = 5) -> tuple[Note, ...]:
        """Return notes that share a collection or unusual words with this one."""
        title, notes = self.title(key), self.all()
        texts = {note.title: set(_stems(f"{note.title} {self._texts[note.title][2]}")) for note in notes}
        many = Counter(word for words in texts.values() for word in words)
        together = {name for one in self.collections() if title in one.notes for name in one.notes}
        scored = []
        for note in notes:
            if note.title == title:
                continue
            shared = [word for word in texts[title] & texts[note.title] if len(word) > 3 and many[word] <= max(3, len(notes) // 4)]
            points = len(shared) + (3 if note.title in together else 0)
            if points > 1:
                scored.append((-points, -note.changed, note))
        return tuple(note for _, _, note in sorted(scored, key=lambda one: one[:2])[:most])

    def removed(self) -> tuple[str, ...]:
        """Return the titles of the removed notes."""
        with self._guard:
            return tuple(sorted(title for title, _ in self._entries(self._folder() / REMOVED)))

    # -- changing ------------------------------------------------------------------------------------------------------

    def write(self, text: str, title: str = "") -> int:
        """Write a new note; without a title it gets one from its first words. Nothing is written over."""
        text = _checked(text)
        with self._guard:
            wanted = _title(title) if title else _title_from(text)
            if not wanted:
                raise NoteProblem(NO_TITLE)
            folder = self._folder(make=True)
            for number in range(1, 1000):
                name = wanted if number == 1 else f"{wanted[:LONGEST_TITLE - 4]} {number}"
                try:
                    if not (folder / (name + ENDING)).exists():
                        self._aside(name)
                    with open(folder / (name + ENDING), "x", encoding="utf-8", newline="\n") as file:
                        file.write(text)
                    break
                except FileExistsError:
                    continue
                except OSError:
                    raise NoteProblem(NOT_SAVED) from None
            else:
                raise NoteProblem("There are too many notes with this name already.")
            self._tell()
            return self.number(name)

    def save(self, key: int, mark: str, text: str, why: str = "Changed") -> NoteText:
        """Replace the text of a note if it still is the one with ``mark``; the version before is kept."""
        text = _checked(text)
        with self._guard:
            title = self.title(key)
            path = self._path(title)
            content = _content(path)
            if _mark(content) != mark:
                raise NoteProblem(CHANGED)
            new = text.encode("utf-8")
            if new != content:
                try:
                    try:
                        self._history(title).keep({_WAY: new}, why)
                    except TooMany:  # the many old ones stay beside
                        self._aside(title)
                        self._history(title).keep({_WAY: new}, why)
                except OSError:
                    raise NoteProblem(NOT_SAVED) from None
                self._tell()
            return self.read(key)

    def undo(self, key: int) -> bool:
        """Use the version of a note before the present one; return ``False`` if there is none."""
        with self._guard:
            title = self.title(key)
            try:
                done = self._history(title).back()
            except OSError:
                raise NoteProblem(NOT_SAVED) from None
            if done is not None:
                self._tell()
            return done is not None

    def rename(self, key: int, title: str) -> str:
        """Give a note another title; return it."""
        with self._guard:
            before, new = self.title(key), _title(title)
            if not new:
                raise NoteProblem(NO_TITLE)
            if new == before:
                return new
            target = self._path(new)
            if target.exists() and new.casefold() != before.casefold():
                raise NoteProblem("There is a note with this name already.")
            try:
                os.rename(self._path(before), target)
                if new.casefold() != before.casefold():
                    self._aside(new)
                if self._earlier(before).is_dir():
                    os.rename(self._earlier(before), self._earlier(new))
            except OSError:
                raise NoteProblem(NOT_SAVED) from None
            self._keys[key] = new
            kept = self._collections()
            if any(before in one.notes for one in kept.all):
                self._keep(replace(kept, all=tuple(replace(one, notes=tuple(new if name == before else name for name in one.notes)) for one in kept.all)))
            self._tell()
            return new

    def remove(self, key: int) -> str:
        """Move a note to ``Removed``; return its name there. It stays in its collections, so it is there again when it comes back."""
        with self._guard:
            title = self.title(key)
            folder = self._folder() / REMOVED
            try:
                folder.mkdir(exist_ok=True)
                target = self._free(folder, title, ENDING)
                os.rename(self._path(title), target)
                if self._earlier(title).is_dir():  # its versions go along
                    (folder / EARLIER).mkdir(exist_ok=True)
                    os.rename(self._earlier(title), self._free(folder / EARLIER, target.stem, ""))
            except OSError:
                raise NoteProblem("Windows did not let me remove this note. Perhaps it is open in another program.") from None
            self._tell()
            return target.stem

    def bring_back(self, name: str) -> int:
        """Bring a removed note back; return its number."""
        with self._guard:
            title = next((one for one in self.removed() if one.casefold() == " ".join(name.split()).casefold()), None)
            if title is None:
                raise NoteProblem(GONE)
            target = self._free(self._folder(), title, ENDING)
            try:
                os.rename(self._folder() / REMOVED / (title + ENDING), target)
                self._aside(target.stem)
                if (versions := self._folder() / REMOVED / EARLIER / title).is_dir():
                    (self._folder() / EARLIER).mkdir(exist_ok=True)
                    os.rename(versions, self._earlier(target.stem))
            except OSError:
                raise NoteProblem(NOT_SAVED) from None
            self._tell()
            return self.number(target.stem)

    # -- collections ---------------------------------------------------------------------------------------------------

    def collections(self) -> tuple[Collection, ...]:
        """Return all collections by their names."""
        with self._guard:
            return tuple(sorted(self._collections().all, key=lambda one: one.name.casefold()))

    def collection(self, words: str) -> tuple[Collection, ...]:
        """Return the collection with this name, or all whose name holds every word."""
        wanted = " ".join(words.split()).casefold()
        exact = tuple(one for one in self.collections() if one.name.casefold() == wanted)
        parts = set(re.findall(r"\w+", wanted))
        return exact or tuple(one for one in self.collections() if parts and parts <= set(re.findall(r"\w+", one.name.casefold())))

    def collect(self, name: str) -> Collection:
        """Return the collection with this name; a new one if there is none."""
        with self._guard:
            name = _title(name)[:LONGEST_NAME].strip()
            if not name:
                raise NoteProblem("This cannot be the name of a collection.")
            kept = self._collections()
            there = next((one for one in kept.all if one.name.casefold() == name.casefold()), None)
            if there is not None:
                return there
            if len(kept.all) >= MOST_COLLECTIONS:
                raise NoteProblem(f"I can keep at most {MOST_COLLECTIONS} collections.")
            made = Collection(kept.last + 1, name)
            self._keep(Collections((*kept.all, made), made.number))
            return made

    def put(self, number: int, *, note: str = "", file: Found | None = None) -> bool:
        """Put a note or a file of a workspace into a collection; return ``False`` if it is in it already."""
        thing = (file.workspace.letter, os.path.relpath(file.record.path, file.workspace.path)) if file is not None else None
        one = self._one(number)
        if note in one.notes or thing in one.files:
            return False
        if len(one.notes if note else one.files) >= MOST_IN_ONE:
            raise NoteProblem(f"A collection can hold at most {MOST_IN_ONE} notes and files.")
        self._change(replace(one, notes=(*one.notes, note)) if note else replace(one, files=(*one.files, thing)))  # type: ignore[arg-type]
        return True

    def take_out(self, number: int, *, note: str = "", file: int = -1) -> None:
        """Take a note, or a file by its place in the list, out of a collection; it stays where it is."""
        one = self._one(number)
        self._change(replace(one, notes=tuple(name for name in one.notes if name != note), files=tuple(way for at, way in enumerate(one.files) if at != file)))

    def rename_collection(self, number: int, name: str) -> None:
        """Give a collection another name."""
        name = _title(name)[:LONGEST_NAME].strip()
        one = self._one(number)
        if not name or any(other.name.casefold() == name.casefold() and other.number != number for other in self.collections()):
            raise NoteProblem("This cannot be the name of the collection, or there is one with it already.")
        self._change(replace(one, name=name))

    def forget_collection(self, number: int) -> None:
        """Remove a collection; its notes and files stay."""
        with self._guard:
            kept = self._collections()
            self._keep(replace(kept, all=tuple(one for one in kept.all if one.number != number)))

    # -- inside --------------------------------------------------------------------------------------------------------

    def _folder(self, *, make: bool = False) -> Path:
        workspace = self._workspace()
        if workspace is None or not workspace.is_dir():
            raise NoteProblem(NOT_THERE)
        folder = workspace / "Notes"
        try:
            if make:
                folder.mkdir(exist_ok=True)
            if folder.exists() and Path(os.path.realpath(folder)) != Path(os.path.realpath(workspace)) / "Notes":
                raise NoteProblem("The folder of your notes leads to another place, so I do not use it.")
        except OSError:
            raise NoteProblem(NOT_SAVED if make else NOT_THERE) from None
        return folder

    @staticmethod
    def _entries(folder: Path) -> list[tuple[str, os.DirEntry[str]]]:
        """Return the notes that lie directly in a folder; links and everything else are left out."""
        found = []
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    if (entry.name.lower().endswith(ENDING) and not entry.name.startswith(".") and entry.is_file(follow_symlinks=False)
                            and not entry.stat(follow_symlinks=False).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT and len(found) < MOST_NOTES):
                        found.append((entry.name[:-len(ENDING)], entry))
        except FileNotFoundError:
            return []
        except OSError:
            raise NoteProblem("Your notes cannot be read now.") from None
        return found

    def _path(self, title: str) -> Path:
        try:
            path = self._folder() / (good_name(title) + ENDING)
        except CodeProblem:
            raise NoteProblem(NO_TITLE) from None
        if path.is_symlink():
            raise NoteProblem(GONE)
        return path

    def _text(self, title: str, entry: os.DirEntry[str]) -> str:
        facts = entry.stat()
        known = self._texts.get(title)
        if known is None or known[:2] != (facts.st_mtime_ns, facts.st_size):
            try:
                known = (facts.st_mtime_ns, facts.st_size, _as_text(_content(Path(entry.path))))
            except NoteProblem:
                known = (facts.st_mtime_ns, facts.st_size, "")
            self._texts[title] = known
        return known[2]

    def _earlier(self, title: str) -> Path:
        return self._folder() / EARLIER / title

    def _aside(self, title: str) -> None:
        """Versions with this title that belong to no note any more must not become those of another one."""
        if self._earlier(title).is_dir():
            os.rename(self._earlier(title), self._free(self._folder() / EARLIER, f"{title} (before)", ""))

    def _history(self, title: str) -> History:
        return History(self._earlier(title), lambda _: self._path(title))

    @staticmethod
    def _free(folder: Path, title: str, ending: str) -> Path:
        for number in range(1, 10_000):
            path = folder / f"{title}{'' if number == 1 else f' {number}'}{ending}"
            if not path.exists():
                return path
        raise OSError("no free name")

    def _collections(self) -> Collections:
        if self._known is None:
            try:
                self._known = self._store.load()
            except OSError:
                raise NoteProblem("Your collections cannot be read now.") from None
        return self._known

    def _one(self, number: int) -> Collection:
        one = next((one for one in self._collections().all if one.number == number), None)
        if one is None:
            raise NoteProblem("This collection is not there any more.")
        return one

    def _change(self, new: Collection) -> None:
        with self._guard:
            kept = self._collections()
            self._keep(replace(kept, all=tuple(new if one.number == new.number else one for one in kept.all)))

    def _keep(self, kept: Collections) -> None:
        try:
            self._store.save(kept)
        except OSError:
            raise NoteProblem("I could not save the collections, so they are as before.") from None
        self._known = kept
        self._tell()

    def _tell(self) -> None:
        self.news += 1
        self.changed()


def _content(path: Path) -> bytes:
    try:
        with open(path, "rb") as file:
            content = file.read(4 * MOST_CHARACTERS + 4)
    except FileNotFoundError:
        raise NoteProblem(GONE) from None
    except OSError:
        raise NoteProblem("This note cannot be read now.") from None
    if len(content) > 4 * MOST_CHARACTERS:
        raise NoteProblem("This note is too long for KYRON. You can open it in another program.")
    return content


def _as_text(content: bytes) -> str:
    try:
        text = content.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    except UnicodeDecodeError:
        raise NoteProblem("This note is not a normal text file, so KYRON cannot show it.") from None
    return _NOT_TEXT.sub("", text)


def _checked(text: str) -> str:
    text = _NOT_TEXT.sub("", text.replace("\r\n", "\n").replace("\r", "\n"))
    if len(text) > MOST_CHARACTERS:
        raise NoteProblem(TOO_LONG)
    return text


def _mark(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _title(text: str) -> str:
    """Return ``text`` as a name that Windows can use, or an empty text."""
    title = " ".join(_BAD.sub(" ", text).split()).strip(" .'")
    if len(title) > LONGEST_TITLE:
        title = title[:LONGEST_TITLE].rpartition(" ")[0] or title[:LONGEST_TITLE]
    try:
        return good_name(title.strip(" ."))
    except CodeProblem:
        return ""


def _title_from(text: str) -> str:
    """Return a title from the first words of a note."""
    line = next((line for line in text.splitlines() if line.strip()), "")
    line = re.split(r"[.!?:](?:\s|$)", line.strip(" -*\u2022"), maxsplit=1)[0]
    first = line.partition(", ")[0]
    words = _BAD.sub(" ", first if len(first.split()) > 2 else line).split()
    short = " ".join(words[:7])
    return _title(short[:1].upper() + short[1:]) or "Note"


def _begin(text: str) -> str:
    return " ".join(text.split())[:120]


def _stems(text: str) -> Counter[str]:
    """Return the words that matter, without common endings."""
    found = []
    for word in re.findall(r"\w+", text.casefold()):
        if word in _COMMON or len(word) < 2:
            continue
        for ending in ("ing", "ies", "es", "ed", "s"):
            if word.endswith(ending) and len(word) - len(ending) >= 3:
                word = word[:-len(ending)] + ("y" if ending == "ies" else "")
                if ending in ("ing", "ed") and len(word) > 3 and word[-1] == word[-2] and word[-1] not in "ls":  # cutting, cut
                    word = word[:-1]
                break
        found.append(word)
    return Counter(found)


