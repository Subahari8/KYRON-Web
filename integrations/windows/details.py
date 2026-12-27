"""What this computer is and how it is looked after (Web SY-6 to SY-10). No package and no administrator rights are needed.

Everything reads, except two things: ``use_plan`` makes one of the power plans that are there already the active one, and ``open_tool`` opens one of a few fixed
windows of Windows, always the file in Windows' own folder, without any argument. Names of the user, serial numbers and names of single devices are not read.
"""

from __future__ import annotations

import ctypes
import os
import sys
import uuid
import winreg
from ctypes import wintypes
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

TEST_LOCK = "KYRON_TEST_NO_PROGRAMS"  # tests never read or change the real computer
PAGES = {"settings": "ms-settings:", "power": "ms-settings:powersleep", "updates": "ms-settings:windowsupdate"}
TOOLS = {"control panel": r"System32\control.exe", "terminal": r"System32\WindowsPowerShell\v1.0\powershell.exe", "task manager": r"System32\Taskmgr.exe",
         "device manager": r"System32\devmgmt.msc", "system restore": r"System32\rstrui.exe"}  # below Windows' own folder
_VERSION = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
_CLASSES = r"SYSTEM\CurrentControlSet\Control\Class"
_KINDS = {"Graphics": "{4d36e968-e325-11ce-bfc1-08002be10318}", "Audio": "{4d36e96c-e325-11ce-bfc1-08002be10318}", "Network": "{4d36e972-e325-11ce-bfc1-08002be10318}",
          "Chipset": "{4d36e97d-e325-11ce-bfc1-08002be10318}"}
_UPDATES = r"SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired"
_PACKAGES = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing"
_FILETIME_1970 = 116_444_736_000_000_000
_INSTALLED, _PHYSICAL = 112, 4
_SUB_SLEEP, _SUB_VIDEO = "238c9fa8-0aad-41ed-83f4-97be242c8f20", "7516b95f-f776-4464-8c53-06167f40cc99"
_SLEEP, _HIBERNATE, _SCREEN = "29f6c1db-86da-48c5-9fdb-f2b67b1f44da", "9d7815a6-7ee4-497e-8888-515a05f02364", "3c0bc021-c8a8-4e07-a973-6b14cbcb2b7e"
_HAS_PROBLEM, _PRESENT = 0x400, 0x100
_NO_PROBLEM = (22, 45)  # switched off by the user, or not connected now


@dataclass(frozen=True)
class Driver:
    """The driver of one kind of device; ``made`` is a day as YYYY-MM-DD, or empty."""

    kind: str
    name: str
    version: str
    made: str


@dataclass(frozen=True)
class PowerPlan:
    """One of the power plans of this computer."""

    code: str
    name: str
    active: bool


@dataclass(frozen=True)
class Power:
    """The plans, and after how many minutes the screen goes off, the computer sleeps or hibernates; 0: never, ``None``: not known."""

    plans: tuple[PowerPlan, ...] = ()
    screen: int | None = None
    sleep: int | None = None
    hibernate: int | None = None


@dataclass(frozen=True)
class Details:
    """What this computer is. An empty text or ``None``: Windows does not tell."""

    windows: str = ""
    processor: str = ""
    graphics: str = ""
    board: str = ""
    memory: int | None = None  # bytes
    display: str = ""
    running: int | None = None  # seconds since the start of Windows
    drivers: tuple[Driver, ...] = ()
    problems: int | None = None  # devices that do not work
    updated: str = ""  # the day of the last update, YYYY-MM-DD
    restart: bool | None = None  # whether an update waits for a restart
    firewall: str = ""  # "good", "poor", "off" or empty
    antivirus: str = ""
    power: Power = Power()
    recycle_bin: int | None = None  # bytes


class _Guid(ctypes.Structure):
    _fields_ = [("data", ctypes.c_ubyte * 16)]

    @classmethod
    def of(cls, text: str) -> _Guid:
        return cls.from_buffer_copy(uuid.UUID(text).bytes_le)

    def __str__(self) -> str:
        return str(uuid.UUID(bytes_le=bytes(self.data)))


class _Screen(ctypes.Structure):
    """The beginning and the used part of ``DEVMODEW``."""

    _fields_ = [("name", wintypes.WCHAR * 32), ("versions", wintypes.WORD * 2), ("size", wintypes.WORD), ("extra", wintypes.WORD), ("fields", wintypes.DWORD), ("position", ctypes.c_ubyte * 16),
                ("colours", ctypes.c_short * 5), ("form", wintypes.WCHAR * 32), ("pixels", wintypes.WORD), ("bits", wintypes.DWORD), ("width", wintypes.DWORD), ("height", wintypes.DWORD),
                ("flags", wintypes.DWORD), ("frequency", wintypes.DWORD), ("rest", ctypes.c_ubyte * 32)]


