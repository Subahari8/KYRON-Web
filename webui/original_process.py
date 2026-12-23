"""Notice a running original KYRON, without opening any of its files (M1 step 3).

Two signs are used, and either one is enough:

1. **A program from the original's folder.** The original runs with its own Python environment in
   ``C:\\Dev\\KYRON_UNIFIED\\.venv``. Windows reports the full location of a running program, so this
   works from the first moment of its start. A program's name alone is never used.
2. **KYRON Desktop's own channel.** A started KYRON opens a named pipe ``KYRON-`` plus 32 hexadecimal
   digits (``desktop/system/single_instance.py``). KYRON Web opens none.

Not noticed: an original started with another Python that has not opened its channel yet, an original
that another Windows user runs, and one started **after** the check. The original does not know about
KYRON Web and cannot be stopped from starting. Nothing here ends or changes a program.
"""

from __future__ import annotations

import ctypes
import os
import re
from ctypes import wintypes

from shared.configuration.original_guard import ORIGINAL_REPOSITORY, real_path

CHANNEL_NAME = re.compile(r"KYRON-[0-9a-f]{32}")
_MAX_PROGRAMS = 65536
_MAX_PATH = 32768
_LIMITED_INFORMATION = 0x1000  # PROCESS_QUERY_LIMITED_INFORMATION


def original_kyron_runs() -> bool:
    """Return whether the original KYRON is noticed.

    Raises:
        OSError: If Windows does not list the programs or channels, so that nobody can tell.
        PathIsolationError: If the original's folder cannot be resolved.
    """
    folders = tuple(os.path.normcase(f"{folder}\\") for folder in (ORIGINAL_REPOSITORY, real_path(ORIGINAL_REPOSITORY)))
    if any(os.path.normcase(program).startswith(folders) for program in running_programs()):
        return True
    return any(CHANNEL_NAME.fullmatch(name) for name in open_channels())


def open_channels() -> list[str]:
    """Return the names of the open named pipes; none is opened."""
    return os.listdir("\\\\.\\pipe")


def running_programs() -> list[str]:
    """Return the full location of every running program that Windows shows to this user.

    Raises:
        OSError: If the programs cannot be listed.
    """
    numbers, used = (wintypes.DWORD * _MAX_PROGRAMS)(), wintypes.DWORD()
    if not _kernel32.K32EnumProcesses(numbers, ctypes.sizeof(numbers), ctypes.byref(used)):
        raise ctypes.WinError(ctypes.get_last_error())
    programs = []
    for number in numbers[: used.value // ctypes.sizeof(wintypes.DWORD)]:
        process = _kernel32.OpenProcess(_LIMITED_INFORMATION, False, number)
        if not process:
            continue  # Windows' own or another user's program, or it has just ended
        try:
            text, size = ctypes.create_unicode_buffer(_MAX_PATH), wintypes.DWORD(_MAX_PATH)
            if _kernel32.QueryFullProcessImageNameW(process, 0, text, ctypes.byref(size)):
                programs.append(text.value)
        finally:
            _kernel32.CloseHandle(process)
    return programs


_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.K32EnumProcesses.argtypes = [ctypes.POINTER(wintypes.DWORD), wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
_kernel32.K32EnumProcesses.restype = wintypes.BOOL
_kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_kernel32.OpenProcess.restype = wintypes.HANDLE
_kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                 ctypes.POINTER(wintypes.DWORD)]
_kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_kernel32.CloseHandle.restype = wintypes.BOOL
