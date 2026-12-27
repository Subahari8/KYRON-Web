"""The approved applications of KYRON Web, their ON/OFF settings and the executor that opens them (Web M5-A).

``APPS`` is the whole list: what is not in it cannot be opened. ON means that EREN may open an application when the
user asks for it; OFF means that EREN asks first. The setting is a permission for EREN only. It never changes, ends or
removes the application in Windows.

**Everything is OFF until the user turns it ON** (Owner decision, 2026-12-25). Whatever is wrong with the settings also
means OFF: a missing, damaged or unreadable file never gives a permission. Such a file is not written over; the user is
told, and decides about a new start with everything OFF.

This module is the only one that uses the launcher in ``integrations.windows``. The core gets one ``Applications``: it
can ask about an application and open an allowed address, but it never sees the launcher. Applications are opened by
the executor, on the mission worker. It is the last gate: whatever led to a mission, it opens nothing that is not in the
list, is OFF at this moment or runs already. Outcomes follow what was seen (ADR-005 r9).
"""

from __future__ import annotations

import ctypes
import json
import logging
import os
import threading
from collections.abc import Callable
from dataclasses import dataclass, replace
from enum import Enum
from pathlib import Path

from eren.engines.web import address_allowed
from eren.execution.registry import (
    ActionOutcome,
    ActionResult,
    ExecutorMetadata,
    PartialChanges,
    completed,
    outcome_unknown,
    refused,
)
from eren.learning.operations import Operation, Step
from eren.planning.plan import Action
import integrations.windows.programs as windows
from shared.storage.safe_file import write_safely

_LOGGER = logging.getLogger(__name__)

ENGINE = "WINDOWS"
OPEN, OPEN_ANOTHER, OPEN_HIDDEN, SWITCH = "OPEN", "OPEN_ANOTHER", "OPEN_HIDDEN", "SWITCH"
FORMAT, FORMAT_VERSION = "kyron-apps", 2  # version 1, of the first test version, had everything ON without being asked

APPS: dict[str, str] = {  # the identifier in ``integrations.windows.programs`` and the name for the user
    "openshot": "OpenShot",
    "blender": "Blender",
    "brave": "Brave",
    "obs": "OBS Studio",
    "vscode": "Visual Studio Code",
    "explorer": "File Explorer",
    "notepad": "Notepad",
    "calculator": "Calculator",
    "camera": "Windows Camera",
    "epic": "Epic Games Launcher",
    "steam": "Steam",
    "vlc": "VLC media player",
    "settings": "Windows Settings",
    "taskmanager": "Task Manager",
    "ndm": "Neat Download Manager",
}

BEHIND = " It opened behind this window: Windows did not let me put it in front."
NOT_IN_FRONT = "Windows did not let me put {name} in front, so please click its button in the taskbar."
NO_WINDOW_NOW = ("{name} is running already, but I see no main window of it. It may still be starting, or be beside the "
                 "clock. I did not start it a second time.")
UNCLEAR = ("A program with the file name of {name} is running, but Windows does not tell me which one it is. So that nothing "
           "is started twice, I opened nothing.")


# what EREN can learn from: fixed names for problems. A stop by the user, a program that is OFF or missing are none.
NO_WINDOW, ONLY_MESSAGE, ENDED, NOT_STARTED = "no window", "only a message", "ended", "not started"
HIDDEN, NOT_FRONT = "runs without a window", "not in front"
_PROBLEMS = {windows.Launch.NO_WINDOW: NO_WINDOW, windows.Launch.MESSAGE: ONLY_MESSAGE, windows.Launch.ENDED: ENDED}
LOOK_LONGER_SECONDS, LOOK_HIDDEN_SECONDS, MOST_LOOK_SECONDS = 45.0, 20.0, 90.0

# -- the settings --------------------------------------------------------------------------------------------


class Condition(Enum):
    """What the settings file is worth. Only with ``GOOD`` can an application be ON or be changed."""

    GOOD = "good"
    MISSING = "missing"
    OUTDATED = "outdated"
    DAMAGED = "damaged"
    UNREADABLE = "unreadable"  # it cannot be opened now; it may be good


