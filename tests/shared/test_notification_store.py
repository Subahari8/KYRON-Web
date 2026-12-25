"""Web M5-D: the saved notification history. All data is invented."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from shared.storage.notifications import History, Note, NotificationStore

NOON = datetime(2026, 12, 25, 12, tzinfo=timezone.utc)
SOME = History((Note(1, NOON, "warning", "Recovery", "KYRON was not closed \u00e4"), Note(4, NOON, "critical", "x", "y", True)), 5, NOON)


def test_what_is_saved_comes_back(tmp_path: Path):
    store = NotificationStore(tmp_path / "n.json")
    assert store.load() == (History(), False) and list(tmp_path.iterdir()) == []  # reading makes no file
    store.save(SOME)
    assert store.load() == (SOME, False) and [path.name for path in tmp_path.iterdir()] == ["n.json"]


def test_another_time_zone_is_the_same_moment(tmp_path: Path):
    store = NotificationStore(tmp_path / "n.json")
    store.save(History((Note(1, NOON.astimezone(timezone(timedelta(hours=5, minutes=30))), "warning", "a", "b"),), 1))
    assert store.load()[0].notes[0].time == NOON


def changed(**change: object) -> bytes:
    note = {"number": 1, "time": NOON.isoformat(), "level": "warning", "source": "a", "text": "b", "read": False}
    data = {"format": 1, "last": 1, "quiet_since": None, "notes": [{**note, **{k: v for k, v in change.items() if k in note}}]}
    data.update({key: value for key, value in change.items() if key not in note})
    return json.dumps(data).encode()


@pytest.mark.parametrize("content", [
    b"", b"{", b"[]", b"null", b"\xff\xfe", b"[" * 100_000, changed(format=2), changed(last="1"), changed(last=0), changed(number=0),
    changed(number=True), changed(level="fatal"), changed(read=1), changed(text=5), changed(text="x" * 501), changed(time="yesterday"),
    changed(time="2026-12-25T12:00:00"), changed(quiet_since="now"), changed(notes=5), changed(notes=[{}])], ids=lambda content: str(content[:40]))
def test_an_unusable_file_is_set_aside_and_never_overwritten(tmp_path: Path, content: bytes):
    path = tmp_path / "n.json"
    for number in (1, 2):
        path.write_bytes(content)
        assert NotificationStore(path).load() == (History(), True)
        assert not path.exists() and (tmp_path / f"n.unusable-{number}.json").read_bytes() == content


def test_a_good_file_is_not_set_aside(tmp_path: Path):
    (tmp_path / "n.json").write_bytes(changed())
    assert NotificationStore(tmp_path / "n.json").load()[1] is False


def test_a_failed_save_leaves_the_old_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    store = NotificationStore(tmp_path / "n.json")
    store.save(SOME)

    def full(*_: object) -> None:
        raise OSError("disk full")
    monkeypatch.setattr("shared.storage.safe_file.os.replace", full)
    with pytest.raises(OSError):
        store.save(History())
    monkeypatch.undo()
    assert store.load() == (SOME, False)
