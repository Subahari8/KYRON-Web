"""Every version of what EREN has changed in one folder (Web V4; Owner decision CD-11), so that each change can be taken back.

Only the files that EREN has touched are kept, with what they were before. What a program or the user has saved elsewhere in the folder is
never touched by "go back". A deleted file is a change like any other. The versions lie outside of the folder itself.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path

from shared.storage.safe_file import write_safely

FORMAT = 2
MOST_VERSIONS = 100
FIRST, BY_HAND = "The first version", "Changed by hand"
_NOTES = "about.json"


class TooMany(Exception):
    """There is no room for another version."""


@dataclass(frozen=True)
class Version:
    """``files``: every touched file with the name of its kept content, or ``None`` if it is not there in this version."""

    why: str
    files: Mapping[str, str | None] = field(default_factory=dict)


@dataclass(frozen=True)
class Record:
    """What is kept about a folder. ``now`` is the number of the version in use, from 1."""

    wish: str = ""
    does: tuple[str, ...] = ()
    versions: tuple[Version, ...] = ()
    now: int = 0

    @property
    def why(self) -> tuple[str, ...]:
        """What was changed, for every version."""
        return tuple(one.why for one in self.versions)


class History:
    """The versions of one folder. Not safe to use from several threads; ``eren.engines.programs`` guards it."""

    def __init__(self, folder: Path, place: Callable[[str], Path]) -> None:
        """``folder`` keeps the versions. ``place`` returns the real path of a file of the work, and raises if it leads elsewhere."""
        self._folder, self._place = folder, place

    def record(self) -> Record:
        """Return what is kept; what cannot be used counts as nothing."""
        try:
            data = json.loads((self._folder / _NOTES).read_bytes().decode("utf-8"))
            wish, does, now = data["wish"], data["does"], data["now"]
            if data["format"] == 1:  # until Web V3 a program was one file
                versions = tuple(Version(why, {"main.py": f"{number:03}.py"}) for number, why in enumerate(data["why"], 1))
            elif data["format"] == FORMAT:
                versions = tuple(Version(one["why"], dict(one["files"])) for one in data["versions"])
            else:
                return Record()
            names = [name for one in versions for name in one.files.values() if name is not None]
            if (isinstance(wish, str) and _texts(does) and all(isinstance(one.why, str) for one in versions) and type(now) is int and 0 <= now <= len(versions)
                    and all(isinstance(name, str) and Path(name).name == name and (self._folder / name).is_file() for name in names)):
                return Record(wish, tuple(does), versions, now)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
            pass
        return Record()

    def keep(self, changes: Mapping[str, bytes | None], why: str, *, wish: str = "", does: tuple[str, ...] = ()) -> int:
        """Make ``changes`` (``None`` deletes a file) and keep them as a new version; return its number.

        Raises:
            TooMany: If there are too many versions. Nothing is changed then.
            OSError: If Windows refuses.
        """
        record = self._with_present(self.record())
        if len(record.versions) + 3 > MOST_VERSIONS:
            raise TooMany
        self._folder.mkdir(parents=True, exist_ok=True)
        before = {way: self._read(way) for way in changes}
        if record.versions and record.now < len(record.versions):  # after "go back": what is there now must be the one before the new version
            ways = {way for one in record.versions for way in one.files}
            record = self._add(record, {way: self._read(way) for way in ways}, f"Back to version {record.now}")
        if not record.versions and any(content is not None for content in before.values()):
            record = self._add(record, before, FIRST)
        elif record.versions:
            missing = {way: content for way, content in before.items() if self._kept(record, record.now, way) is _UNKNOWN}
            record = self._complete(record, missing)
        record = self._add(record, changes, " ".join(why.split())[:200])
        for way, content in changes.items():
            self._write(way, content)
        self._save(replace(record, wish=wish or record.wish, does=does or record.does))
        return record.now

    def back(self) -> tuple[str, dict[str, bytes | None]] | None:
        """Use the version before the present one again; return what is undone by it and the files, or ``None`` if there is none before."""
        record = self._with_present(self.record())
        if record.now < 2:
            return None
        undone = record.versions[record.now - 1]
        found: dict[str, bytes | None] = {}
        for way in undone.files:
            content = self._kept(record, record.now - 1, way)
            if content is not _UNKNOWN:
                assert content is None or isinstance(content, bytes)
                found[way] = content
        for way, content in found.items():
            self._write(way, content)
        self._save(replace(record, now=record.now - 1))
        return undone.why, found

    # -- inside ----------------------------------------------------------------------------------------------------

    def _with_present(self, record: Record) -> Record:
        """What was changed by hand becomes a version too, so that nothing is ever lost."""
        ways = {way for one in record.versions[:record.now] for way in one.files}
        other = {way: self._read(way) for way in sorted(ways) if self._read(way) != self._kept(record, record.now, way)}
        if not other:
            return record
        if record.now < len(record.versions):
            everything = {way: self._read(way) for way in {way for one in record.versions for way in one.files}}
            record = self._add(record, everything, BY_HAND)
        else:
            record = self._add(record, other, BY_HAND)
        self._save(record)
        return record

    def _kept(self, record: Record, number: int, way: str) -> object:
        """Return the content of a file in a version, ``None`` if it was not there, or ``_UNKNOWN``."""
        for one in reversed(record.versions[:number]):
            if way in one.files:
                name = one.files[way]
                return None if name is None else (self._folder / name).read_bytes()
        return _UNKNOWN

    def _add(self, record: Record, files: Mapping[str, bytes | None], why: str) -> Record:
        number = len(record.versions) + 1
        return replace(record, versions=(*record.versions, Version(why, self._store(number, files))), now=number)

    def _complete(self, record: Record, files: Mapping[str, bytes | None]) -> Record:
        """Add to the present version what other files were in it."""
        now = record.versions[record.now - 1]
        more = {**now.files, **self._store(record.now, files, len(now.files))}
        return replace(record, versions=(*record.versions[:record.now - 1], replace(now, files=more), *record.versions[record.now:]))

    def _store(self, number: int, files: Mapping[str, bytes | None], start: int = 0) -> dict[str, str | None]:
        self._folder.mkdir(parents=True, exist_ok=True)
        names: dict[str, str | None] = {}
        for at, (way, content) in enumerate(files.items(), start):
            names[way] = None if content is None else f"{number:03}{f'-{at}' if at else ''}{Path(way).suffix}"
            if content is not None:
                write_safely(self._folder / str(names[way]), content)
        return names

    def _read(self, way: str) -> bytes | None:
        try:
            return self._place(way).read_bytes()
        except FileNotFoundError:
            return None

    def _write(self, way: str, content: bytes | None) -> None:
        path = self._place(way)
        if content is None:
            path.unlink(missing_ok=True)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            write_safely(path, content)

    def _save(self, record: Record) -> None:
        self._folder.mkdir(parents=True, exist_ok=True)
        write_safely(self._folder / _NOTES, json.dumps({
            "format": FORMAT, "wish": record.wish, "does": record.does, "now": record.now,
            "versions": [{"why": one.why, "files": dict(one.files)} for one in record.versions]}, ensure_ascii=False, indent=1).encode("utf-8"))


_UNKNOWN = object()


def _texts(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(one, str) for one in value)
