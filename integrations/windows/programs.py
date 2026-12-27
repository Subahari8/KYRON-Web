"""The 15 approved applications of KYRON Web: find them, start them, see their windows (Web M5-A).

A program can only be named by its fixed identifier. Where it lies, how it is started and with which arguments is
written here, in ``PROGRAMS``; nobody can hand over a path, a command or an argument. The one exception is a web
address for Brave, which must begin with ``https://`` and is checked by EREN before.

* A program is looked for only at its usual places in Windows' own folders. Windows is asked for them, not the
  environment, which any program can change. A link, or a file with another name, is refused.
* It is started as a normal program without a shell and without higher rights. An application of the Microsoft Store is
  started by its identity through Windows itself.
* "Started" is never taken for "open": only a new main window of the program counts, never a message or start window.
* Whether a program runs already is asked from Windows' list of programs, not only from its windows.
* Automated tests lock every function here that would start something or move a window (``TEST_LOCK``).
* Nothing here closes, ends or changes a program.

Windows' functions are called directly, which the guard for the original KYRON cannot see (``original_guard``), so every
path is checked with ``refuse_original()``. Logs name the identifier and the outcome, never a path or a window's title.
"""

from __future__ import annotations

import ctypes
import fnmatch
import logging
import os
import stat
import subprocess
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from ctypes import wintypes
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from types import MappingProxyType

from shared.configuration.original_guard import PathIsolationError, refuse_original

_LOGGER = logging.getLogger(__name__)

WINDOW_SECONDS = 20.0  # until a window must have appeared
SLOW_SECONDS = 45.0  # for programs that prepare a lot before they show one
ENDED_SECONDS = 5.0  # after an early end with an error, a window may still come from another process
MESSAGE_SECONDS = 3.0  # a message that stays so long is not just passing by
FRONT_SECONDS = 0.5
POLL_SECONDS = 0.1
LOOK_SECONDS = 0.5  # while looking again; a slow program needs no haste
TEST_LOCK = "KYRON_TEST_NO_PROGRAMS"  # set by the tests, also for their child processes; it can only forbid


class Folder(Enum):
    """Windows' own folders, by the number that Windows gives them."""

    PROGRAMS = "{6D809377-6AF0-444B-8957-A3773F02200E}"
    PROGRAMS_X86 = "{7C5A40EF-A0FB-4BFC-874A-C0F2E0B9FA8E}"
    USER = "{F1B32785-6FBA-4FCF-9D55-7B8E7F157091}"  # programs that a user installs without an administrator
    WINDOWS = "{F38BF404-1D43-42F2-9305-67DE0B28FC23}"
    SYSTEM = "{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}"


@dataclass(frozen=True)
class Program:
    """How one approved application is found, started and recognised."""

    places: tuple[tuple[Folder, str], ...] = ()  # "*" stands for any version; the newest is taken
    store: str = ""  # the identity of an application of the Microsoft Store
    another: tuple[str, ...] | None = None  # the arguments for another window; None: not reliable
    helpers: tuple[str, ...] = ()  # other files in its folder that show its windows
    window_class: str = ""  # only such windows count
    comes_back: bool = False  # running without a window, it shows one itself when it is started again: never a second one
    hands_over: bool = False  # the started file ends at once, also with an error code, and another process shows the window
    seconds: float = WINDOW_SECONDS
    hidden: tuple[str, ...] = ()  # the arguments with which it starts without a window, beside the clock