class _Memory(ctypes.Structure):
    _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD), ("total", ctypes.c_ulonglong), ("rest", ctypes.c_ulonglong * 6)]


class _Bin(ctypes.Structure):
    _fields_ = [("length", wintypes.DWORD), ("size", ctypes.c_longlong), ("items", ctypes.c_longlong)]


class WindowsDetails:
    """The calls to Windows; a test replaces this class."""

    def __init__(self) -> None:
        """Nothing is read yet."""
        self._locked = bool(os.environ.get(TEST_LOCK)) or sys.platform != "win32"

    def read(self) -> Details:
        """Return everything; what cannot be read is empty and never invented."""
        if self._locked:
            return Details()
        drivers = tuple(found for kind in _KINDS if (found := _driver(kind)) is not None)
        return Details(_windows(), _text(r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString"), next((one.name for one in drivers if one.kind == "Graphics"), ""),
                       _text(r"HARDWARE\DESCRIPTION\System\BIOS", "BaseBoardProduct"), _memory(), _display(), _running(), drivers, _problems(), _updated(),
                       _there(_UPDATES) or _there(rf"{_PACKAGES}\RebootPending"), _health(1), _health(4), self.power(), _bin())

    def power(self) -> Power:
        """Return the power plans and times."""
        if self._locked:
            return Power()
        api, active = ctypes.WinDLL("powrprof"), ctypes.POINTER(_Guid)()
        if api.PowerGetActiveScheme(None, ctypes.byref(active)) != 0:
            return Power()
        now = _Guid.from_buffer_copy(active.contents)
        ctypes.WinDLL("kernel32").LocalFree(active)
        plans = []
        for number in range(50):
            one, size = _Guid(), wintypes.DWORD(16)
            if api.PowerEnumerate(None, None, None, 16, number, ctypes.byref(one), ctypes.byref(size)) != 0:
                break
            length, name = wintypes.DWORD(512), ctypes.create_unicode_buffer(256)
            if api.PowerReadFriendlyName(None, ctypes.byref(one), None, None, name, ctypes.byref(length)) == 0:
                plans.append(PowerPlan(str(one), name.value, str(one) == str(now)))

        def minutes(group: str, setting: str) -> int | None:
            value = wintypes.DWORD()
            worked = api.PowerReadACValueIndex(None, ctypes.byref(now), ctypes.byref(_Guid.of(group)), ctypes.byref(_Guid.of(setting)), ctypes.byref(value)) == 0
            return value.value // 60 if worked else None
        return Power(tuple(plans), minutes(_SUB_VIDEO, _SCREEN), minutes(_SUB_SLEEP, _SLEEP), minutes(_SUB_SLEEP, _HIBERNATE))

    def use_plan(self, code: str) -> bool:
        """Make a power plan that is there already the active one; return whether it is so now."""
        if self._locked or not any(one.code == code for one in self.power().plans):
            return False
        ctypes.WinDLL("powrprof").PowerSetActiveScheme(None, ctypes.byref(_Guid.of(code)))
        return any(one.code == code and one.active for one in self.power().plans)

    def open_tool(self, name: str) -> bool:
        """Open one of the fixed windows of Windows. What asks for an administrator asks the user itself."""
        target = PAGES[name] if name in PAGES else str(Path(os.environ.get("SystemRoot", r"C:\Windows"), TOOLS[name]))
        if self._locked:
            return False
        try:
            os.startfile(target)
        except OSError:
            return False
        return True


def _open(path: str) -> winreg.HKEYType:
    return winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY)


def _values(path: str) -> dict[str, object]:
    try:
        with _open(path) as key:
            return {name.casefold(): value for name, value, _ in (winreg.EnumValue(key, number) for number in range(winreg.QueryInfoKey(key)[1]))}
    except OSError:
        return {}


def _keys(path: str) -> list[str]:
    try:
        with _open(path) as key:
            return [winreg.EnumKey(key, number) for number in range(winreg.QueryInfoKey(key)[0])]
    except OSError:
        return []


def _there(path: str) -> bool:
    try:
        with _open(path):
            return True
    except OSError:
        return False


