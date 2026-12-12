"""Premiere launcher: the integration side of M11 / PR-003 (V1 area 12; Owner decisions Q-A4-3, M11-D1 to M11-D7).

V1 Premiere support is launch only: start Adobe Premiere Pro, with the one
configured project file when one is set. The program and the project come
from the per-user file ``%LOCALAPPDATA%\\KYRON\\premiere.json`` (M11-D5;
ADR-011 D9), for example::

    {"executable": "C:\\\\Program Files\\\\Adobe\\\\Adobe Premiere Pro 2026\\\\Adobe Premiere Pro.exe",
     "project": "C:\\\\Users\\\\me\\\\Documents\\\\My Edit.prproj"}

The file is read at every launch. If it does not exist, it is created once
with the detected program and an empty project (FR-PR-05); an existing file is
**never** overwritten or changed. Command line: ``<executable>`` or
``<executable> <project>`` (verified on Premiere Pro 2026, V-1). Premiere is
started as a separate, detached process from an argument list (never a shell)
and is never closed by KYRON (ADR-011 D10). After starting it, the launcher
watches the started process for a short check (about 2 s; M7-D4 rule) and
reports only what it saw: that is **not** evidence that the project loaded
(AA-P3).

The accepted Premiere adapter exception (ADR-001 V1 addendum r3, AA-3),
reached only from ``eren/engines/premiere.py``. Reworked from ErenAI
``Engines/VideoEditingBridge/Utils/premiere_launcher.py`` (snapshot S-ERN-1):
the hard-coded program path became configuration with detection, and the
project is passed to Premiere. Standard library only (ADR-011 D11). Logs never
contain paths (D16).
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

CONFIG_NAME = "premiere.json"
PROGRAM_NAME = "Adobe Premiere Pro.exe"
FOLDER_PREFIX = "Adobe Premiere Pro "
PROJECT_SUFFIX = ".prproj"
CHECK_SECONDS = 2.0  # M11-D6 (the M7-D4 rule): the short check after starting Premiere
POLL_SECONDS = 0.1


def default_config_path() -> Path:
    """Return ``%LOCALAPPDATA%\\KYRON\\premiere.json`` (or the home fallback)."""
    base = os.environ.get("LOCALAPPDATA")
    root = Path(base) if base else Path.home() / "AppData" / "Local"
    return root / "KYRON" / CONFIG_NAME


def default_adobe_folder() -> Path:
    """Return ``%ProgramFiles%\\Adobe`` (or ``C:\\Program Files\\Adobe``)."""
    return Path(os.environ.get("ProgramFiles") or r"C:\Program Files") / "Adobe"


def detect_executable(adobe_folder: Path) -> Path | None:
    """Return the program in the newest ``Adobe Premiere Pro <year>`` folder that has it (FR-PR-05), or ``None``."""
    found: list[tuple[int, Path]] = []
    try:
        folders = list(adobe_folder.iterdir())
    except OSError:
        return None
    for folder in folders:
        year = folder.name[len(FOLDER_PREFIX):]
        if folder.name.startswith(FOLDER_PREFIX) and year.isdigit():
            program = folder / PROGRAM_NAME
            if program.is_file():
                found.append((int(year), program))
    return max(found)[1] if found else None


class LaunchKind(str, Enum):
    """What the launcher can establish about one launch (M11-D6, the M7-D4 rule)."""

    NOT_CONFIGURED = "not_configured"  # no program in premiere.json: nothing was started
    INVALID_CONFIG = "invalid_config"  # unreadable or wrong settings: nothing was started
    START_FAILED = "start_failed"  # Windows could not start the program: nothing was started
    RUNNING = "running"  # the started process was still running at the end of the check
    EXITED_OK = "exited_ok"  # the started process ended normally (exit code 0) within the check
    EXITED_ERROR = "exited_error"  # the started process ended with an error code within the check


@dataclass(frozen=True)
class LaunchResult:
    """The outcome of one launch: only what was observed of the started process."""

    kind: LaunchKind
    problem: str = ""  # a short reason without paths, for the user message
    exit_code: int | None = None
    with_project: bool = False  # a project file was passed to Premiere (not that it loaded)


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
class PremiereSettings:
    """The validated launch settings."""

    executable: Path
    project: Path | None

    def arguments(self) -> list[str]:
        """Return ``[executable]`` or ``[executable, project]`` (FR-PR-06)."""
        if self.project is None:
            return [str(self.executable)]
        return [str(self.executable), str(self.project)]

    def working_folder(self) -> Path:
        """The project's folder, else the program's folder."""
        return (self.project if self.project is not None else self.executable).parent


def create_config(path: Path, executable: Path | None) -> None:
    """Create ``premiere.json`` once (FR-PR-05): write a temporary file, then rename it into place.

    The rename never replaces an existing file, so an existing configuration is never overwritten.

    Raises:
        OSError: If the file cannot be created (including when it already exists).
    """
    content = json.dumps({"executable": str(executable) if executable is not None else "", "project": ""}, indent=2)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    try:
        temporary.write_bytes((content + "\n").encode("utf-8"))
        os.rename(temporary, path)  # fails if the file already exists: never overwrite
    finally:
        temporary.unlink(missing_ok=True)


def load_settings(path: Path) -> PremiereSettings | LaunchResult:
    """Read and validate ``premiere.json`` (FR-PR-04); return the settings, or why nothing can be started."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return LaunchResult(LaunchKind.INVALID_CONFIG, "premiere.json could not be found")
    except (OSError, UnicodeDecodeError):
        return LaunchResult(LaunchKind.INVALID_CONFIG, "premiere.json could not be read")
    try:
        data = json.loads(text)
    except ValueError:
        return LaunchResult(LaunchKind.INVALID_CONFIG, "premiere.json is not valid JSON")
    if not isinstance(data, dict):
        return LaunchResult(LaunchKind.INVALID_CONFIG, "premiere.json must hold an object")
    executable, project = data.get("executable"), data.get("project", "")
    if not isinstance(executable, str):
        return LaunchResult(LaunchKind.INVALID_CONFIG, "premiere.json has no \"executable\" path")
    if not executable.strip():
        return LaunchResult(LaunchKind.NOT_CONFIGURED)
    if not isinstance(project, str):
        return LaunchResult(LaunchKind.INVALID_CONFIG, "the \"project\" in premiere.json must be text")
    program = Path(executable.strip())
    if not program.is_file():
        return LaunchResult(LaunchKind.INVALID_CONFIG, "the Premiere program in premiere.json was not found")
    if not project.strip():
        return PremiereSettings(program, None)
    project_file = Path(project.strip())
    if project_file.suffix.lower() != PROJECT_SUFFIX or not project_file.is_file():
        return LaunchResult(LaunchKind.INVALID_CONFIG, "the project in premiere.json is not an existing .prproj file")
    return PremiereSettings(program, project_file)


