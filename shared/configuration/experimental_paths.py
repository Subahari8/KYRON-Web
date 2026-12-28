"""Every data path of KYRON Web Experimental, in one place (Phase 1; strengthened in M1 step 1).

KYRON Web keeps all its data in ``C:\\KYRON_WEB\\runtime``. Existing
parts receive their path from here explicitly; without one they would use the original
KYRON's ``%LOCALAPPDATA%\\KYRON``. The start-up code calls ``start_paths()`` before anything
else and stops when it raises.

``start_paths()`` turns on the guard (``original_guard``), checks every path and everything
already in the runtime folder, creates the folders and holds them open. While they are held,
Windows refuses to rename, delete or replace them or a folder above them. Then it checks again.

The runtime folder is fixed in the code: no setting or environment variable can move it.
``LOCALAPPDATA`` itself is never changed, because KYRON also finds Ollama through it.
Messages name the kind of problem only, never a path (ADR-011 D16).
"""

from __future__ import annotations

import ctypes
import os
import stat
import weakref
from ctypes import wintypes
from pathlib import Path

from shared.configuration.original_guard import (
    PathIsolationError,
    install_original_guard,
    original_locations,
    real_path,
)

RUNTIME_ROOT = Path(r"C:\KYRON_WEB\runtime")
LOCK_NAME = "kyron-web-experimental.lock"


def _real_path(path: Path | str) -> Path:
    """Return ``path`` with links and ``..`` resolved; refuse relative paths and ``file:stream`` names."""
    given = Path(path)
    if not given.is_absolute():
        raise PathIsolationError("The path is not absolute.")
    if any(":" in part for part in given.parts[1:]):
        raise PathIsolationError("The path contains a stream name.")
    return real_path(given)


class ExperimentalPaths:
    """The data paths below one runtime folder. Making the object writes nothing."""

    def __init__(self, runtime: Path | str) -> None:
        """Use ``runtime`` as the only allowed data folder.

        Raises:
            PathIsolationError: If it is a link, or overlaps the original KYRON.
        """
        self.runtime = _real_path(runtime)
        if self.runtime != Path(runtime):
            raise PathIsolationError("The runtime folder is a link or is not written plainly.")
        for original in original_locations():
            if self.runtime.is_relative_to(original) or original.is_relative_to(self.runtime):
                raise PathIsolationError("The runtime folder overlaps the original KYRON.")

        config, data = self.runtime / "config", self.runtime / "data"
        self.settings = config / "settings.json"
        self.ai_config = config / "ai.json"
        self.obs_config = config / "obs.json"
        self.web_config = config / "web.json"
        self.apps_config = config / "apps.json"  # which applications EREN may open (Web M5-A)
        self.games_config = config / "games.json"  # the user's own list of games (Web M5-F2)
        self.downloads_config = config / "downloads.json"  # whether downloads are sorted automatically (Web M5-E3)
        self.voice_config = config / "voice.json"  # whether EREN speaks its answers (Web VO2)
        self.alerts_config = config / "alerts.json"  # whether EREN says alerts aloud (Web VO3)
        self.quick_config = config / "quick.json"  # the user's quick messages (Web QM-1)
        self.backup_config = config / "backup.json"  # where backups go (M3)
        self.memory = data / "user_memory.json"
        self.forgotten = data / "forgotten.json"  # checksums of forgotten names, for the backups (M3)
        self.missions = data / "missions.json"
        self.briefing = data / "briefing.json"
        self.notifications = data / "notifications.json"  # the history of the notification centre (Web M5-D)
        self.knowledge = data / "knowledge.json"  # descriptions of the files in EREN's own space (Web K2)
        self.experience = data / "experience.sqlite3"  # what EREN has learned (Web E1, L1)
        self.projects = data / "projects.json"  # the user's code projects (Web V1)
        self.plans = data / "plans.json"  # the user's plan and what is unfinished (Web EH-2)
        self.user_projects = data / "user_projects.json"  # the user's projects (Web PR-1)
        self.collections = data / "collections.json"  # the user's collections of notes and files (Web NO-4)
        self.flashcards = data / "flashcards.json"  # the user's own flashcards (Web FC-1)
        self.recordings = data / "recordings.json"  # what KYRON remembers about recordings (Web CR-14)
        self.choices = data / "choices.json"  # a new plan that was not finished (Web IX-1)
        self.files_root = data / "files"  # folders.json and index.sqlite3
        self.logs = self.runtime / "logs"
        self.protection = self.runtime.parent / "protection"  # sealed records, apart from the data (M3)
        self.speaker = self.runtime.parent / "speaker"  # EREN's voice, apart from the data; only read (Web VO2)
        self.cache = self.runtime / "cache"
        self.backups = self.runtime / "backups"
        self.locks = self.runtime / "locks"
        self.obs_sessions = self.runtime / "obs-sessions"
        self._folders = (config, data, self.files_root, self.logs, self.cache, self.backups, self.locks,
                         self.obs_sessions)
        self._held: list[int] = []
        self._close = weakref.finalize(self, _close_handles, self._held)

    @property
    def held(self) -> bool:
        """Whether the folders are held open, so that they cannot be replaced."""
        return bool(self._held)

    def all(self) -> tuple[Path, ...]:
        """Every folder and file path handed out by this object."""
        return (*self._folders, self.settings, self.ai_config, self.obs_config, self.web_config,
                self.apps_config, self.games_config, self.downloads_config, self.voice_config, self.alerts_config, self.quick_config, self.backup_config, self.memory, self.forgotten, self.missions, self.briefing,
                self.notifications, self.knowledge, self.experience, self.projects, self.plans, self.user_projects, self.collections, self.flashcards, self.recordings, self.choices, self.locks / LOCK_NAME)

    def require_inside(self, path: Path | str) -> Path:
        """Return the real ``path`` if it is inside the runtime folder.

        Use it for every path that comes from a settings file, such as the OBS recording folder.

        Raises:
            PathIsolationError: If it is outside, relative, or leads outside through a link.
        """
        real = _real_path(path)
        if not real.is_relative_to(self.runtime):
            raise PathIsolationError("The path is outside the experimental runtime folder.")
        return real

    def verify(self) -> None:
        """Check every path and everything already in the runtime folder; changes nothing.

        Raises:
            PathIsolationError: If a path leads outside, or the folder holds a link, a file that has
                another name elsewhere (hard link), or anything that cannot be checked.
        """
        for path in self.all():
            self.require_inside(path)
        waiting = [str(self.runtime)]
        while waiting:
            waiting += _checked_folders(waiting.pop(), may_be_missing=not self._held)

    def prepare(self) -> None:
        """Check, create and hold the folders, then check again.

        Raises:
            PathIsolationError: If a check fails (nothing is created if the first one does), or a
                folder cannot be held.
            OSError: If a folder cannot be created.
        """
        self.verify()
        if self._held:
            return
        try:
            for folder in self._folders:
                folder.mkdir(parents=True, exist_ok=True)
            for folder in (self.runtime, *self._folders):
                handle = _hold_folder(folder)
                if handle is None:
                    raise PathIsolationError("A runtime folder cannot be protected against replacement.")
                self._held.append(handle)
            self.verify()
        except BaseException:
            self.release()
            raise

    def release(self) -> None:
        """Stop holding the folders, last at shutdown; safe to call more than once."""
        _close_handles(self._held)


