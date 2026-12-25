"""Notice an abnormal end, protect damaged files and restore good copies (M1 step 5; M3).

``runtime\\backups`` holds a copy of each good data file. EREN's stores record each change there first
(``shared.storage.safe_file``). At a start, before EREN opens anything, a recorded change that did not
finish is completed, so nothing the user has deleted comes back. Then:

* damaged: the file is kept in ``backups\\damaged`` under a new name, and the last good copy is restored.
  Without a copy, EREN starts with an empty file; only the memory file then stays where it is and memory
  is refused, because empty memory would look like forgetting.
* missing although a copy exists: the user may have deleted it on purpose. The copy is moved to
  ``backups\\not-restored`` and nothing restores it.
* good or missing, but facts are missing or changed that the copy or the newest dated version still has: EREN changes
  all of them together, so another program did it. The start is refused until the user brings them back or accepts it (``webui.maintenance``, M3).
* unreadable now, or written by a newer version: the start is refused and nothing is changed.

Old recovery files stay until the user deletes them; what EREN is told to forget is taken out of them.
Damaged settings are not restored either: they stop the start.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from eren.core.web_data import Condition, check, lost_memory, protected_files, unfinished_missions
from shared.configuration.experimental_paths import ExperimentalPaths
from shared.storage.safe_file import DAMAGED, NOT_RESTORED, ProtectedFile, write_safely

_LOGGER = logging.getLogger(__name__)

MARKER_NAME = "session.json"
_NAMES = {"memory": "EREN's memory", "missions": "The mission list", "folders": "The folder list",
          "briefing": "The date of the last briefing", "index": "The file index", "settings": "The settings file"}
_EARLIER = "From the last start, which did not finish: "
_ENDED = {"starting": "it ended while it was starting", "running": "it ended while it was running",
          "stopping": "it ended while it was stopping"}


class RecoveryError(RuntimeError):
    """The data cannot be used safely, so KYRON Web must not start; the message is safe to show."""


class Session:
    """A small file that exists from the start to the normal end; one that is left over means an abnormal end."""

    def __init__(self, path: Path) -> None:
        """Use the marker file at ``path``; nothing is read or written yet."""
        self._path = path
        self._before: bytes | None = None
        self._content: dict[str, object] = {}
        self.failed = False
        self.running = False
        self.report: list[str] = []

    def begin(self) -> None:
        """Write the marker and begin the report with what the last session left behind."""
        try:
            self._before = self._path.read_bytes()
        except FileNotFoundError:
            self._before = None
        last = _marker(self._before)
        count = last.get("in_a_row")
        in_a_row = 0 if self._before is None else (count if type(count) is int and count > 0 else 0) + 1
        self._content = {"started": f"{datetime.now():%Y-%m-%d %H:%M}", "in_a_row": in_a_row}
        if self._before is not None:
            self.report.append(_last_session(last, in_a_row))
        unseen = last.get("report")
        for line in unseen if isinstance(unseen, list) else []:
            self.report.append(_EARLIER + str(line).removeprefix(_EARLIER))
        self.tell()

    def tell(self, line: str | None = None) -> None:
        """Add ``line`` to the report. It is saved at once, so a crash before anybody reads it loses nothing."""
        if line is not None:
            self.report.append(line)
        self._content["report"] = self.report[1:] if self._before is not None else self.report
        self._mark("starting")

    def started(self) -> None:
        """The start is complete."""
        self.running = True
        self._content.pop("report", None)  # it has been shown
        self._mark("running")

    def stopping(self) -> None:
        """The stop has begun."""
        self._mark("stopping")

    def _mark(self, state: str) -> None:
        self._content["state"] = state
        write_safely(self._path, json.dumps(self._content).encode("utf-8"))

    def close(self) -> None:
        """Remove the marker: this session ends in a controlled way.

        After an error it stays, for the next start's report. A start that failed leaves what it found.
        """
        if self.failed:
            self._mark("error")
        elif self._before is not None and not self.running:
            write_safely(self._path, self._before)
        else:
            self._path.unlink(missing_ok=True)


def recover(paths: ExperimentalPaths, session: Session) -> None:
    """Make every data file usable or refuse; the session's report gets one line for each thing done.

    Raises:
        RecoveryError: If a file cannot be judged or protected. Files already handled stay as reported.
    """
    files = {**_copied(paths), "index": paths.files_root / "index.sqlite3"}
    conditions = _conditions(files, paths.backups)  # refuses before anything is changed
    outdated = {kind for kind, file in protected_files(paths).items() if not _finish(kind, file, session)}
    conditions = _conditions(files, paths.backups)
    if any(conditions[kind] is not Condition.GOOD for kind in outdated):
        raise RecoveryError("A file is damaged or missing, and its recovery copy is in use and still holds forgotten "
                            "data. Nothing was restored. Close other programs that use KYRON Web's files and start again.")
    lost = 0 if "memory" in outdated else lost_memory(paths)
    if lost:
        raise RecoveryError(f"{lost} of EREN's facts are missing or changed, and this did not happen in KYRON Web. Nothing "
                            "was changed.\n  To bring them back:           python -m webui.maintenance memory restore\n"
                            "  To keep the file as it is now: python -m webui.maintenance memory accept")
    files["settings"], copy = paths.settings, paths.backups / paths.settings.name
    conditions["settings"] = Condition.GOOD if paths.settings.exists() else Condition.MISSING  # judged when loaded
    conditions["copy of settings"] = Condition.GOOD if copy.exists() else Condition.MISSING
    for kind, path in files.items():
        condition, copy = conditions[kind], paths.backups / path.name
        if condition is Condition.GOOD:
            continue
        try:
            _repair(kind, path, copy, condition, conditions.get(f"copy of {kind}"), session, paths)
        except OSError:
            raise RecoveryError(f"{_NAMES[kind]} is damaged or missing and could not be repaired. Close other programs "
                                "that use it and start again. The file was kept.") from None
    missions = unfinished_missions(paths.missions)
    if missions:
        session.tell(f"{missions} unfinished mission{'s were' if missions > 1 else ' was'} found. EREN marks "
                     f"{'them' if missions > 1 else 'it'} as interrupted and repeats nothing.")


def keep_copies(paths: ExperimentalPaths) -> None:
    """Copy every good data file to the backups, if it has changed. EREN must not be working.

    Raises:
        OSError: If a copy cannot be written; the earlier copy is then still there.
    """
    for file in protected_files(paths).values():
        try:
            file.finish()  # an old recovery file may have been in use
        except ValueError:
            _LOGGER.error("The record of an unfinished change is damaged.")  # the next start keeps it apart
    for kind, path in _copied(paths).items():
        if check(kind, path) is not Condition.GOOD:
            continue
        if kind == "memory":
            if lost_memory(paths):  # the copy is the last good state: the next start asks the user
                _LOGGER.warning("Facts are missing or changed in EREN's memory, and not by a command. The copy was kept.")
                continue
            protected_files(paths)[kind].keep_version(path.read_bytes())
        _copy(path, paths.backups / path.name)


def keep_settings(paths: ExperimentalPaths) -> None:
    """Copy the settings, which have just been loaded and are therefore good.

    Raises:
        OSError: As in ``keep_copies``.
    """
    _copy(paths.settings, paths.backups / paths.settings.name)


def _copied(paths: ExperimentalPaths) -> dict[str, Path]:
    """The small files that nothing else can bring back; the index can be made again."""
    return {"memory": paths.memory, "missions": paths.missions, "folders": paths.files_root / "folders.json",
            "briefing": paths.briefing}


def _conditions(files: dict[str, Path], backups: Path) -> dict[str, Condition]:
    copies = {f"copy of {kind}": _usable(kind, backups / path.name)
              for kind, path in files.items() if kind != "index"}
    return {**{kind: _usable(kind, path) for kind, path in files.items()}, **copies}


def _finish(kind: str, file: ProtectedFile, session: Session) -> bool:
    """Complete a change that the last program recorded and did not finish; return whether nothing is left of it."""
    said = {"completed": "a change that was interrupted was completed.",
            "cleaned": "forgotten data was cleaned from the last old recovery files.",
            "in use": "a recovery file with forgotten data is in use by another program and will be cleaned later."}
    try:
        try:
            outcome = file.finish()
        except ValueError:
            target = _free(file.copy.parent / DAMAGED, file.record)
            session.tell(f"{_NAMES[kind]}: the record of an unfinished change is damaged. It is kept as "
                         f"{_shown(target)}.")
            os.rename(file.record, target)
            return True
    except OSError:
        raise RecoveryError(f"{_NAMES[kind]}: an unfinished change could not be completed. Close other programs that "
                            "use KYRON Web's files and start again.") from None
    if outcome is not None:
        session.tell(f"{_NAMES[kind]}: {said[outcome]}")
    return outcome != "in use"


def _usable(kind: str, path: Path) -> Condition:
    condition = check(kind, path)
    if condition is Condition.UNREADABLE:
        raise RecoveryError(f"{_NAMES[kind]} cannot be read, so KYRON Web was not started. Nothing was changed. "
                            "Close other programs that use it and start again.")
    if condition is Condition.NEWER:
        raise RecoveryError(f"{_NAMES[kind]} was written by a newer KYRON Web, so this one was not started. "
                            "Nothing was changed.")
    return condition


def _repair(kind: str, path: Path, copy: Path, condition: Condition, copy_condition: Condition | None,
            session: Session, paths: ExperimentalPaths) -> None:
    """Handle one damaged or missing file. Each line is saved before the step it announces."""
    name, damaged = _NAMES[kind], copy.parent / DAMAGED
    if copy_condition is Condition.DAMAGED:
        target = _free(damaged, copy)
        session.tell(f"{name}: the copy for the recovery is damaged too and is kept as {_shown(target)}.")
        os.rename(copy, target)
    if condition is Condition.MISSING:
        if copy_condition is Condition.GOOD:
            target = _free(copy.parent / NOT_RESTORED, copy)
            session.tell(f"{name} was missing. It may have been deleted on purpose, so it was not restored. The last "
                         f"copy from {_time(copy)} is kept as {_shown(target)}; delete it if you do not need it.")
            os.rename(copy, target)
            if kind == "memory":
                protected_files(paths)[kind].accept()  # reported now; it must not be reported as a loss next time
    elif copy_condition is Condition.GOOD:
        target = _same(damaged, path) or _free(damaged, path)
        session.tell(f"{name} was damaged. The damaged file is kept as {_shown(target)}, and the last good copy from "
                     f"{_time(copy)} was restored.")
        if not target.exists():
            shutil.copy2(path, target)  # not renamed: after a crash here, a missing file would look deleted
        if target.read_bytes() != path.read_bytes():
            raise OSError("the damaged file was not kept completely")
        _restore(copy, path)
    elif kind == "memory":
        session.tell(f"{name} was damaged and there is no good copy. The file was not changed; memory is switched off "
                     "until it is repaired. Earlier versions: python -m webui.maintenance memory list")
    else:
        target = _free(damaged, path)
        session.tell(f"{name} was damaged. The damaged file is kept as {_shown(target)}. "
                     + ("Please index the folders again." if kind == "index" else
                        "There is no good copy, so EREN starts with an empty one."))
        os.rename(path, target)  # on Windows this never replaces a file


def _free(folder: Path, path: Path) -> Path:
    """Return an unused name for ``path`` in ``folder``."""
    folder.mkdir(exist_ok=True)
    stem, number = f"{path.stem}-{datetime.now():%Y%m%d-%H%M%S}", 1
    target = folder / f"{stem}{path.suffix}"
    while target.exists():
        number += 1
        target = folder / f"{stem}-{number}{path.suffix}"
    return target


def set_aside(path: Path, folder: Path) -> None:
    """Keep the exact content of ``path`` in ``folder`` under a new name."""
    if _same(folder, path) is None:
        target = _free(folder, path)
        write_safely(target, path.read_bytes())


def _same(folder: Path, path: Path) -> Path | None:
    """Return the place where this same damaged content was already kept, by a start that did not finish."""
    content = path.read_bytes()
    kept = folder.glob(f"{path.stem}-*{path.suffix}") if folder.exists() else ()
    return next((other for other in kept if other.read_bytes() == content), None)


def _shown(path: Path) -> str:
    return "\\".join(path.parts[-3:])


def _restore(copy: Path, path: Path) -> None:
    write_safely(path, copy.read_bytes())


def _copy(path: Path, copy: Path) -> None:
    content = path.read_bytes()
    if not copy.exists() or copy.read_bytes() != content:
        write_safely(copy, content)


def _time(copy: Path) -> str:
    return f"{datetime.fromtimestamp(copy.stat().st_mtime):%Y-%m-%d %H:%M}"


def _marker(content: bytes | None) -> dict[str, object]:
    try:
        data = json.loads(content or b"")
    except (ValueError, RecursionError):
        return {}  # the program may have ended while writing it
    return data if isinstance(data, dict) else {}


def _last_session(last: dict[str, object], in_a_row: int) -> str:
    if last.get("state") == "error":
        text = "Last time, KYRON Web stopped itself because of an error. The log has the details."
    else:
        how = _ENDED.get(str(last.get("state")), "how it ended is not known")
        text = f"KYRON Web was not closed properly last time: {how}."
    return text + (f" This has happened {in_a_row} times in a row." if in_a_row > 1 else "")


def attempt_copies(action: Callable[[ExperimentalPaths], None], paths: ExperimentalPaths, report: list[str]) -> None:
    """Make copies at the start; a failure is reported but does not stop the start."""
    try:
        action(paths)
    except OSError as error:
        _LOGGER.warning("Copies of the data could not be made: %s.", type(error).__name__)
        report.append("The copies of the data could not be updated. The data itself is fine.")
