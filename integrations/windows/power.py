"""Ask Windows for a normal shutdown or for sleep, and hear when Windows ends (Web M5-B5).

* **Never forced.** Windows asks every program to end, as after a click in the Start menu. One with unsaved work can
  hold it up, and the user decides.
* There is no restart, no hibernation and no log-off here.
* ``EndSignal`` is a window that nobody sees. Windows tells it that the session ends, whoever wanted that, and gives a
  program about five seconds. Without it a console program such as KYRON Web is just ended. It also hears when the user
  closes the console window with its X button, for which the same is true (M5-B6).
* Automated tests lock the two requests. The signal only listens, so it is not locked.

Whether the user has agreed is decided in ``eren.engines.power``.
"""

from __future__ import annotations

import ctypes
import itertools
import logging
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from ctypes import wintypes

from integrations.windows import programs as base

_LOGGER = logging.getLogger(__name__)

SIGNAL_NAME = "windows-end-signal"
_START_SECONDS = 5.0
_POINTER = ctypes.c_void_p
_PROCEDURE = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
_WM_CLOSE, _WM_DESTROY, _WM_ENDSESSION = 0x10, 0x2, 0x16
_CONSOLE = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.DWORD)
_CONSOLE_CLOSED = 2  # CTRL_CLOSE_EVENT


class _WindowClass(ctypes.Structure):
    _fields_ = [("style", wintypes.UINT), ("procedure", _PROCEDURE), ("class_extra", ctypes.c_int),
                ("window_extra", ctypes.c_int), ("instance", wintypes.HINSTANCE), ("icon", wintypes.HANDLE),
                ("cursor", wintypes.HANDLE), ("background", wintypes.HANDLE), ("menu", wintypes.LPCWSTR),
                ("name", wintypes.LPCWSTR)]


class _Privilege(ctypes.Structure):
    _fields_ = [("count", wintypes.DWORD), ("low", wintypes.DWORD), ("high", wintypes.LONG), ("attributes", wintypes.DWORD)]


_user32, _kernel32 = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
_advapi32, _powrprof = ctypes.WinDLL("advapi32", use_last_error=True), ctypes.WinDLL("powrprof", use_last_error=True)
for _library, _name, _arguments, _result in (
        (_user32, "ExitWindowsEx", (wintypes.UINT, wintypes.DWORD), wintypes.BOOL),
        (_powrprof, "SetSuspendState", (wintypes.BOOLEAN, wintypes.BOOLEAN, wintypes.BOOLEAN), wintypes.BOOLEAN),
        (_kernel32, "GetCurrentProcess", (), wintypes.HANDLE),
        (_kernel32, "CloseHandle", (wintypes.HANDLE,), wintypes.BOOL),
        (_kernel32, "SetConsoleCtrlHandler", (_CONSOLE, wintypes.BOOL), wintypes.BOOL),
        (_kernel32, "GetModuleHandleW", (wintypes.LPCWSTR,), wintypes.HMODULE),
        (_advapi32, "OpenProcessToken", (wintypes.HANDLE, wintypes.DWORD, _POINTER), wintypes.BOOL),
        (_advapi32, "LookupPrivilegeValueW", (wintypes.LPCWSTR, wintypes.LPCWSTR, _POINTER), wintypes.BOOL),
        (_advapi32, "AdjustTokenPrivileges", (wintypes.HANDLE, wintypes.BOOL, _POINTER, wintypes.DWORD, _POINTER, _POINTER),
         wintypes.BOOL),
        (_user32, "RegisterClassW", (_POINTER,), wintypes.ATOM),
        (_user32, "UnregisterClassW", (wintypes.LPCWSTR, wintypes.HINSTANCE), wintypes.BOOL),
        (_user32, "CreateWindowExW", (wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int,
                                      ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND, wintypes.HMENU,
                                      wintypes.HINSTANCE, _POINTER), wintypes.HWND),
        (_user32, "DefWindowProcW", (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM), ctypes.c_ssize_t),
        (_user32, "DestroyWindow", (wintypes.HWND,), wintypes.BOOL),
        (_user32, "PostQuitMessage", (ctypes.c_int,), None),
        (_user32, "PostMessageW", (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM), wintypes.BOOL),
        (_user32, "GetMessageW", (_POINTER, wintypes.HWND, wintypes.UINT, wintypes.UINT), ctypes.c_int),
        (_user32, "DispatchMessageW", (_POINTER,), ctypes.c_ssize_t)):
    _function = getattr(_library, _name)
    _function.argtypes, _function.restype = _arguments, _result


