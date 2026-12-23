"""Persisted mission records in the per-user data folder (ADR-011 D9, D10).

One small JSON file, ``%LOCALAPPDATA%\\KYRON\\missions\\missions.json``,
rewritten atomically after every mission change. It holds unfinished
missions (so a crash can be detected at the next start) and the most recent
finished ones. Nothing is ever resumed: unfinished missions found at start
are recorded as failed (interrupted).
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path

from eren.execution.models import ActionRecord, ActionStatus, MissionSnapshot, MissionStatus
from eren.planning.plan import Action
from shared.storage.safe_file import ProtectedFile

_LOGGER = logging.getLogger(__name__)

FORMAT = "kyron-missions"
FORMAT_VERSION = 1
HISTORY_LIMIT = 50


def default_store_path() -> Path:
    """Return ``%LOCALAPPDATA%\\KYRON\\missions\\missions.json`` (or the home fallback)."""
    base = os.environ.get("LOCALAPPDATA")
    root = Path(base) if base else Path.home() / "AppData" / "Local"
    return root / "KYRON" / "missions" / "missions.json"


class MissionStoreError(RuntimeError):
    """The mission file could not be written."""


class HistoryLoadStatus(str, Enum):
    """How the mission file was found when it was loaded (SY-004 DS-14)."""

    LOADED = "loaded"  # read and parsed; a valid empty file too
    MISSING = "missing"  # no file existed
    UNREADABLE = "unreadable"  # a file existed but could not be read or parsed


@dataclass(frozen=True)
class StoredMissions:
    """What the file held: unfinished missions and finished ones (newest first), and how it was loaded."""

    unfinished: tuple[MissionSnapshot, ...] = ()
    history: tuple[MissionSnapshot, ...] = ()
    status: HistoryLoadStatus = HistoryLoadStatus.LOADED


class MissionStore:
    """Read and write the mission file."""

    def __init__(self, path: Path | None = None, *, history_limit: int = HISTORY_LIMIT,
                 protected: ProtectedFile | None = None) -> None:
        """Use ``path`` (default: the per-user data folder); nothing is read or written yet.

        ``protected`` (KYRON Web) saves the file together with its recovery copy.
        """
        self._protected = protected
        self.path = path if path is not None else default_store_path()
        self._history_limit = history_limit

    def read(self) -> StoredMissions:
        """Return the stored missions of an existing file, and change nothing.

        Raises:
            OSError, ValueError, KeyError, TypeError, AttributeError: If it is unreadable or malformed.
        """
        return parse_missions(self.path.read_text(encoding="utf-8").encode("utf-8"))

    def load(self) -> StoredMissions:
        """Return the stored missions; a missing file is empty.

        An unreadable or malformed file is renamed aside (``.corrupt``),
        logged, and treated as empty, so it is never silently overwritten.
        """
        if not self.path.exists():
            return StoredMissions(status=HistoryLoadStatus.MISSING)
        try:
            return self.read()
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            aside = self.path.with_suffix(".corrupt")
            _LOGGER.warning("Mission file unreadable (%s); moved aside.", type(error).__name__)
            try:
                os.replace(self.path, aside)
            except OSError:
                _LOGGER.exception("Mission file could not be moved aside.")
            return StoredMissions(status=HistoryLoadStatus.UNREADABLE)

    def save(self, unfinished: Iterable[MissionSnapshot], history: Iterable[MissionSnapshot]) -> None:
        """Write the file atomically; keeps at most ``history_limit`` finished missions.

        Raises:
            MissionStoreError: If the file cannot be written.
        """
        data = {
            "format": FORMAT,
            "format_version": FORMAT_VERSION,
            "unfinished": [_encode(m) for m in unfinished],
            "history": [_encode(m) for m in list(history)[: self._history_limit]],
        }
        temporary = self.path.with_suffix(".tmp")
        try:
            text = json.dumps(data, indent=1)
            if self._protected is not None:
                self._protected.save(text.encode("utf-8"))
                return
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary.write_text(text, encoding="utf-8")
            os.replace(temporary, self.path)
        except OSError as error:
            raise MissionStoreError("Mission file could not be written.") from error


def parse_missions(content: bytes) -> StoredMissions:
    """Return the missions in a mission file's ``content``.

    Raises:
        ValueError, KeyError, TypeError, AttributeError: If it is malformed.
    """
    data = json.loads(content.decode("utf-8"))
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ValueError("unexpected format")
    return StoredMissions(
        unfinished=tuple(_decode(item) for item in data.get("unfinished", [])),
        history=tuple(_decode(item) for item in data.get("history", [])),
        status=HistoryLoadStatus.LOADED,
    )


def _time(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _parse(value: object) -> datetime | None:
    return datetime.fromisoformat(value) if isinstance(value, str) else None


def _encode(mission: MissionSnapshot) -> dict[str, object]:
    return {
        "id": mission.id,
        "title": mission.title,
        "status": mission.status.value,
        "created_at": _time(mission.created_at),
        "started_at": _time(mission.started_at),
        "finished_at": _time(mission.finished_at),
        "failure": mission.failure,
        "interrupted": mission.interrupted,
        "actions": [
            {
                "engine": r.action.engine,
                "action": r.action.action,
                "details": [list(pair) for pair in r.action.details],
                "status": r.status.value,
                "message": r.message,
                "outcome": r.outcome,
                "partial": r.partial,
                "applied": list(r.applied),
            }
            for r in mission.actions
        ],
    }


def _decode(item: object) -> MissionSnapshot:
    if not isinstance(item, dict):
        raise ValueError("mission entry must be an object")
    created = _parse(item["created_at"])
    if created is None:
        raise ValueError("mission entry has no creation time")
    actions = tuple(
        ActionRecord(
            action=Action(
                engine=str(a["engine"]),
                action=str(a["action"]),
                details=tuple((str(k), v) for k, v in a.get("details", [])),
            ),
            status=ActionStatus(a["status"]),
            message=str(a.get("message", "")),
            outcome=a.get("outcome"),
            partial=a.get("partial"),
            applied=tuple(str(x) for x in a.get("applied", ())),
        )
        for a in item["actions"]
    )
    return MissionSnapshot(
        id=str(item["id"]),
        title=str(item["title"]),
        status=MissionStatus(item["status"]),
        created_at=created,
        actions=actions,
        started_at=_parse(item.get("started_at")),
        finished_at=_parse(item.get("finished_at")),
        failure=item.get("failure"),
        interrupted=bool(item.get("interrupted", False)),
    )
