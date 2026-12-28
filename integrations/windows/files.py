"""Hand a file or folder to Windows, as a double-click does, and learn which program Windows uses (Web M5-B3).

* Which program opens a kind of file is asked from Windows and never changed.
* A file is opened with ``os.startfile``, which the guard for the original KYRON watches. No program, command or argument
  can be handed over.
* A folder is opened as a folder: with a separator at its end. Without it, Windows could start "photos.exe" that lies
  beside the folder "photos".
* Windows only says that it has taken a request. "Opened" is said when a window was seen that shows it.
* Sometimes Windows asks "Pick an app" first. That window closes as soon as another one is used, so it is told at once.
* Automated tests lock everything here that would open something.

Which files may be opened is decided in ``eren.engines.files``. Nothing here logs a name or a path.
"""

from __future__ import annotations

import ctypes
import os
import time
from collections.abc import Callable
from ctypes import wintypes
from dataclasses import dataclass
from enum import Enum

from integrations.windows import programs as base
from integrations.windows.desk import Desk, Facts, Identity
from integrations.windows.desk import Did as DeskDid
from shared.configuration.original_guard import PathIsolationError

WINDOW_SECONDS = 10.0  # until the program must have shown it
SHOWN_SECONDS = 2.0  # until a window that shows the name since before counts: a new one has had its chance
POLL_SECONDS = 0.1
_NO_PROGRAM = 1155  # ERROR_NO_ASSOCIATION
_CANCELLED = 1223


@dataclass(frozen=True)
class Opener:
    """The program that Windows uses for a kind of file."""

    name: str  # as Windows shows it to the user
    file: str  # the name of its program file in lower case, or an empty text
    store: str  # its Store identity without the part behind "!", in lower case, or an empty text


EXPLORER = Opener("File Explorer", "explorer.exe", "")


class Did(Enum):
    """What was seen; nothing more is claimed."""

    OPENED = "opened"
    ALREADY = "already open"  # a window of the program has shown a file of this name before
    ASKS = "asks"  # Windows asks the user which program to use
    HANDED = "handed over"  # Windows took it, but no window showed it
    NO_PROGRAM = "no program"
    CANCELLED = "cancelled"  # in a question of Windows
    REFUSED = "refused"
    STOPPED = "stopped"  # before anything was done
    STOPPED_LATER = "stopped later"


class Files:
    """Opens one file or folder at a time."""

    def __init__(self, windows: WindowsFiles | None = None, desk: Desk | None = None, *,
                 clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep) -> None:
        """Nothing is read yet. A test hands over stand-ins."""
        self._windows = windows if windows is not None else WindowsFiles()
        self._desk = desk if desk is not None else Desk()
        self._clock, self._sleep = clock, sleep
        self._last: tuple[str, Opener, dict[Identity, str], Identity | None] | None = None  # what was opened last; in memory only

    def opener(self, extension: str) -> Opener | None:
        """Return the program for files with this ``extension`` (".pdf"), or ``None`` if Windows has none."""
        return self._windows.opener(extension)

    def open_file(self, path: str, opener: Opener, stopped: Callable[[], bool]) -> Did:
        """Open the file as a double-click does, and look for the window of ``opener`` that shows it."""
        return self._open(path, os.path.basename(path), opener, stopped)

    def open_folder(self, path: str, stopped: Callable[[], bool]) -> Did:
        """Show the folder in File Explorer."""
        folder = path.rstrip("\\/")
        return self._open(folder + "\\", os.path.basename(folder), EXPLORER, stopped)

    def bring_folder(self, path: str) -> bool:
        """Put the window of a folder that was just opened in front, as KYRON does it with programs; return whether it is there."""
        name = os.path.basename(path.rstrip("\\/"))
        shown = [facts for facts in self._desk.open() if _belongs(facts, EXPLORER) and _names(facts.title, name)]
        front = self._desk.in_front()
        if front is not None and any(facts.identity == front.identity for facts in shown):
            return True
        return bool(shown) and self._desk.switch(shown[0].identity, lambda: False) in (DeskDid.DONE, DeskDid.ALREADY)

    def _open(self, what: str, name: str, opener: Opener, stopped: Callable[[], bool]) -> Did:
        before = {facts.identity: facts.title for facts in self._desk.open()}
        front = self._desk.in_front()
        if stopped():
            return Did.STOPPED
        try:
            self._windows.start(what)
        except PathIsolationError:
            return Did.REFUSED
        except OSError as error:
            return {_NO_PROGRAM: Did.NO_PROGRAM, _CANCELLED: Did.CANCELLED}.get(error.winerror or 0, Did.REFUSED)
        self._last = name, opener, before, front.identity if front is not None else None
        return self._look(stopped)

    def look_again(self, stopped: Callable[[], bool]) -> Did:
        """Look for the window of what was opened last, as long as before. Opens nothing (Web L2)."""
        return self._look(stopped) if self._last is not None else Did.HANDED

    def _look(self, stopped: Callable[[], bool]) -> Did:
        assert self._last is not None
        name, opener, before, front = self._last
        began = self._clock()
        while not self._shown(name, opener, before, front):
            if stopped():
                return Did.STOPPED_LATER
            if self._windows.asks():
                return Did.ASKS
            waited = self._clock() - began
            if waited >= SHOWN_SECONDS and self._still_shown(name, opener, before):
                return Did.ALREADY
            if waited >= WINDOW_SECONDS:
                return Did.HANDED
            self._sleep(POLL_SECONDS)
        return Did.OPENED

    def _shown(self, name: str, opener: Opener, before: dict[Identity, str], front: Identity | None) -> bool:
        """Whether a window of the program is new, or an older one shows ``name`` now. Other windows never count."""
        for facts in self._desk.open():
            if not _belongs(facts, opener):
                continue
            if facts.identity not in before:
                return True
            if _names(facts.title, name) and not _names(before[facts.identity], name):
                return True
        now = self._desk.in_front()  # it was open already and has only come to the front
        return now is not None and now.identity != front and _belongs(now, opener) and _names(now.title, name)

    def _still_shown(self, name: str, opener: Opener, before: dict[Identity, str]) -> bool:
        """Whether a window of the program shows ``name`` now as it did before; it may be another file of this name."""
        return any(_belongs(facts, opener) and _names(before.get(facts.identity, ""), name) and _names(facts.title, name)
                   for facts in self._desk.open())


