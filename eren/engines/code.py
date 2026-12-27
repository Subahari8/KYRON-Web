"""The user's code projects (Web V1): list folders, read and save text files, and nothing outside a chosen project.

The page never gives a path to a file: it gets numbers for what it was shown and gives them back. Every use of a number
resolves the way again, so a link that leads out of the project is refused, also if it was put there later.

**KYRON itself, the original KYRON, the backups, the Shared Workspace and Windows' own folders can never be a project**, and
neither can a folder that holds one of them (Owner decision CD-3).

A save replaces the whole file in one step, and only if it is still the file that was opened: ``mark`` is its checksum. So
KYRON never writes over what another program, for example Visual Studio Code, has saved meanwhile. Nothing is deleted or
renamed here. Paths, names and contents are never logged.
"""

from __future__ import annotations

import hashlib
import itertools
import os
import re
import secrets
import stat
import threading
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from pathlib import Path

from shared.configuration.original_guard import PathIsolationError, original_locations, real_path
from shared.storage.projects import MOST_PROJECTS, MOST_RECENT, Project, ProjectStore

NEW_PROJECTS = Path(r"C:\Kyron WorkSpace D-C\Development")  # Owner decision of 2026-12-27
MOST_BYTES = 1_000_000  # of one file
MOST_LINES = 400  # shown for one folder
MOST_SEARCHED = 10_000  # files and folders of one project
EREN_PROGRAMS = "EREN programs"  # the project for code from the conversation; every program has a folder of its own there
MAIN, EARLIER, TRY, REMOVED = "main.py", ".earlier", ".try", ".removed"  # of ``eren.engines.programs``
_ENDINGS = {"python": "py", "py": "py", "": "py", "javascript": "js", "js": "js", "html": "html", "css": "css", "json": "json", "java": "java", "c": "c", "cpp": "cpp", "c++": "cpp",
            "csharp": "cs", "c#": "cs", "bash": "sh", "sh": "sh", "powershell": "ps1", "sql": "sql", "markdown": "md"}
_EMPTY_WORDS = frozenset("a an the me my i you please can could would write make create build code codes program script file python html javascript simple small new for of to in with and that "
                         "which eren hey hi want need some using it is do generate give show".split())
_KYRON = (Path(r"C:\KYRON_WEB"), Path(__file__).resolve().parents[2])
_APART = (Path(r"E:\KYRON_WEB_BACKUPS"), Path(r"E:\KYRON_RECOVERY_BACKUP_2026-12-20"))
_SHARED = Path(r"E:\Shared Workspace")
_HIDDEN = frozenset({".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache", ".mypy_cache", ".idea", "appdata", EARLIER, TRY, REMOVED})
_NOT_TEXT = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_BAD_NAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_DEVICES = re.compile(r"(con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³]|conin\$|conout\$)(\..*)?", re.IGNORECASE)
_BOM = b"\xef\xbb\xbf"

GONE = "This is not there any more. Please open the folder again."
CHANGED = "This file was changed by another program after you opened it, so nothing was saved. Your text is still here."
NOT_SAVED = "Windows did not let KYRON save this file. Your text is still here."


class CodeProblem(Exception):
    """It was not done; the message is made for the user and holds no path."""


@dataclass(frozen=True)
class Line:
    """One entry of a folder."""

    key: int
    name: str
    folder: bool


@dataclass(frozen=True)
class Text:
    """An opened file."""

    key: int
    name: str
    way: str  # below the project
    text: str
    mark: str  # the checksum of the file as it is on the disk
    fixed: str = ""  # why it can only be read; empty: it can be changed


