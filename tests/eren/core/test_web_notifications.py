"""Web M5-D: what becomes a notification, how long it is kept, and Quiet Mode. The clock and all events are invented."""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from eren.ai.runtime import FAILURES, RuntimeState, RuntimeStatus
from eren.core import web_notifications as notes
from eren.core.contracts import ErenRequest, ErenResult, ResultStatus
from eren.core.web_notifications import CRITICAL, INFORMATION, MOST, WARNING, News, Notifications
from shared.storage.notifications import NotificationStore
from tests.eren.ai.fake_ollama_server import stop_all, wait_for
from tests.eren.core.test_web_composition import Results, guarded, paths  # noqa: F401 - fixtures
from tests.eren.test_m5_integration import Everything


class Time:
    def __init__(self) -> None:
        self.now = datetime(2026, 12, 25, 12, tzinfo=timezone.utc)

    def __call__(self) -> datetime:
        return self.now

    def later(self, **time_: float) -> None:
        self.now += timedelta(**time_)


def centre(folder: Path, clock: Time) -> Notifications:
    made = Notifications(NotificationStore(folder / "n.json"), now=clock)
    made.begin()
    return made


@pytest.fixture
def clock() -> Time:
    return Time()


@pytest.fixture
def made(tmp_path: Path, clock: Time) -> Notifications:
    return centre(tmp_path, clock)


def texts(one: Notifications) -> list[str]:
    return [note["text"] for note in one.view()["notes"]]


def test_the_newest_first_and_kept_over_a_restart(made, tmp_path, clock):
    made.add(INFORMATION, "EREN", "one")
    clock.later(hours=1)
    made.add(CRITICAL, "Recovery", "two")
    assert texts(made) == ["two", "one"] and made.news() == News(2, 2, False)
    again = centre(tmp_path, clock)
    assert again.view() == made.view() and again.news() == made.news()


@pytest.mark.parametrize("level, days", [(INFORMATION, 7), (WARNING, 30)])
def test_how_long_it_is_kept(made, tmp_path, clock, level, days):
    made.add(level, "a", "old")
    made.add(CRITICAL, "a", "critical")
    clock.later(days=days, seconds=-1)
    assert texts(made) == ["critical", "old"]
    clock.later(seconds=1)
    assert texts(made) == ["critical"] and texts(centre(tmp_path, clock)) == ["critical"]
    clock.later(days=5000)
    assert texts(made) == ["critical"]
    assert "old" not in (tmp_path / "n.json").read_text(encoding="utf-8")  # also gone from the file


def test_too_many_never_push_out_a_critical_one(made):
    for number in range(20):
        made.add(CRITICAL, "a", f"critical {number}")
    for number in range(100):
        made.add(WARNING, "a", f"warning {number}")
    for number in range(MOST):
        made.add(INFORMATION, "a", f"information {number}")
    levels = [note["level"] for note in made.view()["notes"]]
    assert (len(levels), levels.count(CRITICAL), levels.count(WARNING)) == (MOST, 20, 100)
    for number in range(100, MOST):
        made.add(WARNING, "a", f"warning {number}")
    levels = [note["level"] for note in made.view()["notes"]]
    assert (len(levels), levels.count(CRITICAL), levels.count(INFORMATION)) == (MOST, 20, 0) and "warning 0" not in texts(made)


def test_the_same_is_not_repeated_at_once(made, clock):
    for _ in range(3):
        made.add(WARNING, "a", "again")
    assert len(texts(made)) == 1
    clock.later(minutes=11)
    made.add(WARNING, "a", "again")
    assert len(texts(made)) == 2


def test_reading_and_clearing_only_what_was_seen(made):
    made.add(INFORMATION, "a", "one")
    made.add(CRITICAL, "a", "two")
    seen = made.news().newest
    made.add(WARNING, "a", "came later")
    made.mark_read(seen)
    assert made.news().unread == 1
    made.clear(seen, critical=False)
    assert texts(made) == ["came later", "two"]
    made.clear(seen, critical=True)
    assert texts(made) == ["came later"] and made.news().newest == 3
    made.clear(99, critical=False)
    made.add(WARNING, "a", "new")
    assert made.news().newest == 4  # a number is never given twice


def test_every_listener_hears_every_change_and_a_broken_one_harms_nobody(made):
    heard: list[News] = []

    def broken() -> None:
        raise RuntimeError("zebrafinch")
    made.add_listener(broken)
    made.add_listener(lambda: heard.append(made.news()))
    made.add(WARNING, "a", "b")
    made.mark_read(1)
    made.clear(1, critical=False)
    made.mark_read(1)  # changes nothing
    assert heard == [News(1, 1), News(1, 0), News(1, 0)]


