"""Drives, startup apps and the network of this computer (Web SY-1 to SY-4). No package and no administrator rights are needed.

Everything reads, except two things: ``switch`` writes the one value with which Windows' own Task Manager turns a startup entry **of this user** on or off, and
``show`` opens one of three fixed pages of Windows' settings. No entry is ever made, changed or removed, no other place of the registry is written, and nothing
is sent anywhere. Command lines, addresses and names of networks are never handed out.
"""

from __future__ import annotations

import ctypes
import hashlib
import os
import string
import sys
import time
import winreg
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path

TEST_LOCK = "KYRON_TEST_NO_PROGRAMS"  # tests never read or change the real computer
PAGES = {"storage": "ms-settings:storagesense", "startup": "ms-settings:startupapps", "network": "ms-settings:network-status"}
_FIXED_DISK = 3
_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
_RUN_32 = r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run"
_APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved"
_STORE = r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\SystemAppData"
_STARTUP = r"Microsoft\Windows\Start Menu\Programs\Startup"
_ON = bytes((2, *[0] * 11))
_FILETIME_1970 = 116_444_736_000_000_000
_ETHERNET, _WIFI, _UP = 6, 71, 1


@dataclass(frozen=True)
class Drive:
    """A built-in drive, in bytes."""

    letter: str
    total: int
    free: int


@dataclass(frozen=True)
class Entry:
    """Something that starts with Windows. ``own``: it belongs to this user and can be switched. ``mark`` tells whether it is still the same."""

    place: str  # "run", "folder", "all", "all 32", "all folder" or "store"
    name: str  # as Windows keeps it
    shown: str
    on: bool
    own: bool
    mark: str


@dataclass(frozen=True)
class Network:
    """The network now. ``level``: ``internet``, ``limited``, ``local``, ``none`` or empty if Windows does not say. Bytes are counted since the start of Windows."""

    level: str = ""
    kind: str = ""  # "cable" or "wi-fi"
    speed: int = 0  # bits in a second
    received: int = 0
    sent: int = 0


class _Row(ctypes.Structure):
    """``MIB_IF_ROW2``."""

    _fields_ = [("luid", ctypes.c_ulonglong), ("index", wintypes.ULONG), ("guid", ctypes.c_ubyte * 16), ("alias", wintypes.WCHAR * 257), ("description", wintypes.WCHAR * 257),
                ("address_length", wintypes.ULONG), ("address", ctypes.c_ubyte * 32), ("permanent", ctypes.c_ubyte * 32), ("mtu", wintypes.ULONG), ("type", wintypes.ULONG),
                ("tunnel", ctypes.c_int), ("media", ctypes.c_int), ("medium", ctypes.c_int), ("access", ctypes.c_int), ("direction", ctypes.c_int), ("flags", ctypes.c_ubyte),
                ("operational", ctypes.c_int), ("admin", ctypes.c_int), ("connected", ctypes.c_int), ("network", ctypes.c_ubyte * 16), ("connection", ctypes.c_int),
                ("send_speed", ctypes.c_ulonglong), ("receive_speed", ctypes.c_ulonglong), ("in_octets", ctypes.c_ulonglong), ("in_counts", ctypes.c_ulonglong * 8),
                ("out_octets", ctypes.c_ulonglong), ("out_counts", ctypes.c_ulonglong * 8)]


class _Hint(ctypes.Structure):
    _fields_ = [("level", ctypes.c_int), ("cost", ctypes.c_int), ("flags", ctypes.c_ubyte * 3)]


