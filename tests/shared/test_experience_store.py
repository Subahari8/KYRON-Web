"""Web L1: the saved cards of what EREN has learned."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from shared.storage import experience
from shared.storage.experience import MOST_CARDS, MOST_EVENTS, MOST_SOLUTION, MOST_WORDS, Card, Event, ExperienceStore, Measured, parse_first_format

ONE = Card(1, "words", "work time \u00fc", "open brave", "", "Brave", "Your words", "verified", 5.0, 6.5, 2, 1, (Event(5.0, "made"), Event(6.5, "worked", "seen")))
TWO = Card(4, "problem", "no sound", "line 1\nline 2", "a cause", "", "Sound", "rejected", 1.0, 1.0)


def test_cards_come_back_as_they_were(tmp_path: Path):
    store = ExperienceStore(tmp_path / "experience.sqlite3")
    assert store.load() == ((), False) and list(tmp_path.iterdir()) == []  # looking writes nothing
    store.save((ONE, TWO))
    assert store.load() == ((ONE, TWO), False)
    changed = Card(**{**vars(ONE), "said": "play time", "events": ONE.events[:1]})
    store.save((changed,), (4,))
    assert ExperienceStore(tmp_path / "experience.sqlite3").load() == ((changed,), False)


def test_a_deleted_card_leaves_no_trace(tmp_path: Path):
    store = ExperienceStore(tmp_path / "e.sqlite3")
    store.save((Card(**{**vars(ONE), "said": "zebrafinch"}),))
    assert b"zebrafinch" in (tmp_path / "e.sqlite3").read_bytes()
    store.save((), (1,))
    assert all(b"zebrafinch" not in path.read_bytes() for path in tmp_path.iterdir())


def spoil(path: Path, *commands: str) -> None:
    with closing(sqlite3.connect(path)) as connection, connection:
        for command in commands:
            connection.execute(command)


@pytest.mark.parametrize("command", [
    "UPDATE cards SET kind = 'x'", "UPDATE cards SET state = 'x'", "UPDATE cards SET category = 'x'", "UPDATE cards SET said = ''", f"UPDATE cards SET said = '{'x' * (MOST_WORDS + 1)}'",
    f"UPDATE cards SET solution = '{'x' * (MOST_SOLUTION + 1)}'", "UPDATE cards SET worked = -1", "UPDATE cards SET worked = 'many'", "UPDATE cards SET made = 'now'", "UPDATE cards SET changed = 1e300",
    "UPDATE cards SET cause = x'00ff'", "UPDATE events SET what = 'x'", "UPDATE events SET moment = -1", "UPDATE events SET card = 9", f"UPDATE events SET note = '{'x' * (MOST_WORDS + 1)}'",
    "DROP TABLE events", "ALTER TABLE cards DROP COLUMN cause", "PRAGMA user_version = 3", "UPDATE cards SET key = 'x'", "UPDATE cards SET seconds = 'long'", "PRAGMA user_version = 0"])
def test_what_is_wrong_is_kept_beside_and_never_used(tmp_path: Path, command: str):
    path = tmp_path / "experience.sqlite3"
    ExperienceStore(path).save((ONE,))
    spoil(path, command)
    content = path.read_bytes()
    assert ExperienceStore(path).load() == ((), True) and not path.exists()
    assert (tmp_path / "experience.unusable-1.sqlite3").read_bytes() == content


@pytest.mark.parametrize("content", [b"no database at all" * 100, b"SQLite format 3\x00" + b"\xff" * 5000])
def test_a_broken_file_is_kept_beside(tmp_path: Path, content: bytes):
    path = tmp_path / "e.sqlite3"
    path.write_bytes(content)
    assert ExperienceStore(path).load() == ((), True) and (tmp_path / "e.unusable-1.sqlite3").read_bytes() == content


def test_too_many_cards_or_events_are_no_memory(tmp_path: Path):
    for name, cards in (("a", tuple(Card(**{**vars(ONE), "number": at}) for at in range(MOST_CARDS + 1))), ("b", (Card(**{**vars(ONE), "events": ONE.events[:1] * (MOST_EVENTS + 1)}),))):
        store = ExperienceStore(tmp_path / f"{name}.sqlite3")
        store.save(cards)
        assert store.load() == ((), True), name


def test_a_file_that_is_busy_is_neither_lost_nor_set_aside(tmp_path: Path, monkeypatch):
    path = tmp_path / "e.sqlite3"
    ExperienceStore(path).save((ONE,))
    real = sqlite3.connect
    monkeypatch.setattr(sqlite3, "connect", lambda where, timeout=0: real(where, timeout=0.05))
    with closing(real(path)) as other:
        other.execute("BEGIN EXCLUSIVE")
        with pytest.raises(OSError):
            ExperienceStore(path).load()
        with pytest.raises(OSError):
            ExperienceStore(path).save((TWO,))
        other.rollback()
    assert ExperienceStore(path).load() == ((ONE,), False)


def test_saving_is_all_or_nothing(tmp_path: Path):
    store = ExperienceStore(tmp_path / "e.sqlite3")
    store.save((ONE,))
    with pytest.raises(OSError):
        store.save((TWO, Card(**{**vars(ONE), "said": None})))
    assert store.load() == ((ONE,), False)


# -- the file of Web E1 ------------------------------------------------------------------------------------------------

FIRST = {"number": 1, "kind": "words", "said": "work time", "does": "open brave", "state": "verified", "made": 5.0, "changed": 6.5, "helped": 2, "history": [[5.0, "made"], [6.5, "worked"]]}


def first(**more) -> bytes:
    return json.dumps({"format": 1, "cards": [{**FIRST, **more}]}).encode()


def test_the_first_file_is_taken_over_once_and_kept(tmp_path: Path):
    (tmp_path / "e.json").write_bytes(first())
    store = ExperienceStore(tmp_path / "e.sqlite3")
    (card,), set_aside = store.load()
    assert (card.said, card.solution, card.state, card.worked, card.category, len(card.events)) == ("work time", "open brave", "verified", 2, "Your words", 2) and not set_aside
    assert (tmp_path / "e.taken-over-1.json").read_bytes() == first() and not (tmp_path / "e.json").exists()
    assert store.load() == ((card,), False)
    store.save((), (1,))
    assert store.load() == ((), False)  # it does not come back


@pytest.mark.parametrize("content", [b"", b"[]", b"{broken", b'{"format": 2, "cards": []}', first(number="1"), first(state="x"), first(said=""), first(made=True), first(history=[[1, "x"]])])
def test_a_first_file_that_is_wrong_is_kept_beside(tmp_path: Path, content: bytes):
    (tmp_path / "e.json").write_bytes(content)
    with pytest.raises((ValueError, KeyError, TypeError, AttributeError)):
        parse_first_format(content)
    assert ExperienceStore(tmp_path / "e.sqlite3").load() == ((), True) and (tmp_path / "e.unusable-1.json").read_bytes() == content


def test_an_empty_first_file_needs_nothing(tmp_path: Path):
    (tmp_path / "e.json").write_bytes(b'{"format": 1, "cards": []}')
    assert ExperienceStore(tmp_path / "e.sqlite3").load() == ((), False)


# -- the first database (Web L1) ------------------------------------------------------------------------------------------


def test_the_first_database_is_extended_and_keeps_everything(tmp_path: Path):
    path = tmp_path / "e.sqlite3"
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.executescript(f"BEGIN; {experience._SCHEMA} PRAGMA user_version = 1; COMMIT;")
        connection.execute("INSERT INTO cards VALUES (3, 'problem', 'no sound', 'restart', '', '', 'Sound', 'verified', 1.0, 2.0, 1, 0)")
        connection.execute("INSERT INTO events VALUES (3, 0, 1.0, 'made', '')")
    store = ExperienceStore(path)
    (card,), set_aside = store.load()
    assert not set_aside and (card.said, card.key, card.seconds, len(card.events)) == ("no sound", "", 0, 1)
    store.measure(Measured(5.0, "APPS|OPEN|brave", "completed"))
    assert store.measured("APPS|OPEN|brave", 0) == (Measured(5.0, "APPS|OPEN|brave", "completed"),) and store.load() == ((card,), False)


def test_old_measurements_go(tmp_path: Path):
    store = ExperienceStore(tmp_path / "e.sqlite3")
    assert store.measured("a", 0) == () and not (tmp_path / "e.sqlite3").exists()
    for when in (0.0, 10.0, experience.KEPT_SECONDS + 5):
        store.measure(Measured(when, "a", "completed"))
    assert [one.when for one in store.measured("a", 0)] == [10.0, experience.KEPT_SECONDS + 5]
