"""Godot launcher: the integration side of M7 (V1 area 10; Owner decisions Q-A4-3 and M7-D1 to M7-D4).

V1 Godot support is launch only: open the one configured project in the
editor, or run it. The Godot executable and project folder come from the
per-user file ``%LOCALAPPDATA%\\KYRON\\godot.json`` (M7-D3; ADR-011 D9),
for example::

    {"executable": "C:\\\\Godot\\\\Godot_v4.7-stable_win64.exe",
     "project": "C:\\\\Users\\\\me\\\\Documents\\\\My Game"}

The file is read at every launch, so an edit takes effect at the next request.

Commands (Godot 4 command line):

* open = ``<executable> --editor --path <project>``
* run  = ``<executable> --path <project>``

(The ErenAI source had these two swapped.) Godot is started as a separate,
detached process with an argument list (never a shell), and KYRON never closes
or kills it (ADR-011 D10). After starting it, the launcher watches the process
for a short check period (about 2 s; M7-D4) and reports what it saw.

Reworked from ErenAI ``Engines/development_engine.py`` (snapshot S-ERN-1),
functions ``open_game_project`` and ``run_game_project``; the hard-coded paths
became per-user configuration. Imports only the standard library (ADR-011 D11).
Logs never contain paths (D16).
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Protocol

_LOGGER = logging.getLogger(__name__)

CONFIG_NAME = "godot.json"
PROJECT_FILE = "project.godot"
CHECK_SECONDS = 2.0  # M7-D4: the short check after starting Godot
POLL_SECONDS = 0.1


def default_config_path() -> Path:
    """Return ``%LOCALAPPDATA%\\KYRON\\godot.json`` (or the home fallback)."""
    base = os.environ.get("LOCALAPPDATA")
    root = Path(base) if base else Path.home() / "AppData" / "Local"
    return root / "KYRON" / CONFIG_NAME


class LaunchMode(str, Enum):
    """What to do with the configured project."""

    OPEN = "open"  # the project in the Godot editor
    RUN = "run"  # the project's game


class LaunchKind(str, Enum):
    """What the launcher can establish about one launch (M7-D4)."""

    NOT_CONFIGURED = "not_configured"  # no godot.json: nothing was started
    INVALID_CONFIG = "invalid_config"  # unreadable or wrong settings: nothing was started
    START_FAILED = "start_failed"  # Windows could not start the program: nothing was started
    RUNNING = "running"  # still running at the end of the check
    EXITED_OK = "exited_ok"  # ended normally (exit code 0) within the check
    EXITED_ERROR = "exited_error"  # ended with an error code within the check


@dataclass(frozen=True)
class LaunchResult:
    """The outcome of one launch."""

    kind: LaunchKind
    problem: str = ""  # a short reason without paths, for the user message
    exit_code: int | None = None


class Process(Protocol):
    """The part of ``subprocess.Popen`` the launcher uses."""

    def poll(self) -> int | None: ...


Spawn = Callable[[Sequence[str], Path], Process]


def spawn_detached(arguments: Sequence[str], working_folder: Path) -> Process:
    """Start ``arguments`` as a detached process with no console streams; never through a shell."""
    flags = 0
    if os.name == "nt":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    return subprocess.Popen(  # noqa: S603 - fixed argument list from configuration, no shell
        list(arguments),
        cwd=working_folder,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
        creationflags=flags,
    )


@dataclass(frozen=True)
class GodotSettings:
    """The validated launch settings."""

    executable: Path
    project: Path

    def arguments(self, mode: LaunchMode) -> list[str]:
        """Return the command line for ``mode`` (Godot 4: ``--editor`` opens the editor; without it the game runs)."""
        if mode is LaunchMode.OPEN:
            return [str(self.executable), "--editor", "--path", str(self.project)]
        return [str(self.executable), "--path", str(self.project)]


def load_settings(path: Path) -> GodotSettings | LaunchResult:
    """Read and validate ``godot.json``; return the settings, or why nothing can be started."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return LaunchResult(LaunchKind.NOT_CONFIGURED)
    except OSError:
        return LaunchResult(LaunchKind.INVALID_CONFIG, "godot.json could not be read")
    try:
        data = json.loads(text)
    except ValueError:
        return LaunchResult(LaunchKind.INVALID_CONFIG, "godot.json is not valid JSON")
    if not isinstance(data, dict):
        return LaunchResult(LaunchKind.INVALID_CONFIG, "godot.json must hold an object")
    executable, project = data.get("executable"), data.get("project")
    if not isinstance(executable, str) or not executable.strip():
        return LaunchResult(LaunchKind.INVALID_CONFIG, "godot.json has no \"executable\" path")
    if not isinstance(project, str) or not project.strip():
        return LaunchResult(LaunchKind.INVALID_CONFIG, "godot.json has no \"project\" path")
    settings = GodotSettings(Path(executable.strip()), Path(project.strip()))
    if not settings.executable.is_file():
        return LaunchResult(LaunchKind.INVALID_CONFIG, "the Godot program in godot.json was not found")
    if not (settings.project / PROJECT_FILE).is_file():
        return LaunchResult(LaunchKind.INVALID_CONFIG, "the project folder in godot.json has no project.godot")
    return settings


class GodotLauncher:
    """Open or run the configured Godot project and report what the process did."""

    def __init__(
        self,
        config_path: Path | None = None,
        *,
        spawn: Spawn = spawn_detached,
        check: float = CHECK_SECONDS,
        poll: float = POLL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        """Use ``config_path`` (default: the per-user ``godot.json``); construction performs no I/O."""
        self._config_path = config_path
        self._spawn, self._check, self._poll = spawn, check, poll
        self._clock, self._sleep = clock, sleep

    @property
    def config_path(self) -> Path:
        """The settings file read at each launch."""
        return self._config_path if self._config_path is not None else default_config_path()

    def launch(self, mode: LaunchMode) -> LaunchResult:
        """Start Godot in ``mode`` and watch it for the check period. Never raises."""
        try:
            settings = load_settings(self.config_path)
        except (OSError, ValueError):  # for example a path the file system rejects
            settings = LaunchResult(LaunchKind.INVALID_CONFIG, "a path in godot.json is not usable")
        if isinstance(settings, LaunchResult):
            _LOGGER.info("Godot %s not started: %s.", mode.value, settings.kind.value)
            return settings
        try:
            process = self._spawn(settings.arguments(mode), settings.project)
        except (OSError, ValueError) as error:
            _LOGGER.warning("Godot %s could not be started: %s.", mode.value, type(error).__name__)
            return LaunchResult(LaunchKind.START_FAILED, "Windows could not start the Godot program")
        result = self._watch(process)
        _LOGGER.info("Godot %s: %s%s.", mode.value, result.kind.value,
                     f" (exit code {result.exit_code})" if result.exit_code is not None else "")
        return result

    def _watch(self, process: Process) -> LaunchResult:
        end = self._clock() + self._check
        while True:
            code = process.poll()
            if code is not None:
                return LaunchResult(LaunchKind.EXITED_OK if code == 0 else LaunchKind.EXITED_ERROR, exit_code=code)
            if self._clock() >= end:
                return LaunchResult(LaunchKind.RUNNING)
            self._sleep(min(self._poll, max(0.0, end - self._clock())))
