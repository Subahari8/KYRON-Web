"""Start the KYRON Web core in one fixed order (M1 step 3).

1. the installation is the real one   2. the guard for the original KYRON   3. the original is not running
4. the runtime folder   5. the lock   6. paths and original once more   7. logs   8. settings
9. EREN is created   10. EREN is started   11. the start is confirmed

Nothing is written before stage 4, and no log, setting or store is opened before stage 6 has passed. If a
stage fails, no later one runs, and what was taken is given back in reverse: EREN, logs, lock, folders.

Messages for the user and the log name the stage and the kind of problem, never a path or a
file's content (ADR-011 D16). There is no server, page or AI here.
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable
from contextlib import ExitStack
from dataclasses import dataclass, field
from enum import IntEnum
from pathlib import Path

from desktop.system.log_manager import LogManager
from eren.core.contracts import FacadeState
from eren.core.facade import ErenFacade
from eren.core.web_composition import create_web_facade
from shared.configuration.config_manager import ConfigManager, ConfigurationError
from shared.configuration.experimental_paths import LOCK_NAME, ExperimentalPaths, start_paths
from shared.configuration.original_guard import PathIsolationError, blocked_operations, install_original_guard
from webui.instance_lock import InstanceLock
from webui.original_process import original_kyron_runs

_LOGGER = logging.getLogger(__name__)

APPLICATION_NAME = "KYRON Web"
APP_FOLDER = Path(r"C:\KYRON_WEB\app")  # written here, not taken from a module that is itself checked
REQUIRED_PACKAGES = frozenset({"webui", "eren", "shared", "desktop"})
_KYRON_PACKAGES = REQUIRED_PACKAGES | {"integrations"}  # EREN's code loads it; nothing in it is started


class ExitCode(IntEnum):
    """What ``python -m webui`` returns."""

    OK = 0
    FAILED = 1
    NOT_ISOLATED = 2
    ALREADY_RUNNING = 3
    ORIGINAL_RUNNING = 4


class StartupError(RuntimeError):
    """The core was not started, and everything taken was given back; the message is safe to show."""

    def __init__(self, stage: str, code: ExitCode, message: str) -> None:
        super().__init__(message)
        self.stage, self.code = stage, code


@dataclass(frozen=True)
class WebCore:
    """The started core."""

    paths: ExperimentalPaths
    settings: ConfigManager
    eren: ErenFacade
    _cleanup: ExitStack = field(repr=False)

    def stop(self) -> None:
        """Stop EREN, close the logs, free the lock and the folders; safe to call more than once."""
        self._cleanup.close()


def start() -> WebCore:
    """Run every stage in order and return the started core.

    Raises:
        StartupError: If a stage failed. Its cause is the original error.
    """
    stage = "checking the installation"
    try:
        with ExitStack() as cleanup:
            check_location()

            stage = "turning on the guard for the original KYRON"
            install_original_guard()

            stage = "looking for a running original KYRON"
            _refuse_running_original(stage)

            stage = "preparing the runtime folder"
            paths = start_paths()
            cleanup.callback(_quietly, paths.release)

            stage = "taking the lock"
            lock = InstanceLock(paths.locks / LOCK_NAME)
            if not lock.acquire():
                raise StartupError(stage, ExitCode.ALREADY_RUNNING, "KYRON Web is already running.")
            cleanup.callback(_quietly, lock.release)

            stage = "checking the runtime folder again"
            paths.verify()
            _refuse_running_original(stage)

            stage = "starting the logs"
            logs = LogManager(paths.logs)
            cleanup.callback(_quietly, logs.shutdown)
            logs.configure()
            cleanup.push(lambda kind, error, trace: _log_end(error, stage))

            stage = "loading the settings"
            settings = _load_settings(paths.settings)
            logs.apply_settings(settings.get("logging", {}))

            stage = "creating EREN"
            eren = create_web_facade(paths)
            cleanup.callback(_quietly, eren.stop)  # also after a start that failed halfway

            stage = "starting EREN"
            eren.start()

            stage = "confirming the start"
            _confirm(eren, stage)
            _LOGGER.info("KYRON Web core started.")
            return WebCore(paths, settings, eren, cleanup.pop_all())
    except StartupError:
        raise
    except Exception as error:
        raise _explained(stage, error) from error


def check_location() -> None:
    """Refuse to run unless every loaded KYRON module comes from KYRON Web's own folder.

    A copy, such as a backup, would share the real runtime folder. A mix is worse: old code without the
    present checks could then use it. Links and other spellings are resolved before comparing.

    Raises:
        StartupError: If a required package is missing, or a module's place is wrong or unknown.
    """
    loaded = [(name, module) for name, module in list(sys.modules.items()) if name.split(".")[0] in _KYRON_PACKAGES]
    present = {name for name, module in loaded if module is not None}
    if not REQUIRED_PACKAGES <= present or not all(_in_its_place(name, module) for name, module in loaded):
        raise StartupError("checking the installation", ExitCode.NOT_ISOLATED,
                           "This is another copy of KYRON Web, or part of it is. It starts only from its own folder.")


def _in_its_place(name: str, module: object) -> bool:
    """Whether ``module``, and where a package looks for its parts, is really in its folder below the app folder."""
    home = APP_FOLDER / name.split(".")[0]
    places = [getattr(module, "__file__", None), *getattr(module, "__path__", ())]
    try:
        return all(Path(place).resolve(strict=True).is_relative_to(home) for place in places)
    except (OSError, TypeError, ValueError, RuntimeError):  # no place, or one that Windows cannot resolve
        return False


def _refuse_running_original(stage: str) -> None:
    if original_kyron_runs():
        raise StartupError(stage, ExitCode.ORIGINAL_RUNNING,
                           "The original KYRON is running. Close it first: only one KYRON may run at a time.")


def _load_settings(path: Path) -> ConfigManager:
    """Load the settings from ``path``; the first start creates them with KYRON Web's own name."""
    settings = ConfigManager(path)
    first_start = not path.exists()
    settings.load()
    if first_start:
        settings.settings.update(application_name=APPLICATION_NAME, organization_name=APPLICATION_NAME)
        settings.save()
    return settings