class WindowsComputer:
    """The calls to Windows; a test replaces this class."""

    def __init__(self) -> None:
        """Nothing is read yet."""
        self._locked = bool(os.environ.get(TEST_LOCK)) or sys.platform != "win32"

    # -- reading -------------------------------------------------------------------------------------------------------

    def drives(self) -> tuple[Drive, ...]:
        """Return the built-in drives."""
        if self._locked:
            return ()
        kernel, found = ctypes.WinDLL("kernel32"), []
        there = kernel.GetLogicalDrives()
        for number, letter in enumerate(string.ascii_uppercase):
            if there >> number & 1 and kernel.GetDriveTypeW(f"{letter}:\\") == _FIXED_DISK:
                free, total = ctypes.c_ulonglong(), ctypes.c_ulonglong()
                if kernel.GetDiskFreeSpaceExW(f"{letter}:\\", ctypes.byref(free), ctypes.byref(total), None) and total.value:
                    found.append(Drive(letter, total.value, free.value))
        return tuple(found)

    def network(self) -> Network:
        """Return how this computer is connected: the fastest real connection that is up."""
        if self._locked:
            return Network()
        api, table = ctypes.WinDLL("iphlpapi"), ctypes.c_void_p()
        api.FreeMibTable.argtypes = [ctypes.c_void_p]
        best: _Row | None = None
        if api.GetIfTable2(ctypes.byref(table)) == 0 and table.value:
            try:
                count = ctypes.cast(table, ctypes.POINTER(wintypes.ULONG)).contents.value
                rows = ctypes.cast(table.value + 8, ctypes.POINTER(_Row))
                for number in range(min(count, 1000)):
                    row = rows[number]
                    if row.type in (_ETHERNET, _WIFI) and row.flags & 1 and row.operational == _UP and (best is None or row.receive_speed > best.receive_speed):
                        best = _Row.from_buffer_copy(row)
            finally:
                api.FreeMibTable(table)
        level = ""
        try:
            hint = _Hint()
            if api.GetNetworkConnectivityHint(ctypes.byref(hint)) == 0:
                level = {1: "none", 2: "local", 3: "internet", 4: "limited"}.get(hint.level, "")
        except AttributeError:  # an older Windows
            pass
        if best is None:
            return Network(level or "none")
        speed = best.receive_speed if best.receive_speed < 2 ** 62 else 0
        return Network(level, "wi-fi" if best.type == _WIFI else "cable", speed, best.in_octets, best.out_octets)

    def entries(self) -> tuple[Entry, ...]:
        """Return everything that starts with Windows, as Task Manager lists it."""
        if self._locked:
            return ()
        user, all_ = winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE
        found = [*_run(user, _RUN, "run", self._states(user, "Run")), *_run(all_, _RUN, "all", self._states(all_, "Run")), *_run(all_, _RUN_32, "all 32", self._states(all_, "Run32")),
                 *_folder(os.environ.get("APPDATA", ""), "folder", self._states(user, "StartupFolder")), *_folder(os.environ.get("ProgramData", ""), "all folder", self._states(all_, "StartupFolder")),
                 *_store()]
        return tuple(sorted(found, key=lambda one: (not one.own, one.shown.casefold())))

    @staticmethod
    def _states(root: int, kind: str) -> dict[str, bool]:
        """Return which entries were switched on or off; one that is not listed is on."""
        return {name.casefold(): not value[0] & 1 for name, value in _values(root, rf"{_APPROVED}\{kind}") if isinstance(value, bytes) and value}

    # -- changing ------------------------------------------------------------------------------------------------------

    def switch(self, entry: Entry, on: bool) -> bool:
        """Turn an entry of this user on or off, exactly as Task Manager does it; return whether it is so now."""
        if self._locked or not entry.own or entry.place not in ("run", "folder") or not any(one.place == entry.place and one.name == entry.name and one.mark == entry.mark for one in self.entries()):
            return False
        value = _ON if on else bytes((3, 0, 0, 0)) + (time.time_ns() // 100 + _FILETIME_1970).to_bytes(8, "little")
        try:
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, rf"{_APPROVED}\{'Run' if entry.place == 'run' else 'StartupFolder'}", 0, winreg.KEY_SET_VALUE) as key:
                winreg.SetValueEx(key, entry.name, 0, winreg.REG_BINARY, value)
        except OSError:
            return False
        return any(one.place == entry.place and one.name == entry.name and one.on is on for one in self.entries())

    def show(self, page: str) -> bool:
        """Open one of the fixed pages of Windows' settings."""
        address = PAGES[page]
        if self._locked:
            return False
        try:
            os.startfile(address)
        except OSError:
            return False
        return True


def _values(root: int, path: str) -> list[tuple[str, object]]:
    found: list[tuple[str, object]] = []
    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
            for number in range(winreg.QueryInfoKey(key)[1]):
                name, value, _ = winreg.EnumValue(key, number)
                found.append((name, value))
    except OSError:
        pass
    return found


def _keys(root: int, path: str) -> list[str]:
    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_READ) as key:
            return [winreg.EnumKey(key, number) for number in range(winreg.QueryInfoKey(key)[0])]
    except OSError:
        return []


def _mark(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()


def _run(root: int, path: str, place: str, states: dict[str, bool]) -> list[Entry]:
    return [Entry(place, name, name, states.get(name.casefold(), True), place == "run", _mark(value)) for name, value in _values(root, path) if name and isinstance(value, str) and value]


def _folder(base: str, place: str, states: dict[str, bool]) -> list[Entry]:
    found = []
    try:
        for path in Path(base, _STARTUP).iterdir() if base else ():
            if path.is_file() and path.name.casefold() != "desktop.ini":
                facts = path.stat()
                found.append(Entry(place, path.name, path.stem, states.get(path.name.casefold(), True), place == "folder", _mark(f"{facts.st_size} {facts.st_mtime_ns}")))
    except OSError:
        pass
    return found


def _store() -> list[Entry]:
    """Apps from the Store keep their own state; only Windows' page switches them."""
    found = []
    for family in _keys(winreg.HKEY_CURRENT_USER, _STORE):
        for task in _keys(winreg.HKEY_CURRENT_USER, rf"{_STORE}\{family}"):
            state = next((value for name, value in _values(winreg.HKEY_CURRENT_USER, rf"{_STORE}\{family}\{task}") if name == "State"), None)
            if isinstance(state, int):
                name = family.partition("_")[0].rpartition(".")[2] or family
                found.append(Entry("store", f"{family}\\{task}", name, state in (2, 4), False, ""))
    return found