def _text(path: str, name: str) -> str:
    value = _values(path).get(name.casefold())
    return " ".join(value.split())[:80] if isinstance(value, str) else ""


def _windows() -> str:
    values = _values(_VERSION)
    build, name = str(values.get("currentbuild", "")), str(values.get("productname", "Windows"))
    if build.isdigit() and int(build) >= 22000:  # Windows 11 still calls itself 10 here
        name = name.replace("Windows 10", "Windows 11")
    return " ".join(filter(None, (name, str(values.get("displayversion", "")), f"(build {build})" if build else "")))


def _memory() -> int | None:
    found = _Memory(length=ctypes.sizeof(_Memory))
    return found.total if ctypes.WinDLL("kernel32").GlobalMemoryStatusEx(ctypes.byref(found)) else None


def _display() -> str:
    now = _Screen(size=ctypes.sizeof(_Screen))
    if not ctypes.WinDLL("user32").EnumDisplaySettingsW(None, -1, ctypes.byref(now)):
        return ""
    return f"{now.width} x {now.height}, {now.frequency} Hz"


def _running() -> int:
    ticks = ctypes.WinDLL("kernel32").GetTickCount64
    ticks.restype = ctypes.c_ulonglong
    return int(ticks() // 1000)


def _driver(kind: str) -> Driver | None:
    """Return the newest driver of a kind that belongs to a real device, not to one that Windows only pretends."""
    found = []
    for number in _keys(rf"{_CLASSES}\{_KINDS[kind]}"):
        values = _values(rf"{_CLASSES}\{_KINDS[kind]}\{number}") if number.isdigit() else {}
        name, version, day, maker = (str(values.get(one, "")) for one in ("driverdesc", "driverversion", "driverdate", "providername"))
        marks = values.get("characteristics", 0)
        if not name or not version or maker.casefold() == "microsoft" or kind == "Network" and not (isinstance(marks, int) and marks & _PHYSICAL):
            continue
        if kind == "Chipset" and not maker.casefold().startswith(("advanced micro", "amd", "intel")):
            continue
        try:
            made = datetime.strptime(day, "%m-%d-%Y").strftime("%Y-%m-%d")
        except ValueError:
            made = ""
        found.append(Driver(kind, " ".join(name.split())[:80], version, made))
    return max(found, key=lambda one: one.made, default=None)


def _problems() -> int | None:
    api, size = ctypes.WinDLL("cfgmgr32"), wintypes.ULONG()
    if api.CM_Get_Device_ID_List_SizeW(ctypes.byref(size), None, _PRESENT) != 0:
        return None
    names = ctypes.create_unicode_buffer(size.value + 1)
    if api.CM_Get_Device_ID_ListW(None, names, size, _PRESENT) != 0:
        return None
    count = 0
    for name in filter(None, names[:size.value].split("\0")):
        node, status, problem = wintypes.DWORD(), wintypes.ULONG(), wintypes.ULONG()
        if api.CM_Locate_DevNodeW(ctypes.byref(node), name, 0) == 0 and api.CM_Get_DevNode_Status(ctypes.byref(status), ctypes.byref(problem), node, 0) == 0:
            count += bool(status.value & _HAS_PROBLEM) and problem.value not in _NO_PROBLEM
    return count


def _updated() -> str:
    newest = 0
    for name in _keys(rf"{_PACKAGES}\Packages"):
        if name.startswith(("Package_for_RollupFix", "Package_for_KB", "Package_for_ServicingStack", "Package_for_DotNetRollup")):
            values = _values(rf"{_PACKAGES}\Packages\{name}")
            high, low = values.get("installtimehigh"), values.get("installtimelow")
            if values.get("currentstate") == _INSTALLED and isinstance(high, int) and isinstance(low, int):
                newest = max(newest, (high << 32) + low)
    return datetime.fromtimestamp((newest - _FILETIME_1970) / 10_000_000).strftime("%Y-%m-%d") if newest else ""


def _health(provider: int) -> str:
    """Return what Windows' security centre says: 1 is the firewall, 4 the virus protection."""
    value = ctypes.c_int()
    try:
        if ctypes.WinDLL("wscapi").WscGetSecurityProviderHealth(provider, ctypes.byref(value)) != 0:
            return ""
    except OSError:
        return ""
    return {0: "good", 2: "poor", 3: "off"}.get(value.value, "")


def _bin() -> int | None:
    found = _Bin(length=ctypes.sizeof(_Bin))
    return found.size if ctypes.WinDLL("shell32").SHQueryRecycleBinW(None, ctypes.byref(found)) == 0 else None
