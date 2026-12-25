"""The open windows of all applications: what they are, and the few things that KYRON may do with them (Web M5-B1).

* **Which windows count.** Those that a user would find in the taskbar. The desktop, the taskbar, Windows' own surfaces,
  prompts for rights or passwords, the lock screen, message boxes, small helper windows and KYRON's own console never do.
* **Which window it is.** Windows uses the number of a closed window again. So a window is known by its number together
  with its process, the moment in which that began, its program file, its kind and its Store identity. What cannot be
  established completely is not offered, and before every action all of it is compared again.
* **What can be done.** Minimise, maximise, restore, bring to the front, and ask to close as the X button does. Nothing
  is typed or clicked, no program is ended, and no right is asked for.

Titles are private: they are handed to the engine only and never logged here.
"""

from __future__ import annotations

import ctypes
import os
import time
from collections.abc import Callable
from ctypes import wintypes
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from integrations.windows import programs as base

SMALLEST = (120, 40)  # a window that is not minimised and smaller than this is a helper
CHANGE_SECONDS = 2.0  # until a window must have changed
CLOSE_SECONDS = 4.0  # until a window must have closed; after that it probably asks the user something
FRONT_SECONDS = 0.5
POLL_SECONDS = 0.05

_SURFACES = frozenset({  # of Windows itself, by the kind of the window
    "progman", "workerw", "shell_traywnd", "shell_secondarytraywnd", "windows.ui.core.corewindow", "foregroundstaging",
    "xamlexplorerhostislandwindow", "xamlexplorerhostislandwindow_wasdk", "multitaskingviewframe",
    "notifyiconoverflowwindow", "toplevelwindowforoverflowxamlisland", "credential dialog xaml host",
    "shell_inputswitchtoplevelwindow", "tooltips_class32"})
_PROTECTED = frozenset({  # programs that ask for rights or passwords, or show the lock screen
    "consent.exe", "credentialuibroker.exe", "logonui.exe", "lockapp.exe", "winlogon.exe", "smartscreen.exe",
    "securityhealthsystray.exe", "useraccountcontrolsettings.exe", "textinputhost.exe", "shellexperiencehost.exe",
    "startmenuexperiencehost.exe", "searchhost.exe", "searchapp.exe", "csrss.exe", "dwm.exe", "sihost.exe"})
_FOLDER_WINDOWS = frozenset({"cabinetwclass", "explorewclass"})  # the only ones of File Explorer
_TERMINALS = frozenset({"consolewindowclass", "cascadia_hosting_window_class", "pseudoconsolewindow"})


@dataclass(frozen=True)
class Identity:
    """Everything that together says which window it is."""

    window: int
    process: int
    began: int  # the moment in which the process began, as Windows counts
    program: Path
    kind: str
    store: str


@dataclass(frozen=True)
class Facts:
    """What a window is at this moment."""

    identity: Identity
    title: str
    minimised: bool
    maximised: bool
    can_minimise: bool
    can_maximise: bool
    enabled: bool  # not, while the application shows a dialog that must be answered first
    owned: bool
    tool: bool  # a helper window that never shows in the taskbar
    in_taskbar: bool  # it says itself that it belongs there
    size: tuple[int, int]
    cloaked: bool  # hidden by Windows, although it is on the present desktop


class Did(Enum):
    """What was seen after an action; nothing more is claimed."""

    DONE = "done"
    ALREADY = "already"  # it was so before
    UNSUPPORTED = "unsupported"  # this window cannot do that
    GONE = "gone"  # the window is not there any more, or it is another one, or not certain
    PROTECTED = "protected"
    ELSEWHERE = "elsewhere"  # on another virtual desktop
    DENIED = "denied"  # it belongs to a program with higher rights
    HANGS = "hangs"  # the program does not answer
    ASKS = "asks"  # the application shows a dialog that needs an answer
    STILL_OPEN = "still open"  # asked to close, but the window is still there
    UNCHANGED = "unchanged"
    STOPPED = "stopped"  # the user stopped it before anything was done
    STOPPED_LATER = "stopped later"  # the user stopped it, after Windows had been asked


