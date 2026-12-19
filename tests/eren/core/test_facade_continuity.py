"""SY-004 through the EREN facade: first-of-day briefing, summaries on request and start-up order.

AC-1 to AC-3, AC-7, AC-10, AC-12, AC-13, AC-16, AC-22, AC-23 and AC-33. The Mission Manager, its file, the Brain
and the briefing date are real, on a temporary folder; the clock and the zone are fixed; chat uses a fake transport.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import eren.core.facade as facade_module
from eren.ai.config import AIConfig
from eren.ai.ollama_provider import OllamaProvider
from eren.ai.service import AIService
from eren.conversation.continuity import BriefingDateStore
from eren.conversation.daily import PLAN_ANSWER
from eren.conversation.handler import RequestHandler
from eren.core.contracts import MISSION_SUMMARY_RESULT_KIND, ErenRequest, ErenResult, ResultStatus
from eren.core.facade import ERROR_MESSAGE, ErenFacade, create_default_facade
from eren.engines.web import WebCommands
from eren.execution.history import HISTORY_LIMIT, HistoryLoadStatus, MissionStore
from eren.execution.mission_manager import MissionManager
from eren.execution.models import MissionSnapshot, MissionStatus
from eren.execution.registry import ExecutorRegistry
from eren.memory.session import SessionCache
from eren.memory.user_memory import UserMemory
from tests.eren.core.test_facade import WAIT, Recorder
from tests.eren.core.test_facade_chat import BRAIN, TrackingOllama
from tests.eren.core.test_facade_web import Blocking
from tests.eren.execution.support import wait_for

IST = timezone(timedelta(hours=5, minutes=30))
EIGHT = datetime(2026, 12, 19, 8, 0, tzinfo=IST)
PHRASES = ["Eren, summarize my day.", "Summarize my day.", "Eren, summarise my day.", "Summarise my day.",
           "Eren, what did I do today?", "What did I do today?"]
FRAME = "Good morning. KYRON is ready. {} What are your plans for today?"
NONE_YESTERDAY = FRAME.format("Yesterday: no missions recorded.")


def local(day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, day, hour, minute, tzinfo=IST).astimezone(timezone.utc)


def mission(id: str, status: MissionStatus, started: datetime, title: str = "M", *, finished: bool = True) -> MissionSnapshot:
    return MissionSnapshot(id, title, status, started - timedelta(minutes=5), (), started, started if finished else None)


class Session:
    """One KYRON session on ``folder``; a second one on the same folder is a restart."""

    def __init__(self, folder: Path, now: datetime = EIGHT, registry: ExecutorRegistry | None = None) -> None:
        self.now, self.folder = now, folder
        self.ollama, self.cache, self.opened = TrackingOllama(), SessionCache(), []
        self.missions = MissionManager(registry or ExecutorRegistry(), MissionStore(folder / "missions.json"),
                                       clock=lambda: self.now.astimezone(timezone.utc))
        self.facade = ErenFacade(
            RequestHandler(BRAIN), missions=self.missions,
            chat=AIService(lambda c: OllamaProvider(c.base_url, urlopen=self.ollama), lambda: AIConfig()),
            session=self.cache, memory=UserMemory(folder / "memory.json"),
            web=WebCommands(folder / "web.json", opener=lambda a: (self.opened.append(a), True)[1]),
            briefings=BriefingDateStore(folder / "briefing.json"), clock=lambda: self.now, local_zone=IST)

    def ask(self, text: str) -> ErenResult:
        recorder = Recorder()
        self.facade.add_observer(recorder)
        self.facade.submit(ErenRequest(text))
        assert recorder.done.wait(WAIT)
        self.facade.remove_observer(recorder)
        return recorder.results[-1]


@pytest.fixture
def kyron(tmp_path: Path) -> Iterator[Callable[..., Session]]:
    made: list[Session] = []

    def build(now: datetime = EIGHT, *, start: bool = True, registry: ExecutorRegistry | None = None) -> Session:
        for earlier in made:
            earlier.facade.stop()
        made.append(Session(tmp_path, now, registry))
        if start:
            made[-1].facade.start()
        return made[-1]

    yield build
    for session in made:
        session.facade.stop()


def store(folder: Path, *history: MissionSnapshot, unfinished: tuple[MissionSnapshot, ...] = ()) -> None:
    MissionStore(folder / "missions.json").save(unfinished, history)


# -- AC-1 to AC-3 the first start of each local day ------------------------------------------------


def test_ac1_first_start_of_the_day_briefs_and_stores_the_date(kyron, tmp_path: Path) -> None:
    assert kyron().facade.start_briefing() == NONE_YESTERDAY
    assert json.loads((tmp_path / "briefing.json").read_text(encoding="utf-8"))["last_briefing"] == "2026-12-19"


def test_ac2_a_restart_on_the_same_day_gives_no_briefing(kyron, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    assert kyron().facade.start_briefing() is not None
    later = kyron(EIGHT + timedelta(hours=15, minutes=59))
    assert later.facade.start_briefing() is None
    assert "Start-up briefing skipped (already given today)." in caplog.messages
    # No briefing was given, so this is an ordinary first message, not an answer to one.
    assert later.ask("I plan to run my Godot project tonight").kind == "mission_created"


def test_ac3_the_next_local_day_briefs_again(kyron) -> None:
    assert kyron(datetime(2026, 12, 19, 23, 50, tzinfo=IST)).facade.start_briefing() is not None
    just_after = kyron(datetime(2026, 12, 20, 0, 1, tzinfo=IST))  # still the 19th in UTC
    assert (just_after.facade.start_briefing() or "").startswith("Good evening. KYRON is ready. ")


def test_the_default_facade_remembers_the_briefing_date(isolated_local_app_data: Path) -> None:
    facade = create_default_facade()
    facade.start()
    try:
        assert facade.start_briefing() is not None
        assert facade.start_briefing() is None
    finally:
        facade.stop()
    assert (isolated_local_app_data / "KYRON" / "conversation" / "briefing.json").exists()


def test_ac10_a_briefing_date_that_cannot_be_saved_does_not_stop_the_briefing(kyron, tmp_path: Path,
                                                                             caplog: pytest.LogCaptureFixture) -> None:
    (tmp_path / "briefing.json").mkdir()
    assert kyron().facade.start_briefing() == NONE_YESTERDAY
    assert any(m.startswith("Briefing date not saved: ") for m in caplog.messages)
    assert str(tmp_path) not in caplog.text


# -- AC-33 start-up order --------------------------------------------------------------------------


def test_ac33_the_first_briefing_reports_last_nights_crash_on_the_day_it_ran(kyron, tmp_path: Path) -> None:
    night = mission("n", MissionStatus.RUNNING, local(18, 22, 30), "NIGHT JOB", finished=False)
    store(tmp_path, unfinished=(night,))
    session = kyron(start=False)
    assert session.facade.start_briefing() is None  # (1) before EREN has started
    assert not (tmp_path / "briefing.json").exists()
    session.facade.start()
    assert session.facade.start_briefing() == FRAME.format(  # (2)
        'Yesterday: 0 completed, 0 failed, 1 interrupted, 0 cancelled. Failed or interrupted: "NIGHT JOB".')
    (recorded,) = session.missions.view(history=HISTORY_LIMIT).history
    assert recorded.finished_at == EIGHT and recorded.started_at == night.started_at
    assert session.ask("What did I do today?").message == "No missions recorded."  # (3)


# -- AC-12, AC-13 today's summary on request -------------------------------------------------------


def test_ac12_ac13_all_six_phrases_give_the_same_summary_of_today(kyron, tmp_path: Path) -> None:
    store(tmp_path, mission("3", MissionStatus.FAILED, local(19, 7), "RUN PROJECT in GODOT"),
          mission("2", MissionStatus.COMPLETED, local(19, 6)), mission("1", MissionStatus.COMPLETED, local(18, 20)))
    session = kyron()
    for phrase in PHRASES:
        result = session.ask(phrase)
        assert (result.status, result.kind, result.reason, result.message) == (
            ResultStatus.COMPLETED, MISSION_SUMMARY_RESULT_KIND, "mission_summary",
            'Today: 1 completed, 1 failed, 0 interrupted, 0 cancelled. Failed or interrupted: "RUN PROJECT in GODOT".')
    assert MISSION_SUMMARY_RESULT_KIND == "mission_summary"
    assert session.ollama.requests == [] and session.opened == [] and session.cache.messages() == []


def test_ac13_a_near_miss_goes_to_chat_as_before(kyron) -> None:
    session = kyron()
    assert session.ask("summarize my week").kind == "chat" and session.ollama.requests != []


def test_a_phrase_right_after_the_briefing_is_answered(kyron) -> None:
    session = kyron()
    session.facade.start_briefing()
    assert session.ask("summarize my day").kind == MISSION_SUMMARY_RESULT_KIND
    assert session.ask("I plan to run my Godot project tonight").message != PLAN_ANSWER  # one message only


def test_the_summary_comes_after_commands_web_and_rest_and_before_memory_and_chat(kyron, monkeypatch) -> None:
    monkeypatch.setattr(facade_module, "is_summary_request", lambda text: True)
    session = kyron()
    kinds = {text: session.ask(text).kind for text in (
        "open blender", "open youtube", "you can rest", "remember my favourite colour is black", "hello there")}
    assert kinds == {"open blender": "mission_created", "open youtube": "web", "you can rest": "rest",
                     "remember my favourite colour is black": "mission_summary", "hello there": "mission_summary"}


def test_a_mission_finished_in_this_session_is_counted(kyron) -> None:
    session = kyron()
    session.ask("open blender")  # no executor here, so it fails
    assert wait_for(lambda: bool(session.facade.missions().history))
    assert session.ask("summarize my day").message.startswith("Today: 0 completed, 1 failed, 0 interrupted, 0 cancelled.")


# -- AC-16 unreadable history ----------------------------------------------------------------------


def test_ac16_unreadable_history_is_unavailable_for_the_whole_session(kyron, tmp_path: Path) -> None:
    (tmp_path / "missions.json").write_text("{not json", encoding="utf-8")
    session = kyron()
    assert session.facade.start_briefing() == FRAME.format("Yesterday's mission summary is unavailable.")
    assert session.ask("summarize my day").message == "Today's mission summary is unavailable."
    session.ask("open blender")
    assert wait_for(lambda: bool(session.facade.missions().history))
    result = session.ask("summarize my day")
    assert (result.status, result.message) == (ResultStatus.COMPLETED, "Today's mission summary is unavailable.")
    assert session.missions.history_load_status is HistoryLoadStatus.UNREADABLE

    restarted = kyron()  # the recorded mission was saved, so a new session can read it
    assert restarted.ask("summarize my day").message.startswith("Today: 0 completed, 1 failed")


def test_without_a_mission_manager_only_the_summary_is_missing() -> None:
    facade, recorder = ErenFacade(RequestHandler(BRAIN), clock=lambda: EIGHT, local_zone=IST), Recorder()
    facade.start()
    try:
        assert facade.start_briefing() == "Good morning. KYRON is ready. What are your plans for today?"
        facade.add_observer(recorder)
        facade.submit(ErenRequest("summarize my day"))
        assert recorder.done.wait(WAIT)
        assert recorder.results[0].message == "Today's mission summary is unavailable."
    finally:
        facade.stop()


def test_an_unexpected_failure_is_never_shown_as_counts_or_details(kyron, monkeypatch, caplog) -> None:
    session = kyron()
    monkeypatch.setattr(session.missions, "view", lambda history=5: (_ for _ in ()).throw(RuntimeError("secretdetail")))
    assert session.facade.start_briefing() == FRAME.format("Yesterday's mission summary is unavailable.")
    assert "Mission summary failed: RuntimeError." in caplog.messages
    result = session.ask("summarize my day")
    assert (result.status, result.kind, result.message, result.error) == (
        ResultStatus.ERROR, "error", ERROR_MESSAGE, "RuntimeError")
    assert "secretdetail" not in caplog.text


# -- AC-22, AC-23 privacy and read-only access -----------------------------------------------------


def test_ac22_no_title_or_text_reaches_logs_files_or_the_session(kyron, tmp_path: Path, caplog) -> None:
    caplog.set_level(logging.DEBUG)
    store(tmp_path, mission("2", MissionStatus.FAILED, local(19, 7), "SECRETTITLE"),
          mission("1", MissionStatus.FAILED, local(18, 7), "SECRETTITLE"))
    session = kyron()
    assert "SECRETTITLE" in (session.facade.start_briefing() or "")
    assert "SECRETTITLE" in session.ask("Eren, summarize my day.").message
    assert "SECRETTITLE" not in caplog.text and "summarize my day" not in caplog.text
    assert "EREN request 1 completed (mission summary)." in caplog.messages
    assert "Start-up briefing given." in caplog.messages
    assert session.cache.messages() == []
    assert "SECRETTITLE" not in (tmp_path / "briefing.json").read_text(encoding="utf-8")


def test_ac23_summaries_change_no_mission(kyron, tmp_path: Path) -> None:
    store(tmp_path, *(mission(str(n), MissionStatus.COMPLETED, local(18, 9)) for n in range(HISTORY_LIMIT)))
    session = kyron()
    path, view = tmp_path / "missions.json", session.missions.view(history=HISTORY_LIMIT)
    content, written = path.read_bytes(), path.stat().st_mtime_ns
    assert session.facade.start_briefing() == FRAME.format(  # every retained mission is read
        "Yesterday (at least): 50 completed, 0 failed, 0 interrupted, 0 cancelled.")
    for phrase in PHRASES:
        session.ask(phrase)
    assert session.missions.view(history=HISTORY_LIMIT) == view and len(view.history) == HISTORY_LIMIT
    assert (path.read_bytes(), path.stat().st_mtime_ns) == (content, written)


def test_ac23_a_summary_during_a_mission_leaves_it_running_and_uncounted(kyron) -> None:
    executor, registry = Blocking(), ExecutorRegistry()
    registry.add(executor)
    session = kyron(registry=registry)
    try:
        session.ask("open godot")
        assert executor.entered.wait(WAIT)
        active = session.facade.missions().active
        assert session.ask("summarize my day").message == "No missions recorded."
        assert active is not None and session.facade.missions().active == active
    finally:
        executor.release.set()
