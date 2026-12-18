"""Launch at login: KYRON's own entry in Windows' per-user start-up list (M14 / SY-003 FR-ST-07, FR-ST-08).

One value named ``KYRON`` under ``HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run``.
It is **off by default**: only ``switch_on``, called when the user ticks
"Start with Windows", creates it. No administrator rights; no other entry is
read for its content, changed or removed.

``state`` always reports what Windows will really do. The user can also switch
an entry off in Task Manager; Windows records that separately. KYRON reads that
choice and never overrides it. Logs name the change or the error type only,
never a path (ADR-011 D16). The only module that uses ``winreg``
(Architecture Authority AA-T4).

Reworked from ErenAI ``Managers/startup_manager.py`` (snapshot S-ERN-1), whose
shortcut started the wrong file.
"""

from __future__ import annotations

import logging
import sys
import winreg
from enum import Enum
from pathlib import Path

_LOGGER = logging.getLogger(__name__)

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
APPROVED_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"  # read only
ENTRY_NAME = "KYRON"
AT_LOGIN_ARGUMENT = "--at-login"
_MAIN_FILE = Path(__file__).resolve().parents[2] / "main.py"


class LoginState(str, Enum):
    """What Windows will do with KYRON at the next login."""

    ON = "on"
    OFF = "off"
    OTHER = "other"  # an entry exists, but for another installation
    SWITCHED_OFF_IN_WINDOWS = "switched_off_in_windows"  # Task Manager
    UNKNOWN = "unknown"  # the list cannot be read or changed


def start_command(python: Path | None = None, main_file: Path = _MAIN_FILE) -> str:
    """Return the quoted command that starts this installation without a console.

    Raises:
        OSError: If this installation has no ``pythonw.exe``.
    """
    windowless = (python if python is not None else Path(sys.executable)).with_name("pythonw.exe")
    if not windowless.is_file():
        raise FileNotFoundError("pythonw.exe is missing")
    return f'"{windowless}" "{main_file}" {AT_LOGIN_ARGUMENT}'


class LaunchAtLogin:
    """Read and change KYRON's start-up entry."""

    def __init__(self, command: str | None = None) -> None:
        """Use ``command`` (default: this installation); performs no I/O."""
        self._command = command

    def state(self) -> LoginState:
        """Return the real state; never changes anything."""
        try:
            return self._read(self._command if self._command is not None else start_command())
        except OSError as error:
            return self._unknown(error)

    def switch_on(self) -> LoginState:
        """Create or replace KYRON's entry and return the resulting real state."""
        try:
            command = self._command if self._command is not None else start_command()
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
                winreg.SetValueEx(key, ENTRY_NAME, 0, winreg.REG_SZ, command)
            _LOGGER.info("Start with Windows switched on.")
            return self._read(command)
        except OSError as error:
            return self._unknown(error)

    def switch_off(self) -> LoginState:
        """Remove KYRON's entry only."""
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, ENTRY_NAME)
        except FileNotFoundError:
            pass  # already off
        except OSError as error:
            return self._unknown(error)
        _LOGGER.info("Start with Windows switched off.")
        return LoginState.OFF

    def _read(self, command: str) -> LoginState:
        entry = self._value(RUN_KEY)
        if entry is None:
            return LoginState.OFF
        if entry != command:
            return LoginState.OTHER
        approved = self._value(APPROVED_KEY)
        if isinstance(approved, bytes) and approved and approved[0] & 1:  # an odd first byte means switched off
            return LoginState.SWITCHED_OFF_IN_WINDOWS
        return LoginState.ON

    @staticmethod
    def _value(key_name: str) -> object | None:
        """Return KYRON's value under ``key_name``, or ``None`` if there is none."""
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_name) as key:
                return winreg.QueryValueEx(key, ENTRY_NAME)[0]
        except FileNotFoundError:
            return None

    @staticmethod
    def _unknown(error: OSError) -> LoginState:
        _LOGGER.warning("Windows start-up list not usable: %s.", type(error).__name__)
        return LoginState.UNKNOWN