class Desk:
    """See the open windows and change one of them. May be used from any thread."""

    def __init__(self, windows: WindowsDesk | None = None, *, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        """Nothing is read yet. A test hands over a stand-in for ``windows``."""
        self._windows = windows if windows is not None else WindowsDesk()
        self._clock, self._sleep = clock, sleep

    # -- reading -----------------------------------------------------------------------------------------

    def open(self) -> list[Facts]:
        """Return the windows that a user would call open, the one used last first."""
        mine, certain = self._windows.own_consoles()
        found = (self._windows.facts(window) for window in self._windows.windows())
        return [facts for facts in found if facts is not None and self._counts(facts, mine, certain)]

    def in_front(self) -> Facts | None:
        """Return the window that the user works with, if it counts."""
        window = self._windows.in_front()
        facts = self._windows.facts(window) if window else None
        return facts if facts is not None and self._counts(facts, *self._windows.own_consoles()) else None

    def again(self, identity: Identity) -> Facts | None:
        """Return ``identity`` as it is now, or ``None`` if it is gone, another window, or does not count any more."""
        facts = self._windows.facts(identity.window)
        if facts is None or facts.identity != identity:
            return None
        return facts if self._counts(facts, *self._windows.own_consoles()) else None

    def is_here(self, identity: Identity) -> bool:
        """Whether the window is on the virtual desktop that the user sees; unknown counts as yes."""
        return self._windows.is_here(identity.window) is not False

    def description(self, program: Path) -> str:
        """Return the name that a program file gives itself, or an empty text."""
        return self._windows.description(program)

    @staticmethod
    def app_of(identity: Identity, places: dict[str, Path | None]) -> str:
        """Return which approved application shows the window (``places`` from ``approved_places``), or an empty text."""
        for app, program in base.PROGRAMS.items():
            if program.store:
                if identity.store.casefold() == program.store.casefold():
                    return app
            elif (path := places.get(app)) is not None and base._belongs(identity.program, path, program.helpers):
                return app
        return ""

    def approved_places(self) -> dict[str, Path | None]:
        """Return where the approved applications are installed."""
        programs = base.Programs(self._windows)
        return {app: programs._find(program)[1] for app, program in base.PROGRAMS.items() if not program.store}

    # -- acting --------------------------------------------------------------------------------------------

    def minimise(self, identity: Identity, stopped: Callable[[], bool]) -> Did:
        """Minimise the window."""
        return self._change(identity, stopped, "minimise", lambda now: now.minimised, lambda now: now.can_minimise)

    def maximise(self, identity: Identity, stopped: Callable[[], bool]) -> Did:
        """Maximise the window, on the monitor where it is."""
        return self._change(identity, stopped, "maximise", lambda now: now.maximised and not now.minimised,
                            lambda now: now.can_maximise)

    def restore(self, identity: Identity, stopped: Callable[[], bool]) -> Did:
        """Bring a minimised window back, or a maximised one to its earlier size. Windows remembers the place."""
        before = self.again(identity)
        if before is not None and before.minimised:
            return self._change(identity, stopped, "restore", lambda now: not now.minimised, lambda now: True)
        return self._change(identity, stopped, "restore", lambda now: not now.maximised, lambda now: True)

    def switch(self, identity: Identity, stopped: Callable[[], bool]) -> Did:
        """Bring the window to the front, in the way of M5-A."""
        problem, _ = self._look(identity)
        if problem is not None:
            return problem
        if self._windows.in_front() == identity.window:
            return Did.ALREADY
        for ask in (self._windows.bring, self._windows.show_again):
            if stopped():
                return Did.STOPPED
            if self._look(identity)[0] is not None:  # it may have closed since the first try
                return Did.GONE
            ask(identity.window)
            if self._until(lambda: self._windows.in_front() == identity.window, FRONT_SECONDS, stopped):
                return Did.DONE
        return Did.STOPPED_LATER if stopped() else Did.UNCHANGED

    def close(self, identity: Identity, title: str, stopped: Callable[[], bool]) -> Did:
        """Ask the window to close, as its X button does. The application may ask the user first; nothing is forced.

        ``title``: what the user saw. If the window shows something else now, it is not closed.
        """
        problem, now = self._look(identity)
        if problem is not None or now is None:
            return problem or Did.GONE
        if now.title != title:
            return Did.GONE
        if not now.enabled:
            return Did.ASKS
        if stopped():
            return Did.STOPPED
        before = set(self._windows.windows())
        if (refused := self._ask(identity, "close")) is not None:
            return refused

        def closed() -> bool:
            facts = self._windows.facts(identity.window)
            return facts is None or facts.identity != identity
        if self._until(closed, CLOSE_SECONDS, stopped):
            return Did.DONE
        if stopped():
            return Did.STOPPED_LATER
        after = self._windows.facts(identity.window)
        new = [window for window in self._windows.windows() if window not in before]
        asks = after is not None and not after.enabled or any(
            (facts := self._windows.facts(window)) is not None and facts.identity.process == identity.process
            for window in new)
        return Did.ASKS if asks else Did.STILL_OPEN

    # -- the parts -------------------------------------------------------------------------------------------

    def _change(self, identity: Identity, stopped: Callable[[], bool], what: str, is_so: Callable[[Facts], bool],
                can: Callable[[Facts], bool]) -> Did:
        problem, now = self._look(identity)
        if problem is not None or now is None:
            return problem or Did.GONE
        if is_so(now):
            return Did.ALREADY
        if not can(now):
            return Did.UNSUPPORTED
        if stopped():
            return Did.STOPPED
        if (refused := self._ask(identity, what)) is not None:
            return refused

        def changed() -> bool:
            facts = self.again(identity)
            return facts is not None and is_so(facts)
        if self._until(changed, CHANGE_SECONDS, stopped):
            return Did.DONE
        if stopped():
            return Did.STOPPED_LATER
        return Did.GONE if self.again(identity) is None else Did.UNCHANGED

    def _look(self, identity: Identity) -> tuple[Did | None, Facts | None]:
        """Compare the window with ``identity`` and return why nothing may be done, if so. Directly before every action."""
        raw = self._windows.facts(identity.window)
        if raw is None or raw.identity != identity:
            return Did.GONE, None
        if not self._counts(raw, *self._windows.own_consoles()):
            return Did.PROTECTED, None
        if not self.is_here(identity):
            return Did.ELSEWHERE, None
        if self._windows.has_higher_rights(identity.process):
            return Did.DENIED, None
        if self._windows.hangs(identity.window):
            return Did.HANGS, None
        return None, raw

    def _ask(self, identity: Identity, what: str) -> Did | None:
        """Hand one request to Windows; return why it was not taken, or ``None``."""
        code = self._windows.ask(identity.window, what)
        if code == 0:
            return None
        return Did.DENIED if code == 5 else Did.UNCHANGED

    def _until(self, is_so: Callable[[], bool], seconds: float, stopped: Callable[[], bool]) -> bool:
        end = self._clock() + seconds
        while not is_so():
            if stopped() or self._clock() >= end:
                return False
            self._sleep(POLL_SECONDS)
        return True

    @staticmethod
    def _counts(facts: Facts, own_consoles: frozenset[int], certain: bool) -> bool:
        """Whether a user would call this an open window, and KYRON may touch it."""
        kind, program = facts.identity.kind.lower(), facts.identity.program.name.lower()
        if facts.identity.window in own_consoles or (not certain and kind in _TERMINALS):
            return False  # KYRON's own console, or perhaps it
        if kind in _SURFACES or program in _PROTECTED or not facts.title.strip():
            return False
        if program == "explorer.exe" and kind not in _FOLDER_WINDOWS:
            return False
        if facts.cloaked:  # Windows keeps the windows of sleeping Store applications, but hides them
            return False
        if facts.tool or (facts.owned and not facts.in_taskbar):
            return False
        if kind == "#32770" and not facts.can_minimise:  # a message box
            return False
        return facts.minimised or (facts.size[0] >= SMALLEST[0] and facts.size[1] >= SMALLEST[1])


# -- Windows itself ------------------------------------------------------------------------------------


class WindowsDesk(base.WindowsApi):
    """The functions of Windows for windows. Everything that changes one is locked in automated tests."""

    def __init__(self) -> None:
        self._descriptions: dict[Path, str] = {}

    def windows(self) -> list[int]:
        """As ``WindowsApi``; the private desktop of the user is never read by automated tests."""
        return [] if os.environ.get(base.TEST_LOCK) else super().windows()

    def in_front(self) -> int:
        return 0 if os.environ.get(base.TEST_LOCK) else super().in_front()

    def facts(self, window: int) -> Facts | None:
        """Return what ``window`` is now, or ``None`` if it is not visible or cannot be established completely."""
        if not _user32.IsWindow(window) or not _user32.IsWindowVisible(window):
            return None
        number = wintypes.DWORD()
        _user32.GetWindowThreadProcessId(window, ctypes.byref(number))
        began, program, kind = _began(number.value), self._path_of(number.value), self.class_of(window)
        if not number.value or began is None or program is None or not kind:
            return None
        title = ctypes.create_unicode_buffer(512)
        _user32.GetWindowTextW(window, title, len(title))
        style, more = _user32.GetWindowLongPtrW(window, -16), _user32.GetWindowLongPtrW(window, -20)
        place = wintypes.RECT()
        _user32.GetWindowRect(window, ctypes.byref(place))
        return Facts(
            Identity(window, number.value, began, program, kind, self.identity_of(window)), title.value,
            minimised=bool(_user32.IsIconic(window)), maximised=bool(_user32.IsZoomed(window)),
            can_minimise=bool(style & 0x20000), can_maximise=bool(style & 0x10000),
            enabled=bool(_user32.IsWindowEnabled(window)), owned=bool(_user32.GetWindow(window, 4)),
            tool=bool(more & 0x80), in_taskbar=bool(more & 0x40000),
            size=(place.right - place.left, place.bottom - place.top),
            cloaked=self.is_cloaked(window) and self.is_here(window) is not False)

    def is_here(self, window: int) -> bool | None:
        """Whether ``window`` is on the present virtual desktop, or ``None`` if Windows does not tell."""
        with base._com():
            try:
                manager = base._create("{AA509086-5CA9-4C25-8F95-589D3C07B48A}",
                                       "{A5CD92FF-29BE-454C-8D04-D82879FB3F1B}", 1)
            except OSError:
                return None
            try:
                here = wintypes.BOOL()
                base._call(manager, 3, (wintypes.HWND, ctypes.c_void_p), window, ctypes.byref(here))
                return bool(here.value)
            except OSError:
                return None
            finally:
                base._release(manager)

    def has_higher_rights(self, process: int) -> bool:
        """Whether ``process`` surely has higher rights than KYRON; Windows then refuses every request."""
        other, mine = _level(process), _level(os.getpid())
        return other is not None and mine is not None and other > mine

    def hangs(self, window: int) -> bool:
        """Whether the program does not answer Windows any more."""
        return bool(_user32.IsHungAppWindow(window))

    def own_consoles(self) -> tuple[frozenset[int], bool]:
        """Return KYRON's own console windows, and whether that is certain.

        In Windows Terminal the console has only a hidden window; the visible one belongs to it, or to a program from
        which KYRON was started. If neither is found, no terminal window is certain.
        """
        console = _kernel32.GetConsoleWindow()
        if not console:
            return frozenset(), True  # KYRON runs without a console
        found = {console, _user32.GetAncestor(console, 3) or console}  # GA_ROOTOWNER
        above = _ancestors(os.getpid())
        for window in super().windows():
            number = wintypes.DWORD()
            _user32.GetWindowThreadProcessId(window, ctypes.byref(number))
            if number.value in above and self.class_of(window).lower() in _TERMINALS:
                found.add(window)
        return frozenset(found), any(_user32.IsWindowVisible(window) for window in found)

    def description(self, program: Path) -> str:
        """Return the name in the program file, read once."""
        if program not in self._descriptions:
            self._descriptions[program] = _description(str(program))
        return self._descriptions[program]

    def ask(self, window: int, what: str) -> int:
        """Ask for one of the four changes and return Windows' error, or 0. It does not wait for the program."""
        base._refuse_in_tests()
        ctypes.set_last_error(0)
        if what == "close":
            taken = _user32.PostMessageW(window, 0x10, 0, 0)  # WM_CLOSE
        else:
            taken = _user32.ShowWindowAsync(window, {"minimise": 6, "maximise": 3, "restore": 9}[what])
        return 0 if taken else (ctypes.get_last_error() or -1)


_kernel32, _user32, _advapi32 = base._kernel32, base._user32, ctypes.WinDLL("advapi32", use_last_error=True)
_version, _POINTER = ctypes.WinDLL("version"), ctypes.c_void_p
for _library, _name, _arguments, _result in (
        (_kernel32, "GetConsoleWindow", (), wintypes.HWND),
        (_kernel32, "GetProcessTimes", (wintypes.HANDLE, _POINTER, _POINTER, _POINTER, _POINTER), wintypes.BOOL),
        (_user32, "IsWindow", (wintypes.HWND,), wintypes.BOOL),
        (_user32, "IsZoomed", (wintypes.HWND,), wintypes.BOOL),
        (_user32, "IsWindowEnabled", (wintypes.HWND,), wintypes.BOOL),
        (_user32, "IsHungAppWindow", (wintypes.HWND,), wintypes.BOOL),
        (_user32, "GetAncestor", (wintypes.HWND, wintypes.UINT), wintypes.HWND),
        (_user32, "GetWindowRect", (wintypes.HWND, _POINTER), wintypes.BOOL),
        (_user32, "GetWindowTextW", (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int), ctypes.c_int),
        (_user32, "PostMessageW", (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM), wintypes.BOOL),
        (_advapi32, "OpenProcessToken", (wintypes.HANDLE, wintypes.DWORD, _POINTER), wintypes.BOOL),
        (_advapi32, "GetTokenInformation", (wintypes.HANDLE, ctypes.c_int, _POINTER, wintypes.DWORD, _POINTER),
         wintypes.BOOL),
        (_advapi32, "GetSidSubAuthorityCount", (_POINTER,), ctypes.POINTER(ctypes.c_ubyte)),
        (_advapi32, "GetSidSubAuthority", (_POINTER, wintypes.DWORD), ctypes.POINTER(wintypes.DWORD)),
        (_version, "GetFileVersionInfoSizeW", (wintypes.LPCWSTR, _POINTER), wintypes.DWORD),
        (_version, "GetFileVersionInfoW", (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, _POINTER), wintypes.BOOL),
        (_version, "VerQueryValueW", (_POINTER, wintypes.LPCWSTR, _POINTER, _POINTER), wintypes.BOOL)):
    _function = getattr(_library, _name)
    _function.argtypes, _function.restype = _arguments, _result


def _began(number: int) -> int | None:
    """Return the moment in which the program ``number`` began."""
    with base._opened(number) as process:
        times = [wintypes.FILETIME() for _ in range(4)]
        if not process or not _kernel32.GetProcessTimes(process, *(ctypes.byref(one) for one in times)):
            return None
        return times[0].dwHighDateTime << 32 | times[0].dwLowDateTime


def _level(number: int) -> int | None:
    """Return how high the rights of the program ``number`` are, or ``None`` if Windows does not tell."""
    with base._opened(number) as process:
        token = wintypes.HANDLE()
        if not process or not _advapi32.OpenProcessToken(process, 0x8, ctypes.byref(token)):  # TOKEN_QUERY
            return None
        try:
            buffer, size = ctypes.create_string_buffer(256), wintypes.DWORD()
            if not _advapi32.GetTokenInformation(token, 25, buffer, len(buffer), ctypes.byref(size)):  # its integrity level
                return None
            account = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_void_p))[0]
            last = _advapi32.GetSidSubAuthorityCount(account)[0] - 1
            return _advapi32.GetSidSubAuthority(account, last)[0]
        finally:
            _kernel32.CloseHandle(token)


