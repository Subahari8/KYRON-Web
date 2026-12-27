"""A stand-in for Windows in the tests of Web M5-A: invented program files, windows and starts. It starts nothing."""

from __future__ import annotations

from pathlib import Path

from eren.engines.apps import APPS, Applications
from integrations.windows.programs import PROGRAMS, Folder, Look, Process, Programs


class FakeProcess(Process):
    def __init__(self, code: int | None = None) -> None:
        super().__init__()
        self.code = code

    def exit_code(self) -> int | None:
        return self.code


class FakeWindows:
    """The functions of ``WindowsApi`` over a temporary folder. A started program shows one new window at once."""

    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        self.started: list[tuple[str, list[str]]] = []  # every start: the file or identity, and the arguments
        self.shown: list[tuple[int, Path | None, str, str]] = []  # window, file, identity, class; the last used first
        self.packages: set[str] = set()
        self.background: list[Path] = []  # programs that run without a window
        self.nameless: set[str] = set()  # file names of running programs whose place Windows does not tell
        self.asleep: set[str] = set()  # Store applications that run without a window
        self.looks: dict[int, Look] = {}  # of windows that are no main window
        self.cloaked: set[int] = set()
        self.next_look = Look.MAIN  # of the window that a start shows
        self.no_list = False  # Windows gives no list of programs
        self.error: OSError | None = None  # Windows refuses the start with it
        self.shows = True  # a start leads to a window
        self.code: int | None = None  # what the started program ends with
        self.may_come_to_front = True
        self.plain_request_works = True  # often it does not, and only minimising and restoring helps
        self.shows_late = 0  # looks at the windows before the new one appears
        self.front = 0
        self.versions: dict[str, str] = {}  # by the name of the file
        self.next = 100

    def install(self, name: str) -> Path | None:
        """Make the application ``name`` look installed; return its file."""
        program = PROGRAMS[name]
        if program.store:
            self.packages.add(program.store.partition("!")[0])
            return None
        folder, below = program.places[0]
        path = self.root / folder.name / below.replace("*", "4.5")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"MZ invented")
        return path

    def open(self, name: str) -> int:
        """Show a window of ``name``; return it."""
        program = PROGRAMS[name]
        path = None if program.store else self.install(name)
        return self._show(path, program.store, program.window_class or "Invented")

    def _show(self, path: Path | None, identity: str, kind: str) -> int:
        self.next += 1
        if self.next_look is not Look.MAIN:
            self.looks[self.next] = self.next_look
        self.shown.insert(0, (self.next, path, identity, kind))
        return self.next

    def folder(self, folder: Folder) -> Path | None:
        return self.root / folder.name

    def has_package(self, family: str) -> bool:
        return family in self.packages

    def version(self, path: Path) -> str:
        return self.versions.get(path.name, "")

    def spawn(self, path: Path, arguments: list[str]) -> Process:
        return self._start(str(path), path, "", arguments)

    def activate(self, identity: str) -> Process:
        return self._start(identity, None, identity, [])

    def _start(self, what: str, path: Path | None, identity: str, arguments: list[str]) -> Process:
        self.started.append((what, arguments))
        if self.error is not None:
            raise self.error
        if "--minimize-to-tray" in arguments and path is not None:
            self.background.append(path)
        elif self.shows and not any(one.startswith("https://") for one in arguments):
            kind = "CabinetWClass" if path and path.name == "explorer.exe" else "Invented"
            if self.shows_late:
                self.waiting = (path, identity, kind)
            else:
                self._show(path, identity, kind)
        return FakeProcess(self.code)

    def running(self, file_name: str) -> list[Path | None]:
        if self.no_list:
            raise OSError("invented")
        shown = [path for _, path, _, _ in self.shown if path is not None]
        found: list[Path | None] = [one for one in (*shown, *self.background) if one.name.lower() == file_name.lower()]
        return found + [None] * (file_name.lower() in {name.lower() for name in self.nameless})

    def runs_identity(self, identity: str) -> bool:
        return identity in self.asleep or any(one == identity for _, _, one, _ in self.shown)

    def look_of(self, window: int) -> Look:
        return self.looks.get(window, Look.MAIN)

    def is_cloaked(self, window: int) -> bool:
        return window in self.cloaked

    def windows(self) -> list[int]:
        if self.shows_late and hasattr(self, "waiting"):
            self.shows_late -= 1
            if not self.shows_late:
                self._show(*self.waiting)
        return [window for window, *_ in self.shown]

    def _of(self, window: int) -> tuple[int, Path | None, str, str]:
        return next(one for one in self.shown if one[0] == window)

    def class_of(self, window: int) -> str:
        return self._of(window)[3]

    def program_of(self, window: int) -> Path | None:
        return self._of(window)[1]

    def identity_of(self, window: int) -> str:
        return self._of(window)[2]

    def in_front(self) -> int:
        return self.front

    def bring(self, window: int) -> None:
        if self.may_come_to_front and self.plain_request_works:
            self.front = window

    def show_again(self, window: int) -> None:
        if self.may_come_to_front:
            self.front = window


class Clock:
    """Time that passes only while somebody sleeps."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


def programs(root: Path, *installed: str) -> tuple[Programs, FakeWindows]:
    """Return the real ``Programs`` over a stand-in where only ``installed`` is there."""
    windows, clock = FakeWindows(root), Clock()
    for name in installed:
        windows.install(name)
    return Programs(windows, clock=clock, sleep=clock.sleep), windows


def applications(settings: Path, root: Path, *installed: str, on: bool = True) -> tuple[Applications, FakeWindows]:
    """Return the applications over a stand-in; ``on``: as if the user had already turned every one ON."""
    made, windows = programs(root, *installed)
    result = Applications(settings, made)
    if on:
        result.begin()
        for app in APPS:
            result.set_on(app, True)
    return result, windows
