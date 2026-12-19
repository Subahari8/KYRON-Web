"""Daily session continuity (SY-004): mission summaries of one day, and the date of the last briefing.

Summaries are fixed texts built from mission snapshots and the history-load
status, both handed in by the facade. Nothing here calls the Mission Manager,
reads the mission file, changes a mission, or uses an AI model. Conversations
are not restored.

A mission belongs to the local calendar day it started on, or was created on
if it never started. Retained history is limited, so counts that may be
incomplete are marked "(at least)", and history that could not be read is
called unavailable, never empty.

``BriefingDateStore`` remembers on which day the last briefing was given
(``%LOCALAPPDATA%\\KYRON\\conversation\\briefing.json``), so the start-up
briefing is given once a day. The file holds that date only. Logs carry error
types only, never titles, counts or paths (ADR-011 D16).
"""

from __future__ import annotations

import json
import logging
import os
import re
import unicodedata
from collections.abc import Sequence
from datetime import date, datetime, time, timedelta, timezone, tzinfo
from pathlib import Path

from eren.execution.history import HISTORY_LIMIT, HistoryLoadStatus
from eren.execution.models import MissionSnapshot, MissionStatus

_LOGGER = logging.getLogger(__name__)

FORMAT = "kyron-briefing"
FORMAT_VERSION = 1
MAX_TITLES = 3

YESTERDAY_EMPTY = "Yesterday: no missions recorded."
YESTERDAY_UNAVAILABLE = "Yesterday's mission summary is unavailable."
TODAY_EMPTY = "No missions recorded."
TODAY_UNAVAILABLE = "Today's mission summary is unavailable."
_COUNTS = "{day}: {completed} completed, {failed} failed, {interrupted} interrupted, {cancelled} cancelled."
_TITLES = " Failed or interrupted: {titles}."
_AT_LEAST = " (at least)"

_REQUEST = re.compile(r"(?:eren,? )?(?:summari[sz]e my day|what did i do today)[.?]?", re.IGNORECASE | re.ASCII)


def is_summary_request(text: str) -> bool:
    """Return whether the whole ``text`` is one of the approved phrases for today's summary (DS-5)."""
    return _REQUEST.fullmatch(" ".join(text.split())) is not None


def local_now(now: datetime, zone: tzinfo | None) -> datetime:
    """Return ``now`` in ``zone`` (``None``: Windows' current zone); a naive ``now`` is already local time."""
    if now.tzinfo is None and zone is not None:
        return now.replace(tzinfo=zone)
    return now.astimezone(zone)


def yesterday_sentence(history: Sequence[MissionSnapshot], status: HistoryLoadStatus | None, now: datetime,
                       zone: tzinfo | None) -> str | None:
    """Return the briefing's sentence about the previous local calendar day.

    ``history`` holds the newest ``HISTORY_LIMIT`` finished missions. ``None`` is
    returned without a ``status``: there is no Mission Manager to report on.
    """
    if status is None:
        return None
    if status is HistoryLoadStatus.UNREADABLE:
        return YESTERDAY_UNAVAILABLE
    day = local_now(now, zone).date() - timedelta(days=1)
    return _summary("Yesterday", history, day, zone) or YESTERDAY_EMPTY


def today_text(history: Sequence[MissionSnapshot], status: HistoryLoadStatus | None, now: datetime,
               zone: tzinfo | None) -> str:
    """Return the answer about the current local calendar day (``history`` as in ``yesterday_sentence``)."""
    if status is None or status is HistoryLoadStatus.UNREADABLE:
        return TODAY_UNAVAILABLE
    return _summary("Today", history, local_now(now, zone).date(), zone) or TODAY_EMPTY


def _summary(name: str, history: Sequence[MissionSnapshot], day: date, zone: tzinfo | None) -> str | None:
    """Return the counts and titles of ``day``, or ``None`` if it certainly had no missions."""
    missions = [m for m in history if _began(m).astimezone(zone).date() == day]
    complete = _reaches_back_to(history, day, zone)
    if not missions and complete:
        return None
    interrupted = [m for m in missions if m.interrupted]
    failed = [m for m in missions if m.status is MissionStatus.FAILED and not m.interrupted]
    text = _COUNTS.format(
        day=name if complete else name + _AT_LEAST,
        completed=sum(m.status is MissionStatus.COMPLETED and not m.interrupted for m in missions),
        failed=len(failed),
        interrupted=len(interrupted),
        cancelled=sum(m.status is MissionStatus.CANCELLED and not m.interrupted for m in missions),
    )
    problems = sorted(interrupted + failed, key=lambda m: (_began(m), m.id))[:MAX_TITLES]
    if problems:
        text += _TITLES.format(titles=", ".join(f'"{_printable(m.title)}"' for m in problems))
    return text


def _reaches_back_to(history: Sequence[MissionSnapshot], day: date, zone: tzinfo | None) -> bool:
    """Return whether no mission of ``day`` can be missing from ``history`` (DS-9).

    History is ordered by finish time, so missions dropped by the limit finished
    no later than the oldest one kept.
    """
    if len(history) < HISTORY_LIMIT:
        return True
    start = local_now(datetime.combine(day, time()), zone)
    return any(m.finished_at is not None and _aware(m.finished_at) < start for m in history)


def _began(mission: MissionSnapshot) -> datetime:
    return _aware(mission.started_at or mission.created_at)


def _aware(stored: datetime) -> datetime:
    """Return a stored time; missions are stored in UTC, so a naive one is UTC."""
    return stored.replace(tzinfo=timezone.utc) if stored.tzinfo is None else stored


def _printable(title: str) -> str:
    return "".join(" " if unicodedata.category(c) == "Cc" else c for c in title)


def default_briefing_path() -> Path:
    """Return ``%LOCALAPPDATA%\\KYRON\\conversation\\briefing.json`` (or the home fallback)."""
    base = os.environ.get("LOCALAPPDATA")
    root = Path(base) if base else Path.home() / "AppData" / "Local"
    return root / "KYRON" / "conversation" / "briefing.json"


class BriefingDateStore:
    """Remember the local calendar day of the last start-up briefing (DS-2). Never raises for file problems."""

    def __init__(self, path: Path | None = None) -> None:
        """Use ``path`` (default: the per-user data folder); nothing is read or written yet."""
        self.path = path if path is not None else default_briefing_path()

    def due(self, today: date) -> bool:
        """Return whether no briefing is known for ``today``; a missing or unusable file means it is due."""
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or data.get("format") != FORMAT:
                raise ValueError("unexpected format")
            last = date.fromisoformat(data["last_briefing"])
            if last > today:
                raise ValueError("date in the future")
        except FileNotFoundError:
            return True
        except (OSError, ValueError, KeyError, TypeError) as error:
            _LOGGER.warning("Briefing date unreadable (%s); replaced.", type(error).__name__)
            return True
        return last != today

    def record(self, today: date) -> None:
        """Store ``today`` atomically; a failure is logged and may only cause another briefing today."""
        data = {"format": FORMAT, "format_version": FORMAT_VERSION, "last_briefing": today.isoformat()}
        temporary = self.path.with_suffix(".tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary.write_text(json.dumps(data), encoding="utf-8")
            os.replace(temporary, self.path)
        except OSError as error:
            _LOGGER.warning("Briefing date not saved: %s.", type(error).__name__)