# -- problems with the file ------------------------------------------------------------------------------------------


def test_a_damaged_history_is_set_aside_and_told(tmp_path, clock):
    (tmp_path / "n.json").write_text("{damaged", encoding="utf-8")
    one = centre(tmp_path, clock)
    assert texts(one) == [notes.SET_ASIDE] and (tmp_path / "n.unusable-1.json").read_text(encoding="utf-8") == "{damaged"


def test_a_file_that_cannot_be_read_is_not_overwritten(tmp_path, clock, monkeypatch):
    centre(tmp_path, clock).add(CRITICAL, "a", "important")
    before = (tmp_path / "n.json").read_bytes()

    def busy(_: Path) -> bytes:
        raise PermissionError("invented")
    with monkeypatch.context() as patch:
        patch.setattr(Path, "read_bytes", busy)
        one = centre(tmp_path, clock)
    one.add(WARNING, "a", "b")
    assert texts(one) == ["b", notes.NOT_SAVED] and one.view()["problem"] == notes.NOT_SAVED
    assert (tmp_path / "n.json").read_bytes() == before


def test_a_full_disk_stops_nothing_and_saving_goes_on_later(made, tmp_path, monkeypatch, clock):
    def full(*_: object) -> None:
        raise OSError("disk full")
    with monkeypatch.context() as patch:
        patch.setattr("shared.storage.notifications.write_safely", full)
        made.add(WARNING, "a", "one")
        assert made.view()["problem"] == notes.NOT_SAVED and texts(made) == ["one"]
    made.add(WARNING, "a", "two")
    assert made.view()["problem"] == "" and texts(centre(tmp_path, clock)) == ["two", "one"]


# -- Quiet Mode ---------------------------------------------------------------------------------------------------------


def test_quiet_mode_collects_and_sums_up_and_survives_a_restart(made, tmp_path, clock):
    made.add(WARNING, "a", "before")
    clock.later(hours=1)
    assert made.answer("EREN, Quiet Mode").message == notes.QUIET_ON and made.news().quiet
    assert made.answer("quiet mode").message == notes.QUIET_ALREADY
    clock.later(hours=1)
    made.add(INFORMATION, "a", "information")
    made.add(CRITICAL, "a", "critical")
    again = centre(tmp_path, clock)
    assert again.news().quiet
    end = again.answer("EREN, Normal Notifications").message.split("\n")
    assert end[0] == "Quiet Mode is off. Unread: 1 critical, 1 information." and "CRITICAL: critical" in end[1] and len(end) == 3
    assert not again.news().quiet and again.answer("normal notifications").message == notes.QUIET_OFF_ALREADY
    clock.later(hours=1)
    again.answer("quiet mode")
    assert again.answer("quiet mode off").message == "Quiet Mode is off. Nothing happened meanwhile."


def test_showing_them_in_the_conversation(made):
    assert made.answer("what did I miss?").message == notes.NOTHING_NEW
    for number in range(12):
        made.add(WARNING, "a", f"warning {number}")
    made.add(CRITICAL, "a", "critical one")
    lines = made.answer("show notifications").message.split("\n")
    assert lines[0] == "Unread: 1 critical, 12 warnings." and "critical one" in lines[1] and "warning 11" in lines[2]
    assert lines[-1] == "and 3 more in Notifications." and len(lines) == 12
    assert made.answer("clear notifications").status is ResultStatus.UNSUPPORTED and len(texts(made)) == 13
    assert made.answer("mute") is None


# -- events --------------------------------------------------------------------------------------------------------------


def result(kind: str, status: ResultStatus = ResultStatus.COMPLETED, reason: str = "x") -> ErenResult:
    return ErenResult(request_id=1, status=status, kind=kind, message="zebrafinch", reason=reason)


def test_only_long_work_is_worth_a_notification_and_it_says_nothing_private(made):
    made.finished(result("chat"), 14.9)
    made.finished(result("control"), 100)
    made.finished(result("notifications"), 100)
    assert texts(made) == []
    made.finished(result("chat"), 42)
    made.finished(result("steps", ResultStatus.ERROR), 200)
    made.finished(result("steps", reason="question: enable"), 20)
    assert texts(made) == ["EREN has a question for you, after 20 seconds.",
                           "Several steps did not succeed, after 3 minutes. The conversation tells why.",
                           "The AI model's answer is ready, after 42 seconds."]
    assert [note["level"] for note in made.view()["notes"]] == [INFORMATION, WARNING, INFORMATION]