def _ancestors(number: int) -> set[int]:
    """Return the programs from which ``number`` was started. A number that Windows used again is left out."""
    parents = {one: parent for one, parent, _ in base.running_programs()}
    found: set[int] = set()
    while (parent := parents.get(number)) and parent not in found:
        begun, before = _began(number), _began(parent)
        if begun is None or before is None or before > begun:
            break
        found.add(parent)
        number = parent
    return found


def _description(program: str) -> str:
    size = _version.GetFileVersionInfoSizeW(program, None)
    data = ctypes.create_string_buffer(size) if size else None
    if data is None or not _version.GetFileVersionInfoW(program, 0, size, data):
        return ""
    value, length = ctypes.c_void_p(), wintypes.UINT()
    if not _version.VerQueryValueW(data, "\\VarFileInfo\\Translation", ctypes.byref(value), ctypes.byref(length)) or (
            length.value < 4):
        return ""
    language, page = ctypes.cast(value, ctypes.POINTER(wintypes.WORD))[0:2]
    name = f"\\StringFileInfo\\{language:04x}{page:04x}\\FileDescription"
    if not _version.VerQueryValueW(data, name, ctypes.byref(value), ctypes.byref(length)) or not length.value:
        return ""
    return ctypes.wstring_at(value, length.value).split("\0")[0].strip()
