"""What EREN has learned (Web L1, L2): one SQLite file with cards, what happened to them, and how long actions took.

A card holds the user's own words, so it belongs to KYRON's private data. A file that cannot be used never stops KYRON: it is
kept beside the new one, and the memory starts empty. Every value is checked when it is read. The file of Web E1, which was JSON,
is taken over once. Nothing is logged here. Standard library only.

A measurement holds only fixed names, numbers and times: never a file, a window or a text.
"""

from __future__ import annotations

import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import astuple, dataclass, fields
from pathlib import Path

FORMAT = 2  # ``user_version`` of the file
MOST_CARDS = 500
MOST_WORDS = 300  # characters of one text
MOST_SOLUTION = 1000
MOST_EVENTS = 40  # of one card, the newest ones
WORDS, PROBLEM, OWN = "words", "problem", "own"  # the user's sentence; a problem that the user has told; one that EREN has met itself
KINDS = frozenset({WORDS, PROBLEM, OWN})
VERIFIED, UNVERIFIED, OUTDATED, REJECTED = "verified", "unverified", "outdated", "rejected"
UNRESOLVED = "unresolved"  # nothing has helped yet
DECLINED = "declined"  # the user did not want it, so it is not asked again; never shown
STATES = frozenset({VERIFIED, UNVERIFIED, OUTDATED, REJECTED, UNRESOLVED, DECLINED})
MADE, WORKED, FAILED, CORRECTED, USED, ATTEMPT = "made", "worked", "failed", "corrected", "used", "attempt"
MARKED_OUTDATED, MARKED_REJECTED = "marked outdated", "marked rejected"
IDEA = "idea"  # of the local AI model; it proves nothing
EVENTS = frozenset({MADE, WORKED, FAILED, CORRECTED, USED, ATTEMPT, MARKED_OUTDATED, MARKED_REJECTED, IDEA})
CATEGORIES = ("Windows", "Files", "Sound", "Video editing", "Blender", "Development", "Your words", "Other")

_NOT_DAMAGE = frozenset({sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED, sqlite3.SQLITE_CANTOPEN, sqlite3.SQLITE_IOERR, sqlite3.SQLITE_PERM,
                         sqlite3.SQLITE_READONLY, sqlite3.SQLITE_FULL, sqlite3.SQLITE_NOMEM, sqlite3.SQLITE_AUTH})
_SCHEMA = """
CREATE TABLE IF NOT EXISTS cards (number INTEGER PRIMARY KEY, kind TEXT NOT NULL, said TEXT NOT NULL, solution TEXT NOT NULL,
    cause TEXT NOT NULL, about TEXT NOT NULL, category TEXT NOT NULL, state TEXT NOT NULL, made REAL NOT NULL, changed REAL NOT NULL,
    worked INTEGER NOT NULL, failed INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS events (card INTEGER NOT NULL, position INTEGER NOT NULL, moment REAL NOT NULL, what TEXT NOT NULL, note TEXT NOT NULL,
    PRIMARY KEY (card, position));
"""
_SECOND = """
ALTER TABLE cards ADD COLUMN key TEXT NOT NULL DEFAULT '';
ALTER TABLE cards ADD COLUMN remedy TEXT NOT NULL DEFAULT '';
ALTER TABLE cards ADD COLUMN version TEXT NOT NULL DEFAULT '';
ALTER TABLE cards ADD COLUMN seconds REAL NOT NULL DEFAULT 0;
CREATE TABLE actions (moment REAL NOT NULL, key TEXT NOT NULL, outcome TEXT NOT NULL, problem TEXT NOT NULL, helped TEXT NOT NULL,
    seconds REAL NOT NULL, version TEXT NOT NULL);
CREATE INDEX actions_by_key ON actions (key, moment);
"""  # Web L2
KEPT_SECONDS = 90 * 86400.0  # of measurements


@dataclass(frozen=True)
class Event:
    """Something that happened to a card. ``note``: the evidence, or what was tried."""

    when: float
    what: str
    note: str = ""


@dataclass(frozen=True)
class Card:
    """One thing that EREN has learned."""

    number: int
    kind: str
    said: str  # the user's sentence in its plain form, or the problem
    solution: str  # the commands it stands for, or what helps
    cause: str = ""
    about: str = ""  # the program it is about, if one is named
    category: str = "Other"
    state: str = UNVERIFIED
    made: float = 0.0
    changed: float = 0.0
    worked: int = 0
    failed: int = 0
    events: tuple[Event, ...] = ()
    key: str = ""  # of a problem that EREN has met itself: which action, of what, and what went wrong
    remedy: str = ""  # the fixed name of the step that helped
    version: str = ""  # of the program
    seconds: float = 0.0  # how long it took when it worked