class CodeProjects:
    """The chosen projects and their files. Safe to use from several threads."""

    def __init__(self, store: ProjectStore, vscode: Callable[[Path, Path | None, int], bool], *, new_projects: Path = NEW_PROJECTS,
                 refused: Callable[[], tuple[tuple[Path, str], ...]] | None = None) -> None:
        """``vscode`` shows a folder, or a file at a line, there. ``refused``: folders that can never be a project, and their names."""
        self._store, self._new, self._vscode = store, new_projects, vscode
        self._find_refused = refused or never_a_project
        self._refused: tuple[tuple[Path, str], ...] = ()
        self._lock = threading.RLock()
        self._projects: tuple[Project, ...] | None = None
        self._keys: dict[int, tuple[str, str]] = {}  # number: the project's folder and the way below it
        self._numbers: dict[tuple[str, str], int] = {}
        self._next = secrets.randbelow(400_000_000) + 1  # so that a page from before a restart never means another file

    # -- projects ----------------------------------------------------------------------------------

    def projects(self) -> tuple[Project, ...]:
        """Return the chosen projects, the one used last first."""
        with self._lock:
            if self._projects is None:
                try:
                    self._projects = self._store.load()
                except OSError:
                    raise CodeProblem("The list of your projects cannot be read now.") from None
            return self._projects

    def add(self, folder: str) -> int:
        """Choose an existing folder as a project; return its number."""
        try:
            given = Path(folder.strip().strip('"'))
            if not given.is_absolute():
                raise CodeProblem("Please give the full path of the folder, for example C:\\Kyron WorkSpace D-C\\Development\\game.")
            real = self._allowed(given)
            if not real.is_dir():
                raise CodeProblem("There is no such folder.")
        except (OSError, ValueError):
            raise CodeProblem("There is no such folder.") from None
        return self._use(real)

    def make(self, name: str) -> int:
        """Make a new, empty project below the folder for new projects; return its number."""
        name = good_name(name)
        if not self._new.parent.is_dir():
            raise CodeProblem("Your workspace on drive C is not there now.")
        target = self._allowed(self._new / name)
        if len(self.projects()) >= MOST_PROJECTS:
            raise CodeProblem(_TOO_MANY)
        try:
            self._new.mkdir(exist_ok=True)
            target.mkdir()
        except FileExistsError:
            raise CodeProblem("There is a folder with this name already. You can add it instead.") from None
        except OSError:
            raise CodeProblem("Windows did not let KYRON make this folder.") from None
        return self._use(target)

    def use(self, key: int) -> int:
        """Make the project ``key`` the present one."""
        folder, way = self._known(key)
        if way:
            raise CodeProblem(GONE)
        real = self._allowed(Path(folder))
        if not real.is_dir():
            raise CodeProblem("The folder of this project is not there now.")
        return self._use(Path(folder))

    def forget(self, key: int) -> None:
        """Take a project off the list; its folder stays as it is."""
        folder, way = self._known(key)
        if way:
            raise CodeProblem(GONE)
        self._save(tuple(one for one in self.projects() if one.folder != folder))

    def number(self, folder: str, way: str = "") -> int:
        """Return the number that the page may use for something in a project."""
        with self._lock:
            known = self._numbers.get((folder, way))
            if known is None:
                known = self._numbers[folder, way] = self._next
                self._keys[known] = (folder, way)
                self._next += 1
            return known

    # -- files -------------------------------------------------------------------------------------

    def look(self, key: int) -> tuple[tuple[Line, ...], bool]:
        """Return what a folder holds, folders first, and whether there is more than is shown."""
        folder, way = self._known(key)
        found = []
        try:
            with os.scandir(self._inside(folder, way)) as entries:
                for entry in entries:
                    is_folder = entry.is_dir(follow_symlinks=False)
                    if entry.name.lower() in _HIDDEN or _leads_away(entry) or entry.name.endswith(_TEMPORARY):
                        continue
                    found.append((not is_folder, entry.name.lower(), entry.name, is_folder))
        except OSError:
            raise CodeProblem("This folder cannot be read now.") from None
        found.sort()
        shown = tuple(Line(self.number(folder, os.path.join(way, name)), name, is_folder) for _, _, name, is_folder in found[:MOST_LINES])
        return shown, len(found) > MOST_LINES

    def read(self, key: int, *, opened: bool = True) -> Text:
        """Open a text file. ``opened``: the user has opened it; otherwise a tab that is open already only shows what is new."""
        folder, way = self._known(key)
        path = self._inside(folder, way)
        content = _content(path)
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise CodeProblem("This is not a text file in UTF-8, so KYRON cannot show it. Visual Studio Code may be able to.") from None
        if "\x00" in text:
            raise CodeProblem("This is not a text file, so KYRON cannot show it.")
        fixed = ""
        if _NOT_TEXT.search(text):
            fixed = "It holds special characters that KYRON cannot save, so it can only be read here."
        elif "\r" in text.replace("\r\n", "") or ("\r\n" in text and "\n" in text.replace("\r\n", "")):
            fixed = "Its lines end in different ways, and saving would change that, so it can only be read here."
        elif not os.access(path, os.W_OK):
            fixed = "It is write-protected."
        if opened:
            self._remember(folder, way)
        return Text(key, path.name, way, text, _mark(content), fixed)

    def save(self, key: int, mark: str, text: str) -> str:
        """Replace the file by ``text`` if it still is the one with ``mark``; return the new mark."""
        folder, way = self._known(key)
        path = self._inside(folder, way)
        with self._lock:
            before = _content(path)
            if _mark(before) != mark:
                raise CodeProblem(CHANGED)
            if _NOT_TEXT.search(text):
                raise CodeProblem("The text holds characters that KYRON cannot save.")
            after = (_BOM if before.startswith(_BOM) else b"") + text.encode("utf-8")
            if len(after) > MOST_BYTES:
                raise CodeProblem("The text is too long to be saved here.")
            if after != before:
                _replace(path, after)
            return _mark(after)

    def new_file(self, key: int, name: str) -> int:
        """Make an empty file in the folder ``key``; return its number."""
        folder, way = self._known(key)
        name = good_name(name)
        path = self._inside(folder, way) / name
        try:
            with open(path, "xb"):
                pass
        except FileExistsError:
            raise CodeProblem("There is a file or folder with this name already.") from None
        except OSError:
            raise CodeProblem("Windows did not let KYRON make this file.") from None
        return self.number(folder, os.path.join(way, name))

    def in_vscode(self, key: int, line: int) -> None:
        """Show a project, or a file at a line, in the user's own Visual Studio Code. The user has pressed the button for it."""
        folder, way = self._known(key)
        path = self._inside(folder, way)
        if not path.exists():
            raise CodeProblem(GONE)
        if not self._vscode(self._inside(folder, ""), path if way else None, line):
            raise CodeProblem("Visual Studio Code could not be started. Is it still installed?")

    def wrote(self, request: str, kind: str, text: str) -> int:
        """Keep code that EREN has written as a new file in the C workspace; return its number. Nothing is written over.

        The user has agreed to run what was there before, not this: the next run asks again.
        """
        if _NOT_TEXT.search(text) or not text.strip() or len(text.encode("utf-8")) > MOST_BYTES:
            raise CodeProblem("This code cannot be kept as a file.")
        now = self.projects()
        if not now or not _under(Path(now[0].folder), self._new):  # every code project belongs into the C workspace
            folder = self._new / EREN_PROGRAMS
            if folder.is_dir():
                self.add(str(folder))
            else:
                self.make(EREN_PROGRAMS)
        project = self.projects()[0].folder
        ending = _ENDINGS.get(kind, "txt")
        apart = ending == "py" and self._is_programs(project)  # a program of EREN: it runs in the lock, and needs a folder of its own
        words = [word for word in re.findall(r"[a-z0-9]+", request.lower()) if word not in _EMPTY_WORDS][:4]
        name = "_".join(words)[:40] or "program"
        if name[0].isdigit():
            name = f"program_{name}"
        for number in range(1, 1000):
            one = f"{name}{'' if number == 1 else f'_{number}'}"
            path = self._inside(project, "") / (f"{one}\\{MAIN}" if apart else f"{one}.{ending}")
            try:
                if apart:
                    path.parent.mkdir()
                with open(path, "x", encoding="utf-8", newline="\n") as file:
                    file.write(text.rstrip("\n") + "\n")
                break
            except FileExistsError:
                continue
            except OSError:
                raise CodeProblem("Windows did not let KYRON make this file.") from None
        else:
            raise CodeProblem("There are too many files with this name already.")
        with self._lock:
            self._save(tuple(replace(one, runs=False) if one.folder == project else one for one in self.projects()))
        way = str(path.relative_to(self._inside(project, "")))
        self._remember(project, way)
        return self.number(project, way)

    # -- programs of EREN (Web V3) -----------------------------------------------------------------

    def _is_programs(self, folder: str) -> bool:
        try:
            return self._inside(folder, "") == self._allowed(self._new / EREN_PROGRAMS)
        except CodeProblem:
            return False

    def programs_place(self, *, make: bool) -> Path | None:
        """Return the folder for EREN's programs; ``make``: make it and choose it as a project if necessary."""
        folder = self._new / EREN_PROGRAMS
        if not folder.is_dir():
            if not make:
                return None
            before = self.projects()
            self.make(EREN_PROGRAMS)
            if before:  # what the user works on stays the present project
                self._save((*before, *(one for one in self.projects() if one not in before)))
        elif make and not any(self._is_programs(one.folder) for one in self.projects()):
            if len(self.projects()) >= MOST_PROJECTS:
                raise CodeProblem(_TOO_MANY)
            self._save((*self.projects(), Project(str(self._allowed(folder)))))  # at the end: what the user works on stays the present one
        return self._allowed(folder)

    def programs_project(self) -> str:
        """Return the folder of the project with EREN's programs, as it is in the list."""
        if self.programs_place(make=False) is None:
            raise CodeProblem(GONE)
        self.programs_place(make=True)  # it may have been taken off the list; the programs are still there
        return next(one.folder for one in self.projects() if self._is_programs(one.folder))

    def program_key(self, name: str) -> int:
        """Return the number of the ``main.py`` of one program."""
        way = os.path.join(name if name == TRY else good_name(name), MAIN)
        project = self.programs_project()
        if not self._inside(project, way).is_file():
            raise CodeProblem(GONE)
        return self.number(project, way)

    def program_now(self) -> str:
        """Return the name of the program that was used last if EREN's programs are the present project, otherwise nothing."""
        now = self.projects()
        if not now or not now[0].recent or not self._is_programs(now[0].folder):
            return ""
        parts = Path(now[0].recent[0]).parts
        return parts[0] if len(parts) > 1 and (Path(now[0].folder) / parts[0] / MAIN).is_file() else ""

    def lock_folder(self, key: int) -> Path | None:
        """Return the one folder that the program behind ``key`` may use, if it is one of EREN's, which only ever run in the lock."""
        folder, way = self._known(key)
        parts = Path(way).parts
        return self._inside(folder, parts[0]) if len(parts) > 1 and self._is_programs(folder) else None

    def is_ours(self, key: int) -> bool:
        """Whether ``key`` belongs to EREN's programs."""
        return self._is_programs(self._known(key)[0])

    # -- for running (Web V2) ----------------------------------------------------------------------

    def present(self) -> tuple[int, int]:
        """Return the numbers of the present project and of the file used last in it; 0 for what there is not."""
        now = self.projects()
        if not now:
            return 0, 0
        return self.number(now[0].folder), self.number(now[0].folder, now[0].recent[0]) if now[0].recent else 0

    def shown(self, key: int) -> None:
        """The user looks at this file now; its project is the present one, also if a tab of another project was in front before."""
        folder, way = self._known(key)
        if way:
            with self._lock:
                self._use(Path(folder))
                self._remember(folder, way)

    def place(self, project: str, way: str) -> Path:
        """Return the real path of a file of a chosen project, also of one that is not there yet; it must lie inside. Raises ``CodeProblem``."""
        parts = Path(way).parts
        if not parts or any(good_name(part) != part for part in parts):
            raise CodeProblem("Windows cannot use this name.")
        path = self._inside(project, way)
        if path.is_file() and path.stat().st_nlink > 1:
            raise CodeProblem("This file has a second name in another place, so KYRON does not change it.")
        return path

    def split(self, key: int) -> tuple[str, str]:
        """Return the project's folder and the way below it for a number."""
        return self._known(key)

    def forget_files(self, project: str, below: str) -> None:
        """A file or folder was removed: it is in no list any more."""
        with self._lock:
            self._save(tuple(replace(one, recent=tuple(way for way in one.recent if way != below and not way.startswith(below + os.sep))) if one.folder == project else one
                             for one in self.projects()))

    def run_again_only_after_a_yes(self, project: str) -> None:
        """EREN has changed the code of a project of the user: what they have agreed to run was the code before."""
        with self._lock:
            self._save(tuple(replace(one, runs=False) if one.folder == project else one for one in self.projects()))

    def ways_below(self, project: str, below: str) -> Iterator[str]:
        """Return the ways of all files of a project, or of one folder in it, without the machinery and without links."""
        start = below + os.sep if below else ""
        return (way for way in self._ways(project, below) if way.startswith(start))

    def behind(self, key: int) -> tuple[Path, Path | None]:
        """Return the project's folder and the file behind a number; ``None`` for the project itself."""
        folder, way = self._known(key)
        root = self._inside(folder, "")
        path = self._inside(folder, way) if way else None
        if path is not None and not path.is_file():
            raise CodeProblem(GONE)
        return root, path

    def way(self, key: int) -> str:
        """Return the way of a file below its project, for the user."""
        return self._known(key)[1]

    def may_run(self, key: int) -> bool:
        """Whether the user has agreed that the code of this project is carried out. A program of EREN needs no yes, because it is locked in."""
        folder, _ = self._known(key)
        return self.lock_folder(key) is not None or any(one.runs for one in self.projects() if one.folder == folder)

    def agree(self, key: int) -> None:
        """The user has said yes to that. It counts until the project is taken off the list."""
        folder, _ = self._known(key)
        with self._lock:
            self._save(tuple(replace(one, runs=True) if one.folder == folder else one for one in self.projects()))

    def number_of(self, folder: Path, path: Path) -> tuple[int, str]:
        """Return number and name of a file if it belongs to the project, otherwise 0 and nothing."""
        for one in self.projects():
            try:
                root = self._inside(one.folder, "")
                if root == folder and (real := self._allowed(path)).is_relative_to(root) and real != root and real.is_file():
                    way = str(real.relative_to(root))
                    return self.number(one.folder, way), way
            except CodeProblem:
                continue
        return 0, ""

    def find(self, key: int, name: str) -> tuple[int, ...]:
        """Return the files of a project with exactly this name, or this way."""
        folder, _ = self._known(key)
        wanted = name.lower().replace("/", "\\")
        return tuple(self.number(folder, way) for way in self._ways(folder) if wanted in (way.lower(), way.lower().rpartition("\\")[2]))

    def python_files(self, key: int, most: int, below: str = "") -> Iterator[tuple[int, str, str]]:
        """Return number, way and text of the project's Python files, or of those in the folder ``below``, not more than ``most``."""
        folder, _ = self._known(key)
        for way in itertools.islice((way for way in self.ways_below(folder, below) if way.lower().endswith((".py", ".pyw"))), most):
            try:
                yield self.number(folder, way), way, _content(self._inside(folder, way)).decode("utf-8-sig")
            except (CodeProblem, UnicodeDecodeError):
                continue

    def _ways(self, folder: str, below: str = "") -> Iterator[str]:
        """Return the ways of all files, without the machinery and without links."""
        waiting, seen = [below], 0
        while waiting:
            way = waiting.pop(0)
            try:
                with os.scandir(self._inside(folder, way)) as entries:
                    found = sorted((entry for entry in entries if entry.name.lower() not in _HIDDEN and not _leads_away(entry)), key=lambda one: one.name.lower())
            except (OSError, CodeProblem):
                continue
            for entry in found:
                seen += 1
                if seen > MOST_SEARCHED:
                    return
                inner = os.path.join(way, entry.name)
                if entry.is_dir(follow_symlinks=False):
                    waiting.append(inner)
                else:
                    yield inner

    # -- inside ------------------------------------------------------------------------------------

    def _known(self, key: int) -> tuple[str, str]:
        with self._lock:
            found = self._keys.get(key)
        if found is None or all(one.folder != found[0] for one in self.projects()):
            raise CodeProblem(GONE)
        return found

    def _inside(self, folder: str, way: str) -> Path:
        """Return the real path, which must still be inside its project."""
        root = self._allowed(Path(folder))
        path = self._allowed(root / way) if way else root
        if not path.is_relative_to(root):
            raise CodeProblem("This leads out of the project, so KYRON does not use it.")
        return path

    def _allowed(self, path: Path) -> Path:
        try:
            real = real_path(path)
        except (PathIsolationError, ValueError):
            raise CodeProblem("KYRON cannot tell where this folder really is, so it does not use it.") from None
        if real == Path(real.anchor):
            raise CodeProblem("A whole drive cannot be a project. Please choose a folder.")
        if not self._refused:
            self._refused = self._find_refused()
        for root, name in self._refused:
            if _under(real, root) or _under(root, real):
                raise CodeProblem(f"This cannot be a project, because it belongs to {name}." if _under(real, root) else
                                  f"This cannot be a project, because it holds {name}.")
        return real

    def _use(self, folder: Path) -> int:
        text = str(folder)
        with self._lock:
            now = self.projects()
            one = next((one for one in now if one.folder.lower() == text.lower()), None)
            if one is None and len(now) >= MOST_PROJECTS:
                raise CodeProblem(_TOO_MANY)
            one = one or Project(text)
            self._save((one, *(other for other in now if other is not one)))
            return self.number(one.folder)

    def programs_folder(self) -> Path:
        """Return where EREN's programs belong, whether it is there or not."""
        return self._allowed(self._new / EREN_PROGRAMS)

    def _remember(self, folder: str, way: str) -> None:
        with self._lock:
            self._save(tuple(replace(one, recent=(way, *(other for other in one.recent if other != way))[:MOST_RECENT])
                             if one.folder == folder else one for one in self.projects()))

    def _save(self, projects: tuple[Project, ...]) -> None:
        with self._lock:
            if projects == self._projects:
                return
            try:
                self._store.save(projects)
            except OSError:
                raise CodeProblem("The list of your projects could not be saved.") from None
            self._projects = projects


