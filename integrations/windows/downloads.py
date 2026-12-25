"""What only Windows can tell or do about a downloaded file (Web M5-E1).

* Whether another program still writes to it.
* What Windows Defender finds in it. Defender's own scan tool is started with fixed arguments and without any action of
  its own: it only looks. Only a clear "nothing found" counts as clean; an error, a missing tool or a timeout does not.
* The mark "from the internet". Download programs do not always set it, and without it Windows does not warn before a
  downloaded program is started. It is only ever added, never changed or removed.

These functions of Windows are called directly, which the guard for the original KYRON cannot see, so every path is
checked with ``refuse_original()``. Automated tests lock the scan tool. Nothing here logs a name.
"""

from __future__ import annotations

import ctypes
import subprocess
import time
from collections.abc import Callable
from ctypes import wintypes
from enum import Enum
from pathlib import Path

from integrations.windows import programs as base
from shared.configuration.original_guard import refuse_original

SCAN_SECONDS = 300.0  # for one file
POLL_SECONDS = 0.05
_TOOL = r"Windows Defender\MpCmdRun.exe"
_MARK = b"[ZoneTransfer]\r\nZoneId=3\r\n"
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
for _name, _arguments, _result in (
        ("CreateFileW", (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD,
                         wintypes.HANDLE), wintypes.HANDLE),
        ("WriteFile", (wintypes.HANDLE, ctypes.c_char_p, wintypes.DWORD, ctypes.c_void_p, ctypes.c_void_p), wintypes.BOOL),
        ("CloseHandle", (wintypes.HANDLE,), wintypes.BOOL)):
    _function = getattr(_kernel32, _name)
    _function.argtypes, _function.restype = _arguments, _result
_READ, _WRITE, _OPEN, _NEW = 0x80000000, 0x40000000, 3, 1
_SHARE_READ, _SHARE_DELETE = 1, 4
_IN_USE, _NOT_THERE, _THERE = (32, 33), (2, 3), (80, 183)


class Scan(Enum):
    """What Defender says."""

    NOTHING_FOUND = "nothing found"
    NOT_CLEAR = "not clear"  # a threat, or an error: Windows uses the same answer for both
    STOPPED = "stopped"  # by the user


class WindowsDownloads:
    """The functions of Windows."""

    def is_busy(self, path: str) -> bool:
        """Whether another program has the file open for writing.

        Raises:
            OSError: If the file cannot be opened for another reason.
        """
        handle, error = _open(path, _READ, _SHARE_READ | _SHARE_DELETE, _OPEN)  # not shared for writing
        if handle is None:
            if error in _IN_USE:
                return True
            raise ctypes.WinError(error)
        _kernel32.CloseHandle(handle)
        return False

    def scan(self, path: str, stopped: Callable[[], bool]) -> Scan:
        """Let Defender look at one file."""
        base._refuse_in_tests()
        refuse_original(path)
        root = base.WindowsApi().folder(base.Folder.PROGRAMS)
        tool = root / _TOOL if root is not None else None
        if tool is None or base._judge(tool) is not base.Presence.INSTALLED:
            return Scan.NOT_CLEAR
        try:
            process = subprocess.Popen([str(tool), "-Scan", "-ScanType", "3", "-File", path, "-DisableRemediation"],
                                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                       cwd=str(tool.parent), creationflags=subprocess.CREATE_NO_WINDOW, shell=False)
        except OSError:
            return Scan.NOT_CLEAR
        end = time.monotonic() + SCAN_SECONDS
        while process.poll() is None:
            if stopped() or time.monotonic() >= end:
                process.kill()  # the scan tool that was started here, and nothing else
                process.wait()
                return Scan.STOPPED if stopped() else Scan.NOT_CLEAR
            time.sleep(POLL_SECONDS)
        return Scan.NOTHING_FOUND if process.returncode == 0 else Scan.NOT_CLEAR

    def add_mark(self, path: str) -> bool:
        """Mark the file as one from the internet if it has no mark yet; return whether it has one now."""
        refuse_original(path)
        handle, error = _open(path + ":Zone.Identifier", _WRITE, 0, _NEW)  # never replaces one
        if handle is None:
            return error in _THERE
        written = wintypes.DWORD()
        try:
            return bool(_kernel32.WriteFile(handle, _MARK, len(_MARK), ctypes.byref(written), None)) and (
                written.value == len(_MARK))
        finally:
            _kernel32.CloseHandle(handle)

    def has_mark(self, path: str) -> bool:
        """Whether the file has a mark of its origin."""
        handle, _ = _open(path + ":Zone.Identifier", _READ, _SHARE_READ, _OPEN)
        if handle is None:
            return False
        _kernel32.CloseHandle(handle)
        return True


def _open(path: str, access: int, share: int, how: int) -> tuple[int | None, int]:
    handle = _kernel32.CreateFileW("\\\\?\\" + str(Path(path)), access, share, None, how, 0, None)
    if handle in (None, wintypes.HANDLE(-1).value):
        return None, ctypes.get_last_error()
    return handle, 0