PROGRAMS: MappingProxyType[str, Program] = MappingProxyType({
    "openshot": Program(((Folder.PROGRAMS, r"OpenShot Video Editor\openshot-qt.exe"),), seconds=SLOW_SECONDS),
    "blender": Program(((Folder.PROGRAMS, r"Blender Foundation\Blender *\blender.exe"),), another=(),
                       seconds=SLOW_SECONDS),
    "brave": Program(((Folder.PROGRAMS, r"BraveSoftware\Brave-Browser\Application\brave.exe"),
                      (Folder.USER, r"BraveSoftware\Brave-Browser\Application\brave.exe")),
                     another=("--new-window",), comes_back=True),
    "obs": Program(((Folder.PROGRAMS, r"obs-studio\bin\64bit\obs64.exe"),), seconds=SLOW_SECONDS, hidden=("--minimize-to-tray",)),
    "vscode": Program(((Folder.USER, r"Programs\Microsoft VS Code\Code.exe"),
                       (Folder.PROGRAMS, r"Microsoft VS Code\Code.exe")),
                      another=("--new-window",), comes_back=True),
    "explorer": Program(((Folder.WINDOWS, "explorer.exe"),), another=(), window_class="CabinetWClass", comes_back=True,
                        hands_over=True),
    "notepad": Program(store="Microsoft.WindowsNotepad_8wekyb3d8bbwe!App", another=(), comes_back=True),
    "calculator": Program(store="Microsoft.WindowsCalculator_8wekyb3d8bbwe!App", another=(), comes_back=True),
    "camera": Program(store="Microsoft.WindowsCamera_8wekyb3d8bbwe!App", comes_back=True),
    "epic": Program(((Folder.USER, r"Epic Games\Launcher\EpicGamesLauncher.exe"),
                     (Folder.PROGRAMS_X86, r"Epic Games\Launcher\Portal\Binaries\Win64\EpicGamesLauncher.exe")),
                    helpers=("EpicWebHelper.exe",), comes_back=True, seconds=SLOW_SECONDS),
    "steam": Program(((Folder.PROGRAMS_X86, r"Steam\Steam.exe"),), helpers=("steamwebhelper.exe",), comes_back=True,
                     seconds=SLOW_SECONDS),
    "vlc": Program(((Folder.PROGRAMS, r"VideoLAN\VLC\vlc.exe"), (Folder.PROGRAMS_X86, r"VideoLAN\VLC\vlc.exe")),
                   another=()),
    "settings": Program(store="windows.immersivecontrolpanel_cw5n1h2txyewy!microsoft.windows.immersivecontrolpanel",
                        comes_back=True),
    "taskmanager": Program(((Folder.SYSTEM, "Taskmgr.exe"),), hands_over=True),
    "ndm": Program(((Folder.PROGRAMS_X86, r"Neat Download Manager\NeatDM.exe"),), comes_back=True),
})


class Presence(Enum):
    """Whether a program can be started."""

    INSTALLED = "installed"
    MISSING = "missing"
    INVALID = "invalid"  # something is there, but it is no program file, or a link
    INACCESSIBLE = "inaccessible"  # it is there, but Windows does not let KYRON read it


class Running(Enum):
    """Whether a program runs already."""

    NO = "no"
    WINDOW = "window"  # with a main window
    BACKGROUND = "background"  # without one: beside the clock, or still starting
    UNCLEAR = "unclear"  # a program of this name runs, but Windows does not say which one


class Look(Enum):
    """What a window is."""

    MAIN = "main"  # it stands for itself and can be minimised, as every main window
    MESSAGE = "message"  # Windows' own kind of message box
    OTHER = "other"  # a start picture, a dialog, or something unknown


class Launch(Enum):
    """What was seen after a start; nothing more is claimed."""

    WINDOW = "window"  # a new window of the program appeared
    NO_WINDOW = "no window"  # started, but no new window was seen in time
    HANDED_OVER = "handed over"  # an address was given to the browser; whether a page came is not known
    HIDDEN = "hidden"  # it was started without a window, as it was asked to
    MESSAGE = "message"  # only a message or start window appeared, not the main window
    ENDED = "ended"  # the program ended with an error before it showed a window
    MISSING = "missing"
    INVALID = "invalid"
    INACCESSIBLE = "inaccessible"
    DENIED = "denied"  # Windows refused: no access
    NEEDS_ADMIN = "needs an administrator"
    FAILED = "failed"  # another error of Windows
    ABANDONED = "abandoned"  # KYRON stops
    NOT_STARTED = "not started"  # the user stopped it before Windows was asked
    CANCELLED = "cancelled"  # the user stopped waiting; Windows had been asked already


@dataclass(frozen=True)
class LaunchResult:
    """The outcome of one start. ``code`` is Windows' error or the program's own exit code."""

    kind: Launch
    code: int = 0
    in_front: bool = False


_NOT_THERE = {Presence.MISSING: Launch.MISSING, Presence.INVALID: Launch.INVALID,
              Presence.INACCESSIBLE: Launch.INACCESSIBLE}
_ERRORS = {5: Launch.DENIED, 740: Launch.NEEDS_ADMIN}


class Process:
    """A started program, or nothing to ask if Windows started it."""

    def __init__(self, process: subprocess.Popen[bytes] | None = None) -> None:
        self._process = process

    def exit_code(self) -> int | None:
        """Return the exit code, or ``None`` while it runs or if that is unknown."""
        return self._process.poll() if self._process is not None else None


