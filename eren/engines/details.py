"""What this computer is and how it is looked after, for EREN (Web SY-6 to SY-11). Looking changes nothing.

The active power plan is changed only by an action for which the user has just said yes, and it can be changed back. Windows' own windows are only opened; what they
do is the user's. Nothing that is read is saved or logged.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path

from eren.execution.registry import ActionResult, ExecutorMetadata, completed, refused
from eren.planning.plan import Action
from integrations.windows.details import PAGES, TOOLS, Details, Driver, Power, PowerPlan, WindowsDetails

__all__ = ["ENGINE", "USE", "WINDOWS_TOOLS", "ComputerDetails", "Details", "Driver", "Power", "PowerPlan"]
_LOGGER = logging.getLogger(__name__)
ENGINE, USE = "POWERPLAN", "USE"
WINDOWS_TOOLS = frozenset((*PAGES, *TOOLS))
NOT_AGREED = "That needs a clear yes first, so nothing was changed."
NOT_CHANGED = "Windows did not let me change the power plan, so it is as before."
FRESH_SECONDS = 10.0  # so long several questions share one look


class PowerPlanExecutor:
    """Changes the active power plan, on the mission worker."""

    def __init__(self, windows: WindowsDetails) -> None:
        self._windows, self._guard = windows, threading.Lock()
        self._agreed = ""
        self._closed = False

    @property
    def metadata(self) -> ExecutorMetadata:
        return ExecutorMetadata(engine=ENGINE, name="Power plan", contract_version="1", action_timeout=20.0)

    @property
    def capabilities(self) -> frozenset[str]:
        return frozenset({USE})

    def agree(self, code: str) -> None:
        """The user has said yes to exactly this plan; it counts once."""
        with self._guard:
            self._agreed = code

    def execute(self, action: Action) -> ActionResult:
        with self._guard:
            agreed, self._agreed = self._agreed, ""
        if action.action != USE or action.details or not agreed or self._closed:
            return refused(NOT_AGREED)
        worked = self._windows.use_plan(agreed)
        _LOGGER.info("The power plan was %schanged.", "" if worked else "not ")
        return completed("Changed.") if worked else refused(NOT_CHANGED)

    def shutdown(self) -> None:
        """KYRON stops."""
        self._closed = True


@dataclass(frozen=True)
class _Look:
    at: float
    details: Details


class ComputerDetails:
    """What EREN and the page may know of it. Safe to use from several threads."""

    def __init__(self, logs: Path, backups: Path, windows: WindowsDetails | None = None, *, clock: Callable[[], float] = time.monotonic) -> None:
        """``logs`` are KYRON's own, ``backups`` the folder with the backups of KYRON. Nothing is read yet."""
        self._logs, self._backups, self._windows, self._clock = logs, backups, windows if windows is not None else WindowsDetails(), clock
        self.executor = PowerPlanExecutor(self._windows)
        self._guard = threading.Lock()
        self._look: _Look | None = None
        self.changed: Callable[[], None] = lambda: None
        self.news = 0

    def details(self) -> Details:
        """Return what Windows tells now."""
        with self._guard:
            if self._look is None or self._clock() - self._look.at > FRESH_SECONDS:
                self._look = _Look(self._clock(), self._windows.read())
            return self._look.details

    def logs_size(self) -> int | None:
        """Return how large KYRON's logs are, in bytes."""
        try:
            return sum(path.stat().st_size for path in self._logs.iterdir() if path.is_file())
        except OSError:
            return None

    def last_backup(self) -> str:
        """Return the day on which the newest backup of KYRON was made (YYYY-MM-DD), or an empty text."""
        newest = 0.0
        try:
            with os.scandir(self._backups) as entries:
                for entry in entries:
                    if entry.is_dir(follow_symlinks=False) and Path(entry.path, "SHA256SUMS.txt").is_file():
                        newest = max(newest, Path(entry.path, "SHA256SUMS.txt").stat().st_mtime)
        except OSError:
            return ""
        return datetime.fromtimestamp(newest).strftime("%Y-%m-%d") if newest else ""

    def agree(self, code: str) -> bool:
        """The user has said yes to this power plan; return ``False`` if there is none like it."""
        if not any(one.code == code for one in self.details().power.plans):
            return False
        self.executor.agree(code)
        return True

    def plan_changed(self) -> None:
        """The power plan was changed: the page shows it."""
        with self._guard:
            if self._look is not None:
                self._look = replace(self._look, at=float("-inf"))
        self.news += 1
        self.changed()

    def open_tool(self, name: str) -> bool:
        """Open one of Windows' own windows."""
        if name not in WINDOWS_TOOLS:
            raise ValueError("no such window")
        return self._windows.open_tool(name)
