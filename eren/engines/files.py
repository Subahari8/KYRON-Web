"""Files and folders for EREN: find them, decide what may be opened, and the executor that opens one (Web M5-B3).

The fourth engine file that uses ``integrations.windows``: only Windows knows which program would open a file.
Finding and opening files is approved for KYRON Web V1, although the older Desktop rules leave opening a file out of V1
(Owner decision of 2026-12-25).

* **What may be opened** is a fixed list of kinds (``OPENS``). Some are opened only after a clear yes (``ASKS``), and so
  is every file for which Windows would use a program that is not expected (``_EXPECTED``): it might send a private
  document to an online service. Everything else is never opened; its folder can be.
* **The executor checks everything again**, directly before: the same file, at the same place, unchanged, of an allowed
  kind, with the program that the user has agreed to.
* **Privacy.** Names of files go into EREN's answer and nowhere else. A mission holds only a number (``key``), its texts
  say "the file", and nothing here logs a name or a path. A key means nothing after a restart.
"""

from __future__ import annotations

import itertools
import logging
import os
import re
import threading
from collections import OrderedDict
from dataclasses import dataclass, replace

from eren.execution.registry import ActionResult, ExecutorMetadata, completed, outcome_unknown, refused
from eren.files.finder import Finder, Found, Query, Workspace
from eren.learning.operations import Operation, Step
from eren.planning.plan import Action
from integrations.windows.files import Did, Files, Opener

_LOGGER = logging.getLogger(__name__)

ENGINE = "FILES"
OPEN_FILE, OPEN_FOLDER = "OPEN_FILE", "OPEN_FOLDER"
MAX_KEYS = 5000  # the galaxy shows up to 500 at once
NOT_SEEN = "not seen"  # the fixed name of the problem, for EREN's memory
THE_FILE, THE_FOLDER = "The file", "The folder"  # how every text begins; the core puts the name there, in the answer only

ASKS = frozenset({".docx", ".xlsx", ".pptx", ".html", ".htm", ".svg"})
OPENS = ASKS | {".pdf", ".txt", ".md", ".csv", ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".mp3", ".wav", ".flac",
                ".m4a", ".mp4", ".mkv", ".mov", ".avi", ".webm", ".osp", ".blend", ".zip"}
_EXPECTED = frozenset({  # by program file or Store identity, never by the name that a program gives itself
    "msedge.exe", "notepad.exe", "code.exe", "vlc.exe", "openshot-qt.exe", "blender.exe", "blender-launcher.exe",
    "winrar.exe", "microsoft.windowsnotepad_8wekyb3d8bbwe", "microsoft.windows.photos_8wekyb3d8bbwe",
    "microsoft.zunemusic_8wekyb3d8bbwe"})
_UNSEEN = re.compile(r"[\x00-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]+")


@dataclass(frozen=True)
class FoundFile:
    """One result, as the core may know it. ``name`` and ``place`` are private: for the answer only."""

    key: int
    name: str
    place: str  # the workspace and the folders below it
    size: int
    changed: float
    is_folder: bool


@dataclass(frozen=True)
class SearchView:
    """What a search has found."""

    files: tuple[FoundFile, ...]
    total: int
    missing: tuple[str, ...]
    incomplete: bool
    stopped: bool


@dataclass(frozen=True)
class Verdict:
    """Whether something may be opened: ``what`` is open, ask, never, no program or gone."""

    what: str
    program: str = ""


