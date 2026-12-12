"""Recording-session rules for M8 (OBS-001; ADR-011 D11; Owner decision M8-D6).

Layout: ``<root>\\<Series>\\Part NNN\\OBS\\`` with ``Part NNN\\session.json``.

* The series name is sanitized: characters Windows forbids and control
  characters are removed, spaces collapsed, trailing dots and spaces trimmed,
  at most 64 characters; reserved device names (``CON``, ``NUL``, ``COM1`` …)
  and ``.``/``..`` are rejected. No series → ``Recording``.
* A part folder is created **exclusively** (never reused); on a collision the
  next number is taken.
* ``session.json`` is written atomically (temporary file, then replace). It
  records the state (``ready``, ``recording``, ``saved``, ``unknown``,
  ``failed``, ``interrupted``) and, once saved, the exact recording file OBS
  returned. OBS records to **its own** output folder (Owner decision M8-D12);
  KYRON never changes it. Moving the recording into ``OBS\\`` ("organize",
  M8-D13 to M8-D16) waits for the Architecture Authority's decision (M8-D14).
* Timestamp markers (M8-D17 to M8-D22) live **only** in ``session.json``:
  ``"markers": [{"id", "timestamp", "milliseconds", "note"}]``, ids sequential
  per session; each addition rewrites the whole file atomically, so a failed
  write leaves every earlier marker intact. Files without ``markers`` read as
  an empty list.
* ``obs_origin`` (F-1 fix, Owner-approved 2026-12-12): the moment OBS's
  recording timeline began (``now - outputDuration`` when KYRON confirmed the
  start), ISO 8601 with milliseconds. It is used only to check that the
  recording OBS is running is the one this session started; marker times
  still come from OBS alone. Files without it read as ``None``.

Reworked from ErenAI ``Engines/RecordingSession/*`` (snapshot S-ERN-1): the
unsanitized series name, the non-exclusive part creation, the nine unused
subfolders and the metadata that was never updated are replaced. Standard
library only; no host-application call.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path

DEFAULT_SERIES = "Recording"
MAX_NAME = 64
MAX_PART = 999
SESSION_FILE = "session.json"
OBS_FOLDER = "OBS"
_INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
_PART = re.compile(r"^Part (\d{3})$")


class SessionError(Exception):
    """The session folder or file could not be prepared."""


def sanitize_series(name: str | None) -> str:
    """Return a safe folder name for ``name`` (``Recording`` when empty). Raises ``SessionError`` if unusable."""
    if name is None or not name.strip():
        return DEFAULT_SERIES
    cleaned = " ".join(_INVALID.sub(" ", name).split())[:MAX_NAME].rstrip(" .")
    if not cleaned or cleaned in (".", ".."):
        raise SessionError("The series name has no usable characters.")
    if cleaned.split(".")[0].upper() in _RESERVED:
        raise SessionError("The series name is reserved by Windows.")
    return cleaned[0].upper() + cleaned[1:]


@dataclass(frozen=True)
class Session:
    """One recording part and its metadata."""

    series: str
    part: str
    path: Path
    created: str
    state: str = "ready"
    started: str | None = None
    stopped: str | None = None
    output_file: str | None = None
    note: str | None = None
    obs_origin: str | None = None
    markers: tuple[dict, ...] = ()

    @property
    def obs_folder(self) -> Path:
        return self.path / OBS_FOLDER

    def as_json(self) -> dict:
        return {"series": self.series, "part": self.part, "created": self.created, "state": self.state,
                "started": self.started, "stopped": self.stopped, "output_file": self.output_file,
                "note": self.note, "obs_origin": self.obs_origin,
                "markers": [dict(marker) for marker in self.markers]}


def format_timestamp(milliseconds: int) -> str:
    """Return ``HH:MM:SS.mmm`` for a duration in milliseconds."""
    seconds, ms = divmod(milliseconds, 1000)
    minutes, secs = divmod(seconds, 60)
    hours, mins = divmod(minutes, 60)
    return f"{hours:02d}:{mins:02d}:{secs:02d}.{ms:03d}"


def _markers(value: object) -> tuple[dict, ...]:
    """Read a stored ``markers`` list; malformed entries are ignored (never invented)."""
    if not isinstance(value, list):
        return ()
    keep = []
    for item in value:
        if (isinstance(item, dict) and isinstance(item.get("id"), int) and isinstance(item.get("milliseconds"), int)
                and isinstance(item.get("timestamp"), str) and (item.get("note") is None or isinstance(item.get("note"), str))):
            keep.append({"id": item["id"], "timestamp": item["timestamp"], "milliseconds": item["milliseconds"],
                         "note": item.get("note")})
    return tuple(keep)


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


class SessionStore:
    """Create, save and find recording sessions under one root folder."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def check_root(self) -> None:
        """The root must exist and be writable (it is never created: it is the user's recording drive)."""
        if not self.root.is_dir():
            raise SessionError("The recording folder does not exist.")
        if not os.access(self.root, os.W_OK):
            raise SessionError("The recording folder is not writable.")

    def create(self, series: str | None) -> Session:
        """Create the next part of ``series`` exclusively and save its ``session.json``."""
        self.check_root()
        name = sanitize_series(series)
        series_path = self.root / name
        try:
            series_path.mkdir(exist_ok=True)
            numbers = [int(m.group(1)) for p in series_path.iterdir() if p.is_dir() and (m := _PART.match(p.name))]
            number = max(numbers, default=0) + 1
            while number <= MAX_PART:
                part_path = series_path / f"Part {number:03d}"
                try:
                    part_path.mkdir()  # exclusive: never reuse an existing part
                    break
                except FileExistsError:
                    number += 1
            else:
                raise SessionError("The series already has the maximum number of parts.")
            (part_path / OBS_FOLDER).mkdir()
        except OSError as error:
            raise SessionError(f"The session folder could not be created ({type(error).__name__}).") from None
        session = Session(series=name, part=part_path.name, path=part_path, created=_now())
        self.save(session)
        return session

    def save(self, session: Session) -> None:
        """Write ``session.json`` atomically."""
        target = session.path / SESSION_FILE
        temporary = target.with_suffix(".json.tmp")
        try:
            temporary.write_text(json.dumps(session.as_json(), indent=2), encoding="utf-8")
            os.replace(temporary, target)
        except OSError as error:
            try:
                temporary.unlink(missing_ok=True)  # the previous session.json stays as it was
            except OSError:
                pass
            raise SessionError(f"session.json could not be written ({type(error).__name__}).") from None

    def update(self, session: Session, **changes: object) -> Session:
        """Save ``session`` with ``changes`` and return the new value."""
        updated = replace(session, **changes)  # type: ignore[arg-type]
        self.save(updated)
        return updated

    def sessions(self, state: str) -> list[Session]:
        """Return the sessions in ``state``, newest first (unreadable files are skipped)."""
        found: list[Session] = []
        if not self.root.is_dir():
            return found
        for path in self.root.glob(f"*/Part */{SESSION_FILE}"):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(data, dict) and data.get("state") == state:
                found.append(Session(series=str(data.get("series")), part=str(data.get("part")), path=path.parent,
                                     created=str(data.get("created")), state=state, started=data.get("started"),
                                     stopped=data.get("stopped"), output_file=data.get("output_file"),
                                     note=data.get("note"),
                                     obs_origin=origin if isinstance(origin := data.get("obs_origin"), str) else None,
                                     markers=_markers(data.get("markers"))))
        return sorted(found, key=lambda s: s.created, reverse=True)

    def latest(self, *states: str) -> Session | None:
        """Return the newest session in any of ``states``, or ``None``."""
        found = [session for state in states for session in self.sessions(state)]
        return max(found, key=lambda s: s.created) if found else None

    def add_marker(self, session: Session, milliseconds: int, note: str | None) -> tuple[Session, dict]:
        """Append the next marker to ``session`` and save atomically; on failure nothing is changed on disk."""
        marker = {"id": max((m["id"] for m in session.markers), default=0) + 1,
                  "timestamp": format_timestamp(milliseconds), "milliseconds": milliseconds, "note": note}
        return self.update(session, markers=session.markers + (marker,)), marker