@dataclass(frozen=True)
class Measured:
    """How one action ended. ``key``: which action, and of which approved program."""

    when: float
    key: str
    outcome: str
    problem: str = ""
    helped: str = ""  # the fixed name of the step that helped, or an empty text
    seconds: float = 0.0
    version: str = ""


_NAMES = tuple(field.name for field in fields(Card) if field.name != "events")


class ExperienceStore:
    """Loads and saves the cards. Each call opens its own connection."""

    def __init__(self, path: Path) -> None:
        """Use ``path``; nothing is read or written yet."""
        self._path, self._before = path, path.with_suffix(".json")

    def load(self) -> tuple[tuple[Card, ...], bool]:
        """Return the cards, and whether an unusable file was set aside.

        Raises:
            OSError: If the file exists but cannot be read or set aside now.
        """
        if not self._path.exists():
            return self._take_over()
        try:
            with self._connect() as connection:
                return _read(connection), False
        except (ValueError, TypeError, _Damaged):
            os.rename(self._path, _free_name(self._path))  # on Windows this never replaces a file
            return (), True

    def save(self, changed: tuple[Card, ...], gone: tuple[int, ...] = ()) -> None:
        """Write ``changed`` and remove the cards with the numbers ``gone``, all or nothing. Raises ``OSError`` if that fails."""
        try:
            with self._connect() as connection, connection:
                for card in changed:
                    connection.execute(f"INSERT OR REPLACE INTO cards ({', '.join(_NAMES)}) VALUES ({', '.join('?' * len(_NAMES))})",  # noqa: S608
                                       [getattr(card, name) for name in _NAMES])
                for number in (*(card.number for card in changed), *gone):
                    connection.execute("DELETE FROM events WHERE card = ?", (number,))
                for number in gone:
                    connection.execute("DELETE FROM cards WHERE number = ?", (number,))
                connection.executemany("INSERT INTO events (card, position, moment, what, note) VALUES (?, ?, ?, ?, ?)", [
                    (card.number, at, event.when, event.what, event.note) for card in changed for at, event in enumerate(card.events)])
        except _Damaged as error:
            raise OSError("The experience file is damaged.") from error

    def measure(self, one: Measured) -> None:
        """Keep one measurement, and forget those that are too old. Raises ``OSError`` if that fails."""
        try:
            with self._connect() as connection, connection:
                connection.execute("INSERT INTO actions (moment, key, outcome, problem, helped, seconds, version) VALUES (?, ?, ?, ?, ?, ?, ?)", astuple(one))
                connection.execute("DELETE FROM actions WHERE moment < ?", (one.when - KEPT_SECONDS,))
        except _Damaged as error:
            raise OSError("The experience file is damaged.") from error

    def measured(self, key: str, since: float) -> tuple[Measured, ...]:
        """Return the measurements for ``key`` since then, the oldest first. Raises ``OSError`` if that fails."""
        if not self._path.exists():
            return ()
        try:
            with self._connect() as connection:
                return tuple(Measured(*row) for row in connection.execute(
                    "SELECT moment, key, outcome, problem, helped, seconds, version FROM actions WHERE key = ? AND moment >= ? ORDER BY moment, rowid", (key, since)))
        except _Damaged as error:
            raise OSError("The experience file is damaged.") from error

    def measured_all(self, beginning: str, since: float) -> tuple[Measured, ...]:
        """Return the measurements whose key begins so, the oldest first. Raises ``OSError`` if that fails."""
        if not self._path.exists():
            return ()
        try:
            with self._connect() as connection:
                return tuple(Measured(*row) for row in connection.execute(
                    "SELECT moment, key, outcome, problem, helped, seconds, version FROM actions WHERE substr(key, 1, ?) = ? AND moment >= ? ORDER BY moment, rowid",
                    (len(beginning), beginning, since)))
        except _Damaged as error:
            raise OSError("The experience file is damaged.") from error

    # -- the parts ---------------------------------------------------------------------------------------------

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """Open the file, and make its tables if it is new. Raises ``OSError`` if it cannot be used now, ``_Damaged`` if it is broken."""
        try:
            with closing(sqlite3.connect(self._path, timeout=5.0)) as connection:
                version = connection.execute("PRAGMA user_version").fetchone()[0]
                if version not in (0, 1, FORMAT) or (version == 0 and connection.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()[0]):
                    raise _Damaged
                connection.execute("PRAGMA secure_delete = ON")  # a deleted card must not stay in the free space of the file
                if version < FORMAT:  # all or nothing
                    connection.executescript(f"BEGIN; {'' if version else _SCHEMA} {_SECOND} PRAGMA user_version = {FORMAT}; COMMIT;")
                yield connection
        except sqlite3.Error as error:
            code = getattr(error, "sqlite_errorcode", sqlite3.SQLITE_CORRUPT) & 0xFF
            if code in _NOT_DAMAGE:
                raise OSError("The experience file cannot be used now.") from error
            raise _Damaged from error

    def _take_over(self) -> tuple[tuple[Card, ...], bool]:
        """Read the file of Web E1 once, and keep it under another name."""
        try:
            content = self._before.read_bytes()
        except FileNotFoundError:
            return (), False
        try:
            cards = parse_first_format(content)
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
            os.rename(self._before, _free_name(self._before))
            return (), True
        if cards:
            self.save(cards)
            os.rename(self._before, _free_name(self._before, "taken-over"))
        return cards, False