class Programs:
    """Find, start and switch to the approved applications. May be used from any thread."""

    def __init__(self, windows: WindowsApi | None = None, *, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        """Nothing is looked for yet. A test hands over a stand-in for ``windows``."""
        self._windows = windows if windows is not None else WindowsApi()
        self._clock, self._sleep = clock, sleep
        self._closing = threading.Event()

    def close(self) -> None:
        """KYRON stops: wait for no window any more, and start nothing."""
        self._closing.set()

    def presence(self, name: str) -> Presence:
        """Return whether the application ``name`` is installed.

        Raises:
            KeyError: If ``name`` is not an approved application.
        """
        return self._find(PROGRAMS[name])[0]

    def windows(self, name: str) -> tuple[int, ...]:
        """Return the open main windows of ``name``, the one used last first."""
        program = PROGRAMS[name]
        return self._open_windows(program, self._find(program)[1])

    def running(self, name: str) -> Running:
        """Return whether ``name`` runs already.

        A program is recognised by its exact file, or a Store application by its identity, never by a name alone.
        Processes that a program starts from the same file, as Brave does, cannot be told from the main one.
        """
        program = PROGRAMS[name]
        path = self._find(program)[1]
        if self._open_windows(program, path):
            return Running.WINDOW
        if (path is None and not program.store) or program.window_class:  # the desktop itself is always an "explorer.exe"
            return Running.NO
        try:
            if path is None:
                return Running.BACKGROUND if self._windows.runs_identity(program.store) else Running.NO
            found = self._windows.running(path.name)
        except OSError:  # Windows gives no list of programs now
            return Running.UNCLEAR
        if any(one is not None and _same(path, one) for one in found):
            return Running.BACKGROUND
        return Running.UNCLEAR if None in found else Running.NO

    def shows_itself_again(self, name: str) -> bool:
        """Whether starting ``name`` while it runs without a window only shows it, and makes no second one."""
        return PROGRAMS[name].comes_back

    def start(self, name: str, *, another: bool = False, address: str | None = None,
              stop: threading.Event | None = None, hidden: bool = False) -> LaunchResult:
        """Start ``name`` and wait until it shows a new main window. Never raises for what Windows refuses.

        Args:
            name: An approved application.
            another: Ask it for another window; only for those that can do it.
            address: A web address, for Brave only.
            stop: Set by another thread if the user does not want to wait any more. It ends the waiting, and prevents a
                start that has not been made; it never ends a program.
            hidden: Start it without a window, beside the clock; only for those that can do it.

        Raises:
            KeyError: If ``name`` is not an approved application.
            ValueError: If it cannot open another window, or the address is not one.
        """
        program = PROGRAMS[name]
        if another and program.another is None:
            raise ValueError("this application has no other window")
        if hidden and not program.hidden:
            raise ValueError("this application needs its window")
        if address is not None and (name != "brave" or not address.startswith("https://")):
            raise ValueError("this is no address for this application")
        presence, path = self._find(program)
        if presence is not Presence.INSTALLED:
            return self._done(name, LaunchResult(_NOT_THERE[presence]))
        before = set(self._windows_of(program, path))
        if self._closing.is_set():
            return self._done(name, LaunchResult(Launch.ABANDONED))
        if stop is not None and stop.is_set():
            return self._done(name, LaunchResult(Launch.NOT_STARTED))
        try:
            if path is None:
                process = self._windows.activate(program.store)
            else:
                arguments = [address] if address is not None else list(program.another or ()) if another else list(program.hidden) if hidden else []
                process = self._windows.spawn(path, arguments)
        except OSError as error:
            return self._done(name, _refused_by_windows(error.winerror or 0))
        if address is not None:
            return self._done(name, LaunchResult(Launch.HANDED_OVER))  # a new tab is no new window: nothing to wait for
        if hidden:
            return self._done(name, LaunchResult(Launch.HIDDEN))
        return self._done(name, self._wait(program, path, before, process, stop or threading.Event()))

    def show_code(self, folder: Path, file: Path | None, line: int) -> bool:
        """Show a folder, or a file at a line, in Visual Studio Code; return whether Windows has started it.

        Raises:
            ValueError: If a way is not a full one, which alone can never be taken for an option.
        """
        if not folder.is_absolute() or file is not None and not file.is_absolute():
            raise ValueError("only full ways can be given to Visual Studio Code")
        presence, path = self._find(PROGRAMS["vscode"])
        if presence is not Presence.INSTALLED or path is None or self._closing.is_set():
            return False
        try:
            self._windows.spawn(path, [str(folder)] if file is None else [str(folder), "--goto", f"{file}:{max(line, 1)}"])
        except OSError:
            return False
        return True

    def switch(self, name: str) -> bool | None:
        """Bring the last used window of ``name`` to the front.

        Returns whether it is really there, or ``None`` if there is no window.
        """
        windows = self.windows(name)
        return self._to_front(windows[0]) if windows else None

    def look_again(self, name: str, seconds: float, stop: threading.Event | None = None) -> LaunchResult:
        """Wait up to ``seconds`` more for a main window of ``name``, which was started before. Starts nothing (Web L2).

        It gives up earlier if the program does not run any more.
        """
        program, stop = PROGRAMS[name], stop or threading.Event()
        path = self._find(program)[1]
        end, gone_since = self._clock() + seconds, None
        while True:
            if stop.is_set():
                return self._done(name, LaunchResult(Launch.CANCELLED))
            if self._closing.is_set():
                return self._done(name, LaunchResult(Launch.ABANDONED))
            if main := self._open_windows(program, path):
                in_front = self._to_front(main[0])
                return self._done(name, LaunchResult(Launch.CANCELLED) if stop.is_set() else LaunchResult(Launch.WINDOW, in_front=in_front))
            now = self._clock()
            if self.running(name) is not Running.NO or self._windows_of(program, path):
                gone_since = None
            elif gone_since is None:
                gone_since = now
            if now >= end or (gone_since is not None and now - gone_since >= ENDED_SECONDS):
                return self._done(name, LaunchResult(Launch.NO_WINDOW))
            self._sleep(LOOK_SECONDS)

    def version(self, name: str) -> str:
        """Return the version of the program file, or an empty text, for example for an application of the Microsoft Store."""
        path = self._find(PROGRAMS[name])[1]
        return self._windows.version(path) if path is not None else ""

    # -- the parts -------------------------------------------------------------------------------------

    def _wait(self, program: Program, path: Path | None, before: set[int], process: Process,
              stop: threading.Event) -> LaunchResult:
        """Look for the main window. The exit code of the started file is never a proof, neither way."""
        end, ended, message_since = self._clock() + program.seconds, 0, None
        while True:
            if stop.is_set():
                return LaunchResult(Launch.CANCELLED)
            if self._closing.is_set():
                return LaunchResult(Launch.ABANDONED)
            looks = {window: self._windows.look_of(window) for window in self._windows_of(program, path)
                     if window not in before}
            main = [window for window, look in looks.items() if look is Look.MAIN]
            if main:
                in_front = self._to_front(main[0])
                return LaunchResult(Launch.CANCELLED) if stop.is_set() else LaunchResult(Launch.WINDOW, in_front=in_front)
            now = self._clock()
            if Look.MESSAGE not in looks.values():
                message_since = None
            elif message_since is None:
                message_since = now
            elif now - message_since >= MESSAGE_SECONDS:
                return LaunchResult(Launch.MESSAGE)
            if not program.hands_over and not ended and (ended := process.exit_code() or 0):
                end = min(end, now + ENDED_SECONDS)
            if now >= end:
                if looks:
                    return LaunchResult(Launch.MESSAGE)
                return LaunchResult(Launch.ENDED, ended) if ended else LaunchResult(Launch.NO_WINDOW)
            self._sleep(POLL_SECONDS)

    def _to_front(self, window: int) -> bool:
        """Ask Windows to show ``window`` in front, and return whether it is there.

        Windows often ignores the plain request of a program that the user does not work with. Then the window is
        minimised and restored, as a user could do it; its size and place stay.
        """
        for ask in (self._windows.bring, self._windows.show_again):
            ask(window)
            end = self._clock() + FRONT_SECONDS
            while self._windows.in_front() != window:
                if self._clock() >= end or self._closing.is_set():
                    break
                self._sleep(POLL_SECONDS)
            else:
                return True
        return False

    def _open_windows(self, program: Program, path: Path | None) -> tuple[int, ...]:
        """The main windows of ``program``."""
        return tuple(window for window in self._windows_of(program, path) if self._windows.look_of(window) is Look.MAIN)

    def _windows_of(self, program: Program, path: Path | None) -> tuple[int, ...]:
        """Every window that belongs to ``program``, whatever it is."""
        found = []
        for window in self._windows.windows():
            if program.window_class and self._windows.class_of(window) != program.window_class:
                continue
            if program.store:  # Windows hides those of sleeping applications, but keeps them
                mine = not self._windows.is_cloaked(window) and (
                    self._windows.identity_of(window).casefold() == program.store.casefold())
            else:
                shown_by = self._windows.program_of(window)
                mine = path is not None and shown_by is not None and _belongs(shown_by, path, program.helpers)
            if mine:
                found.append(window)
        return tuple(found)

    def _find(self, program: Program) -> tuple[Presence, Path | None]:
        """Return whether ``program`` is there and its file; a Store application has none."""
        if program.store:
            installed = self._windows.has_package(program.store.partition("!")[0])
            return (Presence.INSTALLED if installed else Presence.MISSING), None
        problems = {Presence.MISSING}
        for candidate in self._candidates(program):
            presence = Presence.INACCESSIBLE if candidate is None else _judge(candidate)
            if presence is Presence.INSTALLED:
                return presence, candidate
            problems.add(presence)
        return next(one for one in (Presence.INACCESSIBLE, Presence.INVALID, Presence.MISSING) if one in problems), None

    def _candidates(self, program: Program) -> Iterator[Path | None]:
        """Every place where ``program`` may lie; ``None`` for a folder that Windows does not let KYRON read."""
        for folder, below in program.places:
            root = self._windows.folder(folder)
            if root is None:
                continue
            if "*" not in below:
                yield root / below
                continue
            above, pattern, file = below.split("\\")
            try:
                names = [name for name in os.listdir(root / above) if fnmatch.fnmatch(name, pattern)]
            except PermissionError:
                yield None
                continue
            except OSError:
                continue
            yield from (root / above / name / file for name in sorted(names, key=_version, reverse=True))

    def _done(self, name: str, result: LaunchResult) -> LaunchResult:
        _LOGGER.info("Application %s: %s%s.", name, result.kind.value, f" ({result.code})" if result.code else "")
        return result


def _refused_by_windows(code: int) -> LaunchResult:
    """Tell an error of Windows apart; its objects report the same errors as larger numbers (0x8007....)."""
    code &= 0xFFFFFFFF
    plain = code & 0xFFFF if code >> 16 in (0, 0x8007) else 0
    return LaunchResult(_ERRORS.get(plain, Launch.FAILED), plain or code)


def _judge(path: Path) -> Presence:
    """Return whether ``path`` is a normal program file at exactly this place, and not the original KYRON's."""
    try:
        refuse_original(path)
        information = os.stat(path)
        if not stat.S_ISREG(information.st_mode) or not _same(path, os.path.realpath(path, strict=True)):
            return Presence.INVALID
        with open(path, "rb") as file:
            return Presence.INSTALLED if file.read(2) == b"MZ" else Presence.INVALID  # how every program file begins
    except (FileNotFoundError, NotADirectoryError):
        return Presence.INVALID if os.path.lexists(path) else Presence.MISSING  # a link that leads nowhere
    except PathIsolationError:
        return _why_not_verifiable(path)
    except (OSError, ValueError):
        return Presence.INACCESSIBLE


def _why_not_verifiable(path: Path) -> Presence:
    """The guard refuses the original KYRON's files, and also a file that Windows does not let it examine."""
    try:
        os.stat(path)
    except (FileNotFoundError, NotADirectoryError):
        return Presence.INVALID if os.path.lexists(path) else Presence.MISSING
    except OSError:
        return Presence.INACCESSIBLE
    return Presence.INVALID


def _same(one: str | Path, other: str | Path) -> bool:
    return os.path.normcase(str(one)) == os.path.normcase(str(other))


def _belongs(shown_by: Path, program: Path, helpers: tuple[str, ...]) -> bool:
    """Whether a window's program is ``program``, or a helper somewhere in its folder."""
    if _same(shown_by, program):
        return True
    inside = os.path.normcase(str(shown_by)).startswith(os.path.normcase(str(program.parent)) + "\\")
    return inside and shown_by.name.lower() in {helper.lower() for helper in helpers}


def _version(name: str) -> list[int]:
    digits = "".join(sign if sign.isdigit() else " " for sign in name)
    return [int(number) for number in digits.split()]


# -- Windows itself ------------------------------------------------------------------------------------


class WindowsApi:
    """The few functions of Windows that are needed. Everything else in KYRON is tested with a stand-in for it."""

    def folder(self, folder: Folder) -> Path | None:
        """Return one of Windows' own folders."""
        found = ctypes.c_wchar_p()
        try:
            if _shell32.SHGetKnownFolderPath(ctypes.byref(_guid(folder.value)), 0, None, ctypes.byref(found)) != 0:
                return None
            return Path(found.value) if found.value else None
        finally:
            _ole32.CoTaskMemFree(found)

    def has_package(self, family: str) -> bool:
        """Whether an application of the Microsoft Store is installed for this user."""
        count, length = wintypes.UINT(0), wintypes.UINT(0)
        _kernel32.GetPackagesByPackageFamily(family, ctypes.byref(count), None, ctypes.byref(length), None)
        return count.value > 0

    def version(self, path: Path) -> str:
        """Return the version that a program file states, for example ``31.0.2.0``, or an empty text."""
        size = _versions.GetFileVersionInfoSizeW(str(path), None)
        data = ctypes.create_string_buffer(size) if size else None
        value, length = ctypes.c_void_p(), wintypes.UINT()
        if data is None or not _versions.GetFileVersionInfoW(str(path), 0, size, data) or not _versions.VerQueryValueW(
                data, "\\", ctypes.byref(value), ctypes.byref(length)) or length.value < 16:
            return ""
        high, low = ctypes.cast(value, ctypes.POINTER(wintypes.DWORD))[2:4]  # after the signature and the version of the structure
        return ".".join(str(part) for part in (high >> 16, high & 0xFFFF, low >> 16, low & 0xFFFF))

    def spawn(self, path: Path, arguments: list[str]) -> Process:
        """Start the program file ``path``, never through a shell."""
        _refuse_in_tests()
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
        return Process(subprocess.Popen(  # noqa: S603 - a fixed program and fixed arguments
            [str(path), *arguments], executable=str(path), cwd=path.parent, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True, creationflags=flags))

    def activate(self, identity: str) -> Process:
        """Let Windows start an application of the Microsoft Store."""
        _refuse_in_tests()
        with _com():
            manager = _create("{45BA127D-10A8-46EA-8AB7-56EA9078943C}", "{2E941141-7F97-4756-BA1D-9DECDE894A3D}", 4)
            try:
                number = wintypes.DWORD()
                _call(manager, 3, (wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_int, ctypes.c_void_p),
                      identity, None, 0, ctypes.byref(number))
            finally:
                _release(manager)
        return Process()

    def running(self, file_name: str) -> list[Path | None]:
        """Return the files of all running programs called ``file_name``; ``None`` where Windows does not tell."""
        return [self._path_of(number) for number, name in _processes() if name.lower() == file_name.lower()]

    def runs_identity(self, identity: str) -> bool:
        """Whether the application ``identity`` of the Microsoft Store runs, with or without a window."""
        return any(_identity(number).casefold() == identity.casefold() for number, _ in _processes())

    def windows(self) -> list[int]:
        """Return the windows with a title, also minimised ones and those on another desktop; the one used last first."""
        found: list[int] = []

        def look(window: int, _more: int) -> bool:
            if _user32.IsWindowVisible(window) and _user32.GetWindowTextLengthW(window):
                found.append(window)
            return True

        _user32.EnumWindows(_LOOK(look), 0)
        return found

    def look_of(self, window: int) -> Look:
        """Return what ``window`` is. A main window has no owner and can be minimised; a message box cannot."""
        if _user32.GetWindow(window, 4):  # GW_OWNER
            return Look.MESSAGE if self.class_of(window) == "#32770" else Look.OTHER
        if _user32.GetWindowLongPtrW(window, -16) & 0x20000:  # GWL_STYLE, WS_MINIMIZEBOX
            return Look.MAIN
        return Look.MESSAGE if self.class_of(window) == "#32770" else Look.OTHER

    def class_of(self, window: int) -> str:
        """Return the kind of ``window``."""
        name = ctypes.create_unicode_buffer(257)
        return name.value if _user32.GetClassNameW(window, name, len(name)) else ""

    def program_of(self, window: int) -> Path | None:
        """Return the file of the program that shows ``window``."""
        number = wintypes.DWORD()
        _user32.GetWindowThreadProcessId(window, ctypes.byref(number))
        return self._path_of(number.value)

    def identity_of(self, window: int) -> str:
        """Return the identity of the Store application that shows ``window``, or an empty text."""
        number = wintypes.DWORD()
        _user32.GetWindowThreadProcessId(window, ctypes.byref(number))
        return _identity(number.value) or self._frame_identity(window)

    def in_front(self) -> int:
        """Return the window that the user works with."""
        return _user32.GetForegroundWindow() or 0

    def bring(self, window: int) -> None:
        """Ask Windows to put ``window`` in front, and out of the taskbar if it was minimised."""
        _refuse_in_tests()
        if _user32.IsIconic(window):
            _user32.ShowWindowAsync(window, 9)  # SW_RESTORE
        _user32.SetForegroundWindow(window)

    def show_again(self, window: int) -> None:
        """Minimise ``window`` and restore it as it was."""
        _refuse_in_tests()
        _user32.ShowWindowAsync(window, 6)  # SW_MINIMIZE
        end = time.monotonic() + FRONT_SECONDS
        while not _user32.IsIconic(window) and time.monotonic() < end:
            time.sleep(POLL_SECONDS)
        _user32.ShowWindowAsync(window, 9)  # SW_RESTORE

    # -- helpers -----------------------------------------------------------------------------------------

    @staticmethod
    def _path_of(number: int) -> Path | None:
        with _opened(number) as process:
            name, size = ctypes.create_unicode_buffer(32768), wintypes.DWORD(32768)
            if process and _kernel32.QueryFullProcessImageNameW(process, 0, name, ctypes.byref(size)):
                return Path(name.value)
        return None

    def is_cloaked(self, window: int) -> bool:
        """Whether Windows hides ``window``: of a sleeping Store application, or on another desktop."""
        cloaked = wintypes.DWORD()
        _dwmapi.DwmGetWindowAttribute(window, 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
        return cloaked.value != 0

    @staticmethod
    def _frame_identity(window: int) -> str:
        """Some Store applications are shown in a frame of Windows, which carries their identity."""
        with _com():
            store = ctypes.c_void_p()
            if _shell32.SHGetPropertyStoreForWindow(window, ctypes.byref(_guid(
                    "{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}")), ctypes.byref(store)) != 0 or not store:
                return ""
            value = _Value()
            try:
                _call(store, 5, (ctypes.c_void_p, ctypes.c_void_p), ctypes.byref(_IDENTITY), ctypes.byref(value))
                return ctypes.wstring_at(value.pointer) if value.kind == 31 and value.pointer else ""  # VT_LPWSTR
            except OSError:
                return ""
            finally:
                _ole32.PropVariantClear(ctypes.byref(value))
                _release(store)


class _Guid(ctypes.Structure):
    _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]


class _Key(ctypes.Structure):
    _fields_ = [("group", _Guid), ("number", wintypes.DWORD)]


class _ProcessEntry(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("usage", wintypes.DWORD), ("number", wintypes.DWORD),
                ("heap", ctypes.c_size_t), ("module", wintypes.DWORD), ("threads", wintypes.DWORD),
                ("parent", wintypes.DWORD), ("priority", wintypes.LONG), ("flags", wintypes.DWORD),
                ("name", wintypes.WCHAR * 260)]


class _Value(ctypes.Structure):
    _fields_ = [("kind", wintypes.WORD), ("unused", wintypes.WORD * 3), ("pointer", ctypes.c_void_p),
                ("more", ctypes.c_void_p)]


_LOOK = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
_kernel32, _user32 = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.WinDLL("user32", use_last_error=True)
_shell32, _ole32, _dwmapi = ctypes.WinDLL("shell32"), ctypes.WinDLL("ole32"), ctypes.WinDLL("dwmapi")
_versions = ctypes.WinDLL("version")
_versions.GetFileVersionInfoSizeW.argtypes, _versions.GetFileVersionInfoSizeW.restype = (wintypes.LPCWSTR, ctypes.c_void_p), wintypes.DWORD
_versions.GetFileVersionInfoW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p)
_versions.GetFileVersionInfoW.restype = wintypes.BOOL
_versions.VerQueryValueW.argtypes = (ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p)
_versions.VerQueryValueW.restype = wintypes.BOOL
_POINTER = ctypes.c_void_p
for _library, _name, _arguments, _result in (
        (_kernel32, "OpenProcess", (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD), wintypes.HANDLE),
        (_kernel32, "CloseHandle", (wintypes.HANDLE,), wintypes.BOOL),
        (_kernel32, "QueryFullProcessImageNameW", (wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, _POINTER),
         wintypes.BOOL),
        (_kernel32, "CreateToolhelp32Snapshot", (wintypes.DWORD, wintypes.DWORD), wintypes.HANDLE),
        (_kernel32, "Process32FirstW", (wintypes.HANDLE, _POINTER), wintypes.BOOL),
        (_kernel32, "Process32NextW", (wintypes.HANDLE, _POINTER), wintypes.BOOL),
        (_kernel32, "GetApplicationUserModelId", (wintypes.HANDLE, _POINTER, wintypes.LPWSTR), wintypes.LONG),
        (_kernel32, "GetPackagesByPackageFamily", (wintypes.LPCWSTR, _POINTER, _POINTER, _POINTER, _POINTER),
         wintypes.LONG),
        (_user32, "EnumWindows", (_LOOK, wintypes.LPARAM), wintypes.BOOL),
        (_user32, "IsWindowVisible", (wintypes.HWND,), wintypes.BOOL),
        (_user32, "IsIconic", (wintypes.HWND,), wintypes.BOOL),
        (_user32, "GetWindow", (wintypes.HWND, wintypes.UINT), wintypes.HWND),
        (_user32, "GetWindowLongPtrW", (wintypes.HWND, ctypes.c_int), ctypes.c_ssize_t),
        (_user32, "GetWindowTextLengthW", (wintypes.HWND,), ctypes.c_int),
        (_user32, "GetClassNameW", (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int), ctypes.c_int),
        (_user32, "GetWindowThreadProcessId", (wintypes.HWND, _POINTER), wintypes.DWORD),
        (_user32, "GetForegroundWindow", (), wintypes.HWND),
        (_user32, "SetForegroundWindow", (wintypes.HWND,), wintypes.BOOL),
        (_user32, "ShowWindowAsync", (wintypes.HWND, ctypes.c_int), wintypes.BOOL),
        (_shell32, "SHGetKnownFolderPath", (_POINTER, wintypes.DWORD, wintypes.HANDLE, _POINTER), wintypes.LONG),
        (_shell32, "SHGetPropertyStoreForWindow", (wintypes.HWND, _POINTER, _POINTER), wintypes.LONG),
        (_ole32, "CoTaskMemFree", (_POINTER,), None),
        (_ole32, "CoInitializeEx", (_POINTER, wintypes.DWORD), wintypes.LONG),
        (_ole32, "CoUninitialize", (), None),
        (_ole32, "CoCreateInstance", (_POINTER, _POINTER, wintypes.DWORD, _POINTER, _POINTER), wintypes.LONG),
        (_ole32, "PropVariantClear", (_POINTER,), wintypes.LONG),
        (_dwmapi, "DwmGetWindowAttribute", (wintypes.HWND, wintypes.DWORD, _POINTER, wintypes.DWORD), wintypes.LONG)):
    _function = getattr(_library, _name)
    _function.argtypes, _function.restype = _arguments, _result


