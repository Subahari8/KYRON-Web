"""A stand-in for Notepad in the tests of Web M5-B2: invented tabs with invented notes. Nothing is really typed."""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from integrations.windows.typing import Look, Notepad
from tests.eren.fake_desk import FakeDesk, desk
from tests.eren.fake_windows import Clock


@dataclass
class Tab:
    """One tab with its own field."""

    field: int
    text: str = ""
    lines: int = 1
    first: int = 0
    password: bool = False


class FakeNotepad:
    """The functions of ``WindowsNotepad`` over invented tabs."""

    def __init__(self, windows: FakeDesk) -> None:
        self.desk = windows
        self.tabs: dict[int, list[Tab]] = {}  # by window
        self.shown: dict[int, Tab] = {}
        self.next = 900
        self.asked: list[str] = []
        self.read_fields: list[int] = []
        self.adds = 1  # tabs that the button makes
        self.new_text = ""  # what a new tab holds
        self.new_password = False
        self.keeps: Callable[[str], str] = lambda text: text  # what the field makes of a text
        self.error = ""  # the function that Windows refuses
        self.after_tab: Callable[[int], None] = lambda window: None  # what the user does then

    def window(self, *notes: str) -> int:
        """Open a window of Notepad with these notes; the last one is shown."""
        window = self.desk.add("notepad", "Invented note - Notepad").facts.identity.window
        self.tabs[window] = []
        for note in notes or ("",):
            self.add(window, note)
        return window

    def add(self, window: int, text: str = "") -> Tab:
        self.next += 1
        tab = Tab(self.next, text)
        self.tabs[window].append(tab)
        self.shown[window] = tab
        return tab

    def _tab(self, field: int) -> tuple[int, Tab]:
        return next((window, tab) for window, tabs in self.tabs.items() for tab in tabs if tab.field == field)

    def _may(self, what: str) -> None:
        if self.error == what:
            raise OSError("invented")

    def look(self, window: int) -> Look | None:
        if window not in self.tabs:  # opened by the start of the program
            self.tabs[window] = []
            self.add(window)
        return Look(len(self.tabs[window]), frozenset(tab.field for tab in self.tabs[window]), self.shown[window].field)

    def new_tab(self, window: int) -> None:
        self._may("new tab")
        self.asked.append("new tab")
        for _ in range(self.adds):
            self.add(window, self.new_text).password = self.new_password
        self.after_tab(window)

    def shown_by(self, field: int) -> int:
        return self._tab(field)[0]

    def is_free(self, field: int) -> bool:
        self._may("is free")
        tab = self._tab(field)[1]
        return not tab.text and not tab.password

    def put(self, field: int, text: str) -> None:
        self._may("put")
        self.asked.append("put")
        self._tab(field)[1].text = self.keeps(text)

    def read(self, field: int) -> str:
        self._may("read")
        self.read_fields.append(field)
        return self._tab(field)[1].text

    def first_line(self, field: int) -> int:
        return self._tab(field)[1].first

    def scroll(self, field: int, down: bool) -> None:
        self._may("scroll")
        self.asked.append("scroll")
        tab = self._tab(field)[1]
        tab.first = max(0, min(tab.lines - 1, tab.first + (30 if down else -30)))


class FakePrograms:
    """The start of Notepad, which M5-A tests itself: a window with one tab, if it ``shows``."""

    def __init__(self, windows: FakeDesk) -> None:
        self.desk = windows

    def start(self, name: str, *, stop: threading.Event) -> None:
        assert name == "notepad" and not stop.is_set()
        self.desk.started.append((name, []))
        if self.desk.shows:
            self.desk.add("notepad", "Untitled - Notepad")

    def close(self) -> None:
        """Nothing waits."""


def notepad(root: Path) -> tuple[Notepad, FakeNotepad]:
    """Return the real ``Notepad`` over a stand-in, with a clock that only sleeping moves."""
    made, windows = desk(root)
    fake, clock = FakeNotepad(windows), Clock()
    return Notepad(fake, made, FakePrograms(windows), clock=clock, sleep=clock.sleep), fake  # type: ignore[arg-type]