class _Damaged(Exception):
    """The file is no usable memory."""


def _free_name(path: Path, word: str = "unusable") -> Path:
    number = 1
    while (free := path.with_name(f"{path.stem}.{word}-{number}{path.suffix}")).exists():
        number += 1
    return free


def _is_time(value: object) -> bool:
    return type(value) in (int, float) and 0 <= value < 1e11  # type: ignore[operator]


def check(card: Card) -> None:
    """Raise ``ValueError`` if anything in ``card`` is not as it must be."""
    if card.kind not in KINDS or card.state not in STATES or card.category not in CATEGORIES:
        raise ValueError("not a card")
    if not all(type(number) is int and number >= 0 for number in (card.number, card.worked, card.failed)) or not all(map(_is_time, (card.made, card.changed, card.seconds))):
        raise ValueError("not a card")
    if not all(isinstance(text, str) for text in (card.said, card.solution, card.cause, card.about, card.key, card.remedy, card.version)) or not card.said:
        raise ValueError("not a card")
    if (card.kind == OWN) != bool(card.key):
        raise ValueError("not a card")
    if max(map(len, (card.said, card.cause, card.about, card.key, card.remedy, card.version))) > MOST_WORDS or len(card.solution) > MOST_SOLUTION or len(card.events) > MOST_EVENTS:
        raise ValueError("not a card")
    if not all(_is_time(event.when) and event.what in EVENTS and isinstance(event.note, str) and len(event.note) <= MOST_WORDS for event in card.events):
        raise ValueError("not a card")


def _read(connection: sqlite3.Connection) -> tuple[Card, ...]:
    if connection.execute("PRAGMA quick_check(1)").fetchone()[0] != "ok" or connection.execute("SELECT COUNT(*) FROM cards").fetchone()[0] > MOST_CARDS:
        raise ValueError("not a memory")
    events: dict[int, list[Event]] = {}
    for number, when, what, note in connection.execute("SELECT card, moment, what, note FROM events ORDER BY card, position"):
        events.setdefault(number, []).append(Event(when, what, note))
    cards = tuple(Card(**dict(zip(_NAMES, row, strict=True)), events=tuple(events.pop(row[0], ())))
                  for row in connection.execute(f"SELECT {', '.join(_NAMES)} FROM cards ORDER BY number"))  # noqa: S608
    for card in cards:
        check(card)
    if events:
        raise ValueError("something happened to a card that does not exist")
    return cards


def parse_first_format(content: bytes) -> tuple[Card, ...]:
    """Return the cards in a file of Web E1. Raises ``ValueError`` and the like if anything in it is wrong."""
    data = json.loads(content.decode("utf-8"))
    if data["format"] != 1 or not isinstance(data["cards"], list) or len(data["cards"]) > MOST_CARDS:
        raise ValueError("another format")
    cards = tuple(Card(one["number"], WORDS, one["said"], one["does"], "", "", "Your words", one["state"], one["made"], one["changed"], one["helped"], 0,
                       tuple(Event(when, what) for when, what in one["history"])) for one in data["cards"])
    for card in cards:
        check(card)
    if len({card.number for card in cards}) != len(cards) or len({card.said for card in cards}) != len(cards):
        raise ValueError("two cards for one thing")
    return cards
