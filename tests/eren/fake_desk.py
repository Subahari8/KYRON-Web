"""A stand-in for the open windows of Windows in the tests of Web M5-B1. It touches no real window."""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from eren.engines.windows import OpenWindows
from integrations.windows.desk import Desk, Facts, Identity
from integrations.windows.programs import PROGRAMS
from tests.eren.fake_windows import Clock, FakeWindows


@dataclass
class Window:
    """One invented window; everything may be changed by a test."""

    facts: Facts
    here: bool | None = True
    higher: bool = False
    hangs: bool = False
    obeys: bool = True  # it changes when it is asked
    asks: str = ""  # what happens instead of closing: "dialog" (a new window), "blocked" (disabled) or "inside"
    error: int = 0  # Windows refuses with it


class FakeDesk(FakeWindows):
    """The functions of ``WindowsDesk`` over invented windows; the first one was used last."""

    def __init__(self, root: Path) -> None:
        super().__init__(root)
        self.order: list[Window] = []
        self.asked: list[tuple[int, str]] = []  # every request to change a window
        self.consoles: tuple[frozenset[int], bool] = (frozenset(), True)
        self.names = {"claude.exe": "Claude", "gimp.exe": "GNU Image Program", "taskmgr.exe": "Task Manager"}
        self.keeps_front = False  # Windows does not let another window come to the front
        self.next_process = 5000

    def add(self, app: str = "", title: str = "Invented", *, program: str = r"C:\Tools\gimp.exe", kind: str = "Invented",
            process: int | None = None, **facts: object) -> Window:
        """Open a window of the approved ``app`` or of any ``program``; it is in front."""
        store = ""
        if app:
            store = PROGRAMS[app].store
            program = r"C:\Windows\System32\ApplicationFrameHost.exe" if store else str(self.install(app))
            kind = PROGRAMS[app].window_class or kind
        self.next += 1
        self.next_process += 4
        made = Window(replace(Facts(
            Identity(self.next, process or self.next_process, 77, Path(program), kind, store), title, False, False, True, True,
            True, False, False, False, (900, 600), False), **facts))  # type: ignore[arg-type]
        self.order.insert(0, made)
        self.front = self.next
        return made

    def one(self, window: int) -> Window | None:
        return next((one for one in self.order if one.facts.identity.window == window), None)

    def remove(self, window: Window) -> None:
        self.order.remove(window)
        self.front = self.order[0].facts.identity.window if self.order else 0

    def user_works_in(self, window: Window) -> None:
        self.order.remove(window)
        self.order.insert(0, window)
        self.front = window.facts.identity.window

    def windows(self) -> list[int]:
        return [one.facts.identity.window for one in self.order]

    def facts(self, window: int) -> Facts | None:
        found = self.one(window)
        return found.facts if found is not None else None

    def is_here(self, window: int) -> bool | None:
        found = self.one(window)
        return found.here if found is not None else None

    def has_higher_rights(self, process: int) -> bool:
        return any(one.higher for one in self.order if one.facts.identity.process == process)

    def hangs(self, window: int) -> bool:
        found = self.one(window)
        return found is not None and found.hangs

    def own_consoles(self) -> tuple[frozenset[int], bool]:
        return self.consoles

    def description(self, program: Path) -> str:
        return self.names.get(program.name.lower(), "")

    def ask(self, window: int, what: str) -> int:
        self.asked.append((window, what))
        found = self.one(window)
        assert found is not None, "a window that is not there was asked"
        if found.error:
            return found.error
        if not found.obeys:
            return 0
        if what == "close":
            if found.asks == "dialog":
                self.add(title="Save?", program=str(found.facts.identity.program), kind="#32770",
                         process=found.facts.identity.process, owned=True, can_minimise=False)
            elif found.asks == "blocked":
                found.facts = replace(found.facts, enabled=False)
            elif not found.asks:
                self.remove(found)
        elif what == "restore" and found.facts.minimised:
            found.facts = replace(found.facts, minimised=False)
        else:
            found.facts = replace(found.facts, minimised=what == "minimise", maximised=what == "maximise")
        return 0

    def bring(self, window: int) -> None:
        self.asked.append((window, "bring"))
        found = self.one(window)
        if found is not None and self.plain_request_works and not self.keeps_front:
            found.facts = replace(found.facts, minimised=False)
            self.user_works_in(found)

    def show_again(self, window: int) -> None:
        self.asked.append((window, "show again"))
        found = self.one(window)
        if found is not None and not self.keeps_front:
            self.user_works_in(found)


def desk(root: Path) -> tuple[Desk, FakeDesk]:
    """Return the real ``Desk`` over a stand-in, with a clock that only sleeping moves."""
    windows, clock = FakeDesk(root), Clock()
    return Desk(windows, clock=clock, sleep=clock.sleep), windows  # type: ignore[arg-type]


def open_windows(root: Path) -> tuple[OpenWindows, FakeDesk]:
    """Return the engine's part over a stand-in."""
    made, windows = desk(root)
    return OpenWindows(made), windows