def _guid(text: str) -> _Guid:
    parts = bytes.fromhex(text.strip("{}").replace("-", ""))
    return _Guid(int.from_bytes(parts[:4]), int.from_bytes(parts[4:6]), int.from_bytes(parts[6:8]),
                 (ctypes.c_ubyte * 8)(*parts[8:]))


_IDENTITY = _Key(_guid("{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}"), 5)  # System.AppUserModel.ID


def _refuse_in_tests() -> None:
    """The lock of the automated tests. Child processes inherit it; without it nothing changes."""
    if os.environ.get(TEST_LOCK):
        raise RuntimeError("an automated test tried to start or move a real application")


def _processes() -> list[tuple[int, str]]:
    """Return number and file name of every running program."""
    return [(number, name) for number, _, name in running_programs()]


def running_programs() -> list[tuple[int, int, str]]:
    """Return number, number of the program that started it, and file name of every running program."""
    found: list[tuple[int, int, str]] = []
    snapshot = _kernel32.CreateToolhelp32Snapshot(2, 0)  # TH32CS_SNAPPROCESS
    if snapshot in (None, wintypes.HANDLE(-1).value):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        entry = _ProcessEntry(size=ctypes.sizeof(_ProcessEntry))
        more = _kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
        while more:
            found.append((entry.number, entry.parent, entry.name))
            more = _kernel32.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        _kernel32.CloseHandle(snapshot)
    return found