_SAFE = "For safety every application counts as OFF; nothing was removed from Windows."
NOTES = {
    Condition.MISSING: f"The file with your application settings has disappeared. {_SAFE}",
    Condition.OUTDATED: f"Your application settings come from an earlier test version, which turned everything ON without "
                        f"asking you. {_SAFE}",
    Condition.DAMAGED: f"The file with your application settings is damaged. {_SAFE}",
    Condition.UNREADABLE: f"Your application settings cannot be read now. {_SAFE} The file was not changed. Close other "
                          "programs that may use it, and open this window again.",
}
FIRST = "No saved settings were found at this start, so every application is OFF. This is normal at the first start."
CAN_RESET = frozenset({Condition.MISSING, Condition.OUTDATED, Condition.DAMAGED})


class SettingsProblem(Exception):
    """The settings were not changed; the message is safe to show."""


class AppSettings:
    """Which applications EREN may open without asking. Safe to use from several threads."""

    def __init__(self, path: Path) -> None:
        """Use the file ``path``; nothing is read or written yet."""
        self._path = path
        self._lock = threading.Lock()
        self._first = False  # the file was made at this start

    def begin(self) -> None:
        """At the start of KYRON: without a file, make one with everything OFF. An existing one is never touched."""
        with self._lock:
            if self._read()[0] is not Condition.MISSING:
                return
            try:
                self._write(frozenset())
                self._first = True
            except OSError as error:
                _LOGGER.error("The application settings could not be made: %s.", type(error).__name__)

    def is_on(self, app: str) -> bool:
        """Whether EREN may open ``app`` without asking; read anew every time."""
        return app in self.look()[1]

    def look(self) -> tuple[Condition, frozenset[str]]:
        """Return what the file is worth and which applications are ON."""
        with self._lock:
            return self._read()

    def note(self, condition: Condition) -> str:
        """Return what the user should know about the settings, or an empty text."""
        return NOTES.get(condition, FIRST if self._first else "")

    def set(self, app: str, on: bool) -> None:
        """Turn one application ON or OFF; no other one changes.

        Raises:
            KeyError: If ``app`` is not in the list.
            SettingsProblem: If the present settings cannot be read completely, or the new ones cannot be saved. The
                file is then as it was.
        """
        if app not in APPS:
            raise KeyError(app)
        with self._lock:
            condition, now = self._read()
            if condition is not Condition.GOOD:
                raise SettingsProblem(NOTES[condition])
            self._save(now | {app} if on else now - {app})
            self._first = False
        _LOGGER.info("Application %s is now %s for EREN.", app, "ON" if on else "OFF")

    def reset(self) -> None:
        """Start again with everything OFF, only because the user wants it. An unusable file is kept beside the new one.

        Raises:
            SettingsProblem: If the settings are good, cannot be read now, or cannot be replaced.
        """
        with self._lock:
            condition, _ = self._read()
            if condition not in CAN_RESET:
                raise SettingsProblem(NOTES.get(condition, "The application settings are fine. Nothing was changed."))
            if condition is not Condition.MISSING:
                try:
                    os.replace(self._path, self._path.with_name("apps.unusable.json"))
                except OSError:
                    raise SettingsProblem("The unusable file could not be put aside. Nothing was changed.") from None
            self._save(frozenset())
        _LOGGER.warning("The application settings were %s; the user started again with everything OFF.", condition.value)

    def _save(self, on: frozenset[str]) -> None:
        try:
            self._write(on)
        except OSError as error:
            _LOGGER.error("The application settings could not be saved: %s.", type(error).__name__)
            raise SettingsProblem("The setting could not be saved. Nothing was changed.") from None

    def _write(self, on: frozenset[str]) -> None:
        content = {"format": FORMAT, "format_version": FORMAT_VERSION, "apps": {app: app in on for app in APPS}}
        write_safely(self._path, json.dumps(content, indent=1).encode("utf-8"))

    def _read(self) -> tuple[Condition, frozenset[str]]:
        """Read the whole file; anything but a complete one gives no permission at all."""
        nothing: frozenset[str] = frozenset()
        try:
            content = self._path.read_bytes()
        except FileNotFoundError:
            return Condition.MISSING, nothing
        except OSError as error:
            _LOGGER.warning("The application settings cannot be read (%s).", type(error).__name__)
            return Condition.UNREADABLE, nothing
        try:
            data = json.loads(content.decode("utf-8"))
        except (ValueError, RecursionError):
            return Condition.DAMAGED, nothing
        if not isinstance(data, dict) or data.get("format") != FORMAT:
            return Condition.DAMAGED, nothing
        if data.get("format_version") == 1:
            return Condition.OUTDATED, nothing
        apps = data.get("apps")
        if data.get("format_version") != FORMAT_VERSION or not isinstance(apps, dict) or set(apps) != set(APPS) or any(
                type(on) is not bool for on in apps.values()):
            return Condition.DAMAGED, nothing
        return Condition.GOOD, frozenset(app for app, on in apps.items() if on)


