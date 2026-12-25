"""Invented downloads in a temporary folder, and a stand-in for Windows and Defender (tests of Web M5-E1)."""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

from eren.engines.downloads import QUIET_SECONDS, Downloads
from integrations.windows.downloads import Scan

PNG = b"\x89PNG\r\n\x1a\n" + b"invented"
MP4 = b"\x00\x00\x00\x20ftypisom" + b"\x00" * 40
EXE = b"MZ\x90\x00" + b"\x00" * 40
PDF = b"%PDF-1.7 invented"


class FakeWindows:
    """The functions of ``WindowsDownloads``; everything may be changed by a test."""

    def __init__(self) -> None:
        self.busy: set[str] = set()  # names that another program writes to
        self.answers: dict[str, Scan] = {}  # by name; otherwise nothing is found
        self.scanned: list[str] = []
        self.marked: set[str] = set()
        self.mark_fails = False
        self.while_scanning: Callable[[str], None] = lambda path: None

    def is_busy(self, path: str) -> bool:
        return os.path.basename(path) in self.busy

    def scan(self, path: str, stopped: Callable[[], bool]) -> Scan:
        self.scanned.append(os.path.basename(path))
        self.while_scanning(path)
        return Scan.STOPPED if stopped() else self.answers.get(os.path.basename(path), Scan.NOTHING_FOUND)

    def add_mark(self, path: str) -> bool:
        if not self.mark_fails:
            self.marked.add(os.path.basename(path))
        return not self.mark_fails


class Arrivals:
    """A folder for downloads, a workspace, and everything over them."""

    def __init__(self, root: Path, notify: Callable[[int], None]) -> None:
        root = root.resolve()
        self.folder, self.space = root / "Downloads", root / "Space"
        self.folder.mkdir(parents=True)
        self.space.mkdir()
        self.windows, self.now = FakeWindows(), 1000.0
        self.downloads = Downloads(str(self.folder), str(self.space), self.windows, clock=lambda: self.now,  # type: ignore[arg-type]
                                   notify=notify)

    def add(self, name: str, content: bytes = PNG, *, there: str = "") -> Path:
        """Put a file into the folder, or into the category ``there`` of the workspace."""
        folder = self.space / there if there else self.folder
        folder.mkdir(exist_ok=True)
        (folder / name).write_bytes(content)
        return folder / name

    def wait(self, seconds: float = QUIET_SECONDS) -> None:
        """Look, let time pass, and look again."""
        self.downloads.look()
        self.now += seconds
        self.downloads.look()

    def tree(self) -> list[str]:
        """Every file, as ``Downloads/a.png`` or ``Space/Images/a.png``."""
        root = self.folder.parent
        return sorted(str(path.relative_to(root)).replace("\\", "/") for path in root.rglob("*") if path.is_file())


def arrivals(root: Path, notify: Callable[[int], None] = lambda waiting: None) -> Arrivals:
    """Return two empty invented folders and the real engine over them."""
    return Arrivals(root, notify)
