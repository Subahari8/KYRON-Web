"""M7: the Godot executor, the Brain's RUN action and missions end to end (Owner decisions M7-D1 to M7-D4).

End to end: Brain -> plan -> Mission Manager -> GodotExecutor -> GodotLauncher with a fake spawn.
No Godot is started.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from eren.brain.brain import Brain
from eren.brain.knowledge import KnowledgeBase
from eren.engines import godot as godot_module
from eren.engines.godot import (
    CAPABILITIES,
    EXITED_ERROR,
    OPENED,
    RUNNING,
    GodotExecutor,
    result_for,
)
from eren.execution.history import MissionStore
from eren.execution.mission_manager import MissionManager
from eren.execution.models import MissionStatus
from eren.execution.registry import ActionOutcome, ExecutorRegistry, PartialChanges, not_capable_message
from eren.planning.plan import Action, is_mission_request, plan_from_thought
from integrations.godot.launcher import GodotLauncher, LaunchKind, LaunchMode, LaunchResult
from tests.eren.execution.support import wait_for

BRAIN = Brain(KnowledgeBase())


class FakeLauncher:
    def __init__(self, result: LaunchResult) -> None:
        self.result, self.modes = result, []
        self.config_path = Path("C:/Users/me/AppData/Local/KYRON/godot.json")

    def launch(self, mode: LaunchMode) -> LaunchResult:
        self.modes.append(mode)
        return self.result


def execute(action: str, result: LaunchResult = LaunchResult(LaunchKind.RUNNING)):
    launcher = FakeLauncher(result)
    return GodotExecutor(launcher).execute(Action("GODOT", action)), launcher  # type: ignore[arg-type]


# -- the Brain's RUN action (M7-D2) and planning ------------------------------------------------


@pytest.mark.parametrize("text, action", [
    ("open godot", "OPEN"),
    ("open my godot project", "OPEN"),
    ("launch godot", "OPEN"),
    ("start godot", "OPEN"),
    ("run godot", "RUN"),
    ("run my godot project", "RUN"),
    ("play my game in godot", "RUN"),
    ("close godot", "CLOSE"),
])
def test_godot_phrases_plan_open_or_run(text: str, action: str) -> None:
    thought = BRAIN.think(text).thought
    assert is_mission_request(thought)
    assert [(a.engine, a.action) for a in plan_from_thought(thought).actions()] == [("GODOT", action)]


def test_run_without_a_target_is_incomplete_not_a_mission() -> None:
    result = BRAIN.think("run")
    assert result.thought.action == "RUN" and not result.success and "target" in result.reason.lower()
    assert not is_mission_request(result.thought)


def test_open_and_run_together_is_ambiguous() -> None:
    assert BRAIN.think("open and run my godot project").actions_found == ("OPEN", "RUN")


# -- executor: capabilities and outcomes (M7-D4) ------------------------------------------------


def test_metadata_and_capabilities() -> None:
    executor = GodotExecutor(FakeLauncher(LaunchResult(LaunchKind.RUNNING)))  # type: ignore[arg-type]
    assert executor.metadata.engine == "GODOT" and executor.capabilities == CAPABILITIES == {"OPEN", "RUN"}


@pytest.mark.parametrize("action, mode", [("OPEN", LaunchMode.OPEN), ("RUN", LaunchMode.RUN)])
def test_open_and_run_use_their_launch_mode(action: str, mode: LaunchMode) -> None:
    _, launcher = execute(action)
    assert launcher.modes == [mode]


def test_close_is_refused_and_nothing_is_launched() -> None:
    result, launcher = execute("CLOSE")
    assert (result.outcome, result.partial) == (ActionOutcome.REFUSED, PartialChanges.NO)
    assert result.message == not_capable_message("GODOT", "CLOSE") and launcher.modes == []


@pytest.mark.parametrize("launch, mode, outcome, partial, text", [
    (LaunchResult(LaunchKind.NOT_CONFIGURED), LaunchMode.OPEN, ActionOutcome.REFUSED, PartialChanges.NO,
     "not set up yet"),
    (LaunchResult(LaunchKind.INVALID_CONFIG, "the Godot program in godot.json was not found"), LaunchMode.RUN,
     ActionOutcome.REFUSED, PartialChanges.NO, "program in godot.json was not found"),
    (LaunchResult(LaunchKind.START_FAILED, "x"), LaunchMode.OPEN, ActionOutcome.REFUSED, PartialChanges.NO,
     "could not start"),
    (LaunchResult(LaunchKind.RUNNING), LaunchMode.OPEN, ActionOutcome.COMPLETED, PartialChanges.NO, OPENED),
    (LaunchResult(LaunchKind.RUNNING), LaunchMode.RUN, ActionOutcome.COMPLETED, PartialChanges.NO, RUNNING),
    (LaunchResult(LaunchKind.EXITED_OK, exit_code=0), LaunchMode.RUN, ActionOutcome.COMPLETED, PartialChanges.NO,
     "ran and closed normally"),
    (LaunchResult(LaunchKind.EXITED_ERROR, exit_code=255), LaunchMode.OPEN, ActionOutcome.FAILED, PartialChanges.NO,
     EXITED_ERROR.format(code=255)),
])
def test_launch_evidence_maps_to_outcomes(launch, mode, outcome, partial, text) -> None:
    result = result_for(mode, launch, "C:/x/godot.json")
    assert (result.outcome, result.partial) == (outcome, partial)
    assert text in result.message and result.is_allowed()
    if outcome is ActionOutcome.REFUSED:
        assert "nothing was started" in result.message and "C:/x/godot.json" in result.message


def test_shutdown_never_touches_godot() -> None:
    launcher = FakeLauncher(LaunchResult(LaunchKind.RUNNING))
    GodotExecutor(launcher).shutdown()  # type: ignore[arg-type]
    assert launcher.modes == []


def test_executor_never_starts_processes_itself() -> None:
    tree = ast.parse(Path(godot_module.__file__).read_text(encoding="utf-8"))
    names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    modules = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert not names & {"subprocess", "os"} and "integrations.godot.launcher" in modules


# -- composition and missions end to end ------------------------------------------------------


def test_composition_registers_godot_with_open_and_run(tmp_path: Path) -> None:
    from eren.core.facade import create_default_facade

    facade = create_default_facade(mission_store=MissionStore(tmp_path / "m.json"), files_root=tmp_path / "files")
    registry = facade._missions._registry  # noqa: SLF001 - composition check
    executor = registry._executors["GODOT"]  # noqa: SLF001
    assert isinstance(executor, GodotExecutor) and executor.capabilities == {"OPEN", "RUN"}


def _mission(tmp_path: Path, text: str, spawn) -> object:
    exe, game = tmp_path / "godot.exe", tmp_path / "Game"
    exe.write_bytes(b"MZ")
    game.mkdir()
    (game / "project.godot").write_text("", encoding="utf-8")
    config = tmp_path / "godot.json"
    config.write_text(json.dumps({"executable": str(exe), "project": str(game)}), encoding="utf-8")
    registry = ExecutorRegistry()
    registry.add(GodotExecutor(GodotLauncher(config, spawn=spawn, check=0.05, poll=0.01)))
    manager = MissionManager(registry, MissionStore(tmp_path / "missions.json"))
    manager.start()
    try:
        mission_id = manager.submit(plan_from_thought(BRAIN.think(text).thought))
        assert wait_for(lambda: any(m.id == mission_id for m in manager.view().history), timeout=10)
        return next(m for m in manager.view().history if m.id == mission_id)
    finally:
        manager.stop()


class Running:
    def poll(self):
        return None


def test_end_to_end_run_my_godot_project_runs_the_game(tmp_path: Path) -> None:
    calls = []
    mission = _mission(tmp_path, "run my godot project", lambda args, folder: (calls.append(args), Running())[1])
    assert mission.status is MissionStatus.COMPLETED and mission.actions[0].message == RUNNING
    assert calls == [[str(tmp_path / "godot.exe"), "--path", str(tmp_path / "Game")]]


def test_end_to_end_open_godot_opens_the_editor(tmp_path: Path) -> None:
    calls = []
    mission = _mission(tmp_path, "open godot", lambda args, folder: (calls.append(args), Running())[1])
    assert mission.status is MissionStatus.COMPLETED and mission.actions[0].message == OPENED
    assert "--editor" in calls[0]


def test_end_to_end_close_godot_is_refused(tmp_path: Path) -> None:
    calls = []
    mission = _mission(tmp_path, "close godot", lambda args, folder: (calls.append(args), Running())[1])
    assert mission.status is MissionStatus.FAILED and mission.actions[0].outcome == "refused" and calls == []


def test_end_to_end_without_configuration_is_refused(tmp_path: Path, isolated_local_app_data: Path) -> None:
    registry = ExecutorRegistry()
    registry.add(GodotExecutor())  # the real default: %LOCALAPPDATA%\KYRON\godot.json, absent in the test
    manager = MissionManager(registry, MissionStore(tmp_path / "missions.json"))
    manager.start()
    try:
        mission_id = manager.submit(plan_from_thought(BRAIN.think("open godot").thought))
        assert wait_for(lambda: any(m.id == mission_id for m in manager.view().history), timeout=10)
        mission = next(m for m in manager.view().history if m.id == mission_id)
    finally:
        manager.stop()
    assert mission.actions[0].outcome == "refused" and "not set up yet" in mission.actions[0].message
    assert str(isolated_local_app_data / "KYRON" / "godot.json") in mission.actions[0].message
