"""M8 OBS-001 v0.3: timestamp markers (Owner decisions M8-D17 to M8-D22; spec FR-OBS-10 to FR-OBS-14).

The fake OBS reports ``outputDuration`` (the field verified live on OBS 33.0.3); markers live only in
the recording's ``session.json``.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from eren.brain.brain import Brain
from eren.brain.knowledge import KnowledgeBase
from eren.brain.phrases import PhraseMatch, match_phrase
from eren.conversation.handler import OutcomeKind, RequestHandler
from eren.engines.obs import (
    MARK_NOT_SAVED,
    NO_SESSION_MARK,
    NO_TIME_MARK,
    NOT_RECORDING_MARK,
    NOTE_TOO_LONG,
    ObsExecutor,
    clean_note,
)
from eren.engines.obs_session import SessionStore, format_timestamp
from eren.execution.history import MissionStore
from eren.execution.mission_manager import MissionManager
from eren.execution.registry import ActionOutcome, ExecutorRegistry, PartialChanges
from eren.planning.plan import Action, plan_from_thought
from integrations.obs.client import ObsClient
from tests.eren.execution.support import wait_for
from tests.integrations.fake_obs import FakeObs, FakeWall

BRAIN = Brain(KnowledgeBase())


class Clock:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.t += seconds


def setup(tmp_path: Path, obs: FakeObs | None = None):
    root = tmp_path / "Recorded_Projects"
    root.mkdir(parents=True, exist_ok=True)
    (tmp_path / "obs.json").write_text(json.dumps({"recording_root": str(root)}), encoding="utf-8")
    obs = obs or FakeObs(directory=str(tmp_path / "Videos"), start_after_polls=0)
    client = ObsClient(tmp_path / "obs.json", connect=lambda *a: obs, password=lambda: "test-" + "x",
                       logging_safe=lambda: True)
    clock = Clock()
    executor = ObsExecutor(client, clock=clock, sleep=clock.sleep, file_wait=1.0, now=FakeWall(obs))
    return executor, obs, root


def run(executor: ObsExecutor, action: str, name: str | None = None):
    return executor.execute(Action("OBS", action, (("name", name),) if name is not None else ()))


def markers(root: Path, series: str = "Minecraft", part: str = "Part 001") -> list[dict]:
    return json.loads((root / series / part / "session.json").read_text(encoding="utf-8"))["markers"]


# -- phrases (D18) -------------------------------------------------------------------------------


@pytest.mark.parametrize("text, note", [
    ("Mark this", None), ("Mark this clip", None), ("Mark clip", None), ("mark it", None), ("marker", None),
    ("Mark this as funny moment", "funny moment"), ("Add marker boss fight", "boss fight"),
    ("Mark this as a Shorts highlight", "Shorts highlight"), ("please mark this now", None),
    ("add a marker please", None), ("mark this moment for intro", "intro"),
    ("mark the clip as best part in obs", "best part"),
])
def test_marker_phrases(text: str, note: str | None) -> None:
    assert match_phrase(text) == PhraseMatch("MARK", note)
    plan = plan_from_thought(BRAIN.think(text).thought)
    assert [(a.engine, a.action) for a in plan.actions()] == [("OBS", "MARK")]


@pytest.mark.parametrize("text", ["remark this", "bookmark this page", "mark", "trademark it"])
def test_non_marker_sentences(text: str) -> None:
    assert match_phrase(text) is None or match_phrase(text).action != "MARK"


@pytest.mark.parametrize("text", ["don't mark this", "do not add marker boss fight", "never mark this clip"])
def test_negated_marker_requests_create_nothing(text: str) -> None:
    assert RequestHandler(BRAIN).handle(text).kind is OutcomeKind.NEGATED


# -- notes (FR-OBS-14) ---------------------------------------------------------------------------


@pytest.mark.parametrize("raw, cleaned", [
    (None, None), ("", None), ("   ", None), ("boss\tfight\n", "boss fight"), ("a\x00b\x1bc", "a b c"),
    ("  funny   moment ", "funny moment"),
])
def test_notes_are_cleaned(raw, cleaned) -> None:
    assert clean_note(raw) == cleaned


def test_note_of_100_characters_is_accepted_and_101_refused(tmp_path: Path) -> None:
    executor, obs, root = setup(tmp_path)
    run(executor, "RECORD_START", "minecraft")
    obs.duration_ms = 1000
    assert run(executor, "MARK", "x" * 100).outcome is ActionOutcome.COMPLETED
    calls_before = len(obs.calls)
    result = run(executor, "MARK", "x" * 101)
    assert (result.outcome, result.message) == (ActionOutcome.REFUSED, NOTE_TOO_LONG)
    assert len(obs.calls) == calls_before  # refused before contacting OBS
    assert len(markers(root)) == 1


# -- markers, timing and persistence (FR-OBS-11 to 13) ------------------------------------------


def test_markers_use_obs_time_sequential_ids_and_optional_notes(tmp_path: Path) -> None:
    executor, obs, root = setup(tmp_path)
    run(executor, "RECORD_START", "minecraft")
    results = []
    for ms, note in ((135450, "Funny moment"), (342120, None), (496800, "Shorts highlight")):
        obs.duration_ms = ms
        results.append(run(executor, "MARK", note))
    assert [r.message for r in results] == ["Marker 1 at 00:02:15 — Funny moment.", "Marker 2 at 00:05:42.",
                                            "Marker 3 at 00:08:16 — Shorts highlight."]
    assert all((r.outcome, r.partial) == (ActionOutcome.COMPLETED, PartialChanges.NO) for r in results)
    assert markers(root) == [
        {"id": 1, "timestamp": "00:02:15.450", "milliseconds": 135450, "note": "Funny moment"},
        {"id": 2, "timestamp": "00:05:42.120", "milliseconds": 342120, "note": None},
        {"id": 3, "timestamp": "00:08:16.800", "milliseconds": 496800, "note": "Shorts highlight"},
    ]


def test_timestamp_comes_from_obs_not_the_clock(tmp_path: Path, monkeypatch) -> None:
    import eren.engines.obs as obs_module

    monkeypatch.setattr(obs_module, "_now", lambda: pytest.fail("the marker must not read the wall clock"))
    executor, obs, root = setup(tmp_path)
    obs.recording = True
    SessionStore(root).update(SessionStore(root).create("minecraft"), state="recording")
    obs.duration_ms = 3723004
    assert run(executor, "MARK").message == "Marker 1 at 01:02:03."
    assert markers(root)[0]["timestamp"] == "01:02:03.004"


@pytest.mark.parametrize("ms, text", [(0, "00:00:00.000"), (999, "00:00:00.999"), (61001, "00:01:01.001"),
                                       (36000000, "10:00:00.000")])
def test_timestamp_format(ms: int, text: str) -> None:
    assert format_timestamp(ms) == text


def test_markers_survive_stop_and_reload_and_other_fields_stay(tmp_path: Path) -> None:
    executor, obs, root = setup(tmp_path)
    run(executor, "RECORD_START", "minecraft")
    obs.duration_ms = 5000
    run(executor, "MARK", "intro")
    assert run(executor, "RECORD_STOP").outcome is ActionOutcome.COMPLETED
    data = json.loads((root / "Minecraft" / "Part 001" / "session.json").read_text(encoding="utf-8"))
    assert data["state"] == "saved" and data["output_file"] and data["started"] and data["stopped"]
    assert data["markers"] == [{"id": 1, "timestamp": "00:00:05.000", "milliseconds": 5000, "note": "intro"}]
    reloaded = SessionStore(root).latest("saved")
    assert reloaded.markers == tuple(data["markers"])


def test_markers_attach_to_the_newest_kyron_session_only(tmp_path: Path) -> None:
    executor, obs, root = setup(tmp_path)
    run(executor, "RECORD_START", "first")
    obs.duration_ms = 1000
    run(executor, "MARK", "one")
    run(executor, "RECORD_STOP")
    run(executor, "RECORD_START", "second")
    obs.duration_ms = 2000
    run(executor, "MARK", "two")
    assert [m["note"] for m in markers(root, "First")] == ["one"]
    assert [m["note"] for m in markers(root, "Second")] == ["two"]


def test_old_session_files_without_markers_still_work(tmp_path: Path) -> None:
    executor, obs, root = setup(tmp_path)
    run(executor, "RECORD_START", "minecraft")
    path = root / "Minecraft" / "Part 001" / "session.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    del data["markers"]
    path.write_text(json.dumps(data), encoding="utf-8")
    obs.duration_ms = 1500
    assert run(executor, "MARK").outcome is ActionOutcome.COMPLETED
    assert [m["id"] for m in markers(root)] == [1]


# -- refusals and failures -----------------------------------------------------------------------


def test_not_recording_is_refused(tmp_path: Path) -> None:
    executor, obs, root = setup(tmp_path)
    assert run(executor, "MARK", "x").message == NOT_RECORDING_MARK


def test_recording_not_started_through_kyron_is_refused(tmp_path: Path) -> None:
    executor, obs, root = setup(tmp_path)
    obs.recording, obs.duration_ms = True, 4000
    result = run(executor, "MARK", "x")
    assert (result.outcome, result.message) == (ActionOutcome.REFUSED, NO_SESSION_MARK)
    assert not any(root.iterdir())


def test_missing_obs_time_is_refused_without_wall_clock_substitute(tmp_path: Path) -> None:
    executor, obs, root = setup(tmp_path)
    run(executor, "RECORD_START", "minecraft")
    obs.duration_ms = None
    assert run(executor, "MARK").message == NO_TIME_MARK
    assert markers(root) == []


def test_unreadable_session_metadata_is_refused(tmp_path: Path) -> None:
    executor, obs, root = setup(tmp_path)
    run(executor, "RECORD_START", "minecraft")
    (root / "Minecraft" / "Part 001" / "session.json").write_text("{corrupt", encoding="utf-8")
    obs.duration_ms = 1000
    assert run(executor, "MARK").message == NO_SESSION_MARK


def test_failed_write_keeps_the_previous_session_file_intact(tmp_path: Path, monkeypatch) -> None:
    executor, obs, root = setup(tmp_path)
    run(executor, "RECORD_START", "minecraft")
    obs.duration_ms = 1000
    run(executor, "MARK", "kept")
    path = root / "Minecraft" / "Part 001" / "session.json"
    before = path.read_bytes()
    import eren.engines.obs_session as session_module

    real_replace = session_module.os.replace
    monkeypatch.setattr(session_module.os, "replace", lambda *a: (_ for _ in ()).throw(PermissionError("locked")))
    obs.duration_ms = 2000
    result = run(executor, "MARK", "lost")
    monkeypatch.setattr(session_module.os, "replace", real_replace)
    assert (result.outcome, result.partial, result.message) == (ActionOutcome.FAILED, PartialChanges.NO, MARK_NOT_SAVED)
    assert path.read_bytes() == before and not list(path.parent.glob("*.tmp"))


def test_marker_notes_are_never_logged(tmp_path: Path, caplog) -> None:
    caplog.set_level(logging.DEBUG)
    executor, obs, root = setup(tmp_path)
    run(executor, "RECORD_START", "minecraft")
    obs.duration_ms = 1000
    run(executor, "MARK", "secret plot twist")
    run(executor, "MARK", "y" * 101)
    assert "secret plot twist" not in caplog.text and "yyyy" not in caplog.text


def test_no_marker_file_or_global_store_is_created(tmp_path: Path) -> None:
    executor, obs, root = setup(tmp_path)
    run(executor, "RECORD_START", "minecraft")
    obs.duration_ms = 1000
    run(executor, "MARK", "x")
    files = sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())
    assert files == ["Minecraft/Part 001/session.json"]  # D20: session.json only


def test_marker_mission_end_to_end(tmp_path: Path) -> None:
    executor, obs, root = setup(tmp_path)
    registry = ExecutorRegistry()
    registry.add(executor)
    manager = MissionManager(registry, MissionStore(tmp_path / "missions.json"))
    manager.start()
    try:
        outcomes = []
        for text, ms in (("start recording minecraft", 0), ("mark this as boss fight", 42000), ("stop recording", 0)):
            obs.duration_ms = ms if ms else obs.duration_ms
            mission_id = manager.submit(plan_from_thought(BRAIN.think(text).thought))
            assert wait_for(lambda: any(m.id == mission_id for m in manager.view().history), timeout=10)
            outcomes.append(next(m for m in manager.view().history if m.id == mission_id).actions[0].outcome)
    finally:
        manager.stop()
    assert outcomes == ["completed"] * 3
    assert markers(root) == [{"id": 1, "timestamp": "00:00:42.000", "milliseconds": 42000, "note": "boss fight"}]


# -- F-1 fix: association of the running OBS recording with the KYRON session (plan 2026-12-12) ---


def wall_of(executor: ObsExecutor):
    return executor._now  # noqa: SLF001 - the FakeWall installed by setup()


def session_bytes(root: Path, series: str = "Minecraft", part: str = "Part 001") -> bytes:
    return (root / series / part / "session.json").read_bytes()


@pytest.mark.parametrize("drift_s, accepted", [(0.0, True), (2.9, True), (-2.9, True), (3.1, False), (-3.1, False)])
def test_f1_association_tolerance(tmp_path: Path, drift_s: float, accepted: bool) -> None:
    from datetime import timedelta

    from eren.engines.obs import NOT_ASSOCIATED_MARK

    executor, obs, root = setup(tmp_path)
    run(executor, "RECORD_START", "minecraft")
    obs.duration_ms = 10000
    wall_of(executor).shift = timedelta(seconds=drift_s)
    result = run(executor, "MARK")
    assert (result.outcome is ActionOutcome.COMPLETED) is accepted
    if not accepted:
        assert (result.outcome, result.message) == (ActionOutcome.REFUSED, NOT_ASSOCIATED_MARK)


def test_f1_start_stores_the_obs_timeline_origin_using_only_status_reads(tmp_path: Path) -> None:
    from datetime import datetime

    obs = FakeObs(directory=str(tmp_path / "Videos"), start_after_polls=2)
    executor, obs, root = setup(tmp_path, obs)
    obs.duration_ms = 0
    assert run(executor, "RECORD_START", "minecraft").outcome is ActionOutcome.COMPLETED
    after_start = [name for name, _ in obs.calls[obs.calls.index(("StartRecord", None)) + 1:]]
    assert after_start and set(after_start) == {"GetRecordStatus"}
    origin = json.loads(session_bytes(root))["obs_origin"]
    assert abs((datetime.fromisoformat(origin) - wall_of(executor).base).total_seconds()) < 0.001  # stored in ms
    assert len(origin.split("T")[1].split(".")[1]) >= 3  # milliseconds kept


def test_f1_live_scenario_marker_after_obs_side_restart_is_refused(tmp_path: Path) -> None:
    from datetime import timedelta

    from eren.engines.obs import NOT_ASSOCIATED_MARK

    executor, obs, root = setup(tmp_path)
    run(executor, "RECORD_START", "minecraft")  # 00:03:58 in the live run
    obs.duration_ms = 4000
    assert run(executor, "MARK", "kept").outcome is ActionOutcome.COMPLETED
    before = session_bytes(root)
    obs.stop_outside()  # about 00:04:08: stopped with OBS's button
    wall_of(executor).shift = timedelta(seconds=15)
    obs.restart_outside()  # 00:04:13: a new recording started in OBS
    obs.duration_ms = 8949
    result = run(executor, "MARK", "outside")
    assert (result.outcome, result.partial, result.message) == (ActionOutcome.REFUSED, PartialChanges.NO,
                                                                NOT_ASSOCIATED_MARK)
    assert session_bytes(root) == before  # byte-unchanged; the earlier marker is intact


def test_f1_markers_still_use_obs_time_exactly_within_tolerance(tmp_path: Path, monkeypatch) -> None:
    from datetime import timedelta

    import eren.engines.obs as obs_module

    executor, obs, root = setup(tmp_path)
    run(executor, "RECORD_START", "minecraft")
    monkeypatch.setattr(obs_module, "_now", lambda: pytest.fail("the marker must not read the wall clock"))
    wall_of(executor).shift = timedelta(seconds=2)  # the clock drifts; the timestamp must not
    obs.duration_ms = 61001
    assert run(executor, "MARK").message == "Marker 1 at 00:01:01."
    assert markers(root)[0]["timestamp"] == "00:01:01.001" and markers(root)[0]["milliseconds"] == 61001


def test_f1_session_without_origin_uses_the_created_window(tmp_path: Path) -> None:
    from datetime import timedelta

    from eren.engines.obs import NOT_ASSOCIATED_MARK

    executor, obs, root = setup(tmp_path)
    store = SessionStore(root)
    store.update(store.create("minecraft"), state="recording")  # a pre-fix file: no obs_origin
    assert "obs_origin" not in json.loads(session_bytes(root)) or json.loads(session_bytes(root))["obs_origin"] is None
    obs.recording, obs.duration_ms = True, 5000
    wall_of(executor).shift = timedelta(seconds=2)
    assert run(executor, "MARK", "inside").outcome is ActionOutcome.COMPLETED
    wall_of(executor).shift = timedelta(seconds=20)
    assert run(executor, "MARK", "outside").message == NOT_ASSOCIATED_MARK
    assert [m["note"] for m in markers(root)] == ["inside"]