class WindowsPower:
    """The two requests to Windows, locked in automated tests."""

    def shut_down(self) -> bool:
        """Ask for what "Shut down" in the Start menu does; return whether Windows has begun."""
        base._refuse_in_tests()
        with _right_to_shut_down():  # EWX_SHUTDOWN, EWX_POWEROFF, EWX_HYBRID_SHUTDOWN (Fast Startup); planned
            return bool(_user32.ExitWindowsEx(0x1 | 0x8 | 0x00400000, 0x80000000))

    def sleep(self) -> bool:
        """Ask for sleep, not for hibernation; return whether Windows took it, perhaps only after waking up."""
        base._refuse_in_tests()
        with _right_to_shut_down():
            return bool(_powrprof.SetSuspendState(False, False, False))


@contextmanager
def _right_to_shut_down() -> Iterator[None]:
    """Every user has this right, but a program must switch it on for itself. It is switched off again afterwards."""
    token = wintypes.HANDLE()
    if not _advapi32.OpenProcessToken(_kernel32.GetCurrentProcess(), 0x28, ctypes.byref(token)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        right = _Privilege(1, 0, 0, 2)  # SE_PRIVILEGE_ENABLED
        if not _advapi32.LookupPrivilegeValueW(None, "SeShutdownPrivilege", ctypes.byref(right, _Privilege.low.offset)):
            raise ctypes.WinError(ctypes.get_last_error())
        ctypes.set_last_error(0)
        _advapi32.AdjustTokenPrivileges(token, False, ctypes.byref(right), 0, None, None)
        if ctypes.get_last_error():
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            yield
        finally:
            right.attributes = 0
            _advapi32.AdjustTokenPrivileges(token, False, ctypes.byref(right), 0, None, None)
    finally:
        _kernel32.CloseHandle(token)


class EndSignal:
    """Tells once that the Windows session ends, or that the console window was closed."""

    _numbers = itertools.count(1)

    def __init__(self) -> None:
        """Nothing is listened to yet."""
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._window = 0
        self._told = False
        self._once = threading.Lock()
        self._ends: Callable[[], None] = lambda: None
        self._console = _CONSOLE(self._console_event)  # kept as long as Windows may call it

    def start(self, ends: Callable[[], None]) -> None:
        """Listen from now on. ``ends`` is called on a thread of its own; Windows waits a few seconds until it returns.

        Raises:
            OSError: If Windows does not give a window. Everything else works without the signal.
        """
        with self._lock:
            if self._thread is not None:
                return
            self._ends = ends
            ready: list[OSError | None] = []
            there = threading.Event()
            self._thread = threading.Thread(target=self._listen, args=(ready, there), name=SIGNAL_NAME, daemon=True)
            self._thread.start()
            there.wait(_START_SECONDS)
            if not ready or ready[0] is not None:
                self._thread = None
                raise ready[0] if ready and ready[0] is not None else OSError("the signal did not start")
            _kernel32.SetConsoleCtrlHandler(self._console, True)  # without a console there is nothing to hear

    def close(self) -> None:
        """Listen no longer. While the end is being told, it only leaves the thread alone: that waits for the caller."""
        with self._lock:
            thread, self._thread = self._thread, None
        if thread is None:
            return
        if not self._told:  # while a console event is told, Windows would let this call wait for the end of it
            _kernel32.SetConsoleCtrlHandler(self._console, False)
        _user32.PostMessageW(self._window, _WM_CLOSE, 0, 0)
        if not self._told and thread is not threading.current_thread():
            thread.join(1.0)

    def _console_event(self, event: int) -> bool:
        """Called by Windows on a new thread. It ends the program as soon as this returns; Ctrl+C is not for here."""
        if event != _CONSOLE_CLOSED:
            return False
        self._tell()
        return True

    def _tell(self) -> None:
        with self._once:
            if self._told:
                return
            self._told = True
        try:
            self._ends()
        except Exception as error:  # noqa: BLE001 - Windows goes on in any case
            _LOGGER.error("The end could not be told (%s).", type(error).__name__)

    def _listen(self, ready: list[OSError | None], there: threading.Event) -> None:
        instance, name = _kernel32.GetModuleHandleW(None), f"KYRON end signal {next(self._numbers)}"

        def answer(window: int, message: int, first: int, second: int) -> int:
            if message == _WM_ENDSESSION:
                if first:
                    self._tell()
                return 0
            if message == _WM_CLOSE:
                _user32.DestroyWindow(window)
                return 0
            if message == _WM_DESTROY:
                _user32.PostQuitMessage(0)
                return 0
            return _user32.DefWindowProcW(window, message, first, second)  # it never objects to the end
        procedure = _PROCEDURE(answer)
        kind = _WindowClass(procedure=procedure, instance=instance, name=name)
        made = _user32.RegisterClassW(ctypes.byref(kind))
        self._window = _user32.CreateWindowExW(0, name, "KYRON Web", 0, 0, 0, 0, 0, None, None, instance, None) or 0 if (
            made) else 0
        ready.append(None if self._window else ctypes.WinError(ctypes.get_last_error()))
        there.set()
        message = wintypes.MSG()
        while self._window and _user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            _user32.DispatchMessageW(ctypes.byref(message))
        _user32.UnregisterClassW(name, instance)
