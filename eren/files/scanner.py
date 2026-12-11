"""Read-only folder scanner (ADR-011 D12; M5).

Reworked from KYRON ``services/file_intelligence/scanner.py`` and the metadata
reading of ``metadata.py`` (``7485b60``). It lists folders with ``os.scandir``
and reads ``stat`` metadata only: it never opens a file, never changes one,
and never follows a symbolic link or a junction (links are skipped entirely).
It stops at ``limit`` entries or when ``should_stop`` returns true.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field

from shared.contracts.files import FileRecord

# Windows system folders that are never scanned.
SKIPPED_NAMES = frozenset({"$recycle.bin", "system volume information", "$windows.~bt", "$windows.~ws"})


@dataclass
class ScanReport:
    """What a scan did: how many entries it yielded and whether it stopped early."""

    scanned: int = 0
    capped: bool = False
    stopped: bool = False
    skipped_links: int = 0
    unreadable: int = 0
    seen: set[str] = field(default_factory=set)


def _is_link(entry: os.DirEntry[str]) -> bool:
    try:
        return entry.is_symlink() or entry.is_junction()
    except OSError:
        return True


def scan(
    folder: str,
    *,
    limit: int,
    report: ScanReport,
    should_stop: Callable[[], bool] = lambda: False,
) -> Iterator[FileRecord]:
    """Yield metadata for every entry below ``folder`` (not the folder itself).

    Directories are yielded before their contents. Unreadable entries are
    counted and skipped. ``report`` is updated as the scan goes; an entry
    already yielded (through an overlapping folder) is not yielded again.
    """
    stack = [folder]
    while stack:
        directory = stack.pop()
        try:
            with os.scandir(directory) as entries:
                children = list(entries)
        except OSError:
            report.unreadable += 1
            continue
        for entry in children:
            if should_stop():
                report.stopped = True
                return
            if report.scanned >= limit:
                report.capped = True
                return
            if _is_link(entry):
                report.skipped_links += 1
                continue
            if entry.name.casefold() in SKIPPED_NAMES:
                continue
            if entry.path in report.seen:
                continue
            try:
                info = entry.stat(follow_symlinks=False)
                is_directory = entry.is_dir(follow_symlinks=False)
            except OSError:
                report.unreadable += 1
                continue
            report.seen.add(entry.path)
            report.scanned += 1
            yield FileRecord(
                name=entry.name,
                path=entry.path,
                parent=directory,
                extension="" if is_directory else os.path.splitext(entry.name)[1],
                size=0 if is_directory else info.st_size,
                modified_time=info.st_mtime,
                is_directory=is_directory,
            )
            if is_directory:
                stack.append(entry.path)