class FileExecutor:
    """Opens one file or folder, on the mission worker. It knows only the keys that this run has given out."""

    def __init__(self, files: SystemFiles) -> None:
        self._files = files
        self._agreed: dict[int, str] = {}
        self._last = THE_FILE, ""  # how the last text begins, and the program
        self._stop = threading.Event()
        self._closing = threading.Event()

    @property
    def metadata(self) -> ExecutorMetadata:
        return ExecutorMetadata(engine=ENGINE, name="Files and folders", contract_version="1", action_timeout=30.0)

    @property
    def capabilities(self) -> frozenset[str]:
        return frozenset({OPEN_FILE, OPEN_FOLDER})

    def next_stop(self) -> threading.Event:
        """Return the sign that ends the next action or search; each has its own."""
        self._stop = threading.Event()
        return self._stop

    def stopped(self) -> bool:
        """Whether the user or the end of KYRON has stopped the present one."""
        return self._stop.is_set() or self._closing.is_set()

    def agree(self, key: int, program: str) -> None:
        """The user has said yes to opening exactly this file with this program; it counts once."""
        self._agreed[key] = program

    def close(self) -> None:
        """KYRON stops: wait for nothing any more."""
        self._closing.set()

    def execute(self, action: Action) -> ActionResult:
        """Open what is behind the key in ``action``, if everything still allows it."""
        stop = self._stop

        def stopped() -> bool:
            return stop.is_set() or self._closing.is_set()
        details = dict(action.details)
        key = details.get("item")
        is_folder = action.action == OPEN_FOLDER
        name = THE_FOLDER if is_folder else THE_FILE
        found = self._files.behind(key) if type(key) is int and set(details) == {"item"} else None
        if action.action not in self.capabilities or found is None or found.record.is_directory is not is_folder:
            return refused(f"{name} is not known any more, so nothing was opened. Please search again.")
        agreed = self._agreed.pop(key, None)
        verdict, opener = self._files.judge(found)
        if verdict.what == "gone":
            return refused(f"{name} is not there any more, or has changed since I showed it, so nothing was opened. "
                           "Please search again.")
        if verdict.what == "never":
            return refused(f"{name} is of a kind that I never open, so nothing was opened.")
        if verdict.what == "no program":
            return refused(f"{name} was not opened: Windows has no program for this kind of file.")
        if verdict.what == "ask" and agreed != verdict.program:
            return refused(f"{name} is opened with {verdict.program} only after a clear yes, so nothing was opened.")
        if is_folder:
            did = self._files.windows.open_folder(found.record.path, stopped)
        else:
            assert opener is not None
            did = self._files.windows.open_file(found.record.path, opener, stopped)
        _LOGGER.info("File action %s: %s.", action.action, did.value)
        self._last = name, verdict.program
        return told(name, verdict.program, did)

    def operation(self, action: Action) -> Operation | None:
        """Describe ``action``, so that EREN can learn from it. Which file it is stays unknown there. Nothing is opened a second time."""
        what = {OPEN_FILE: "A file", OPEN_FOLDER: "A folder"}.get(action.action)
        if what is None:
            return None
        look = Step("look again", "look again for its window", lambda _: self._look_again(action), cause="The window came only after {seconds} seconds")
        return Operation("", "", "Files", {NOT_SEEN: f"{what} was handed to its program, but no window shows it"}, {NOT_SEEN: (look,)})

    def _look_again(self, action: Action) -> ActionResult:
        did = self._files.windows.look_again(self.stopped)
        _LOGGER.info("File action %s, looked again: %s.", action.action, did.value)
        return told(*self._last, did)

    def shutdown(self) -> None:
        """Nothing to stop."""


def told(name: str, program: str, did: Did) -> ActionResult:
    """Say what was seen, without the name of a file."""
    if did is Did.OPENED:
        return completed(f"{name} is open in {program} now.")
    if did is Did.ALREADY:
        return completed(f"{name} seems to be open already: a window of {program} shows a file with this name.")
    if did is Did.ASKS:
        return outcome_unknown(f"{name} is not open yet: Windows is asking which program to use. Please choose there. If the "
                               "question has disappeared, please ask me again.")
    if did is Did.HANDED:
        return replace(outcome_unknown(f"{name} was handed to Windows for {program}, but I could not confirm that it is open. Please "
                                       "have a look."), problem=NOT_SEEN)
    if did is Did.STOPPED_LATER:
        return outcome_unknown(f"{name} had been handed to {program} already when you stopped me, so it may still open.")
    return refused(f"{name} " + {
        Did.NO_PROGRAM: "was not opened: Windows has no program for this kind of file.",
        Did.CANCELLED: "was not opened: the question of Windows was answered with no.",
        Did.REFUSED: "was not opened: Windows refused it.",
        Did.STOPPED: "was not opened: you stopped me first.",
    }[did])


