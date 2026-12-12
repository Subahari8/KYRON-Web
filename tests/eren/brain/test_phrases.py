"""M8 (OBS-001 FR-OBS-01; Owner decision M8-D4): OBS phrases, the Thought name, and missions end to end."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from eren.brain.brain import Brain
from eren.brain.knowledge import KnowledgeBase
from eren.brain.phrases import PhraseMatch, match_phrase
from eren.brain.thought import Thought
from eren.conversation.handler import OutcomeKind, RequestHandler
from eren.engines.obs import ObsExecutor
from eren.execution.history import MissionStore
from eren.execution.mission_manager import MissionManager
from eren.execution.models import MissionStatus
from eren.execution.registry import ExecutorRegistry
from eren.planning.plan import Action, is_mission_request, plan_from_thought
from integrations.obs.client import ObsClient
from tests.eren.execution.support import wait_for
from tests.integrations.fake_obs import FakeObs

BRAIN = Brain(KnowledgeBase())


@pytest.mark.parametrize("text, expected", [
    ("start recording", PhraseMatch("RECORD_START")),
    ("Start recording Minecraft", PhraseMatch("RECORD_START", "Minecraft")),
    ("start recording minecraft in obs", PhraseMatch("RECORD_START", "minecraft")),
    ("begin recording God of War", PhraseMatch("RECORD_START", "God of War")),
    ("please start recording.", PhraseMatch("RECORD_START")),
    ("record", PhraseMatch("RECORD_START")),
    ("record in OBS", PhraseMatch("RECORD_START")),
    ("start recording obs", PhraseMatch("RECORD_START")),
    ("stop recording", PhraseMatch("RECORD_STOP")),
    ("stop the recording in obs studio!", PhraseMatch("RECORD_STOP")),
    ("finish recording", PhraseMatch("RECORD_STOP")),
    ("stop recording now", PhraseMatch("RECORD_STOP")),  # F-3
    ("stop recording please", PhraseMatch("RECORD_STOP")),
    ("stop obs recording", PhraseMatch("RECORD_STOP")),
    ("stop the obs recording", PhraseMatch("RECORD_STOP")),
    ("record now", PhraseMatch("RECORD_START")),
    ("start recording minecraft please", PhraseMatch("RECORD_START", "minecraft")),
    ("switch to a facecam scene", PhraseMatch("SCENE", "facecam")),  # F-4
    ("switch to the Gameplay scene please", PhraseMatch("SCENE", "Gameplay")),
    ("switch to gameplay scene", PhraseMatch("SCENE", "gameplay")),
    ("switch obs scene to Just Chatting", PhraseMatch("SCENE", "Just Chatting")),
    ("change scene to webcam", PhraseMatch("SCENE", "webcam")),
    ("go to the Lobby scene in obs", PhraseMatch("SCENE", "Lobby")),
])
def test_obs_phrases(text: str, expected: PhraseMatch) -> None:
    assert match_phrase(text) == expected


@pytest.mark.parametrize("text", [
    "record a clip with the camera",  # a source characterization case: keeps its source meaning
    "switch to dark mode", "open obs", "close obs", "recording", "start", "change to webcam",
    "create a red cube in blender", "what is recording",
])
def test_other_sentences_are_not_obs_phrases(text: str) -> None:
    assert match_phrase(text) is None


def test_thought_name_is_found_but_not_part_of_the_source_shape() -> None:
    thought = Thought(engine="OBS", action="SCENE", target="OBS", name="Gameplay")
    assert ("name", "Gameplay") in thought.found() and "name" not in thought.as_dict()
    assert Thought(action="OPEN").found() == (("action", "OPEN"),)


@pytest.mark.parametrize("text, action, title", [
    ("start recording minecraft", "RECORD_START", "RECORD_START minecraft in OBS"),
    ("start recording", "RECORD_START", "RECORD_START OBS"),
    ("stop recording", "RECORD_STOP", "RECORD_STOP OBS"),
    ("switch to gameplay scene", "SCENE", "SCENE gameplay in OBS"),
])
def test_phrases_become_obs_missions(text: str, action: str, title: str) -> None:
    result = BRAIN.think(text)
    assert result.success and is_mission_request(result.thought)
    plan = plan_from_thought(result.thought)
    assert [(a.engine, a.action) for a in plan.actions()] == [("OBS", action)] and plan.goal == title


def test_negated_phrases_are_negated_not_missions() -> None:
    handler = RequestHandler(BRAIN)
    for text in ("don't start recording", "do not stop recording", "never switch to gameplay scene"):
        assert handler.handle(text).kind is OutcomeKind.NEGATED


def test_open_and_close_obs_still_plan_open_and_close() -> None:
    assert [a.action for a in plan_from_thought(BRAIN.think("open obs").thought).actions()] == ["OPEN"]
    assert [a.action for a in plan_from_thought(BRAIN.think("close obs").thought).actions()] == ["CLOSE"]


def test_action_title_with_a_name() -> None:
    assert Action("OBS", "SCENE", (("name", "Gameplay"),)).describe() == "SCENE Gameplay in OBS"


# -- composition and missions end to end -----------------------------------------------------------


def test_composition_registers_obs(tmp_path: Path) -> None:
    from eren.core.facade import create_default_facade

    facade = create_default_facade(mission_store=MissionStore(tmp_path / "m.json"), files_root=tmp_path / "files")
    executor = facade._missions._registry._executors["OBS"]  # noqa: SLF001 - composition check
    assert isinstance(executor, ObsExecutor) and executor.capabilities == {"RECORD_START", "RECORD_STOP", "SCENE", "MARK"}


def test_end_to_end_recording_session_through_missions(tmp_path: Path) -> None:
    root = tmp_path / "Recorded_Projects"
    root.mkdir()
    (tmp_path / "obs.json").write_text(json.dumps({"recording_root": str(root)}), encoding="utf-8")
    obs = FakeObs(directory=str(tmp_path / "Videos"))
    client = ObsClient(tmp_path / "obs.json", connect=lambda *a: obs, password=lambda: "test-" + "x",
                       logging_safe=lambda: True)
    registry = ExecutorRegistry()
    registry.add(ObsExecutor(client, file_wait=1.0))
    manager = MissionManager(registry, MissionStore(tmp_path / "missions.json"))
    manager.start()
    try:
        outcomes = []
        for text in ("start recording minecraft", "switch to webcam scene", "stop recording", "open obs"):
            mission_id = manager.submit(plan_from_thought(BRAIN.think(text).thought))
            assert wait_for(lambda: any(m.id == mission_id for m in manager.view().history), timeout=10)
            mission = next(m for m in manager.view().history if m.id == mission_id)
            outcomes.append((mission.status, mission.actions[0].outcome))
    finally:
        manager.stop()
    assert outcomes[:3] == [(MissionStatus.COMPLETED, "completed")] * 3
    assert outcomes[3] == (MissionStatus.FAILED, "refused")  # no launch in V1 (M8-D5)
    assert (tmp_path / "Videos" / obs.output_name).is_file()  # OBS's own folder (M8-D12); no move yet (M8-D14)
    assert json.loads((root / "Minecraft" / "Part 001" / "session.json").read_text(encoding="utf-8"))["state"] == "saved"
    assert obs.directory == str(tmp_path / "Videos") and obs.current == "Webcam"
