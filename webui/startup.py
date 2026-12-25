"""Start the KYRON Web core in one fixed order (M1 steps 3 and 5; M3).

1. the installation is the real one   2. the guard for the original KYRON   3. the original is not running
4. nobody else has access to the program and the data, and the folders are the same as last time
5. the runtime folder   6. the lock   7. access, paths and original once more   8. logs   9. the last session and
the saved data   10. settings   11. EREN is created   12. EREN is started   13. the start is confirmed

Nothing is written before stage 5, except one line in ``logs\\start-refused.log`` if stage 4 or 7 refuses
the access. No log, setting or store is opened before stage 7 has passed. If a
stage fails, no later one runs, and ``webui.shutdown`` gives back what was taken, as in a normal stop.

Messages for the user and the log name the stage and the kind of problem, never a path or a
file's content (ADR-011 D16). There is no server, page or AI here.
"""

from __future__ import annotations

import logging
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import IntEnum
from pathlib import Path

from desktop.system.log_manager import LogManager
from eren.core.contracts import FacadeState
from eren.core.facade import ErenFacade
from eren.core.web_backups import ManagedBackups
from eren.core.web_composition import create_web_facade
from shared.configuration.config_manager import ConfigManager, ConfigurationError
from shared.configuration import experimental_paths
from shared.configuration.experimental_paths import LOCK_NAME, ExperimentalPaths, start_paths
from shared.configuration.folder_permissions import check_folders, check_private
from shared.configuration.original_guard import PathIsolationError, blocked_operations, install_original_guard
from webui.diagnostics import describe, note_refusal
from webui.instance_lock import InstanceLock
from webui.original_process import original_kyron_runs
from webui.recovery import MARKER_NAME, RecoveryError, Session, attempt_copies, keep_copies, keep_settings, recover
from webui.shutdown import POLL_SECONDS, Shutdown, StopReport, StopRequest

_LOGGER = logging.getLogger(__name__)

APPLICATION_NAME = "KYRON Web"
APP_FOLDER = Path(r"C:\KYRON_WEB\app")  # written here, not taken from a module that is itself checked
REQUIRED_PACKAGES = frozenset({"webui", "eren", "shared", "desktop"})
ACCESS_HELP = "Nothing was changed. See tools\\permissions\\README.md."
_KYRON_PACKAGES = REQUIRED_PACKAGES | {"integrations"}  # EREN's code loads it; nothing in it is started


class ExitCode(IntEnum):
    """What ``python -m webui`` returns."""

    OK = 0
    FAILED = 1
    NOT_ISOLATED = 2
    ALREADY_RUNNING = 3
    ORIGINAL_RUNNING = 4
    WORK_UNFINISHED = 5  # EREN did not finish in time; its work ended with the program
    CLEANUP_FAILED = 6  # stopped, but something could not be given back properly
    RUNTIME_ERROR = 7  # an unexpected error while running; stopped in the controlled way
    PORT_UNAVAILABLE = 8  # the local server could not have its port; stopped in the controlled way


class StartupError(RuntimeError):
    """The core was not started; the message is safe to show.

    Everything taken was given back, unless ``work_left``: then EREN did not finish in time, and the
    program must end now, which frees the lock.
    """

    def __init__(self, stage: str, code: ExitCode, message: str) -> None:
        super().__init__(message)
        self.stage, self.code, self.work_left = stage, code, False
        self.recovery: tuple[str, ...] = ()  # the recovery report, if nobody was informed yet


@dataclass(frozen=True)
class WebCore:
    """The started core."""

    paths: ExperimentalPaths
    settings: ConfigManager
    eren: ErenFacade
    recovery: tuple[str, ...]  # the recovery report: one sentence for each thing found or done
    _request: StopRequest = field(repr=False)
    _shutdown: Shutdown = field(repr=False)

    @property
    def stop_requested(self) -> bool:
        """Whether somebody asked for the stop."""
        return self._request.requested

    def request_stop(self) -> None:
        """Ask for the stop and return at once; from any thread, any number of times."""
        self._request.set()

    @property
    def failure(self) -> str | None:
        """The unexpected error that makes KYRON Web stop, without its own words."""
        return self._shutdown.failure

    def fail(self, error: Exception) -> None:
        """Record an unexpected ``error``; then call ``stop()``."""
        self._shutdown.fail(describe(error))

    def wait(self) -> None:
        """Return once the stop has been asked for or EREN has lost a part; then call ``stop()``."""
        while not self._request.requested:
            lost = self._shutdown.lost_worker()
            if lost is not None:
                self._shutdown.fail(f"{lost} has ended")
                return
            time.sleep(POLL_SECONDS)

    def stop(self) -> StopReport:
        """Stop EREN, close the logs, free the folders and then the lock; it runs only once.

        If the report says that EREN did not finish, the program must end: the lock is kept until then.

        Raises:
            RuntimeError: If called on one of EREN's threads; they use ``request_stop()``.
        """
        return self._shutdown.run(logging.INFO, "KYRON Web core stopped.")


