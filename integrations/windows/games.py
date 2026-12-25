"""Which program is in front, whether it still runs, and whether it is a game (Web M5-F2; Owner decisions MO-6, MO-9).

Only Windows is asked, and only for the file of the program and the moment in which it began. The memory, the files and
the windows of a game are never read or changed, and nothing here can end a program.

A program is a game by the place where it lies: Epic puts a marker folder into every game, Steam has one folder for
games, and the Owner has two. Full screen is no sign, because films use it too. Logs name nothing.
"""

from __future__ import annotations

import ctypes
import os
import re
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path

from integrations.windows import programs as base
from integrations.windows.desk import _began

EPIC_MARKER = ".egstore"
STEAM_GAMES = "\\steamapps\\common\\"
OWNERS_FOLDERS = ("F:\\Games\\", "E:\\Game\\")
MOST_PARENTS = 12
_NO_GAME = re.compile(  # helpers that lie beside a game
    r"crash|setup|install|uninst|unins\d|redist|vcredist|dxwebsetup|launcher|updater|patcher|webhelper|webengine|helper|"
    r"anticheat|easyanti|battleye|login|report", re.IGNORECASE)
_NEVER = frozenset({  # what is in front all the time and is no game, also not if the user says "this is a game"
    "brave.exe", "chrome.exe", "msedge.exe", "firefox.exe", "opera.exe", "vivaldi.exe", "explorer.exe", "searchhost.exe",
    "startmenuexperiencehost.exe", "shellexperiencehost.exe", "applicationframehost.exe", "lockapp.exe", "logonui.exe",
    "windowsterminal.exe", "conhost.exe", "openconsole.exe", "cmd.exe", "powershell.exe", "pwsh.exe", "python.exe", "pythonw.exe",
    "taskmgr.exe", "systemsettings.exe", "textinputhost.exe", "dwm.exe", "epicgameslauncher.exe", "steam.exe", "steamwebhelper.exe",
    "epicwebhelper.exe"})


@dataclass(frozen=True)
class Running:
    """One run of a program."""

    process: int
    began: int  # the moment, as Windows counts; the number of a process is used again later
    path: Path


class GameWindows:
    """Asks Windows. An automated test sees nothing of the user's programs."""

    def in_front(self) -> Running | None:
        """Return the program that the user works with, or ``None`` if Windows does not tell."""
        if os.environ.get(base.TEST_LOCK):
            return None
        window = base._user32.GetForegroundWindow() or 0
        number = wintypes.DWORD()
        base._user32.GetWindowThreadProcessId(window, ctypes.byref(number))
        if not window or not number.value:
            return None
        path, began = base.WindowsApi._path_of(number.value), _began(number.value)
        return Running(number.value, began, path) if path is not None and began is not None else None

    def runs(self, program: Running) -> bool:
        """Whether exactly this run of the program goes on."""
        return _began(program.process) == program.began and base.WindowsApi._path_of(program.process) == program.path


def lies_with_games(path: Path) -> bool:
    """Whether ``path`` is a game by its place. Helpers beside a game are none."""
    text = os.path.normcase(str(path))
    if text.startswith("\\\\") or _NO_GAME.search(path.stem) or is_never(path):
        return False
    if STEAM_GAMES in text or any(text.startswith(os.path.normcase(folder)) for folder in OWNERS_FOLDERS):
        return True
    return any(_is_folder(folder / EPIC_MARKER) for folder in list(path.parents)[:MOST_PARENTS])


def is_never(path: Path) -> bool:
    """Whether ``path`` is a browser, a launcher or a part of Windows."""
    return path.name.lower() in _NEVER


def _is_folder(path: Path) -> bool:
    try:
        return path.is_dir()
    except OSError:
        return False