def _identity(number: int) -> str:
    """Return the identity of the Store application that runs as ``number``, or an empty text."""
    with _opened(number) as process:
        name, size = ctypes.create_unicode_buffer(256), wintypes.UINT(256)
        if process and _kernel32.GetApplicationUserModelId(process, ctypes.byref(size), name) == 0:
            return name.value
    return ""


@contextmanager
def _opened(number: int) -> Iterator[int | None]:
    """Open a program only to ask what it is."""
    process = _kernel32.OpenProcess(0x1000, False, number) if number else None  # PROCESS_QUERY_LIMITED_INFORMATION
    try:
        yield process
    finally:
        if process:
            _kernel32.CloseHandle(process)


@contextmanager
def _com() -> Iterator[None]:
    """Windows' objects must be announced on every thread that uses them."""
    announced = _ole32.CoInitializeEx(None, 2) >= 0  # COINIT_APARTMENTTHREADED
    try:
        yield
    finally:
        if announced:
            _ole32.CoUninitialize()


def _create(kind: str, use: str, where: int) -> ctypes.c_void_p:
    made = ctypes.c_void_p()
    result = _ole32.CoCreateInstance(ctypes.byref(_guid(kind)), None, where, ctypes.byref(_guid(use)),
                                     ctypes.byref(made))
    if result < 0:
        raise ctypes.WinError(result)
    return made


def _call(thing: ctypes.c_void_p, number: int, kinds: tuple[type, ...], *arguments: object) -> None:
    """Call function ``number`` of one of Windows' objects.

    Raises:
        OSError: If it reports an error.
    """
    table = ctypes.cast(thing, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *kinds)(table[number])(thing, *arguments)


def _release(thing: ctypes.c_void_p) -> None:
    table = ctypes.cast(thing, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    ctypes.WINFUNCTYPE(wintypes.ULONG, ctypes.c_void_p)(table[2])(thing)