# -- the executor ----------------------------------------------------------------------------------------------


class AppExecutor:
    """Opens an approved application or brings it to the front, on the mission worker."""

    def __init__(self, programs: windows.Programs, settings: AppSettings) -> None:
        self._programs, self._settings = programs, settings
        self._stop = threading.Event()

    @property
    def metadata(self) -> ExecutorMetadata:
        return ExecutorMetadata(engine=ENGINE, name="Windows applications", contract_version="1", action_timeout=60.0)

    @property
    def capabilities(self) -> frozenset[str]:
        return frozenset({OPEN, OPEN_ANOTHER, OPEN_HIDDEN, SWITCH})

    def next_stop(self) -> threading.Event:
        """Return the sign that ends the waiting of the next action. Each has its own, so that none stops another."""
        self._stop = threading.Event()
        return self._stop

    def execute(self, action: Action) -> ActionResult:
        """Do one action. Only the identifier in it is used, and only if it is in the list and ON."""
        stop = self._stop
        app = dict(action.details).get("app")
        if action.action not in self.capabilities or not isinstance(app, str) or app not in APPS:
            return refused("That is not one of the approved applications, so nothing was opened.")
        name = APPS[app]
        if not self._settings.is_on(app):
            return refused(f"{name} is OFF for EREN, so nothing was opened.")
        if stop.is_set():
            return told(name, windows.LaunchResult(windows.Launch.NOT_STARTED))
        if action.action == SWITCH:
            in_front = self._programs.switch(app)
            if in_front is None:
                return refused(f"{name} has no open window any more, so nothing was done.")
            if in_front:
                return completed(f"{name} is in front now.")
            return ActionResult(ActionOutcome.FAILED, NOT_IN_FRONT.format(name=name), PartialChanges.NO, problem=NOT_FRONT)
        if action.action == OPEN_HIDDEN and not windows.PROGRAMS[app].hidden:
            return refused(f"{name} cannot run without its window, so nothing was opened.")
        if action.action in (OPEN, OPEN_HIDDEN):
            running = self._programs.running(app)
            if running is windows.Running.WINDOW:
                return refused(f"{name} has been opened meanwhile, so I did not start it a second time.")
            if running is not windows.Running.NO and not self._programs.shows_itself_again(app):
                if running is windows.Running.UNCLEAR:
                    return refused(UNCLEAR.format(name=name))
                return replace(refused(NO_WINDOW_NOW.format(name=name)), problem=HIDDEN)
        return told(name, self._programs.start(app, another=action.action == OPEN_ANOTHER, stop=stop, hidden=action.action == OPEN_HIDDEN))

    def operation(self, action: Action) -> Operation | None:
        """Describe ``action``, so that EREN can learn from it. Every step here only looks or asks for the front: none starts a program."""
        app = dict(action.details).get("app")
        if not isinstance(app, str) or app not in APPS or action.action == OPEN_HIDDEN:  # there is no window to learn about
            return None
        name, stop = APPS[app], self._stop

        def look(least: float) -> Callable[[float], ActionResult]:
            return lambda known: told(name, self._programs.look_again(app, min(max(least, known * 1.5), MOST_LOOK_SECONDS), stop), again=True)
        longer = Step("look longer", "look longer for its window", look(LOOK_LONGER_SECONDS), cause="The window came only after {seconds} seconds")
        hidden = Step("look longer", "look longer for its window", look(LOOK_HIDDEN_SECONDS), cause="It was still starting; the window came after {seconds} seconds")
        problems = {NO_WINDOW: f"{name} shows no window after it was started", ONLY_MESSAGE: f"{name} shows only a message or start window",
                    ENDED: f"{name} ends with an error right after it was started", NOT_STARTED: f"Windows cannot start {name}",
                    HIDDEN: f"{name} runs, but shows no window", NOT_FRONT: f"The window of {name} does not come to the front"}
        steps = {} if action.action == OPEN_ANOTHER else {  # there an older window would look like the new one
            NO_WINDOW: (longer,), ONLY_MESSAGE: (longer,), HIDDEN: (hidden,),
            NOT_FRONT: (Step("once more", "ask for the front once more", lambda _: self.execute(action), lasting=False),)}
        return Operation(app, name, {"blender": "Blender", "openshot": "Video editing"}.get(app, "Windows"), problems, steps, version=lambda: self._programs.version(app), lasts=action.action == OPEN)

    def shutdown(self) -> None:
        """Nothing to stop: KYRON never closes an application."""


