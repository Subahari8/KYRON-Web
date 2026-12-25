"""Save a small file so that every change is whole and a deletion is final (KYRON Web M1 step 5; M3).

``ProtectedFile`` keeps a recovery copy beside a store's file. A change is made in this order:

1. the **record** (``<name>.unfinished``): the new content of the file, of its copy and of every old recovery
   file that must be cleaned. It holds results only, never what was forgotten
2. the file   3. the copy and the old recovery files   4. the record is removed

The first step decides. If the program ends before it, nothing has changed. After it, ``finish()`` makes
the rest at the next start, from the record: that is how a newer content is told from an older but valid
file. Without a record the file is the newest, and an older copy is never preferred to it.

A file may also have dated **versions** (M3): earlier good contents, in a folder of their own. Kept are the newest
``VERSIONS_NEWEST``, and for each of the last ``VERSIONS_DAYS`` days the largest one, because after a loss the larger
one is what somebody will want back. What is forgotten is taken out of them like out of every recovery file.

This holds when the **program** ends at any moment. Each content is flushed before it replaces a file, but
Windows documents no way for a normal program to make the replacement itself survive a **power cut**: the
last changes may then be undone, also a confirmed deletion. Removed data is not overwritten on the disk.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Callable, Iterable
from datetime import date, datetime, timedelta
from pathlib import Path

DAMAGED, NOT_RESTORED = "damaged", "not-restored"  # folders for old recovery files, below the backups
VERSIONS = "versions"  # the folder for dated versions, below the backups
VERSIONS_NEWEST, VERSIONS_DAYS = 10, 30  # so never more than 40
_FOLDERS = (DAMAGED, NOT_RESTORED, VERSIONS)
_ASIDE = "corrupt"  # the store itself moves a file it cannot use to <name>.corrupt

Items = list[dict[str, str]]  # what was forgotten, in the words of the store
Contents = dict[str, bytes | None]  # recovery files by name; None: remove it


class ChangeRecorded(OSError):
    """The file could not be saved now, and the record could not be taken back: the next start will save it."""


def write_safely(path: Path, content: bytes) -> None:
    """Replace ``path`` in one step, after ``content`` has really reached the disk.

    Raises:
        OSError: If that fails; ``path`` is then unchanged.
    """
    temporary = path.with_name(path.name + ".tmp")
    try:
        with open(temporary, "wb") as file:
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, path)
    except OSError:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass  # it is removed before the next change
        raise


class ProtectedFile:
    """One store's file, its recovery copy, its record and its old recovery files."""

    def __init__(self, path: Path, backups: Path, *, valid: Callable[[bytes], bool],
                 clean: Callable[[bytes, Items], bytes | None] | None = None, rebuildable: Iterable[str] = (),
                 worth_keeping: Callable[[bytes], bool] | None = None) -> None:
        """Protect ``path``; nothing is read or written yet.

        Args:
            path: The store's file.
            backups: The folder for the copy, the record and the old recovery files.
            valid: Whether a content is a good one; only that becomes the recovery copy.
            clean: Returns a content without the forgotten items, unchanged if it holds none, or ``None`` if
                nothing else is left.
            rebuildable: Names of files that can be made again; their old damaged versions cannot be cleaned
                reliably and are removed when something is forgotten.
            worth_keeping: Whether a content is worth a dated version; without it, no versions are kept.
        """
        self.path, self.copy = path, backups / path.name
        self.record = backups / f"{path.stem}.unfinished"
        self._valid, self._clean, self._rebuildable = valid, clean, tuple(rebuildable)
        self._worth_keeping = worth_keeping

    def save(self, content: bytes, forget: Items | None = None) -> bool:
        """Save ``content``; return whether everything forgotten is gone from every recovery file.

        If not, a file was in use: the record stays, and the next save, stop or start tries again.

        Raises:
            ChangeRecorded: If the change will only be made by ``finish()``.
            OSError: If the file cannot be saved, or an old recovery file cannot be read; nothing has changed then.
        """
        before = self.record.read_bytes() if self.record.exists() else None
        try:
            waiting = self._read(before)[1] if before is not None else {}
        except ValueError:
            waiting = {}
        self._remove_temporary_files()
        files = self._cleaned_files(content, waiting, forget or [])
        write_safely(self.record, self._write(files, content, new=not self.path.exists()))
        try:
            write_safely(self.path, content)
        except OSError as error:
            try:
                if before is None:
                    self.record.unlink(missing_ok=True)
                else:
                    write_safely(self.record, before)
            except OSError:
                raise ChangeRecorded(error.errno, "The change is recorded.") from None
            raise
        return self._complete(files)

    def finish(self) -> str | None:
        """Finish what the last program left: ``completed``, ``cleaned``, ``in use``, or ``None`` if nothing.

        Raises:
            ValueError: If the record is damaged.
            OSError: If the file, the record or a temporary file cannot be used.
        """
        self._remove_temporary_files()
        if not self.record.exists():
            return None
        content, files, new = self._read(self.record.read_bytes())
        exists = self.path.exists()
        if content is not None and (exists or new) and not (exists and self.path.read_bytes() == content):
            write_safely(self.path, content)  # but a file deleted since then is not made again
        if not self._complete(files):
            return "in use"
        return "cleaned" if content is None else "completed"

    def cleaned(self, content: bytes, items: Items) -> bytes | None:
        """Return ``content`` without ``items``, or ``None`` if nothing else is left."""
        return self._clean(content, items) if self._clean is not None else content

    def holds(self, items: Items) -> bool:
        """Whether a recovery file holds one of ``items``, or cannot be read now. Removes temporary files."""
        try:
            self._remove_temporary_files()
            files = {self.copy.name: self.copy, **self._old_files()}
            return any(self.cleaned(content, items) != content for content in
                       (file.read_bytes() for file in files.values() if file.exists()))
        except OSError:
            return True

    def versions(self) -> list[Path]:
        """Return the dated versions, the newest first."""
        found = [(moment, file) for file in (self.copy.parent / VERSIONS).glob(f"{self.path.stem}-*{self.path.suffix}")
                 if (moment := self._moment(file)) is not None]
        return [file for _, file in sorted(found, reverse=True)]

    def accept(self) -> None:
        """Remember that the present state is wanted: the versions kept so far are no longer compared with it.

        Raises:
            OSError: If that cannot be written; the user is then asked again.
        """
        kept = self.versions()
        if kept:
            write_safely(self._accepted, kept[0].name.encode("utf-8"))

    def newest_version(self) -> bytes | None:
        """Return the newest good version made since the last ``accept()``."""
        try:
            limit = self._moment(Path(self._accepted.read_text("utf-8")))
        except (FileNotFoundError, UnicodeDecodeError):
            limit = None
        for file in self.versions():
            if limit is not None and self._moment(file) <= limit:  # type: ignore[operator]
                break
            if self._valid(content := file.read_bytes()):
                return content
        return None

    @property
    def _accepted(self) -> Path:
        return self.copy.with_name(f"{self.path.stem}.accepted")

    def keep_version(self, content: bytes) -> None:
        """Keep ``content`` as the newest version, unless it already is, and remove those that are too many.

        Raises:
            OSError: If it cannot be kept; the earlier versions are then all still there.
        """
        if self._worth_keeping is None or not self._valid(content) or not self._worth_keeping(content):
            return
        kept = self.versions()
        if kept and kept[0].read_bytes() == content:
            return
        folder, now, number = self.copy.parent / VERSIONS, datetime.now(), 1
        folder.mkdir(exist_ok=True)
        target = folder / f"{self.path.stem}-{now:%Y%m%d-%H%M%S}{self.path.suffix}"
        while target.exists():
            number += 1
            target = folder / f"{self.path.stem}-{now:%Y%m%d-%H%M%S}-{number}{self.path.suffix}"
        write_safely(target, content)
        for file in self._too_many(now.date()):
            try:
                file.unlink(missing_ok=True)
            except OSError:
                pass  # in use now; the next version tries again

    def _too_many(self, today: date) -> list[Path]:
        kept = self.versions()
        best: dict[str, Path] = {}
        for file in kept:
            day = self._moment(file)[0][:8]  # type: ignore[index]
            if day not in best or file.stat().st_size > best[day].stat().st_size:
                best[day] = file
        first = f"{today - timedelta(days=VERSIONS_DAYS - 1):%Y%m%d}"
        stay = {*kept[:VERSIONS_NEWEST], *(file for day, file in best.items() if first <= day <= f"{today:%Y%m%d}")}
        return [file for file in kept if file not in stay]

    def _moment(self, file: Path) -> tuple[str, int] | None:
        """Return when a version was kept, from its name, or ``None`` if it is not one."""
        match = re.fullmatch(rf"{re.escape(self.path.stem)}-(\d{{8}}-\d{{6}})(?:-(\d+))?", file.stem, re.ASCII)
        return None if match is None else (match[1], int(match[2] or 1))

    def _cleaned_files(self, content: bytes, waiting: Contents, items: Items) -> Contents:
        """Return the new content of every recovery file that must change with this save."""
        files = dict(waiting)
        for name, file in self._old_files().items() if items else ():
            old = waiting[name] if name in waiting else file.read_bytes()
            new = None if old is None else self.cleaned(old, items)
            if new != old:
                files[name] = new
        if items:
            files.update(dict.fromkeys(self._old_files(*self._rebuildable) if self._rebuildable else ()))
        if self._valid(content):
            files[self.copy.name] = content
        elif self.copy.exists():  # never replace a good copy by a damaged content
            files[self.copy.name] = self.cleaned(self.copy.read_bytes(), items) if items else self.copy.read_bytes()
        return files

    def _complete(self, files: Contents) -> bool:
        """Steps 3 and 4; every one may be repeated."""
        left: Contents = {}
        for name, content in files.items():
            file = self._place(name)
            try:
                if content is None:
                    file.unlink(missing_ok=True)
                elif name == self.copy.name or file.exists():  # an old file deleted meanwhile stays deleted
                    if not file.exists() or file.read_bytes() != content:
                        write_safely(file, content)
            except OSError:
                left[name] = content
        try:
            if left:
                write_safely(self.record, self._write(left))
            else:
                self.record.unlink(missing_ok=True)
        except OSError:
            return False
        return not left

    def _old_files(self, *stems: str) -> dict[str, Path]:
        """Old recovery files by name, of this file or of ``stems``."""
        found = {}
        for folder in _FOLDERS:
            for stem in stems or (self.path.stem,):
                for file in (self.copy.parent / folder).glob(f"{stem}-*"):
                    if file.suffix != ".tmp":
                        found[f"{folder}/{file.name}"] = file
        aside = self.path.with_suffix(f".{_ASIDE}")
        if not stems and aside.exists():
            found[_ASIDE] = aside
        return found

    def _place(self, name: str) -> Path:
        """Return the recovery file called ``name`` in a record.

        Raises:
            ValueError: If it is none, so that a damaged record can never lead elsewhere.
        """
        if name == _ASIDE:
            return self.path.with_suffix(f".{_ASIDE}")
        if name == self.copy.name:
            return self.copy
        folder, _, file = name.partition("/")
        if folder not in _FOLDERS or not file or file != Path(file).name or ":" in file:
            raise ValueError("not a recovery file")
        return self.copy.parent / folder / file

    def _remove_temporary_files(self) -> None:
        """Remove what a program left that ended while writing; such a file was never in use.

        Raises:
            OSError: If one cannot be removed. It may hold what the user wants to be forgotten.
        """
        names = [self.path.with_suffix(".tmp")]
        names += [file.with_name(file.name + ".tmp") for file in (self.path, self.copy, self.record)]
        for folder in _FOLDERS:
            names += (self.copy.parent / folder).glob(f"{self.path.stem}-*.tmp")
        for file in names:
            file.unlink(missing_ok=True)

    @staticmethod
    def _write(files: Contents, content: bytes | None = None, *, new: bool = False) -> bytes:
        def text(raw: bytes | None) -> str | None:  # a damaged file may hold bytes that are no text
            return None if raw is None else raw.decode("utf-8", "surrogateescape")
        data: dict[str, object] = {"files": {name: text(raw) for name, raw in files.items()}}
        if content is not None:
            data.update(content=text(content), new=new)
        return json.dumps(data).encode("utf-8")

    def _read(self, raw: bytes) -> tuple[bytes | None, Contents, bool]:
        """Return the content for the file, those for the recovery files, and whether the file is a new one."""
        def content(text: object) -> bytes | None:
            if text is not None and not isinstance(text, str):
                raise ValueError("not a record")
            return None if text is None else text.encode("utf-8", "surrogateescape")
        data = json.loads(raw)
        if not isinstance(data, dict) or not isinstance(data.get("files"), dict):
            raise ValueError("not a record")
        for name in data["files"]:
            self._place(name)
        return content(data.get("content")), {n: content(c) for n, c in data["files"].items()}, bool(data.get("new"))
