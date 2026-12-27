"""The programs that EREN writes for the user (Web V3; Owner decision CD-9): their folders, earlier versions and copies of files.

Every program has a folder of its own below the project ``EREN programs`` in the C workspace, with ``main.py`` in it. Beside them:

* ``.earlier``: every version of a program, and what the user wanted. It is outside of what the program itself can reach.
* ``.try``: a throw-away copy in which a new version is tried first, so that a mistake cannot damage what the program has kept.

The user's own files are only ever copied in, by the user, into the folder ``files`` of a program. Names and contents are never logged.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import threading
import time
from dataclasses import dataclass, replace
from pathlib import Path

from eren.engines.code import EARLIER, MAIN, TRY, CodeProblem, CodeProjects, good_name
from shared.storage.safe_file import write_safely

GIVEN = "files"  # copies of the user's files, below a program
FORMAT = 1
MOST_VERSIONS = 50
MOST_GIVEN, MOST_GIVEN_BYTES = 500, 1_000_000_000  # files and bytes for one program
MOST_TRIED_BYTES = 200_000_000  # more is not copied for a trial
_NUMBER = re.compile(r"(.+) \(([0-9]{1,3})\)")


@dataclass(frozen=True)
class Record:
    """What is kept about a program. ``now`` is the number of the version in use, from 1; ``why`` says for each what was changed."""

    wish: str = ""
    does: tuple[str, ...] = ()
    why: tuple[str, ...] = ()
    now: int = 0


class Programs:
    """The folders of the programs. Safe to use from several threads."""

    def __init__(self, projects: CodeProjects) -> None:
        self._projects = projects
        self._guard = threading.RLock()

    # -- which ones ------------------------------------------------------------------------------------------------

    def names(self) -> tuple[str, ...]:
        """Return the names of all programs, the one changed last first."""
        place = self._projects.programs_place(make=False)
        if place is None:
            return ()
        found = []
        try:
            for path in place.iterdir():
                if path.is_dir() and not path.name.startswith(".") and (path / MAIN).is_file():
                    found.append((-(path / MAIN).stat().st_mtime, path.name))
        except OSError:
            raise CodeProblem("The folder of my programs cannot be read now.") from None
        return tuple(name for _, name in sorted(found))

    def present(self) -> str:
        """Return the program that the user looks at or has used last, or an empty text."""
        return self._projects.program_now()

    def foreign_file(self) -> bool:
        """Whether the user looks at a file that is no program of EREN."""
        file = self._projects.present()[1]
        return bool(file) and not self.present()

    def adopt(self) -> str:
        """Give a single Python file that lies directly in ``EREN programs``, as EREN wrote them before Web V3, a folder of its own; return its name.

        The file itself stays where it is. An empty text: the user does not look at such a file.
        """
        file = self._projects.present()[1]
        if not file or not self._projects.is_ours(file) or self._projects.lock_folder(file) is not None or not self._projects.way(file).lower().endswith(".py"):
            return ""
        name = self.free_name(Path(self._projects.way(file)).stem.replace("_", " "))
        self.keep(name, self._projects.read(file).text, "The first version")
        return name

    def free_name(self, wanted: str) -> str:
        """Return a name for a new program that nothing has yet."""
        words = " ".join(re.sub(r"[^A-Za-z0-9 _-]+", " ", wanted).split())[:40].strip(" .-_") or "program"
        place = self._projects.programs_place(make=True)
        assert place is not None
        for number in range(1, 1000):
            name = words if number == 1 else f"{words} {number}"
            try:
                good_name(name)
            except CodeProblem:
                name = f"program {name}"
            if not (place / name).exists() and not (place / EARLIER / name).exists():
                return name
        raise CodeProblem("There are too many programs with this name already.")

    def key(self, name: str) -> int:
        """Return the number of the program's ``main.py``."""
        return self._projects.program_key(name)

    def read(self, name: str) -> str:
        """Return the program as it is now."""
        try:
            return (self._folder(name) / MAIN).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError):
            raise CodeProblem("This program cannot be read now.") from None

    def record(self, name: str) -> Record:
        """Return what is kept about a program; nothing of it is needed to run it."""
        try:
            data = json.loads((self._earlier(name) / "about.json").read_bytes().decode("utf-8"))
            does, why, now = data["does"], data["why"], data["now"]
            if data["format"] == FORMAT and isinstance(data["wish"], str) and _texts(does) and _texts(why) and type(now) is int and 0 <= now <= len(why) and (
                    all(self._version(name, number).is_file() for number in range(1, len(why) + 1))):
                return Record(data["wish"], tuple(does), tuple(why), now)
        except (OSError, ValueError, KeyError, TypeError, RecursionError):
            pass
        return Record()

    # -- writing ---------------------------------------------------------------------------------------------------

    def keep(self, name: str, text: str, why: str, *, wish: str = "", does: tuple[str, ...] = ()) -> int:
        """Keep a new version of a program, or a new program, and use it; return its number. What was there before stays a version."""
        with self._guard:
            place = self._projects.programs_place(make=True)
            assert place is not None
            folder = place / good_name(name)
            record = self.record(name)
            try:
                folder.mkdir(exist_ok=True)
                if not (folder / GIVEN).exists():  # the program expects it, also while it is empty
                    (folder / GIVEN).mkdir()
                self._earlier(name).mkdir(parents=True, exist_ok=True)
                if (folder / MAIN).is_file():
                    record = self._with_present(name, record)
                    if record.now < len(record.why):  # after "go back": what is there now must be the one before the new version
                        write_safely(self._version(name, len(record.why) + 1), self._version(name, record.now).read_bytes())
                        record = replace(record, why=(*record.why, f"Back to version {record.now}"), now=len(record.why) + 1)
                if len(record.why) >= MOST_VERSIONS:
                    raise CodeProblem(f"This program has {MOST_VERSIONS} versions already. Please start a new one.")
                number = len(record.why) + 1
                write_safely(self._version(name, number), text.encode("utf-8"))
                write_safely(folder / MAIN, text.encode("utf-8"))
                self._save(name, Record(wish or record.wish, does or record.does, (*record.why, " ".join(why.split())[:200]), number))
            except OSError:
                raise CodeProblem("Windows did not let me save this program.") from None
        self._projects.shown(self.key(name))
        return number

    def back(self, name: str) -> str:
        """Use the version before the present one again; return what is undone by it, or an empty text if there is none before."""
        with self._guard:
            record = self._with_present(name, self.record(name))
            if record.now < 2:
                return ""
            undone = record.why[record.now - 1]
            try:
                write_safely(self._folder(name) / MAIN, self._version(name, record.now - 1).read_bytes())
                self._save(name, Record(record.wish, record.does, record.why, record.now - 1))
            except OSError:
                raise CodeProblem("Windows did not let me bring the version before back.") from None
            return undone

    def _with_present(self, name: str, record: Record) -> Record:
        """What was changed by hand, or was there before anything was kept, becomes a version too."""
        now = (self._folder(name) / MAIN).read_bytes()
        if record.now and self._version(name, record.now).read_bytes() == now:
            return record
        self._earlier(name).mkdir(parents=True, exist_ok=True)
        number = len(record.why) + 1
        write_safely(self._version(name, number), now)
        record = Record(record.wish, record.does, (*record.why, "Changed by hand" if record.why else "The first version"), number)
        self._save(name, record)
        return record

    # -- trying ----------------------------------------------------------------------------------------------------

    def prepare_trial(self, name: str, text: str) -> int:
        """Make the throw-away copy with ``text`` as the program; return the number of its ``main.py``. ``name`` may be a new one."""
        place = self._projects.programs_place(make=True)
        assert place is not None
        folder, source = place / TRY, place / name
        self.end_trial()
        try:
            folder.mkdir()
            if name and source.is_dir():
                self._copy(source, folder)
            (folder / GIVEN).mkdir(exist_ok=True)
            (folder / MAIN).write_text(text, encoding="utf-8", newline="\n")
        except OSError:
            raise CodeProblem("Windows did not let me try the program.") from None
        return self._projects.program_key(TRY)

    def end_trial(self) -> None:
        """Remove the throw-away copy."""
        place = self._projects.programs_place(make=False)
        folder = place / TRY if place is not None else None
        for _ in range(20):  # a program that has just ended may hold a file for a moment
            if folder is None or not folder.exists():
                return
            shutil.rmtree(folder, ignore_errors=True)
            if folder.exists():
                time.sleep(0.1)

    def _copy(self, source: Path, target: Path) -> None:
        left = MOST_TRIED_BYTES
        for here, folders, files in os.walk(source, followlinks=False):
            folders[:] = [one for one in folders if not (Path(here) / one).is_junction()]
            below = target / Path(here).relative_to(source)
            below.mkdir(exist_ok=True)
            for one in files:
                path = Path(here) / one
                size = path.lstat().st_size
                if path.is_symlink() or size > left:
                    continue
                left -= size
                shutil.copyfile(path, below / one)

    # -- files of the user -----------------------------------------------------------------------------------------

    def give(self, name: str, file: str, content: bytes) -> str:
        """Put a copy of a file of the user into the program's folder ``files``; return its name there. Nothing is written over."""
        folder = self._folder(name) / GIVEN
        file = good_name(file)
        if folder.is_junction() or folder.is_symlink():  # the program itself could have made it
            raise CodeProblem("The folder for files leads to another place, so I do not use it.")
        with self._guard:
            try:
                folder.mkdir(exist_ok=True)
                there = [path.stat().st_size for path in folder.iterdir() if path.is_file()]
                if len(there) >= MOST_GIVEN or sum(there) + len(content) > MOST_GIVEN_BYTES:
                    raise CodeProblem("The program has as many files as it can get.")
                stem, ending = os.path.splitext(file)
                for number in range(1, 1000):
                    path = folder / (file if number == 1 else f"{stem} ({number}){ending}")
                    try:
                        with open(path, "xb") as new:
                            new.write(content)
                        return path.name
                    except FileExistsError:
                        if path.is_file() and path.stat().st_size == len(content) and path.read_bytes() == content:
                            return path.name  # it has this one already
            except OSError:
                raise CodeProblem("Windows did not let me copy this file.") from None
        raise CodeProblem("There are too many files with this name already.")

    def given(self, name: str) -> int:
        """Return how many files the user has given to a program."""
        try:
            return sum(1 for path in (self._folder(name) / GIVEN).iterdir() if path.is_file())
        except OSError:
            return 0

    def folder(self, name: str) -> Path:
        """Return the folder of a program, to show it in File Explorer."""
        return self._folder(name)

    # -- inside ----------------------------------------------------------------------------------------------------

    def _folder(self, name: str) -> Path:
        return self._projects.behind(self._projects.program_key(name))[1].parent  # type: ignore[union-attr]  # it is a file, or this has raised

    def _earlier(self, name: str) -> Path:
        place = self._projects.programs_place(make=True)
        assert place is not None
        return place / EARLIER / good_name(name)

    def _version(self, name: str, number: int) -> Path:
        return self._earlier(name) / f"{number:03}.py"

    def _save(self, name: str, record: Record) -> None:
        write_safely(self._earlier(name) / "about.json", json.dumps(
            {"format": FORMAT, "wish": record.wish, "does": record.does, "why": record.why, "now": record.now}, ensure_ascii=False, indent=1).encode("utf-8"))


def _texts(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(one, str) for one in value)