def start(request: StopRequest | None = None, inform: Callable[[tuple[str, ...]], None] | None = None) -> WebCore:
    """Run every stage in order and return the started core.

    Args:
        request: Asked by Ctrl+C or the application; a new one if omitted. It does not interrupt the start.
        inform: Gets the recovery report before EREN is made, so before it can use an empty replacement.

    Raises:
        StartupError: If a stage failed. Its cause is the original error.
    """
    stage = "checking the installation"
    taken = Shutdown()
    recovery: list[str] = []
    informed = False
    try:
        check_location()

        stage = "turning on the guard for the original KYRON"
        install_original_guard()

        stage = "looking for a running original KYRON"
        _refuse_running_original(stage)

        stage = "checking who has access"
        check_access()

        stage = "preparing the runtime folder"
        paths = taken.paths = start_paths()

        stage = "taking the lock"
        lock = InstanceLock(paths.locks / LOCK_NAME)
        if not lock.acquire():
            raise StartupError(stage, ExitCode.ALREADY_RUNNING, "KYRON Web is already running.")
        taken.lock = lock

        stage = "checking the runtime folder again"
        paths.verify()
        check_data(paths.runtime)  # now nobody can exchange the folders any more
        _refuse_running_original(stage)

        stage = "starting the logs"
        logs = taken.logs = LogManager(paths.logs)
        logs.configure()
        taken.use_logs()

        stage = "checking the saved data"
        session = Session(paths.locks / MARKER_NAME)
        recovery = session.report
        session.begin()
        taken.session = session
        recover(paths, session)
        _clean_backups(paths, session)

        stage = "loading the settings"
        settings = _load_settings(paths)
        logs.apply_settings(settings.get("logging", {}))

        attempt_copies(keep_settings, paths, recovery)
        attempt_copies(keep_copies, paths, recovery)

        stage = "reporting the recovery"
        _log_recovery(recovery)
        if inform is not None:
            inform(tuple(recovery))
        informed = True

        stage = "creating EREN"
        taken.keep_copies = lambda: keep_copies(paths)
        eren = taken.eren = create_web_facade(paths)

        stage = "starting EREN"
        with taken.watch_workers():
            eren.start()

        stage = "confirming the start"
        _confirm(eren, stage)
        session.started()
        _LOGGER.info("KYRON Web core started.")
        return WebCore(paths, settings, eren, tuple(recovery), request or StopRequest(), taken)
    except BaseException as error:
        if taken.logging_ready and not informed:
            _log_recovery(recovery)
        report = taken.run(logging.ERROR, f"KYRON Web start failed while {stage}: {describe(error)}.")
        if not isinstance(error, Exception):
            raise
        problem = error if isinstance(error, StartupError) else _explained(stage, error)
        problem.work_left, problem.recovery = not report.eren_finished, () if informed and inform else tuple(recovery)
        if problem is error:
            raise
        raise problem from error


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


def check_access() -> None:
    """Refuse to run if another account can use the program or the data, or a data folder is not the known one.

    Raises:
        StartupError: If so. Nothing is repaired; a short note is left in the log folder.
    """
    check_program()
    check_data(experimental_paths.RUNTIME_ROOT)


def check_program() -> None:
    """Refuse a program folder that others can use: whoever changes the code can do whatever the user can."""
    _refuse_access("the program folder", lambda: check_private(APP_FOLDER))


def check_data(runtime: Path, *, known: bool = True) -> None:
    """Refuse a runtime folder that others can use, now or through the folder above it, or that is another one.

    ``known=False``: the user says that the present folders are the right ones.
    """
    _refuse_access("the data folder", lambda: check_private(runtime.parent, everything=False))
    if known:
        _refuse_access("the data folder", lambda: check_folders(runtime))
    if runtime.exists():
        _refuse_access("the data folder", lambda: check_private(runtime))


def _refuse_access(where: str, check: Callable[[], None]) -> None:
    try:
        check()
    except PathIsolationError as error:
        message = f"KYRON Web was not started: the check of {where} failed. {error} {ACCESS_HELP}"
        note_refusal(experimental_paths.RUNTIME_ROOT / "logs", message)
        raise StartupError("checking who has access", ExitCode.NOT_ISOLATED, message) from error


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


def _log_recovery(recovery: list[str]) -> None:
    for line in recovery:
        _LOGGER.warning("Recovery: %s", line)


def _clean_backups(paths: ExperimentalPaths, session: Session) -> None:
    """Take forgotten facts out of backups that could not be cleaned before; a drive may be connected again."""
    backups = ManagedBackups(paths)
    waiting = backups.waiting()
    if backups.damage_kept:
        session.tell("The list of forgotten facts was damaged. The damaged file is kept in backups\\damaged.")
    if waiting:
        done = backups.clean()
        if done.cleaned:
            session.tell("Forgotten data was removed from backups that could not be cleaned before.")
        if backups.in_doubt:
            session.tell("The list of forgotten facts and its copy were damaged. Backups may still hold facts that you "
                         "forgot earlier. To remove everything from them that EREN does not remember now: python -m "
                         "webui.maintenance backup clean unremembered")
        elif done.left:
            session.tell("A backup may still hold forgotten data, because it cannot be reached or judged now.")


def _load_settings(paths: ExperimentalPaths) -> ConfigManager:
    """Load the settings; the first start creates them with KYRON Web's own name.

    Raises:
        StartupError: If they are damaged. They hold the user's choices, so they are not replaced here.
    """
    settings = ConfigManager(paths.settings)
    first_start = not paths.settings.exists()
    try:
        settings.load()
    except (ConfigurationError, ValueError, RecursionError) as error:
        copy = paths.backups / paths.settings.name
        help_text = f" To use the last good copy, copy {copy.relative_to(paths.runtime)} to the config folder." if (
            copy.exists()) else ""
        raise StartupError("loading the settings", ExitCode.FAILED,
                           f"KYRON Web's settings file cannot be used. It was not changed.{help_text}") from error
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
    if isinstance(error, RecoveryError):
        return StartupError(stage, ExitCode.FAILED, str(error))
    if isinstance(error, ConfigurationError):
        return StartupError(stage, ExitCode.FAILED, "KYRON Web's settings file cannot be used. It was not changed.")
    return StartupError(stage, ExitCode.FAILED, f"KYRON Web failed while {stage} ({type(error).__name__}).")
