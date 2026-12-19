"""SY-004: day summaries, phrases and the briefing date (AC-7 to AC-11, AC-14, AC-15, AC-17 to AC-21).

Pure functions with fixed times. Zones are fixed offsets; nothing reads the PC's clock or the real user folder.
"""

from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from eren.conversation import continuity
from eren.conversation.continuity import (
    BriefingDateStore,
    is_summary_request,
    local_now,
    today_text,
    yesterday_sentence,
)
from eren.conversation.daily import briefing_text
from eren.execution.history import HISTORY_LIMIT, HistoryLoadStatus, MissionStore
from eren.execution.models import MissionSnapshot, MissionStatus

UTC = timezone.utc
IST = timezone(timedelta(hours=5, minutes=30))
ZONES = [UTC, IST, timezone(timedelta(hours=-5)), timezone(timedelta(hours=14)), timezone(timedelta(hours=-12))]
NOW = datetime(2026, 12, 19, 8, 0, tzinfo=IST)
LOADED, MISSING, UNREADABLE = HistoryLoadStatus.LOADED, HistoryLoadStatus.MISSING, HistoryLoadStatus.UNREADABLE
COMPLETED, FAILED, CANCELLED = MissionStatus.COMPLETED, MissionStatus.FAILED, MissionStatus.CANCELLED


def at(day: int, hour: int, minute: int = 0, zone: timezone = IST) -> datetime:
    """A local time in December 2026, as stored (UTC)."""
    return datetime(2026, 12, day, hour, minute, tzinfo=zone).astimezone(UTC)


def mission(status: MissionStatus, started: datetime | None, *, title: str = "M", id: str = "1",
            created: datetime | None = None, finished: datetime | None = None, interrupted: bool = False) -> MissionSnapshot:
    begin = created or started
    assert begin is not None
    return MissionSnapshot(id, title, status, begin, (), started, finished or started or begin, None, interrupted)


def yesterday(*missions: MissionSnapshot, status: HistoryLoadStatus | None = LOADED) -> str | None:
    return yesterday_sentence(missions, status, NOW, IST)


def today(*missions: MissionSnapshot, status: HistoryLoadStatus | None = LOADED) -> str:
    return today_text(missions, status, NOW, IST)


# -- AC-11 counts by outcome, one day only ---------------------------------------------------------


def test_ac11_exact_counts_of_the_previous_day_only() -> None:
    missions = [
        mission(COMPLETED, at(18, 10)), mission(COMPLETED, at(18, 11)), mission(COMPLETED, at(18, 12)),
        mission(FAILED, at(18, 13), title="RUN PROJECT in GODOT"),
        mission(FAILED, at(18, 9), title="CREATE RED CUBE in BLENDER", interrupted=True),
        mission(CANCELLED, at(18, 14)), mission(CANCELLED, at(18, 15)),
        mission(FAILED, at(17, 10), title="TOO OLD"), mission(FAILED, at(19, 7), title="TODAY"),
    ]
    assert yesterday(*missions) == (
        'Yesterday: 3 completed, 1 failed, 1 interrupted, 2 cancelled. '
        'Failed or interrupted: "CREATE RED CUBE in BLENDER", "RUN PROJECT in GODOT".')
    assert today(*missions) == 'Today: 0 completed, 1 failed, 0 interrupted, 0 cancelled. Failed or interrupted: "TODAY".'


def test_ac11_without_problems_there_are_no_titles() -> None:
    assert yesterday(mission(COMPLETED, at(18, 10))) == "Yesterday: 1 completed, 0 failed, 0 interrupted, 0 cancelled."


def test_ac11_no_search_back_over_an_empty_day() -> None:
    assert yesterday(mission(COMPLETED, at(17, 10))) == "Yesterday: no missions recorded."


def test_ac11_previous_day_crosses_month_and_year() -> None:
    new_year = datetime(2027, 1, 1, 0, 5, tzinfo=IST)
    text = yesterday_sentence([mission(COMPLETED, at(31, 23, 59))], LOADED, new_year, IST)
    assert text == "Yesterday: 1 completed, 0 failed, 0 interrupted, 0 cancelled."


def test_an_interrupted_mission_is_never_also_failed() -> None:
    assert "0 failed, 1 interrupted" in today(mission(FAILED, at(19, 7), interrupted=True))


# -- AC-14, AC-15 and the unavailable texts --------------------------------------------------------


def test_ac14_ac15_empty_and_missing_history_give_the_same_texts(tmp_path: Path) -> None:
    store = MissionStore(tmp_path / "missions.json")
    missing = store.load()
    store.save([], [])
    loaded = store.load()
    assert (missing.status, loaded.status) == (MISSING, LOADED)
    for stored in (missing, loaded):
        assert yesterday(*stored.history, status=stored.status) == "Yesterday: no missions recorded."
        assert today(*stored.history, status=stored.status) == "No missions recorded."


def test_unreadable_history_is_never_counted_or_called_empty() -> None:
    for missions in ((), (mission(COMPLETED, at(18, 10)), mission(COMPLETED, at(19, 7)))):
        assert yesterday(*missions, status=UNREADABLE) == "Yesterday's mission summary is unavailable."
        assert today(*missions, status=UNREADABLE) == "Today's mission summary is unavailable."