def start_paths() -> ExperimentalPaths:
    """Turn on the guard, then return the checked, prepared and held paths for a real start.

    Raises:
        PathIsolationError: If isolation is not certain; the application must not start.
        OSError: If a folder cannot be created.
    """
    install_original_guard()
    paths = ExperimentalPaths(RUNTIME_ROOT)
    paths.prepare()
    return paths


def _checked_folders(folder: str, *, may_be_missing: bool) -> list[str]:
    """Return the folders in ``folder`` after checking each entry; refuse links and what cannot be read."""
    folders = []
    try:
        with os.scandir(folder) as entries:
            for entry in entries:
                info = os.stat(entry.path, follow_symlinks=False)  # the entry's own data has no link count
                if info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                    raise PathIsolationError("The runtime folder contains a link.")
                if stat.S_ISDIR(info.st_mode):
                    folders.append(entry.path)
                elif info.st_nlink != 1:
                    raise PathIsolationError("The runtime folder contains a file that also exists elsewhere.")
    except FileNotFoundError:
        if not may_be_missing:
            raise PathIsolationError("The runtime folder cannot be checked.") from None
    except OSError:
        raise PathIsolationError("The runtime folder cannot be checked.") from None
    return folders


def _hold_folder(folder: Path) -> int | None:
    """Open ``folder`` itself (not a link's target) without allowing its removal; ``None`` if refused."""
    handle = _kernel32.CreateFileW(str(folder), _LIST_FOLDER, _SHARE_READ_WRITE, None, _OPEN_EXISTING,
                                   _FOLDER_ITSELF, None)
    return None if handle == wintypes.HANDLE(-1).value else handle


def _close_handles(handles: list[int]) -> None:
    while handles:
        _kernel32.CloseHandle(handles.pop())


_LIST_FOLDER = 0x1
_SHARE_READ_WRITE = 0x1 | 0x2  # without FILE_SHARE_DELETE: Windows then refuses rename and delete
_OPEN_EXISTING = 3
_FOLDER_ITSELF = 0x02000000 | 0x00200000  # FILE_FLAG_BACKUP_SEMANTICS, FILE_FLAG_OPEN_REPARSE_POINT
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                  wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
_kernel32.CreateFileW.restype = wintypes.HANDLE
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_kernel32.CloseHandle.restype = wintypes.BOOL
