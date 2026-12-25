"""Read how busy the computer is (Web M5-F1): processor, memory, disks and an NVIDIA graphics card.

Reads only; nothing here changes Windows or another program. No package and no administrator rights are needed.
What cannot be read is ``None``, never 0. Names of disks, cards and programs are not read.

* processor: ``GetSystemTimes``; disks: ``IOCTL_DISK_PERFORMANCE``. Both are the difference between two looks
* graphics card: the driver's own ``nvml.dll``, only from Windows' system folder; opened and closed for every look, so
  that KYRON holds nothing of the driver while nobody asks
* the processor's temperature is not available without a driver of its own, so it is left out
"""

from __future__ import annotations

import ctypes
import logging
import os
import string
import sys
import time
from collections.abc import Callable
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path

_LOGGER = logging.getLogger(__name__)

SHORT_LOOK = 0.3  # seconds between the two looks, if the last one is too old
OLD = 15.0  # seconds
_FIXED_DISK = 3
_IOCTL_DISK_PERFORMANCE = 0x70020
_NOTHING = wintypes.HANDLE(-1).value


@dataclass(frozen=True)
class Reading:
    """What was read; sizes in bytes, times in percent. ``None``: not available."""

    processor: float | None = None
    memory_used: int | None = None
    memory_total: int | None = None
    disk: float | None = None  # the busiest one
    graphics: float | None = None
    video_used: int | None = None
    video_total: int | None = None
    graphics_temperature: int | None = None


@dataclass(frozen=True)
class _Look:
    time: float
    processor: tuple[int, int] | None  # idle, all
    disks: dict[str, tuple[int, int]]  # idle, all


class _Memory(ctypes.Structure):
    _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD), ("total", ctypes.c_ulonglong),
                ("free", ctypes.c_ulonglong), ("rest", ctypes.c_ulonglong * 5)]


class _Disk(ctypes.Structure):
    _fields_ = [("read", ctypes.c_longlong), ("written", ctypes.c_longlong), ("read_time", ctypes.c_longlong),
                ("write_time", ctypes.c_longlong), ("idle", ctypes.c_longlong), ("counts", wintypes.DWORD * 4),
                ("now", ctypes.c_longlong), ("number", wintypes.DWORD), ("name", wintypes.WCHAR * 8)]


class _Use(ctypes.Structure):
    _fields_ = [("graphics", ctypes.c_uint), ("memory", ctypes.c_uint)]


class _Video(ctypes.Structure):
    _fields_ = [("total", ctypes.c_ulonglong), ("free", ctypes.c_ulonglong), ("used", ctypes.c_ulonglong)]


