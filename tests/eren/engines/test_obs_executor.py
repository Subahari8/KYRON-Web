"""M8 (OBS-001 v0.2): session rules and the OBS executor (Owner decisions M8-D4 to M8-D7, M8-D12).

A fake OBS that starts asynchronously (F-2), real session folders under a temporary root,
and a fake clock for the start confirmation and the file check. OBS records to its own
folder; KYRON never reads or changes it (M8-D12).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from eren.engines.obs import (
    ALREADY_RECORDING,
    AUTH_FAILED,
    CONNECTION_LOST_EARLY,
    FILE_UNCONFIRMED,
    LOGGING_UNSAFE,
    NO_CREDENTIAL,
    NO_SCENE_NAME,
    NOT_RECORDING,
    NOT_RUNNING,
    START_UNCONFIRMED,
    START_UNKNOWN,
    STOP_UNKNOWN,
    ObsExecutor,
)
from eren.engines.obs_session import SessionError, SessionStore, sanitize_series
from eren.execution.registry import ActionOutcome, PartialChanges, not_capable_message
from eren.planning.plan import Action
from integrations.obs.client import ObsClient
from obsws_python.error import OBSSDKError
from tests.integrations.fake_obs import TIMEOUT, FakeObs, FakeWall

SECRET = "test-" + "credential-0002"


class Clock:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.t += seconds


def setup(tmp_path: Path, obs: FakeObs | None = None, *, password: str | None = SECRET, connect_error=None,
          logging_safe: bool = True, now=None):
    root = tmp_path / "Recorded_Projects"
    root.mkdir(parents=True, exist_ok=True)
    settings = tmp_path / "obs.json"
    settings.write_text(json.dumps({"recording_root": str(root)}), encoding="utf-8")
    obs = obs or FakeObs(directory=str(tmp_path / "Videos"))

    def connect(host, port, secret, timeout):
        if connect_error is not None:
            raise connect_error
        assert secret == SECRET
        return obs

    client = ObsClient(settings, connect=connect, password=lambda: password, logging_safe=lambda: logging_safe)
    clock = Clock()
    return ObsExecutor(client, clock=clock, sleep=clock.sleep, now=now), obs, root


def run(executor: ObsExecutor, action: str, name: str | None = None):
    details = (("name", name),) if name is not None else ()
    return executor.execute(Action("OBS", action, details))


def session_json(root: Path, series: str, part: str = "Part 001") -> dict:
    return json.loads((root / series / part / "session.json").read_text(encoding="utf-8"))


# -- session rules (M8-D6, as revised by M8-D12) -------------------------------------------------


@pytest.mark.parametrize("name, expected", [
    (None, "Recording"), ("  ", "Recording"), ("minecraft", "Minecraft"), ("GTA 6", "GTA 6"),
    ('god: of/war?', "God of war"), ("trailing dots...", "Trailing dots"), ("x" * 80, "X" + "x" * 63),
    ("a\tb\nc", "A b c"),
])
def test_series_names_are_sanitized(name, expected) -> None:
    assert sanitize_series(name) == expected


@pytest.mark.parametrize("name", ["CON", "nul", "com1.txt", "..", '<>:"/|?*'])
def test_unusable_series_names_are_rejected(name) -> None:
    with pytest.raises(SessionError):
        sanitize_series(name)


def test_parts_are_numbered_and_created_exclusively(tmp_path: Path) -> None:
    store = SessionStore(tmp_path)
    first, second = store.create("minecraft"), store.create("minecraft")
    assert (first.part, second.part) == ("Part 001", "Part 002")
    (tmp_path / "Minecraft" / "Part 005").mkdir()
    assert store.create("minecraft").part == "Part 006"
    assert sorted(p.name for p in (tmp_path / "Minecraft" / "Part 001").iterdir()) == ["OBS", "session.json"]


def test_missing_root_is_refused_and_never_created(tmp_path: Path) -> None:
    with pytest.raises(SessionError, match="does not exist"):
        SessionStore(tmp_path / "absent").create("x")
    assert not (tmp_path / "absent").exists()


def test_session_json_is_atomic_and_has_no_obs_folder_fields(tmp_path: Path) -> None:
    session = SessionStore(tmp_path).create(None)
    data = json.loads((session.path / "session.json").read_text(encoding="utf-8"))
    assert data["series"] == "Recording" and data["state"] == "ready"
    assert "previous_record_directory" not in data and not list(session.path.glob("*.tmp"))


def test_latest_returns_the_newest_session_in_the_given_states(tmp_path: Path) -> None:
    store = SessionStore(tmp_path)
    old = store.update(store.create("a"), state="recording", created="2026-12-11T10:00:00+05:30")
    new = store.update(store.create("b"), state="unknown", created="2026-12-11T11:00:00+05:30")
    store.update(store.create("c"), state="saved", created="2026-12-11T12:00:00+05:30")
    assert store.latest("recording", "unknown").series == new.series and old.series == "A"
    assert store.latest("interrupted") is None


# -- start (spec v0.2 §4; F-1a) ------------------------------------------------------------------


def _requests(obs: FakeObs) -> list[str]:
    return [name for name, _ in obs.calls]


def test_start_creates_the_session_and_waits_for_obs_to_confirm(tmp_path: Path) -> None:
    executor, obs, root = setup(tmp_path)  # the fake becomes active only after two more status reads
    result = run(executor, "RECORD_START", "minecraft")
    assert (result.outcome, result.partial) == (ActionOutcome.COMPLETED, PartialChanges.NO)
    assert result.message == "Recording started: Minecraft Part 001."
    assert obs.recording and _requests(obs).count("GetRecordStatus") >= 3
    assert "SetRecordDirectory" not in _requests(obs) and "GetRecordDirectory" not in _requests(obs)
    assert obs.directory == str(tmp_path / "Videos")  # OBS's own folder is untouched (M8-D12)
    data = session_json(root, "Minecraft")
    assert data["state"] == "recording" and data["started"]


def test_start_without_series_uses_recording(tmp_path: Path) -> None:
    executor, _, _ = setup(tmp_path)
    assert run(executor, "RECORD_START").message == "Recording started: Recording Part 001."


def test_start_never_confirmed_is_unknown_not_failed(tmp_path: Path) -> None:
    executor, obs, root = setup(tmp_path, FakeObs(directory=str(tmp_path / "Videos"), start_after_polls=None))
    result = run(executor, "RECORD_START", "x")
    assert (result.outcome, result.partial, result.message) == (ActionOutcome.OUTCOME_UNKNOWN, PartialChanges.UNKNOWN,
                                                                START_UNCONFIRMED)
    assert session_json(root, "X")["state"] == "unknown"


def test_a_start_confirmed_late_can_still_be_stopped_into_the_same_session(tmp_path: Path) -> None:
    executor, obs, root = setup(tmp_path, FakeObs(directory=str(tmp_path / "Videos"), start_after_polls=None))
    run(executor, "RECORD_START", "x")  # unknown: OBS had not confirmed in time ...
    obs.recording = True  # ... but then started (as in the first live test)
    result = run(executor, "RECORD_STOP")
    assert result.outcome is ActionOutcome.COMPLETED
    data = session_json(root, "X")
    assert data["state"] == "saved" and data["output_file"] == str(tmp_path / "Videos" / obs.output_name)


def test_start_while_recording_is_refused_and_changes_nothing(tmp_path: Path) -> None:
    executor, obs, root = setup(tmp_path)
    obs.recording = True
    result = run(executor, "RECORD_START", "x")
    assert (result.outcome, result.message) == (ActionOutcome.REFUSED, ALREADY_RECORDING)
    assert not any(root.iterdir()) and _requests(obs) == ["GetRecordStatus"]


def test_start_with_missing_root_is_refused(tmp_path: Path) -> None:
    executor, obs, root = setup(tmp_path)
    root.rmdir()
    result = run(executor, "RECORD_START", "x")
    assert result.outcome is ActionOutcome.REFUSED and "does not exist" in result.message
    assert "StartRecord" not in _requests(obs) and not obs.recording


def test_start_rejected_by_obs_is_failed(tmp_path: Path) -> None:
    executor, obs, root = setup(tmp_path)
    obs.fail = {"StartRecord": 500}
    result = run(executor, "RECORD_START", "x")
    assert (result.outcome, result.partial) == (ActionOutcome.FAILED, PartialChanges.NO) and "500" in result.message
    assert session_json(root, "X")["state"] == "failed"


def test_connection_lost_after_the_start_request_is_unknown(tmp_path: Path) -> None:
    executor, obs, root = setup(tmp_path)
    obs.fail = {"StartRecord": TIMEOUT}
    result = run(executor, "RECORD_START", "x")
    assert (result.outcome, result.message) == (ActionOutcome.OUTCOME_UNKNOWN, START_UNKNOWN)
    assert session_json(root, "X")["state"] == "unknown"


# -- stop (spec v0.2 §4) -------------------------------------------------------------------------


def test_stop_confirms_the_exact_file_and_leaves_it_where_obs_wrote_it(tmp_path: Path) -> None:
    executor, obs, root = setup(tmp_path)
    run(executor, "RECORD_START", "minecraft")
    result = run(executor, "RECORD_STOP")
    assert (result.outcome, result.message) == (ActionOutcome.COMPLETED, f"Recording saved: {obs.output_name}.")
    original = tmp_path / "Videos" / obs.output_name
    assert original.is_file() and not any((root / "Minecraft" / "Part 001" / "OBS").iterdir())  # no move yet
    data = session_json(root, "Minecraft")
    assert (data["state"], data["output_file"]) == ("saved", str(original)) and data["stopped"]
    assert "organize" not in result.message.lower()  # the D15 prompt waits for the organize feature (M8-D14)


def test_stop_when_not_recording_is_refused(tmp_path: Path) -> None:
    executor, obs, _ = setup(tmp_path)
    result = run(executor, "RECORD_STOP")
    assert (result.outcome, result.message) == (ActionOutcome.REFUSED, NOT_RECORDING)
    assert "StopRecord" not in _requests(obs)


def test_missing_or_empty_file_is_never_reported_saved(tmp_path: Path) -> None:
    for write, content in ((False, b""), (True, b"")):
        executor, obs, root = setup(tmp_path / str(write))
        run(executor, "RECORD_START", "x")
        obs.write_file, obs.file_bytes = write, content
        result = run(executor, "RECORD_STOP")
        assert (result.outcome, result.message) == (ActionOutcome.OUTCOME_UNKNOWN, FILE_UNCONFIRMED)
        assert session_json(root, "X")["state"] == "unknown"


def test_stop_rejected_by_obs_is_failed(tmp_path: Path) -> None:
    executor, obs, _ = setup(tmp_path)
    run(executor, "RECORD_START", "x")
    obs.fail = {"StopRecord": 501}
    result = run(executor, "RECORD_STOP")
    assert (result.outcome, result.partial) == (ActionOutcome.FAILED, PartialChanges.NO) and "501" in result.message


def test_connection_lost_after_the_stop_request_is_unknown(tmp_path: Path) -> None:
    executor, obs, _ = setup(tmp_path)
    run(executor, "RECORD_START", "x")
    obs.fail = {"StopRecord": ConnectionResetError("reset")}
    assert run(executor, "RECORD_STOP").message == STOP_UNKNOWN


def test_stop_of_a_recording_started_outside_kyron(tmp_path: Path) -> None:
    executor, obs, root = setup(tmp_path)
    obs.recording = True
    result = run(executor, "RECORD_STOP")
    assert result.outcome is ActionOutcome.COMPLETED and not any(root.iterdir())


# -- interrupted sessions (FR-OBS-07) ----------------------------------------------------------


def test_a_session_left_recording_becomes_interrupted(tmp_path: Path) -> None:
    executor, obs, root = setup(tmp_path)
    run(executor, "RECORD_START", "x")  # KYRON then "crashes"; OBS stops on its own
    obs.recording = False
    assert run(executor, "RECORD_STOP").message == NOT_RECORDING
    assert session_json(root, "X")["state"] == "interrupted"
    assert run(executor, "RECORD_START", "y").outcome is ActionOutcome.COMPLETED


# -- scenes (spec §4) --------------------------------------------------------------------------


def test_scene_switch_matches_ignoring_case_and_is_confirmed(tmp_path: Path) -> None:
    executor, obs, _ = setup(tmp_path, FakeObs(scenes=("Gameplay", "Just Chatting")))
    result = run(executor, "SCENE", "just chatting")
    assert (result.outcome, result.message) == (ActionOutcome.COMPLETED, 'Switched to scene "Just Chatting".')
    assert obs.current == "Just Chatting"


def test_unknown_scene_and_missing_name_are_refused(tmp_path: Path) -> None:
    executor, obs, _ = setup(tmp_path)
    assert run(executor, "SCENE", "Lobby").outcome is ActionOutcome.REFUSED
    assert run(executor, "SCENE").message == NO_SCENE_NAME
    assert "SetCurrentProgramScene" not in [c[0] for c in obs.calls]


def test_current_scene_is_already_active(tmp_path: Path) -> None:
    executor, obs, _ = setup(tmp_path)
    result = run(executor, "SCENE", "gameplay")
    assert result.outcome is ActionOutcome.COMPLETED and "already active" in result.message


def test_scene_switch_without_effect_is_failed(tmp_path: Path) -> None:
    executor, obs, _ = setup(tmp_path)
    obs.set_scene_effective = False
    result = run(executor, "SCENE", "webcam")
    assert (result.outcome, result.partial) == (ActionOutcome.FAILED, PartialChanges.NO)


# -- connection-level refusals and contract ------------------------------------------------------


@pytest.mark.parametrize("kwargs, message", [
    ({"password": None}, NO_CREDENTIAL),
    ({"connect_error": ConnectionRefusedError("refused")}, NOT_RUNNING),
    ({"connect_error": OBSSDKError("authentication failed")}, AUTH_FAILED),
    ({"logging_safe": False}, LOGGING_UNSAFE),
])
def test_connection_problems_are_refused_with_nothing_done(tmp_path: Path, kwargs, message) -> None:
    executor, obs, root = setup(tmp_path, **kwargs)
    for action in ("RECORD_START", "RECORD_STOP", "SCENE"):
        result = run(executor, action, "gameplay")
        assert (result.outcome, result.partial, result.message) == (ActionOutcome.REFUSED, PartialChanges.NO, message)
    assert obs.calls == [] and not any(root.iterdir())


def test_connection_lost_during_reads_is_refused(tmp_path: Path) -> None:
    executor, obs, _ = setup(tmp_path)
    obs.fail = {"GetRecordStatus": TIMEOUT}
    assert run(executor, "RECORD_START", "x").message == CONNECTION_LOST_EARLY


@pytest.mark.parametrize("action", ["OPEN", "CLOSE", "CREATE"])
def test_other_actions_are_refused(tmp_path: Path, action) -> None:
    executor, obs, _ = setup(tmp_path)
    result = executor.execute(Action("OBS", action))
    assert result.message == not_capable_message("OBS", action) and obs.calls == []


def test_metadata_capabilities_and_shutdown(tmp_path: Path) -> None:
    executor, obs, _ = setup(tmp_path)
    assert executor.metadata.engine == "OBS"
    assert executor.capabilities == {"RECORD_START", "RECORD_STOP", "SCENE", "MARK"}
    executor.shutdown()
    assert obs.calls == []


def test_every_result_is_an_allowed_pair_and_logs_carry_no_names(tmp_path: Path, caplog) -> None:
    caplog.set_level(logging.DEBUG)
    executor, obs, root = setup(tmp_path, FakeObs(scenes=("Secret Scene",), directory=str(tmp_path / "Videos")))
    results = [run(executor, "RECORD_START", "private series"), run(executor, "SCENE", "secret scene"),
               run(executor, "RECORD_STOP")]
    assert all(r.is_allowed() for r in results)
    text = caplog.text.lower()
    assert "private series" not in text and "secret scene" not in text and str(tmp_path).lower() not in text
    assert SECRET not in caplog.text


# -- F-1 fix: stop links OBS's file only to the session it belongs to (plan 2026-12-12) -----------


def setup_with_wall(tmp_path: Path, obs: FakeObs | None = None):
    obs = obs or FakeObs(directory=str(tmp_path / "Videos"))
    wall = FakeWall(obs)
    executor, obs, root = setup(tmp_path, obs, now=wall)
    return executor, obs, root, wall


def test_f1_normal_stop_links_the_file_and_keeps_the_origin(tmp_path: Path) -> None:
    executor, obs, root, wall = setup_with_wall(tmp_path)
    run(executor, "RECORD_START", "minecraft")
    obs.duration_ms = 90000
    result = run(executor, "RECORD_STOP")
    data = session_json(root, "Minecraft")
    assert result.message == f"Recording saved: {obs.output_name}."
    assert data["state"] == "saved" and data["output_file"].endswith(obs.output_name) and data["obs_origin"]


def test_f1_stop_of_an_obs_started_recording_is_not_linked_to_the_stale_session(tmp_path: Path) -> None:
    from datetime import timedelta

    executor, obs, root, wall = setup_with_wall(tmp_path)
    run(executor, "RECORD_START", "minecraft")
    obs.duration_ms = 4000
    obs.stop_outside()
    wall.shift = timedelta(seconds=15)
    obs.restart_outside()
    obs.duration_ms = 78000
    obs.output_name = "2026-12-12 00-04-13.mkv"
    result = run(executor, "RECORD_STOP")
    assert (result.outcome, result.partial) == (ActionOutcome.COMPLETED, PartialChanges.NO)
    assert result.message == ("Recording saved: 2026-12-12 00-04-13.mkv. It was not the recording KYRON started, "
                              "so it was not added to Minecraft Part 001.")
    assert not obs.recording  # OBS was stopped as asked
    data = session_json(root, "Minecraft")
    assert data["state"] == "interrupted" and data["output_file"] is None
    assert data["note"] == "the stopped recording did not match this session"


def test_f1_stop_without_any_session_is_unchanged(tmp_path: Path) -> None:
    executor, obs, root, wall = setup_with_wall(tmp_path)
    obs.recording, obs.duration_ms = True, 5000
    assert run(executor, "RECORD_STOP").message == f"Recording saved: {obs.output_name}."
    assert not any(root.iterdir())


@pytest.mark.parametrize("late_s, linked", [(6, True), (30, False)])
def test_f1_unconfirmed_start_is_linked_only_within_the_window(tmp_path: Path, late_s: int, linked: bool) -> None:
    from datetime import timedelta

    obs = FakeObs(directory=str(tmp_path / "Videos"), start_after_polls=None)  # OBS never confirms in time
    executor, obs, root, wall = setup_with_wall(tmp_path, obs)
    assert run(executor, "RECORD_START", "minecraft").outcome is ActionOutcome.OUTCOME_UNKNOWN
    assert session_json(root, "Minecraft")["state"] == "unknown"
    wall.shift = timedelta(seconds=late_s)  # OBS's timeline began this late after the session was created
    obs.recording, obs.duration_ms = True, 20000
    run(executor, "RECORD_STOP")
    data = session_json(root, "Minecraft")
    assert (data["state"] == "saved" and data["output_file"] is not None) is linked
    if not linked:
        assert data["state"] == "interrupted" and data["output_file"] is None