def told(name: str, result: windows.LaunchResult, *, again: bool = False) -> ActionResult:
    """Say what was seen after a start, and nothing more. ``again``: only looked again, a window of a program that was started before."""
    kind, seen = result.kind, windows.Launch
    if kind is seen.WINDOW:
        return completed(f"{name} is open.{'' if result.in_front else BEHIND}")
    if kind is seen.HIDDEN:
        return completed(f"{name} runs in the background.")
    if kind is seen.HANDED_OVER:
        return completed(f"The address was given to {name}.")
    unknown = {
        seen.NO_WINDOW: f"Windows started {name}, but I have not seen a new window of it. Please have a look: it may still "
                        "be starting, or have used a window that was open already.",
        seen.MESSAGE: f"{name} started, but I see only a message or start window of it, not its main window. Please have a "
                      "look at what it says.",
        seen.ENDED: f"The file of {name} ended with the error code {result.code}, and I have not seen a window. {name} "
                    "is probably not open. Please have a look.",
        seen.CANCELLED: f"I stopped waiting for {name}. Windows had been asked to open it already, so it may still open. I "
                        "closed nothing.",
        seen.ABANDONED: f"KYRON is stopping, so I did not wait for {name}.",
    }
    if again and kind is seen.NO_WINDOW:
        return replace(outcome_unknown(f"I still see no window of {name}. Please have a look: it may need even longer, or not run any more."), problem=NO_WINDOW)
    if kind in unknown:
        return replace(outcome_unknown(unknown[kind]), problem=_PROBLEMS.get(kind, ""))
    not_done = {
        seen.NOT_STARTED: f"You stopped me before I opened {name}, so nothing was opened.",
        seen.MISSING: _obstacle(name, windows.Presence.MISSING),
        seen.INVALID: _obstacle(name, windows.Presence.INVALID),
        seen.INACCESSIBLE: _obstacle(name, windows.Presence.INACCESSIBLE),
        seen.DENIED: f"Windows denied access to {name}, so it was not opened.",
        seen.NEEDS_ADMIN: f"{name} asks for administrator rights. I do not use them, so please open it yourself.",
    }
    if kind in not_done:
        return refused(not_done[kind])
    reason = ctypes.FormatError(result.code).strip() if result.code else "no reason given"
    return replace(refused(f"Windows could not start {name}: {reason} (error {result.code})."), problem=NOT_STARTED)


def _obstacle(name: str, presence: windows.Presence) -> str:
    return {
        windows.Presence.INSTALLED: "",
        windows.Presence.MISSING: f"{name} is not installed at its usual place on this computer, so nothing was opened.",
        windows.Presence.INVALID: f"What I found in the place of {name} is not a proper program file, so nothing was opened.",
        windows.Presence.INACCESSIBLE: f"{name} seems to be installed, but Windows does not let me read its program file, so "
                                       "nothing was opened.",
    }[presence]


# -- what the core may use ---------------------------------------------------------------------------------------