def _belongs(facts: Facts, opener: Opener) -> bool:
    if opener.file and facts.identity.program.name.lower() == opener.file:
        return True
    return bool(opener.store) and facts.identity.store.lower().split("!")[0] == opener.store


def _names(title: str, name: str) -> bool:
    title, name = title.casefold(), name.casefold()
    stem = os.path.splitext(name)[0]
    return name in title or (len(stem) > 3 and stem in title)


# -- Windows itself ------------------------------------------------------------------------------------

_shlwapi = ctypes.WinDLL("shlwapi")
_shlwapi.AssocQueryStringW.argtypes = (wintypes.DWORD, ctypes.c_int, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPWSTR,
                                       ctypes.c_void_p)
_shlwapi.AssocQueryStringW.restype = wintypes.LONG
_find_window = ctypes.WinDLL("user32").FindWindowExW
_find_window.argtypes, _find_window.restype = (wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR), wintypes.HWND
_PICK_AN_APP, _ITS_PROGRAM = "Open With", "openwith.exe"  # the kind of the window; Windows' usual list leaves it out
_IGNORE_UNKNOWN = 0x400  # otherwise Windows names its "Pick an app" window
_PROGRAM_FILE, _FRIENDLY_NAME, _STORE_IDENTITY = 2, 4, 21


class WindowsFiles:
    """The functions of Windows. The one that opens something is locked in automated tests."""

    def opener(self, extension: str) -> Opener | None:
        """Read only."""
        name = self._ask(extension, _FRIENDLY_NAME)
        file, identity = self._ask(extension, _PROGRAM_FILE), self._ask(extension, _STORE_IDENTITY)
        if not name or not (file or identity):
            return None
        family, separator, _ = identity.partition("!")  # an ordinary program may have an identity too, without "!"
        return Opener(name, os.path.basename(file).lower(), family.lower() if separator else "")

    def start(self, path: str) -> None:
        """Do what a double-click on ``path`` does.

        Raises:
            OSError: If Windows refuses it.
            PathIsolationError: If it could lead to the original KYRON.
        """
        base._refuse_in_tests()
        with base._com():
            os.startfile(path)

    def asks(self) -> bool:
        """Whether Windows shows its "Pick an app" question now. The desktop is not read by automated tests."""
        if os.environ.get(base.TEST_LOCK):
            return False
        window = None
        while window := _find_window(None, window, _PICK_AN_APP, None):
            number = wintypes.DWORD()
            base._user32.GetWindowThreadProcessId(window, ctypes.byref(number))
            program = base.WindowsApi._path_of(number.value)
            if program is not None and program.name.lower() == _ITS_PROGRAM and base._user32.IsWindowVisible(window):
                return True
        return False

    @staticmethod
    def _ask(extension: str, what: int) -> str:
        text, size = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
        result = _shlwapi.AssocQueryStringW(_IGNORE_UNKNOWN, what, extension, None, text, ctypes.byref(size))
        return text.value if result == 0 else ""