_TEMPORARY = ".kyron-tmp"
_TOO_MANY = f"There are {MOST_PROJECTS} projects already. Please take one off the list first."


def never_a_project() -> tuple[tuple[Path, str], ...]:
    """Return the folders that can never be a project, and what they are."""
    windows = [os.environ.get(name) for name in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData")]
    own = [*((path, "KYRON") for path in _KYRON), *((path, "the original KYRON") for path in original_locations()),
           *((path, "KYRON's backups") for path in _APART), (_SHARED, "your Shared Workspace"),
           (Path.home() / "AppData", "the data of your programs"), (Path.home() / ".ssh", "your keys")]
    found = [*own, *((Path(path), "Windows") for path in windows if path)]
    real = []
    for path, name in found:
        real.append((path, name))
        try:
            real.append((real_path(path), name))
        except PathIsolationError:
            pass  # its drive is not there now; its written name still counts
    return tuple(real)


def _under(path: Path, root: Path) -> bool:
    parts, above = [part.lower() for part in path.parts], [part.lower() for part in root.parts]
    return parts[:len(above)] == above


def _leads_away(entry: os.DirEntry[str]) -> bool:
    try:
        return bool(entry.stat(follow_symlinks=False).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT) and (
            entry.is_symlink() or entry.is_junction())
    except OSError:
        return True


def good_name(name: str) -> str:
    """Return ``name`` if Windows can use it for a file or folder. Raises ``CodeProblem``."""
    name = name.strip()
    if not name or len(name) > 100 or _BAD_NAME.search(name) or name.endswith(".") or _DEVICES.fullmatch(name) or (
            name.lower() in _HIDDEN or name.endswith(_TEMPORARY)):
        raise CodeProblem("Windows cannot use this name. Please take letters, digits, spaces, - and _.")
    return name


def _content(path: Path) -> bytes:
    try:
        with open(path, "rb") as file:
            content = file.read(MOST_BYTES + 1)
    except FileNotFoundError:
        raise CodeProblem(GONE) from None
    except OSError:
        raise CodeProblem("This file cannot be read now.") from None
    if len(content) > MOST_BYTES:
        raise CodeProblem("This file is too large for KYRON. You can open it in Visual Studio Code.")
    return content


def _mark(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _replace(path: Path, content: bytes) -> None:
    """Replace the file in one step, by way of a file with a name that nobody else uses."""
    temporary = path.with_name(f".{secrets.token_hex(8)}{_TEMPORARY}")
    try:
        if os.stat(path).st_nlink > 1:
            raise CodeProblem("This file has a second name in another place, so KYRON does not change it.")
        with open(temporary, "xb") as file:
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, path)
    except OSError:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        raise CodeProblem(NOT_SAVED) from None