class PremiereLauncher:
    """Start Premiere, with the configured project when set, and report what the started process did."""

    def __init__(
        self,
        config_path: Path | None = None,
        *,
        adobe_folder: Path | None = None,
        spawn: Spawn = spawn_detached,
        check: float = CHECK_SECONDS,
        poll: float = POLL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        """Use ``config_path`` (default: the per-user ``premiere.json``); construction performs no I/O."""
        self._config_path = config_path
        self._adobe_folder = adobe_folder
        self._spawn, self._check, self._poll = spawn, check, poll
        self._clock, self._sleep = clock, sleep

    @property
    def config_path(self) -> Path:
        """The settings file read at each launch."""
        return self._config_path if self._config_path is not None else default_config_path()

    def launch(self) -> LaunchResult:
        """Start Premiere and watch the started process for the check period. Never raises."""
        path = self.config_path
        try:
            if not path.exists():
                adobe = self._adobe_folder if self._adobe_folder is not None else default_adobe_folder()
                create_config(path, detect_executable(adobe))
                _LOGGER.info("Premiere settings file created on first use.")
            settings = load_settings(path)
        except (OSError, ValueError) as error:
            _LOGGER.warning("Premiere settings not usable: %s.", type(error).__name__)
            settings = LaunchResult(LaunchKind.INVALID_CONFIG, "premiere.json could not be created or read")
        if isinstance(settings, LaunchResult):
            _LOGGER.info("Premiere open not started: %s.", settings.kind.value)
            return settings
        try:
            process = self._spawn(settings.arguments(), settings.working_folder())
        except (OSError, ValueError) as error:
            _LOGGER.warning("Premiere could not be started: %s.", type(error).__name__)
            return LaunchResult(LaunchKind.START_FAILED, "Windows could not start the Premiere program")
        result = self._watch(process, with_project=settings.project is not None)
        _LOGGER.info("Premiere open: %s%s.", result.kind.value,
                     f" (exit code {result.exit_code})" if result.exit_code is not None else "")
        return result

    def _watch(self, process: Process, *, with_project: bool) -> LaunchResult:
        end = self._clock() + self._check
        while True:
            code = process.poll()
            if code is not None:
                kind = LaunchKind.EXITED_OK if code == 0 else LaunchKind.EXITED_ERROR
                return LaunchResult(kind, exit_code=code, with_project=with_project)
            if self._clock() >= end:
                return LaunchResult(LaunchKind.RUNNING, with_project=with_project)
            self._sleep(min(self._poll, max(0.0, end - self._clock())))