def test_the_model_is_told_once_until_it_works_again(made, clock):
    for state in (RuntimeState.CHECKING, RuntimeState.STARTING, RuntimeState.AVAILABLE, RuntimeState.READY, RuntimeState.STOPPED):
        made.on_ai_status(RuntimeStatus(state, "invented:1b", False))
    assert texts(made) == []
    for _ in range(3):
        clock.later(hours=1)
        made.on_ai_status(RuntimeStatus(RuntimeState.NOT_RESPONDING, "invented:1b", False))
        made.on_ai_status(RuntimeStatus(RuntimeState.CHECKING, "invented:1b", False))
    assert len(texts(made)) == 1
    made.on_ai_status(RuntimeStatus(RuntimeState.READY, "invented:1b", False))
    made.on_ai_status(RuntimeStatus(RuntimeState.NOT_RESPONDING, "invented:1b", False))
    assert len(texts(made)) == 2


@pytest.mark.parametrize("state", sorted(FAILURES))
def test_every_failure_of_the_model_has_a_text(made, state):
    made.on_ai_status(RuntimeStatus(state, "invented:1b", False))
    assert texts(made)[0] and made.view()["notes"][0]["level"] == WARNING


def test_the_recovery_report(made):
    made.recovered(("KYRON Web was not closed properly last time: it ended while it was running.",
                    "The mission list was damaged. The damaged file is kept as x, and the last good copy from y was restored.",
                    "EREN's memory was damaged and there is no good copy. The file was not changed; memory is switched off"))
    assert [note["level"] for note in reversed(made.view()["notes"])] == [WARNING, CRITICAL, CRITICAL]


# -- in KYRON Web --------------------------------------------------------------------------------------------------------


@pytest.fixture
def kyron(guarded, paths, monkeypatch, tmp_path) -> Iterator[Everything]:  # noqa: F811
    one = Everything(monkeypatch, paths, tmp_path / "stand-ins")
    monkeypatch.setattr(notes, "LONG_SECONDS", 0.3)
    yield one
    stop_all([one.eren])


def slow(kyron: Everything, monkeypatch) -> threading.Event:
    began, real = threading.Event(), kyron.space.files.search

    def search(*arguments: object, **more: object):
        began.set()
        end = time.monotonic() + 0.5
        while time.monotonic() < end and not kyron.space.files.executor.stopped():
            time.sleep(0.02)
        return real(*arguments, **more)
    monkeypatch.setattr(kyron.space.files, "search", search)
    return began


def test_long_work_becomes_one_and_normal_answers_do_not(kyron, monkeypatch, paths, caplog):  # noqa: F811
    caplog.set_level("DEBUG")
    kyron.eren.start()
    kyron.space.add("c/zebrafinch.txt")
    kyron.say("mute")
    assert kyron.eren.news() == News()
    slow(kyron, monkeypatch)
    kyron.say("find zebrafinch")
    view = kyron.eren.notifications().view()["notes"]
    assert [note["text"][:24] for note in view] == ["Work with files is ready"]
    assert "zebrafinch" not in paths.notifications.read_text(encoding="utf-8").lower() + caplog.text.lower()
    assert "Unread: 1 information." in kyron.say("what did I miss").message
    assert kyron.say("quiet mode and mute").status is ResultStatus.COMPLETED and kyron.eren.news().quiet


def test_what_the_user_has_stopped_is_none(kyron, monkeypatch):
    kyron.eren.start()
    kyron.space.add("c/plan.txt")
    monkeypatch.setattr(notes, "LONG_SECONDS", 0.05)
    results = Results()
    kyron.eren.add_observer(results)
    for how in ("button", "word"):
        began = slow(kyron, monkeypatch)
        before = len(results.results)
        number = kyron.eren.submit(ErenRequest("show recent files"))
        assert began.wait(5)
        time.sleep(0.1)
        assert kyron.eren.cancel_answer(number) if how == "button" else kyron.eren.submit(ErenRequest("stop"))
        assert wait_for(lambda: len(results.results) > before and kyron.eren.status().state.value == "idle")
    assert kyron.eren.news() == News()


def test_recovery_and_unusable_settings_at_the_start(kyron, paths):  # noqa: F811
    paths.apps_config.write_text("{damaged", encoding="utf-8")
    kyron.eren.start()
    kyron.eren.report_recovery(("The mission list was damaged. It was restored.",))
    levels = [(note["level"], note["source"]) for note in kyron.eren.notifications().view()["notes"]]
    assert levels == [(CRITICAL, "Recovery"), (WARNING, "Applications")]


def test_a_damaged_history_never_prevents_the_start(kyron, paths):  # noqa: F811
    paths.notifications.write_text(json.dumps({"format": 99}), encoding="utf-8")
    kyron.eren.start()
    assert kyron.say("mute").status is ResultStatus.COMPLETED and kyron.eren.news().unread == 1
