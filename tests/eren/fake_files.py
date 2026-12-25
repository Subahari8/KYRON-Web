"""Stand-ins for the workspaces and for Windows in the tests of Web M5-B3. Files are invented; none is really opened."""

from __future__ import annotations

import os
from dataclasses import dataclass, replace
from pathlib import Path

from eren.engines.files import SystemFiles
from eren.files.finder import Finder, Workspace
from integrations.windows.files import Files, Opener
from tests.eren.fake_desk import FakeDesk, desk
from tests.eren.fake_windows import Clock

NOTEPAD = Opener("Notepad", "notepad.exe", "microsoft.windowsnotepad_8wekyb3d8bbwe")
VLC = Opener("VLC media player", "vlc.exe", "")
PHOTOS = Opener("Photo Viewer", "", "microsoft.windows.photos_8wekyb3d8bbwe")
CHAT = Opener("Invented Chat", "", "invented.chat_123")


class FakeOpening:
    """The functions of ``WindowsFiles`` over an invented desk."""

    def __init__(self, windows: FakeDesk) -> None:
        self.desk = windows
        self.openers: dict[str, Opener | None] = {
            **dict.fromkeys((".txt", ".md", ".pdf", ".csv", ".zip"), NOTEPAD), ".mp4": VLC, ".png": PHOTOS, ".docx": CHAT}
        self.started: list[str] = []
        self.error = 0  # Windows refuses with it
        self.shows = "new"  # what the program does: "new" window, "title" of its old one, "nothing"
        self.asks_after = 0  # so many looks after the start, Windows shows "Pick an app"; 0: never
        self.looks = 0
        self.old_windows: dict[str, object] = {}

    def opener(self, extension: str) -> Opener | None:
        return self.openers.get(extension)

    def asks(self) -> bool:
        self.looks += 1
        return 0 < self.asks_after <= self.looks

    def start(self, path: str) -> None:
        self.started.append(path)
        if self.error:
            raise OSError(None, "invented", None, self.error)
        name = os.path.basename(path.rstrip("\\"))
        opener = self.openers.get(os.path.splitext(path)[1].lower())
        program = "explorer.exe" if path.endswith("\\") else opener.file if opener else ""
        kind = "CabinetWClass" if path.endswith("\\") else "Invented"
        if self.shows == "new":
            window = self.desk.add(title=f"{name} - shown", program="C:\\Tools\\" + (program or "host.exe"), kind=kind)
            if opener is not None and opener.store:
                window.facts = replace(window.facts, identity=replace(window.facts.identity, store=opener.store + "!App"))
        elif self.shows == "title":
            for one in self.desk.order:
                if one.facts.identity.program.name.lower() == program:
                    one.facts = replace(one.facts, title=f"{name} - shown")


@dataclass
class Made:
    """Two invented workspaces and everything over them."""

    files: SystemFiles
    opening: FakeOpening
    desk: FakeDesk
    c: Path
    e: Path
    clock: Clock

    def add(self, where: str, *, age: float = 0.0, text: str = "invented") -> Path:
        """Make a file such as ``"c/Taxes/budget.pdf"``; ``age`` in hours."""
        letter, _, below = where.partition("/")
        path = {"c": self.c, "e": self.e}[letter] / below
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        os.utime(path, (1_790_000_000 - age * 3600,) * 2)
        return path


def workspaces(root: Path, most_entries: int = 100_000) -> Made:
    """Return the engine's part over two empty invented workspaces, with a clock that only sleeping moves."""
    root = root.resolve()
    c, e = root / "space c", root / "space e"
    c.mkdir(parents=True)
    e.mkdir()
    made, fake = desk(root / "desk")
    opening, clock = FakeOpening(fake), Clock()
    finder = Finder((Workspace("C", str(c)), Workspace("E", str(e))), clock=clock, most_entries=most_entries)
    return Made(SystemFiles(finder, Files(opening, made, clock=clock, sleep=clock.sleep)),  # type: ignore[arg-type]
                opening, fake, c, e, clock)
