"""What EREN writes and changes for the user (Web V3 and V4; Owner decisions CD-9 to CD-11): whole folders with all their files.

A ``Work`` is one program of EREN, in a folder of its own below ``EREN programs`` in the C workspace, or one project of the user. EREN sees all
its files, and only those. Beside the programs of EREN lie:

* ``.earlier``: every version of what EREN has changed (``eren.engines.history``), outside of what a program itself can reach.
* ``.try``: a throw-away copy in which a new version is tried first, so that a mistake cannot damage what the program has kept.
* ``.removed``: programs that the user has let EREN delete. They can be brought back.

The user's own files are only ever copied into a program, by the user, into its folder ``files``. Names and contents are never logged.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from eren.engines.code import EARLIER, MAIN, REMOVED, TRY, CodeProblem, CodeProjects, good_name
from eren.engines.history import FIRST, History, Record, TooMany

GIVEN = "files"  # copies of the user's files, below a program
MOST_GIVEN, MOST_GIVEN_BYTES = 500, 1_000_000_000  # files and bytes for one program
MOST_TRIED_BYTES = 200_000_000  # more is not copied for a trial
MOST_FILES, MOST_TEXT = 300, 200_000  # files of one work that EREN looks at, and bytes of each
TEXTS = frozenset(".py .pyw .txt .md .json .html .htm .css .js .csv .ini .toml .cfg .xml .yaml .yml .sql .bat .ps1".split())
_STARTS = re.compile(r"""^if\s+__name__\s*==\s*["']__main__["']""", re.MULTILINE)


@dataclass(frozen=True)
class Work:
    """A folder that belongs together. ``ours``: a program of EREN, which runs only in the lock."""

    name: str
    project: str  # the folder of the chosen project
    below: str  # the way from there to the work; empty for a project of the user
    ours: bool


class Programs:
    """The programs of EREN and the projects of the user. Safe to use from several threads."""

    def __init__(self, projects: CodeProjects) -> None:
        self._projects = projects
        self._guard = threading.RLock()

    # -- which ones ------------------------------------------------------------------------------------------------

    def names(self) -> tuple[str, ...]:
        """Return the names of all programs of EREN, the one changed last first."""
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

    def work(self, name: str) -> Work:
        """Return the program of EREN with this name."""
        return Work(name, self._projects.split(self._projects.program_key(name))[0], name, True)

    def here(self) -> Work | None:
        """Return what the user has in front in Develop: the program or the project to which the present file belongs."""
        project, _ = self._projects.present()
        if not project:
            return None
        folder = self._projects.split(project)[0]
        if self._projects.is_ours(project):
            name = self._projects.program_now()
            return Work(name, folder, name, True) if name else None
        return Work(Path(folder).name, folder, "", False)

    def present(self) -> str:
        """Return the program of EREN that the user looks at, or an empty text."""
        here = self.here()
        return here.name if here is not None and here.ours else ""

    def open_file(self, work: Work) -> str:
        """Return the way of the file that is in front, below ``work``, or an empty text if it belongs to something else."""
        return self.way_of(work, self._projects.present()[1])

    def way_of(self, work: Work, key: int) -> str:
        """Return the way of the file with this number below ``work``, or an empty text."""
        if not key:
            return ""
        try:
            project, way = self._projects.split(key)
        except CodeProblem:
            return ""
        start = work.below + os.sep if work.below else ""
        return way[len(start):] if project == work.project and way.startswith(start) else ""

    def files(self, work: Work) -> tuple[str, ...]:
        """Return the ways of the texts of a work that EREN can read and change: code, notes and settings, but not the copies in ``files``."""
        found = []
        for way in self._projects.ways_below(work.project, work.below):
            inner = way[len(work.below) + 1:] if work.below else way
            if Path(inner).suffix.lower() not in TEXTS or work.ours and Path(inner).parts[0] == GIVEN:
                continue
            try:
                if self._place(work, inner).stat().st_size <= MOST_TEXT:
                    found.append(inner)
            except (CodeProblem, OSError):
                continue
            if len(found) >= MOST_FILES:
                break
        return tuple(found)

    def all_files(self, work: Work) -> tuple[str, ...]:
        """Return the ways of all files of a work, also pictures and the like."""
        ways = []
        for way in self._projects.ways_below(work.project, work.below):
            ways.append(way[len(work.below) + 1:] if work.below else way)
            if len(ways) >= 10 * MOST_FILES:
                break
        return tuple(ways)

    def text(self, work: Work, way: str) -> str:
        """Return a text of the work."""
        try:
            return self._place(work, way).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError):
            raise CodeProblem(f"I cannot read \"{way}\" now.") from None

    def as_bytes(self, work: Work | None, written: Mapping[str, str]) -> dict[str, bytes]:
        """Return texts as they are saved: a file keeps the kind of line ends that it has."""
        found = {}
        for way, text in written.items():
            try:
                windows = work is not None and b"\r\n" in self._place(work, way).read_bytes()
            except OSError:
                windows = False
            found[way] = (text.replace("\n", "\r\n") if windows else text).encode("utf-8")
        return found

    def start_file(self, work: Work, wanted: str = "") -> str:
        """Return the file that starts the work: ``wanted`` if it is one that can be started, otherwise ``main.py``. A part that only helps is not started."""
        python = [way for way in self.files(work) if way.lower().endswith((".py", ".pyw"))]
        if wanted in python and (MAIN not in python or wanted == MAIN or _STARTS.search(self.text(work, wanted))):
            return wanted
        if MAIN in python:
            return MAIN
        return next((way for way in python if _STARTS.search(self.text(work, way))), python[0] if len(python) == 1 else "")

    def number(self, work: Work, way: str) -> int:
        """Return the number that the page knows for a file of a work."""
        return self._projects.number(work.project, os.path.join(work.below, way) if way else work.below)

    def shown_name(self, key: int) -> str:
        """Return how the user sees a file: a program by its name, as on its tab, and other files with where they belong."""
        project, way = self._projects.split(key)
        name, _, inner = way.partition("\\")
        if not self._projects.is_ours(key):
            return f"{way} of your project {Path(project).name}"
        return name if inner in ("", MAIN) else f"{inner} of {name}"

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

    def adopt(self) -> str:
        """Give a single Python file that lies directly in ``EREN programs``, as EREN wrote them before Web V3, a folder of its own; return its name.

        The file itself stays where it is. An empty text: the user does not look at such a file.
        """
        file = self._projects.present()[1]
        if not file or not self._projects.is_ours(file) or self._projects.lock_folder(file) is not None or not self._projects.way(file).lower().endswith(".py"):
            return ""
        name = self.free_name(Path(self._projects.way(file)).stem.replace("_", " "))
        self.keep(name, self._projects.read(file).text, FIRST)
        return name

    # -- versions --------------------------------------------------------------------------------------------------

    def record_of(self, work: Work) -> Record:
        """Return what is kept about a work; nothing of it is needed to run it."""
        return self._history(work).record()

    def change(self, work: Work, changes: Mapping[str, bytes | None], why: str, *, wish: str = "", does: tuple[str, ...] = ()) -> int:
        """Make ``changes`` to files of a work (``None`` deletes one) and keep them as a new version; return its number."""
        with self._guard:
            for way in changes:
                self._place(work, way)
            try:
                number = self._history(work).keep(changes, why, wish=wish, does=does)
            except TooMany:
                raise CodeProblem("There are too many versions of this already.") from None
            except OSError:
                raise CodeProblem("Windows did not let me save this.") from None
            self._changed(work, changes)
            return number

    def undo(self, work: Work) -> tuple[str, dict[str, bytes | None]] | None:
        """Use the version before the present one again; return what is undone and the files, or ``None``."""
        with self._guard:
            try:
                done = self._history(work).back()
            except OSError:
                raise CodeProblem("Windows did not let me bring the version before back.") from None
            if done is not None:
                self._changed(work, done[1])
            return done

    def _changed(self, work: Work, changes: Mapping[str, bytes | None]) -> None:
        for way, content in changes.items():
            if content is None:
                self._projects.forget_files(work.project, os.path.join(work.below, way))
        if not work.ours:
            self._projects.run_again_only_after_a_yes(work.project)

    # -- a program of EREN with one file ---------------------------------------------------------------------------

    def key(self, name: str) -> int:
        """Return the number of the program's ``main.py``."""
        return self._projects.program_key(name)

    def read(self, name: str) -> str:
        """Return the ``main.py`` of a program."""
        return self.text(self.work(name), MAIN)

    def record(self, name: str) -> Record:
        """Return what is kept about a program."""
        return self.record_of(self._program(name))

    def keep(self, name: str, text: str, why: str, *, wish: str = "", does: tuple[str, ...] = ()) -> int:
        """Keep a new version of ``main.py`` of a program, or a new program, and show it."""
        work = self._program(name)
        folder = self._projects.programs_folder() / good_name(name)
        try:
            folder.mkdir(exist_ok=True)
            if not (folder / GIVEN).exists():  # the program expects it, also while it is empty
                (folder / GIVEN).mkdir()
        except OSError:
            raise CodeProblem("Windows did not let me save this program.") from None
        number = self.change(work, {MAIN: text.encode("utf-8")}, why, wish=wish, does=does)
        self._projects.shown(self.key(name))
        return number

    def back(self, name: str) -> str:
        """Use the version before the present one of a program; return what is undone by it, or an empty text."""
        done = self.undo(self.work(name))
        return done[0] if done is not None else ""

    # -- deleting --------------------------------------------------------------------------------------------------

    def remove(self, name: str) -> None:
        """Move a whole program out of the way; ``bring_back`` returns it."""
        work, place = self.work(name), self._projects.programs_folder()
        with self._guard:
            target = self._removed(name)
            if target.exists():
                self._put_aside(target)
            try:
                target.parent.mkdir(exist_ok=True)
                os.rename(place / name, target)
            except OSError:
                raise CodeProblem("Windows did not let me delete it. Perhaps a file of it is still open in another program.") from None
        self._projects.forget_files(work.project, name)

    def removed(self) -> tuple[str, ...]:
        """Return the names of the programs that can be brought back."""
        try:
            return tuple(sorted(path.name for path in (self._projects.programs_folder() / REMOVED).iterdir() if path.is_dir() and not _NUMBERED.search(path.name)))
        except OSError:
            return ()

    def bring_back(self, name: str) -> str:
        """Bring a deleted program back; return the name that it has now."""
        with self._guard:
            place = self._projects.programs_folder()
            now = name
            for number in range(2, 1000):
                if not (place / now).exists():
                    break
                now = f"{name} {number}"
            try:
                os.rename(self._removed(name), place / now)
            except OSError:
                raise CodeProblem("Windows did not let me bring it back.") from None
        self._projects.shown(self.key(now))
        return now

    def _removed(self, name: str) -> Path:
        return self._projects.programs_folder() / REMOVED / good_name(name)

    @staticmethod
    def _put_aside(path: Path) -> None:
        """An older deleted program with the same name stays too."""
        for number in range(1, 1000):
            if not (other := path.with_name(f"{path.name} (older {number})")).exists():
                os.rename(path, other)
                return

    # -- trying ----------------------------------------------------------------------------------------------------

    def prepare_trial(self, work: Work | str | None, changes: Mapping[str, bytes | None] | str, start: str = MAIN) -> int:
        """Make the throw-away copy with ``changes`` in it; return the number of the file ``start`` there. ``None``: a new program."""
        if isinstance(work, str):
            work = self._program(work) if work else None
        if isinstance(changes, str):
            changes = {MAIN: changes.encode("utf-8")}
        place = self._projects.programs_place(make=True)
        assert place is not None
        folder = place / TRY
        self.end_trial()
        try:
            folder.mkdir()
            if work is not None and (source := self._root(work)).is_dir():
                self._copy(source, folder)
            (folder / GIVEN).mkdir(exist_ok=True)
            for way, content in changes.items():
                path = folder / way
                if content is None:
                    path.unlink(missing_ok=True)
                else:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(content)
        except OSError:
            raise CodeProblem("Windows did not let me try the program.") from None
        return self._projects.number(self._projects.programs_project(), os.path.join(TRY, start))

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
            folders[:] = [one for one in folders if not (Path(here) / one).is_junction() and one.lower() not in _NOT_TRIED]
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
        folder = self.folder(name) / GIVEN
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
            return sum(1 for path in (self.folder(name) / GIVEN).iterdir() if path.is_file())
        except OSError:
            return 0

    def folder(self, name: str) -> Path:
        """Return the folder of a program."""
        return self._projects.behind(self._projects.program_key(name))[1].parent  # type: ignore[union-attr]  # it is a file, or this has raised

    def root(self, work: Work) -> Path:
        """Return the folder of a work, to show it in File Explorer."""
        return self._root(work)

    # -- inside ----------------------------------------------------------------------------------------------------

    def _program(self, name: str) -> Work:
        """Return a program of EREN, also one that is not there yet."""
        self._projects.programs_place(make=True)
        return Work(name, self._projects.programs_project(), good_name(name), True)

    def _root(self, work: Work) -> Path:
        return self._projects.place(work.project, work.below) if work.below else self._projects.behind(self._projects.number(work.project))[0]

    def _place(self, work: Work, way: str) -> Path:
        if Path(way).is_absolute() or ".." in Path(way).parts:
            raise CodeProblem("This leads out of the project, so I do not use it.")
        return self._projects.place(work.project, os.path.join(work.below, way))

    def _history(self, work: Work) -> History:
        name = work.name if work.ours else f"project {work.name[:40]} {hashlib.sha256(work.project.lower().encode()).hexdigest()[:12]}"
        return History(self._projects.programs_folder() / EARLIER / name, lambda way: self._place(work, way))


_NUMBERED = re.compile(r" \(older \d+\)$")
_NOT_TRIED = frozenset({".git", ".venv", "venv", "node_modules", "__pycache__", "appdata"})