class SystemFiles:
    """Files and folders for the core. It hands out no path and nothing of the integrations."""

    def __init__(self, finder: Finder | None = None, windows: Files | None = None) -> None:
        """Nothing is read yet. A test hands over both."""
        self._finder = finder if finder is not None else Finder(()) if os.environ.get(
            "KYRON_TEST_NO_PROGRAMS") else Finder()  # the real workspaces are private, also for automated tests
        self.windows = windows if windows is not None else Files()
        self._lock = threading.Lock()
        self._keys = itertools.count(1)
        self._known: OrderedDict[int, Found] = OrderedDict()
        self._executor = FileExecutor(self)

    @property
    def executor(self) -> FileExecutor:
        """For the registry of the Mission Manager."""
        return self._executor

    def next_stop(self) -> threading.Event:
        """Return the sign with which the user ends the next search or action."""
        return self._executor.next_stop()

    def show_folder(self, folder: Path) -> str:
        """Show a folder of KYRON's own choice in File Explorer: only for a button that the user has pressed, which is the yes.

        Returns:
            ``front`` or ``behind`` (Windows left it behind other windows), or an empty text if it was not opened.
        """
        if not folder.is_dir() or self.windows.open_folder(str(folder), lambda: False) in (Did.REFUSED, Did.CANCELLED, Did.NO_PROGRAM):
            return ""
        return "front" if self.windows.bring_folder(str(folder)) else "behind"

    def close(self) -> None:
        """KYRON stops: forget everything."""
        self._executor.close()
        with self._lock:
            self._known.clear()

    def search(self, words: str = "", *, extensions: frozenset[str] = frozenset(), workspace: str = "", folders: bool = True,
               files: bool = True, whole_name: bool = False) -> SearchView:
        """Look for files and folders; the user can stop it."""
        findings = self._finder.search(Query(words, extensions, workspace, folders, files, whole_name),
                                       self._executor.stopped)
        _LOGGER.info("File search: %d found%s.", findings.total, ", incomplete" if findings.limited else "")
        return SearchView(tuple(map(self.offer, findings.found)), findings.total, findings.missing,
                          findings.limited or findings.unreadable > 0, findings.stopped)

    def folder_of(self, key: int) -> FoundFile | None:
        """Return the folder in which the result ``key`` lies."""
        found = self.behind(key)
        folder = self._finder.folder_of(found) if found is not None else None
        return self.offer(folder) if folder is not None else None

    def workspace(self, letter: str) -> FoundFile | None:
        """Return the workspace on this drive, or ``None`` if it is not there."""
        found = self._finder.workspace(letter)
        return self.offer(found) if found is not None else None

    def may_open(self, key: int) -> Verdict:
        """Say whether the result ``key`` may be opened now, and with which program."""
        found = self.behind(key)
        return self.judge(found)[0] if found is not None else Verdict("gone")

    def agree(self, key: int, program: str) -> None:
        """The user has said yes to opening exactly this file with this program."""
        self._executor.agree(key, program)

    # -- for the executor -------------------------------------------------------------------------------------

    def behind(self, key: int) -> Found | None:
        """Return what ``key`` stands for."""
        with self._lock:
            return self._known.get(key)

    @property
    def workspaces(self) -> tuple[Workspace, ...]:
        """The two workspaces."""
        return self._finder.workspaces

    def is_unchanged(self, found: Found) -> bool:
        """Whether ``found`` is still exactly what was shown."""
        return self._finder.unchanged(found)

    def judge(self, found: Found) -> tuple[Verdict, Opener | None]:
        """Decide about ``found`` as it is now."""
        if not self._finder.unchanged(found):
            return Verdict("gone"), None
        if found.record.is_directory:
            return Verdict("open", "File Explorer"), None
        kind = os.path.splitext(found.record.path)[1].lower()
        if kind not in OPENS:
            return Verdict("never"), None
        opener = self.windows.opener(kind)
        if opener is None:
            return Verdict("no program"), None
        expected = opener.file in _EXPECTED or opener.store in _EXPECTED
        return Verdict("open" if expected and kind not in ASKS else "ask", _clean(opener.name)), opener

    def offer(self, found: Found) -> FoundFile:
        """Give ``found`` a number, under which it can be asked for later."""
        with self._lock:
            key = next(self._keys)
            self._known[key] = found
            while len(self._known) > MAX_KEYS:
                self._known.popitem(last=False)
        record, root = found.record, found.workspace.path
        below = record.parent[len(root):].strip("\\/") if record.path != root else ""
        return FoundFile(key, _clean(record.name), _clean(f"{found.workspace.letter} workspace" + (
            f"\\{below}" if below else "")), record.size, record.modified_time, record.is_directory)


def _clean(text: str) -> str:
    """Remove signs that cannot be seen and could show a name in another order."""
    return _UNSEEN.sub(" ", text).strip()