class WindowsCalls:
    """The calls to Windows and to the driver; a test replaces this class."""

    def __init__(self) -> None:
        self._kernel = ctypes.WinDLL("kernel32", use_last_error=True) if sys.platform == "win32" else None
        if self._kernel is not None:
            self._kernel.CreateFileW.restype = wintypes.HANDLE
            self._kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                                 wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
            self._kernel.CloseHandle.argtypes = [wintypes.HANDLE]
            self._kernel.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
                                                     wintypes.LPVOID, wintypes.DWORD, wintypes.LPVOID, wintypes.LPVOID]

    def processor(self) -> tuple[int, int] | None:
        """Return how long the processor was idle and how long it was there, in the same unit."""
        idle, kernel, user = (ctypes.c_ulonglong() for _ in range(3))  # the time of the kernel includes the idle time
        if self._kernel is None or not self._kernel.GetSystemTimes(*map(ctypes.byref, (idle, kernel, user))):
            return None
        return idle.value, kernel.value + user.value

    def memory(self) -> tuple[int, int] | None:
        """Return the used and the whole memory."""
        found = _Memory(length=ctypes.sizeof(_Memory))
        if self._kernel is None or not self._kernel.GlobalMemoryStatusEx(ctypes.byref(found)):
            return None
        return found.total - found.free, found.total

    def disks(self) -> dict[str, tuple[int, int]]:
        """Return for every fixed disk how long it was idle and how long it was there."""
        found: dict[str, tuple[int, int]] = {}
        if self._kernel is None:
            return found
        there = self._kernel.GetLogicalDrives()
        for number, letter in enumerate(string.ascii_uppercase):
            if there >> number & 1 and self._kernel.GetDriveTypeW(f"{letter}:\\") == _FIXED_DISK:
                if (times := self._disk(letter)) is not None:
                    found[letter] = times
        return found

    def _disk(self, letter: str) -> tuple[int, int] | None:
        assert self._kernel is not None
        handle = self._kernel.CreateFileW(f"\\\\.\\{letter}:", 0, 3, None, 3, 0, None)  # no right to read or to write
        if handle in (None, _NOTHING):
            return None
        try:
            data, size = _Disk(), wintypes.DWORD()
            if not self._kernel.DeviceIoControl(handle, _IOCTL_DISK_PERFORMANCE, None, 0, ctypes.byref(data),
                                                ctypes.sizeof(data), ctypes.byref(size), None):
                return None
            return data.idle, data.now
        finally:
            self._kernel.CloseHandle(handle)

    def graphics(self) -> tuple[int | None, int | None, int | None, int | None]:
        """Return use, used and whole memory, and temperature of the first NVIDIA card."""
        nothing = (None, None, None, None)
        file = Path(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "nvml.dll")
        if self._kernel is None or not file.is_file():
            return nothing
        driver = ctypes.CDLL(str(file))
        if driver.nvmlInit_v2() != 0:
            return nothing
        try:
            card, use, video, heat = ctypes.c_void_p(), _Use(), _Video(), ctypes.c_uint()
            if driver.nvmlDeviceGetHandleByIndex_v2(ctypes.c_uint(0), ctypes.byref(card)) != 0:
                return nothing
            used = driver.nvmlDeviceGetUtilizationRates(card, ctypes.byref(use)) == 0
            memory = driver.nvmlDeviceGetMemoryInfo(card, ctypes.byref(video)) == 0
            warm = driver.nvmlDeviceGetTemperature(card, ctypes.c_uint(0), ctypes.byref(heat)) == 0
            return (use.graphics if used else None, video.used if memory else None, video.total if memory else None,
                    heat.value if warm else None)
        finally:
            driver.nvmlShutdown()


class WindowsSystem:
    """Reads everything once. Not for several threads at the same time."""

    def __init__(self, calls: WindowsCalls | None = None, *, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        """Nothing is read yet."""
        self._calls, self._clock, self._sleep = calls or WindowsCalls(), clock, sleep
        self._last: _Look | None = None

    def read(self) -> Reading:
        """Return the present values. One that fails leaves the others alone."""
        before = self._last
        if before is None or self._clock() - before.time > OLD:
            before = self._look()
            self._sleep(SHORT_LOOK)
        now = self._last = self._look()
        used, total = self._try(self._calls.memory) or (None, None)
        graphics, video_used, video_total, heat = self._try(self._calls.graphics) or (None, None, None, None)
        disks = [share for name, times in now.disks.items() if (share := _busy(before.disks.get(name), times)) is not None]
        return Reading(_busy(before.processor, now.processor), used, total, max(disks, default=None), graphics, video_used,
                       video_total, heat)

    def _look(self) -> _Look:
        return _Look(self._clock(), self._try(self._calls.processor), self._try(self._calls.disks) or {})

    @staticmethod
    def _try[T](call: Callable[[], T]) -> T | None:
        try:
            return call()
        except (OSError, AttributeError, ValueError) as error:  # a missing driver or function
            _LOGGER.debug("A system value cannot be read (%s).", type(error).__name__)
            return None


def _busy(before: tuple[int, int] | None, now: tuple[int, int] | None) -> float | None:
    """Return the share of the time between two looks that was not idle."""
    if before is None or now is None or now[1] <= before[1]:
        return None
    return min(max(100 * (1 - (now[0] - before[0]) / (now[1] - before[1])), 0.0), 100.0)