def test_without_a_mission_manager_the_briefing_has_no_sentence() -> None:
    assert yesterday(status=None) is None
    assert today(status=None) == "Today's mission summary is unavailable."


# -- AC-17 to AC-19 the day of a mission -----------------------------------------------------------


def test_ac17_a_crash_is_counted_on_the_day_the_mission_ran() -> None:
    crashed = mission(FAILED, at(18, 22, 30), finished=at(19, 8), interrupted=True, title="NIGHT")
    assert yesterday(crashed) == ('Yesterday: 0 completed, 0 failed, 1 interrupted, 0 cancelled. '
                                  'Failed or interrupted: "NIGHT".')
    assert today(crashed) == "No missions recorded."


def test_ac18_a_mission_that_never_started_counts_on_its_creation_day() -> None:
    never = mission(CANCELLED, None, created=at(18, 23), finished=at(19, 1))
    assert yesterday(never) == "Yesterday: 0 completed, 0 failed, 0 interrupted, 1 cancelled."
    assert today(never) == "No missions recorded."


def test_the_start_day_wins_over_the_creation_day() -> None:
    late = mission(COMPLETED, at(19, 0, 1), created=at(18, 23, 59))
    assert today(late) == "Today: 1 completed, 0 failed, 0 interrupted, 0 cancelled."


@pytest.mark.parametrize("zone", ZONES, ids=str)
def test_ac19_times_near_local_midnight_fall_on_the_right_day(zone: timezone) -> None:
    now = datetime(2026, 12, 19, 8, 0, tzinfo=zone)
    before, after = at(18, 23, 59, zone), at(19, 0, 0, zone)
    assert today_text([mission(COMPLETED, before)], LOADED, now, zone) == "No missions recorded."
    assert today_text([mission(COMPLETED, after)], LOADED, now, zone).startswith("Today: 1 completed")
    assert (yesterday_sentence([mission(COMPLETED, before)], LOADED, now, zone) or "").startswith("Yesterday: 1 completed")


def test_ac19_naive_stored_times_are_utc_and_a_naive_now_is_local() -> None:
    stored = datetime(2026, 12, 18, 18, 30)  # 00:00 on the 19th in IST
    naive_now = datetime(2026, 12, 19, 0, 30)
    assert today_text([mission(COMPLETED, stored)], LOADED, naive_now, IST).startswith("Today: 1 completed")
    assert local_now(naive_now, IST) == datetime(2026, 12, 19, 0, 30, tzinfo=IST)
    assert local_now(datetime(2026, 12, 18, 19, 0, tzinfo=UTC), IST).hour == 0


def test_without_a_zone_windows_current_zone_is_used() -> None:
    naive = datetime(2026, 12, 19, 8, 0)
    assert local_now(naive, None) == naive.astimezone()
    run = mission(COMPLETED, naive.astimezone(UTC))
    assert today_text([run], LOADED, naive, None).startswith("Today: 1 completed")


# -- AC-20 retention -------------------------------------------------------------------------------


def full(day: int, count: int = HISTORY_LIMIT) -> list[MissionSnapshot]:
    return [mission(COMPLETED, at(day, 7), id=str(n)) for n in range(count)]


def test_ac20_a_full_history_that_does_not_reach_back_is_marked() -> None:
    assert today(*full(19)) == "Today (at least): 50 completed, 0 failed, 0 interrupted, 0 cancelled."
    assert yesterday(*full(18)) == "Yesterday (at least): 50 completed, 0 failed, 0 interrupted, 0 cancelled."


def test_ac20_a_day_that_may_have_been_cut_is_never_called_empty() -> None:
    assert yesterday(*full(19)) == "Yesterday (at least): 0 completed, 0 failed, 0 interrupted, 0 cancelled."


def test_ac20_counts_are_exact_below_the_limit_or_with_an_older_mission() -> None:
    assert today(*full(19, 49)).startswith("Today: 49 completed")
    assert today(*full(19, 49), mission(COMPLETED, at(18, 23))).startswith("Today: 49 completed")


def test_ac20_only_the_finish_time_shows_how_far_history_reaches() -> None:
    crashed = mission(FAILED, at(18, 22), finished=at(19, 8), interrupted=True)  # ran before, finished today
    assert today(*full(19, 49), crashed).startswith("Today (at least): 49 completed")


def test_ac20_a_mission_finished_exactly_at_midnight_does_not_prove_coverage() -> None:
    assert today(*full(19, 49), mission(COMPLETED, at(19, 0))).startswith("Today (at least): 50 completed")


# -- AC-21 titles ----------------------------------------------------------------------------------


def test_ac21_the_three_earliest_problems_are_named_in_time_order() -> None:
    missions = [mission(FAILED, at(18, hour), title=f"T{hour}", id=str(hour)) for hour in (15, 9, 12, 20)]
    missions.append(mission(CANCELLED, at(18, 1), title="CANCELLED"))
    expected = 'Failed or interrupted: "T9", "T12", "T15".'
    assert (yesterday(*missions) or "").endswith(expected)
    assert yesterday(*reversed(missions)) == yesterday(*missions)