@dataclass(frozen=True)
class AppState:
    """What the page shows about one application."""

    id: str
    name: str
    on: bool  # EREN may open it without asking
    presence: str  # installed, missing, invalid or inaccessible


@dataclass(frozen=True)
class AppsView:
    """What the page shows about all of them."""

    apps: tuple[AppState, ...]
    note: str = ""  # what the user should know about the settings
    usable: bool = True  # the settings can be changed
    can_reset: bool = False  # the user may start again with everything OFF


class Now(Enum):
    """Whether an application is open."""

    CLOSED = "closed"  # or it runs without a window and shows itself when it is started again
    OPEN = "open"
    HIDDEN = "hidden"  # it runs without a window, perhaps it is still starting; it must not be started a second time
    NOT_VISIBLE = "not visible"  # perhaps it runs


class Applications:
    """The approved applications for the core: questions, permissions and one address. It hands out no launcher."""

    def __init__(self, path: Path, programs: windows.Programs | None = None) -> None:
        """Use the settings file ``path``; nothing is read or started yet. A test hands over ``programs``."""
        self._programs = programs if programs is not None else windows.Programs()
        self._settings = AppSettings(path)
        self._executor = AppExecutor(self._programs, self._settings)

    @property
    def executor(self) -> AppExecutor:
        """For the registry of the Mission Manager."""
        return self._executor

    def begin(self) -> None:
        """Called at the start of KYRON."""
        self._settings.begin()

    def close(self) -> None:
        """KYRON stops: wait for nothing any more, and start nothing."""
        self._programs.close()

    def next_stop(self) -> threading.Event:
        """Return the sign with which the user ends the waiting of the next action."""
        return self._executor.next_stop()

    def view(self) -> AppsView:
        """Return everything for the page."""
        condition, on = self._settings.look()
        apps = tuple(AppState(app, name, app in on, self._programs.presence(app).value) for app, name in APPS.items())
        return AppsView(apps, self._settings.note(condition), condition is Condition.GOOD, condition in CAN_RESET)

    def set_on(self, app: str, on: bool) -> None:
        """Change one permission. Raises as ``AppSettings.set``."""
        self._settings.set(app, on)

    def reset(self) -> None:
        """Start again with everything OFF. Raises as ``AppSettings.reset``."""
        self._settings.reset()

    def is_on(self, app: str) -> bool:
        """Whether EREN may open ``app`` without asking."""
        return self._settings.is_on(app)

    def settings_problem(self) -> str:
        """Return why no permission can be read or given now, or an empty text."""
        return NOTES.get(self._settings.look()[0], "")

    def obstacle(self, app: str) -> str:
        """Return why ``app`` cannot be opened on this computer, or an empty text."""
        return _obstacle(APPS[app], self._programs.presence(app))

    def now(self, app: str) -> tuple[Now, str]:
        """Return whether ``app`` is open, and what to say if it runs without a visible window."""
        running = self._programs.running(app)
        if running is windows.Running.WINDOW:
            return Now.OPEN, ""
        if running is windows.Running.NO or self._programs.shows_itself_again(app):
            return Now.CLOSED, ""
        if running is windows.Running.UNCLEAR:
            return Now.NOT_VISIBLE, UNCLEAR.format(name=APPS[app])
        return Now.HIDDEN, NO_WINDOW_NOW.format(name=APPS[app])

    def can_open_another(self, app: str) -> bool:
        """Whether ``app`` can reliably open another window while one is open."""
        return windows.PROGRAMS[app].another is not None

    def show_code(self, folder: Path, file: Path | None, line: int) -> bool:
        """Show the user's project in Visual Studio Code: only for a button that the user has pressed, which is the yes."""
        return self._programs.show_code(folder, file, line)

    def open_address(self, address: str) -> ActionResult:
        """Give a web address to Brave, if it is allowed and Brave is ON."""
        if not address_allowed(address):
            return refused("That address is not allowed, so nothing was opened.")
        if not self._settings.is_on("brave"):
            return refused(f"{APPS['brave']} is OFF for EREN, so nothing was opened.")
        return told(APPS["brave"], self._programs.start("brave", address=address))
