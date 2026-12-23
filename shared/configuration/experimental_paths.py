"""Every data path of KYRON Web Experimental, in one place (Phase 1: isolation foundation).

The experiment keeps all its data in ``C:\\Dev\\KYRON_WEB_EXPERIMENTAL\\runtime``. Existing
parts receive their path from here explicitly; without one they would use the original
KYRON's ``%LOCALAPPDATA%\\KYRON``. The start-up code calls ``start_paths()`` before anything
else and stops when it raises.

The runtime folder is fixed in the code: no setting or environment variable can move it.
``LOCALAPPDATA`` itself is never changed, because KYRON also finds Ollama through it.
Messages name the kind of problem only, never a path (ADR-011 D16).
"""

from __future__ import annotations

import os
from pathlib import Path

RUNTIME_ROOT = Path(r"C:\Dev\KYRON_WEB_EXPERIMENTAL\runtime")
ORIGINAL_REPOSITORY = Path(r"C:\Dev\KYRON_UNIFIED")
LOCK_NAME = "kyron-web-experimental.lock"


class PathIsolationError(RuntimeError):
    """A path is not allowed for the experiment; the application must not start or use it."""


def _original_locations() -> tuple[Path, ...]:
    """The original KYRON's repository and per-user data folder (never opened here)."""
    home_data = Path.home() / "AppData" / "Local"
    data = {home_data, Path(os.environ.get("LOCALAPPDATA") or home_data)}
    return (ORIGINAL_REPOSITORY, *(folder / "KYRON" for folder in data))


def _real_path(path: Path | str) -> Path:
    """Return ``path`` with links and ``..`` resolved; refuse relative paths and ``file:stream`` names."""
    given = Path(path)
    if not given.is_absolute():
        raise PathIsolationError("The path is not absolute.")
    if any(":" in part for part in given.parts[1:]):
        raise PathIsolationError("The path contains a stream name.")
    return given.resolve()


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
        for original in _original_locations():
            if self.runtime.is_relative_to(original) or original.is_relative_to(self.runtime):
                raise PathIsolationError("The runtime folder overlaps the original KYRON.")

        config, data = self.runtime / "config", self.runtime / "data"
        self.settings = config / "settings.json"
        self.ai_config = config / "ai.json"
        self.obs_config = config / "obs.json"
        self.web_config = config / "web.json"
        self.memory = data / "user_memory.json"
        self.missions = data / "missions.json"
        self.briefing = data / "briefing.json"
        self.files_root = data / "files"  # folders.json and index.sqlite3
        self.logs = self.runtime / "logs"
        self.cache = self.runtime / "cache"
        self.backups = self.runtime / "backups"
        self.locks = self.runtime / "locks"
        self.obs_sessions = self.runtime / "obs-sessions"
        self._folders = (config, data, self.logs, self.cache, self.backups, self.locks, self.obs_sessions)

    def all(self) -> tuple[Path, ...]:
        """Every folder and file path handed out by this object."""
        return (*self._folders, self.settings, self.ai_config, self.obs_config, self.web_config,
                self.memory, self.missions, self.briefing, self.files_root, self.locks / LOCK_NAME)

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

    def prepare(self) -> None:
        """Check every path, then create the folders.

        Raises:
            PathIsolationError: If any path leads outside the runtime folder; nothing is created then.
            OSError: If a folder cannot be created.
        """
        for path in self.all():
            self.require_inside(path)
        for folder in self._folders:
            folder.mkdir(parents=True, exist_ok=True)


def start_paths() -> ExperimentalPaths:
    """Return the checked and prepared paths for a real start.

    Raises:
        PathIsolationError: If isolation is not certain; the application must not start.
        OSError: If a folder cannot be created.
    """
    paths = ExperimentalPaths(RUNTIME_ROOT)
    paths.prepare()
    return paths
