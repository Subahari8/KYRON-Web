"""Type a text into a new tab of Notepad, and scroll Notepad (Web M5-B2). Nothing else.

* **No simulated keys.** Every tab of Notepad has a field of its own, and Windows' UI Automation puts the text directly
  into that one. It cannot land in another tab or program, whatever the user does meanwhile.
* **Only a new and empty field.** To put a text replaces everything in the field, so an existing note is never used: there
  must be exactly one tab more than before, and the field that is shown must be new, empty, writable and no password.
* **Proof.** The text is read back and compared; scrolling is proven by the first line that is shown.
* Nothing is saved, closed or deleted. What does not look as expected is not used, and nothing is tried twice.
* Automated tests lock everything that changes something, and never read the real desktop.

Texts are private. The present text of a field is read only if EREN made the tab, and nothing here logs a text or a title.
"""

from __future__ import annotations

import ctypes
import os
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from ctypes import wintypes
from dataclasses import dataclass
from enum import Enum

from integrations.windows import programs as base
from integrations.windows.desk import Desk, Identity

TAB_SECONDS = 4.0  # until the new tab must be there
READ_SECONDS = 1.0
SCROLL_SECONDS = 1.0
POLL_SECONDS = 0.05
_APP = "notepad"


@dataclass(frozen=True)
class Look:
    """What a window of Notepad shows now."""

    tabs: int
    fields: frozenset[int]  # the field of every tab that has been shown
    shown: int  # the one that is shown now, or 0


class Did(Enum):
    """What was seen; nothing more is claimed."""

    DONE = "done"
    NO_NOTEPAD = "no notepad"  # it is not open, or did not open
    UNCLEAR = "unclear"  # no tab that is surely new and empty, so nothing was typed
    DIFFERENT = "different"  # typed, but something else was read back
    UNCHANGED = "unchanged"  # it did not scroll
    STOPPED = "stopped"  # before anything was done
    STOPPED_LATER = "stopped later"  # with a new empty tab, but before the text


