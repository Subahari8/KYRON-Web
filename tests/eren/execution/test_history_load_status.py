"""SY-004: how the mission history was loaded (DS-14 to DS-16; AC-26 to AC-31).

The recovery facts of AC-30 were observed at HEAD ``6477fca`` before SY-004 and
are written here as literals, so a change in recovery fails these tests.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Iterator
from datetime import datetime, timezone
from pathlib import Path

import pytest

from eren.core.contracts import MissionsView
from eren.execution.history import HISTORY_LIMIT, HistoryLoadStatus, MissionStore, StoredMissions
from eren.execution.mission_manager import MissionManager
from eren.execution.models import MissionSnapshot, MissionStatus
from tests.eren.execution.support import GateExecutor, manager_with, plan, wait_for

WHEN = datetime(2026, 12, 18, 6, 0, tzinfo=timezone.utc)
CORRUPT = [b"{not json", b"", b"\xff\xfe\x00", b"[]", b'{"format": "other"}',
           b'{"format": "kyron-missions", "history": [{"id": "1"}]}', b'{"format": "kyron-missions", "unfinished": 3}']


def mission(number: int = 1, status: MissionStatus = MissionStatus.COMPLETED) -> MissionSnapshot:
    return MissionSnapshot(str(number), f"M{number}", status, WHEN, (), WHEN, WHEN)


@pytest.fixture
def make(tmp_path: Path) -> Iterator[Callable[[], MissionManager]]:
    """Build managers with one working executor on ``tmp_path/missions.json``; stop them afterwards."""
    made: list[MissionManager] = []

    def build() -> MissionManager:
        made.append(manager_with(tmp_path, GateExecutor("A")))
        return made[-1]

    yield build
    for manager in made:
        manager.stop()


class Views:
    """Mission observer: EREN calls it after each attempt to save, also after one that failed."""

    def __init__(self) -> None:
        self.seen: list[MissionsView] = []

    def on_missions(self, view: MissionsView) -> None:
        self.seen.append(view)


def run_one(manager: MissionManager, path: Path) -> None:
    """Complete one mission, wait until EREN has tried to save it, and read the file once.

    Reading again and again while EREN replaces the file is refused by Windows now and then. After the
    message about the finished mission nothing is written any more, so one reading must be enough.
    """
    before = len(manager.view(history=HISTORY_LIMIT).history)
    views = Views()
    manager.add_observer(views)
    number = manager.submit(plan("A"))
    assert wait_for(lambda: any(view.history and view.history[0].id == number for view in list(views.seen)))
    manager.remove_observer(views)
    assert len(manager.view(history=HISTORY_LIMIT).history) == before + 1
    saved = {item["id"]: item["status"] for item in json.loads(path.read_text(encoding="utf-8"))["history"]}
    assert saved[number] == "completed"


# -- AC-26 the store determines the status ---------------------------------------------------------


def test_ac26_populated_and_empty_files_are_loaded(tmp_path: Path) -> None:
    store = MissionStore(tmp_path / "missions.json")
    store.save([], [mission()])
    assert store.load() == StoredMissions(history=(mission(),), status=HistoryLoadStatus.LOADED)
    store.save([], [])
    assert store.load() == StoredMissions(status=HistoryLoadStatus.LOADED)


def test_ac26_no_file_is_missing(tmp_path: Path) -> None:
    assert MissionStore(tmp_path / "missions.json").load() == StoredMissions(status=HistoryLoadStatus.MISSING)


@pytest.mark.parametrize("content", CORRUPT)
def test_ac26_an_existing_file_that_cannot_be_parsed_is_unreadable(tmp_path: Path, content: bytes) -> None:
    path = tmp_path / "missions.json"
    path.write_bytes(content)
    assert MissionStore(path).load() == StoredMissions(status=HistoryLoadStatus.UNREADABLE)


def test_ac26_a_file_that_cannot_be_read_is_unreadable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "missions.json"
    MissionStore(path).save([], [mission()])
    monkeypatch.setattr(Path, "read_text", lambda *a, **k: (_ for _ in ()).throw(PermissionError(13, "denied")))
    assert MissionStore(path).load().status is HistoryLoadStatus.UNREADABLE


# -- AC-27 to AC-29 the manager keeps the status of its one load -----------------------------------


@pytest.mark.parametrize("existing, expected", [(True, HistoryLoadStatus.LOADED), (False, HistoryLoadStatus.MISSING)])
def test_ac27_missions_and_saves_do_not_change_the_status(tmp_path: Path, make, existing: bool,
                                                          expected: HistoryLoadStatus) -> None:
    path = tmp_path / "missions.json"
    if existing:
        MissionStore(path).save([], [])
    manager = make()
    assert manager.history_load_status is None  # nothing loaded yet
    manager.start()
    assert manager.history_load_status is expected
    run_one(manager, path)
    assert manager.history_load_status is expected
    manager.stop()
    assert manager.history_load_status is expected


def test_ac28_ac29_unreadable_lasts_for_the_session_and_a_new_session_loads_afresh(tmp_path: Path, make) -> None:
    path = tmp_path / "missions.json"
    path.write_text("{not json", encoding="utf-8")
    first = make()
    first.start()
    assert first.history_load_status is HistoryLoadStatus.UNREADABLE
    run_one(first, path)
    assert json.loads(path.read_text(encoding="utf-8"))["format"] == "kyron-missions"  # a valid file was saved
    assert first.history_load_status is HistoryLoadStatus.UNREADABLE
    first.stop()

    second = make()
    second.start()
    assert second.history_load_status is HistoryLoadStatus.LOADED
    assert len(second.view(history=HISTORY_LIMIT).history) == 1
    second.stop()

    path.unlink()
    third = make()
    third.start()
    assert third.history_load_status is HistoryLoadStatus.MISSING


# -- AC-30 recovery is the same as at 6477fca ------------------------------------------------------


def test_ac30_recovery_of_a_corrupted_file_is_unchanged(tmp_path: Path, make, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger="eren.execution")
    path, other = tmp_path / "missions.json", tmp_path / "other.txt"
    path.write_text("{not json", encoding="utf-8")
    other.write_text("kept", encoding="utf-8")

    manager = make()
    manager.start()

    view = manager.view(history=HISTORY_LIMIT)
    assert (view.active, view.queued, view.history) == (None, (), ())
    assert (tmp_path / "missions.corrupt").read_text(encoding="utf-8") == "{not json"  # moved aside, intact
    assert other.read_text(encoding="utf-8") == "kept"
    assert [(r.levelname, r.name, r.getMessage()) for r in caplog.records] == [
        ("WARNING", "eren.execution.history", "Mission file unreadable (JSONDecodeError); moved aside.")]


def test_ac30_a_file_that_cannot_be_moved_aside_is_logged_as_before(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                                    caplog: pytest.LogCaptureFixture) -> None:
    path = tmp_path / "missions.json"
    path.write_text("{not json", encoding="utf-8")
    monkeypatch.setattr("eren.execution.history.os.replace", lambda *a: (_ for _ in ()).throw(PermissionError("x")))
    assert MissionStore(path).load() == StoredMissions(status=HistoryLoadStatus.UNREADABLE)
    assert [r.getMessage() for r in caplog.records] == [
        "Mission file unreadable (JSONDecodeError); moved aside.", "Mission file could not be moved aside."]
    assert path.read_text(encoding="utf-8") == "{not json"


def test_ac30_retention_is_still_fifty(tmp_path: Path) -> None:
    assert HISTORY_LIMIT == 50
    store = MissionStore(tmp_path / "missions.json")
    store.save([], [mission(n) for n in range(60)])
    assert [m.id for m in store.load().history] == [str(n) for n in range(50)]


def test_ac30_crash_recovery_keeps_the_start_time_and_reports_loaded(tmp_path: Path, make) -> None:
    path = tmp_path / "missions.json"
    started = MissionSnapshot("7", "M7", MissionStatus.RUNNING, WHEN, (), WHEN)
    MissionStore(path).save([started], [])
    manager = make()
    manager.start()
    (recovered,) = manager.view(history=HISTORY_LIMIT).history
    assert recovered.interrupted and recovered.status is MissionStatus.FAILED and recovered.started_at == WHEN
    assert manager.history_load_status is HistoryLoadStatus.LOADED


# -- AC-31 read-only -------------------------------------------------------------------------------


def test_ac31_the_status_cannot_be_set_from_outside(make) -> None:
    manager = make()
    with pytest.raises(AttributeError):
        manager.history_load_status = HistoryLoadStatus.LOADED  # type: ignore[misc]
    with pytest.raises(AttributeError):
        StoredMissions().status = HistoryLoadStatus.MISSING  # type: ignore[misc]