def _confirm(eren: ErenFacade, stage: str) -> None:
    """A part may log a problem and go on; the start counts only if EREN works and nothing was blocked."""
    if eren.status().state is not FacadeState.IDLE:
        raise StartupError(stage, ExitCode.FAILED, "EREN did not start.")
    if blocked_operations():
        raise StartupError(stage, ExitCode.NOT_ISOLATED,
                           "KYRON Web was stopped, because a part of it tried to use the original KYRON's data.")


def _explained(stage: str, error: Exception) -> StartupError:
    """Return the error for the user; the original's own text may hold a path and is left out."""
    if isinstance(error, PathIsolationError):  # its messages never contain a path
        return StartupError(stage, ExitCode.NOT_ISOLATED, f"KYRON Web was not started while {stage}. {error}")
    if isinstance(error, ConfigurationError):
        return StartupError(stage, ExitCode.FAILED, "KYRON Web's settings file cannot be used. It was not changed.")
    return StartupError(stage, ExitCode.FAILED, f"KYRON Web failed while {stage} ({type(error).__name__}).")


def _log_end(error: BaseException | None, stage: str) -> None:
    """Write the last line while the logs are still open; EREN has already stopped."""
    if error is None:
        _LOGGER.info("KYRON Web core stopped.")
    else:
        _LOGGER.error("KYRON Web start failed while %s: %s.", stage, type(error).__name__)


def _quietly(action: Callable[[], None]) -> None:
    """Run one cleanup; a failure must not hide the reason for the stop or keep the rest from running."""
    try:
        action()
    except Exception as error:  # noqa: BLE001 - recorded, as in ShutdownManager (SM-6)
        _LOGGER.error("KYRON Web cleanup failed: %s.", type(error).__name__)