class Notepad:
    """Types and scrolls. Used on the mission worker only."""

    def __init__(self, windows: WindowsNotepad | None = None, desk: Desk | None = None,
                 programs: base.Programs | None = None, *, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        """Nothing is read yet. A test hands over stand-ins."""
        self._windows = windows if windows is not None else WindowsNotepad()
        self._desk = desk if desk is not None else Desk()
        self._programs = programs if programs is not None else base.Programs()
        self._clock, self._sleep = clock, sleep

    def close(self) -> None:
        """KYRON stops: do not wait for Notepad to open."""
        self._programs.close()

    def type(self, text: str, stop: threading.Event, stopped: Callable[[], bool]) -> Did:
        """Put ``text`` into a new tab of the Notepad window used last; open Notepad if there is none."""
        if stopped():
            return Did.STOPPED
        window = self._last()
        if window is None:
            self._programs.start(_APP, stop=stop)
            if stopped():
                return Did.STOPPED
            window = self._last()
            if window is None:
                return Did.NO_NOTEPAD
        try:
            field = self._new_field(window, stopped)
            if not field:
                return Did.STOPPED_LATER if stopped() else Did.UNCLEAR
            if self._desk.again(window) is None or self._windows.shown_by(field) != window.window or (
                    not self._windows.is_free(field)):
                return Did.UNCLEAR
        except OSError:
            return Did.UNCLEAR
        if stopped():
            return Did.STOPPED_LATER
        try:
            self._windows.put(field, text)
            same = self._until(lambda: _lines(self._windows.read(field)) == _lines(text), READ_SECONDS, lambda: False)
        except OSError:
            return Did.DIFFERENT
        return Did.DONE if same else Did.DIFFERENT

    def scroll(self, down: bool, stopped: Callable[[], bool]) -> Did:
        """Scroll the tab that Notepad shows by one page."""
        if stopped():
            return Did.STOPPED
        window = self._last()
        if window is None:
            return Did.NO_NOTEPAD
        try:
            look = self._windows.look(window.window)
            if look is None or not look.shown:
                return Did.UNCLEAR
            before = self._windows.first_line(look.shown)
            self._windows.scroll(look.shown, down)
            moved = self._until(lambda: (self._windows.first_line(look.shown) - before) * (1 if down else -1) > 0,
                                SCROLL_SECONDS, stopped)
        except OSError:
            return Did.UNCLEAR
        return Did.DONE if moved else Did.UNCHANGED

    # -- the parts --------------------------------------------------------------------------------------------

    def _last(self) -> Identity | None:
        """Return the window of Notepad that was used last, recognised by its Store identity."""
        store = base.PROGRAMS[_APP].store.casefold()
        return next((facts.identity for facts in self._desk.open() if facts.identity.store.casefold() == store), None)

    def _new_field(self, window: Identity, stopped: Callable[[], bool]) -> int:
        """Open a new tab and return its field, or 0 if it is not certain or the user stopped it."""
        before = self._windows.look(window.window)
        if before is None or before.tabs < 1 or stopped():
            return 0
        self._windows.new_tab(window.window)
        found = 0

        def there() -> bool:
            nonlocal found
            now = self._windows.look(window.window)
            if now is not None and now.tabs == before.tabs + 1 and now.shown and now.shown not in before.fields:
                found = now.shown
            return bool(found)
        self._until(there, TAB_SECONDS, stopped)
        return found

    def _until(self, is_so: Callable[[], bool], seconds: float, stopped: Callable[[], bool]) -> bool:
        end = self._clock() + seconds
        while not is_so():
            if stopped() or self._clock() >= end:
                return False
            self._sleep(POLL_SECONDS)
        return True


def _lines(text: str) -> str:
    """Notepad may keep another kind of line end; the words must be the same."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


# -- Windows itself ------------------------------------------------------------------------------------

_FIELD_CLASS, _ADD_BUTTON = "RichEditD2DPT", "AddButton"
_BUTTON, _TAB = 50000, 50019  # kinds of controls in UI Automation
_INVOKE, _VALUE = 10000, 10002  # what a control can do
_oleaut32, _user32 = ctypes.WinDLL("oleaut32"), base._user32
_POINTER = ctypes.c_void_p
_CHILD = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
for _library, _name, _arguments, _result in (
        (_oleaut32, "SysAllocStringLen", (wintypes.LPCWSTR, wintypes.UINT), _POINTER),
        (_oleaut32, "SysStringLen", (_POINTER,), wintypes.UINT),
        (_oleaut32, "SysFreeString", (_POINTER,), None),
        (_user32, "EnumChildWindows", (wintypes.HWND, _CHILD, wintypes.LPARAM), wintypes.BOOL),
        (_user32, "GetAncestor", (wintypes.HWND, wintypes.UINT), wintypes.HWND),
        (_user32, "IsHungAppWindow", (wintypes.HWND,), wintypes.BOOL),
        (_user32, "SendMessageTimeoutW", (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM, wintypes.UINT,
                                          wintypes.UINT, _POINTER), wintypes.LPARAM)):
    _function = getattr(_library, _name)
    _function.argtypes, _function.restype = _arguments, _result


class WindowsNotepad:
    """The functions of Windows. Those that change something are locked in automated tests."""

    def look(self, window: int) -> Look | None:
        """Return the number of tabs and the fields, or ``None`` if Notepad does not answer."""
        if os.environ.get(base.TEST_LOCK) or _user32.IsHungAppWindow(window):
            return None
        fields = _fields(window)
        shown = [field for field in fields if _user32.IsWindowVisible(field)]
        with _controls(window) as controls:
            tabs = sum(1 for control in controls if _number(control, 21) == _TAB)
        return Look(tabs, frozenset(fields), shown[0] if len(shown) == 1 else 0)

    def new_tab(self, window: int) -> None:
        """Use Notepad's own button for a new tab.

        Raises:
            OSError: If there is not exactly one such button.
        """
        base._refuse_in_tests()
        with _controls(window) as controls:
            buttons = [control for control in controls if _number(control, 21) == _BUTTON
                       and _string(control, 29) == _ADD_BUTTON]
            if len(buttons) != 1:
                raise OSError("there is no certain button for a new tab")
            with _pattern(buttons[0], _INVOKE) as button:
                base._call(button, 3, ())

    def shown_by(self, field: int) -> int:
        """Return the main window in which ``field`` is."""
        return _user32.GetAncestor(field, 2) or 0  # GA_ROOT

    def is_free(self, field: int) -> bool:
        """Whether ``field`` is empty, can be written, and is no password field."""
        with _automation() as automation, _element(automation, field) as element, _pattern(element, _VALUE) as value:
            return (_string(element, 30) == _FIELD_CLASS and bool(_number(element, 28)) and not _number(element, 35)
                    and not _number(value, 5) and _string(value, 4) == "")

    def put(self, field: int, text: str) -> None:
        """Replace everything in ``field`` by ``text``."""
        base._refuse_in_tests()
        content = _oleaut32.SysAllocStringLen(text, len(text.encode("utf-16-le")) // 2)
        try:
            with _automation() as automation, _element(automation, field) as element, _pattern(element, _VALUE) as value:
                base._call(value, 3, (_POINTER,), content)
        finally:
            _oleaut32.SysFreeString(content)

    def read(self, field: int) -> str:
        """Return the text of ``field``; only for a tab that EREN made."""
        with _automation() as automation, _element(automation, field) as element, _pattern(element, _VALUE) as value:
            return _string(value, 4)

    def first_line(self, field: int) -> int:
        """Return the number of the first line that is shown."""
        return _send(field, 0xCE, 0)  # EM_GETFIRSTVISIBLELINE

    def scroll(self, field: int, down: bool) -> None:
        """Scroll by one page, as a click beside the scroll bar does."""
        base._refuse_in_tests()
        _send(field, 0x115, 3 if down else 2)  # WM_VSCROLL with SB_PAGEDOWN or SB_PAGEUP


def _send(window: int, message: int, value: int) -> int:
    answer = ctypes.c_size_t()
    if not _user32.SendMessageTimeoutW(window, message, value, 0, 2, 1000, ctypes.byref(answer)):  # SMTO_ABORTIFHUNG
        raise OSError("the window does not answer")
    return answer.value


def _fields(window: int) -> list[int]:
    found: list[int] = []

    def look(child: int, _more: int) -> bool:
        name = ctypes.create_unicode_buffer(64)
        _user32.GetClassNameW(child, name, len(name))
        if name.value == _FIELD_CLASS:
            found.append(child)
        return True
    _user32.EnumChildWindows(window, _CHILD(look), 0)
    return found


@contextmanager
def _automation() -> Iterator[ctypes.c_void_p]:
    with base._com():
        automation = base._create("{ff48dba4-60ef-4201-aa87-54103eef594e}", "{30cbe57d-d9d0-452a-ab13-7ac5ac4825ee}", 1)
        try:
            yield automation
        finally:
            base._release(automation)


@contextmanager
def _got(thing: ctypes.c_void_p, number: int, kinds: tuple[type, ...] = (), *arguments: object) -> Iterator[ctypes.c_void_p]:
    """Get an object from function ``number`` of another one, and give it back afterwards."""
    result = ctypes.c_void_p()
    base._call(thing, number, (*kinds, _POINTER), *arguments, ctypes.byref(result))
    if not result:
        raise OSError("Windows gave nothing")
    try:
        yield result
    finally:
        base._release(result)


def _element(automation: ctypes.c_void_p, window: int):  # noqa: ANN202 - a context manager
    return _got(automation, 6, (wintypes.HWND,), window)  # ElementFromHandle


def _pattern(element: ctypes.c_void_p, kind: int):  # noqa: ANN202 - a context manager
    return _got(element, 16, (ctypes.c_int,), kind)  # GetCurrentPattern


@contextmanager
def _controls(window: int) -> Iterator[list[ctypes.c_void_p]]:
    """All controls in ``window``."""
    with _automation() as automation, _element(automation, window) as element, _got(automation, 21) as everything, _got(
            element, 6, (ctypes.c_int, _POINTER), 4, everything) as found:  # CreateTrueCondition, FindAll in descendants
        controls: list[ctypes.c_void_p] = []
        try:
            for place in range(_number(found, 3)):
                one = ctypes.c_void_p()
                base._call(found, 4, (ctypes.c_int, _POINTER), place, ctypes.byref(one))
                if one:
                    controls.append(one)
            yield controls
        finally:
            for one in controls:
                base._release(one)


def _number(thing: ctypes.c_void_p, number: int) -> int:
    result = ctypes.c_int()
    base._call(thing, number, (_POINTER,), ctypes.byref(result))
    return result.value


def _string(thing: ctypes.c_void_p, number: int) -> str:
    result = ctypes.c_void_p()
    base._call(thing, number, (_POINTER,), ctypes.byref(result))
    if not result:
        return ""
    try:
        return ctypes.wstring_at(result, _oleaut32.SysStringLen(result))
    finally:
        _oleaut32.SysFreeString(result)