def test_ac21_equal_times_are_ordered_by_id() -> None:
    missions = [mission(FAILED, at(18, 9), title=f"T{i}", id=i) for i in "dbca"]
    assert (yesterday(*missions) or "").endswith('"Ta", "Tb", "Tc".')


def test_ac21_titles_are_shown_as_stored_without_control_characters() -> None:
    text = yesterday(mission(FAILED, at(18, 9), title='A {x} "q"\n\tB'))
    assert (text or "").endswith('Failed or interrupted: "A {x} "q"  B".')
    assert 'A {x} "q"  B' in briefing_text(8, text)


# -- the briefing frame and the phrases ------------------------------------------------------------


def test_the_sentence_goes_between_readiness_and_question() -> None:
    assert briefing_text(8, "Yesterday: no missions recorded.") == (
        "Good morning. KYRON is ready. Yesterday: no missions recorded. What are your plans for today?")
    assert briefing_text(8, None) == briefing_text(8) == "Good morning. KYRON is ready. What are your plans for today?"


@pytest.mark.parametrize("phrase", [
    "Eren, summarize my day.", "Summarize my day.", "Eren, summarise my day.", "Summarise my day.",
    "Eren, what did I do today?", "What did I do today?", "what did i do today", "SUMMARIZE MY DAY", "eren summarize my day",
    "  summarize   my day  ", "summarize my day?",
])
def test_ac13_the_approved_phrases(phrase: str) -> None:
    assert is_summary_request(phrase)


@pytest.mark.parametrize("phrase", [
    "summarize my week", "what did I do yesterday", "summarize my day please", "please summarize my day",
    "summarize the day", "what did I do today in Blender", "summarize my day!", "summarize my day..", "summarize my days",
    "Erenummarize my day", "Eren", "", "what will I do today",
])
def test_ac13_near_misses_are_not_summaries(phrase: str) -> None:
    assert not is_summary_request(phrase)


# -- AC-7 to AC-10 the briefing date ---------------------------------------------------------------

TODAY = date(2026, 12, 19)


def test_default_location_is_the_per_user_conversation_folder(isolated_local_app_data: Path) -> None:
    assert BriefingDateStore().path == isolated_local_app_data / "KYRON" / "conversation" / "briefing.json"


def test_ac7_a_missing_file_means_due_and_recording_creates_it(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    store = BriefingDateStore(tmp_path / "new" / "briefing.json")
    assert store.due(TODAY)
    assert not store.path.exists()  # asking writes nothing
    store.record(TODAY)
    assert json.loads(store.path.read_text(encoding="utf-8")) == {
        "format": "kyron-briefing", "format_version": 1, "last_briefing": "2026-12-19"}
    assert [p.name for p in store.path.parent.iterdir()] == ["briefing.json"]  # no temporary file left
    assert not store.due(TODAY) and store.due(TODAY + timedelta(days=1))
    assert caplog.records == []


@pytest.mark.parametrize("content, error", [
    (b"{not json", "JSONDecodeError"), (b"", "JSONDecodeError"), (b"\xff\xfe", "UnicodeDecodeError"), (b"[]", "ValueError"),
    (b'{"format": "other", "last_briefing": "2026-12-19"}', "ValueError"), (b'{"format": "kyron-briefing"}', "KeyError"),
    (b'{"format": "kyron-briefing", "last_briefing": 5}', "TypeError"),
    (b'{"format": "kyron-briefing", "last_briefing": "soon"}', "ValueError"),
    (b'{"format": "kyron-briefing", "last_briefing": "2026-12-20"}', "ValueError"),  # AC-9: later than today
])
def test_ac8_ac9_an_unusable_file_means_due_and_is_rewritten(tmp_path: Path, caplog: pytest.LogCaptureFixture,
                                                             content: bytes, error: str) -> None:
    store = BriefingDateStore(tmp_path / "briefing.json")
    store.path.write_bytes(content)
    assert store.due(TODAY)
    assert [r.getMessage() for r in caplog.records] == [f"Briefing date unreadable ({error}); replaced."]
    store.record(TODAY)
    assert not store.due(TODAY)
    assert [p.name for p in tmp_path.iterdir()] == ["briefing.json"]  # not moved aside


def test_ac10_a_write_failure_logs_the_error_type_only(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    blocked = tmp_path / "secretfolder"
    blocked.write_text("a file, not a folder", encoding="utf-8")
    BriefingDateStore(blocked / "briefing.json").record(TODAY)  # does not raise
    (record,) = caplog.records
    assert record.getMessage() in ("Briefing date not saved: FileExistsError.", "Briefing date not saved: NotADirectoryError.")
    assert record.exc_info is None and "secretfolder" not in caplog.text


def test_texts_are_the_approved_ones() -> None:
    assert continuity.YESTERDAY_UNAVAILABLE == "Yesterday's mission summary is unavailable."
