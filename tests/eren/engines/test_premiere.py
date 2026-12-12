"""PR-003 (M11): the Brain target PREMIERE, the Premiere executor and missions end to end.

Specification v0.1.1: T-01 to T-04, T-12, the executor side of T-14 and T-15,
and the composition check. End to end: Brain -> plan -> Mission Manager ->
PremiereExecutor -> PremiereLauncher with a fake spawn. No Premiere is started.
"""

from __future__ import annotations

import ast
import json
import shutil
from pathlib import Path

import pytest

from eren.brain.brain import Brain
from eren.brain.knowledge import KNOWLEDGE_DIRECTORY, KnowledgeBase
from eren.conversation.handler import RequestHandler
from eren.engines import premiere as premiere_module
from eren.engines.premiere import (
    CAPABILITIES,
    EXITED_ERROR,
    STARTED_ALONE,
    STARTED_WITH_PROJECT,
    PremiereExecutor,
    result_for,
)
from eren.execution.history import MissionStore
from eren.execution.mission_manager import MissionManager
from eren.execution.models import MissionStatus
from eren.execution.registry import ActionOutcome, ExecutorRegistry, PartialChanges, not_capable_message
from eren.planning.plan import Action, is_mission_request, plan_from_thought
from integrations.video_editing.premiere_launcher import LaunchKind, LaunchResult, PremiereLauncher
from tests.eren.core.test_facade_chat import GOLDEN
from tests.eren.execution.support import wait_for

BRAIN = Brain(KnowledgeBase())
CONFIG = "C:/Users/me/AppData/Local/KYRON/premiere.json"


class FakeLauncher:
    def __init__(self, result: LaunchResult) -> None:
        self.result, self.calls = result, 0
        self.config_path = Path(CONFIG)

    def launch(self) -> LaunchResult:
        self.calls += 1
        return self.result


# -- T-01, T-02 recognition ---------------------------------------------------------------------


@pytest.mark.parametrize("text", ["open premiere", "launch premiere", "start premiere pro", "open adobe premiere",
                                  "open my premiere project", "please open premiere"])
def test_t01_premiere_phrases_are_open_premiere_missions(text: str) -> None:
    thought = BRAIN.think(text).thought
    assert is_mission_request(thought)
    assert [(a.engine, a.action) for a in plan_from_thought(thought).actions()] == [("PREMIERE", "OPEN")]


def test_t01_open_my_project_stays_incomplete() -> None:
    result = BRAIN.think("open my project")
    assert not result.success and result.thought.target is None and not is_mission_request(result.thought)


GOLDEN_EXTRA = ["open godot", "run my godot project", "close godot", "open blender", "create 10 red cubes in blender",
                "start recording", "remember my favourite colour is black", "hello there", "open my project",
                "open premiere and godot", "edit video", "open video editor"]


def test_t02_adding_premiere_changes_no_other_outcome(tmp_path: Path) -> None:
    for path in KNOWLEDGE_DIRECTORY.glob("*.json"):
        shutil.copy(path, tmp_path / path.name)
    commands = json.loads((tmp_path / "brain_commands.json").read_text(encoding="utf-8"))
    del commands["targets"]["PREMIERE"]
    (tmp_path / "brain_commands.json").write_text(json.dumps(commands), encoding="utf-8")
    before, after = RequestHandler(Brain(KnowledgeBase(tmp_path))), RequestHandler(BRAIN)
    for text in GOLDEN + GOLDEN_EXTRA:
        old, new = before.handle(text), after.handle(text)
        if "premiere" in text:
            continue
        assert (old.kind, old.message, old.thought) == (new.kind, new.message, new.thought), text


def test_t02_video_words_are_not_premiere() -> None:
    for text in ("edit video", "open video editor"):
        assert BRAIN.think(text).thought.target != "PREMIERE"


# -- T-03 mission, T-04 capabilities ------------------------------------------------------------


def test_t03_an_understood_command_is_one_open_action() -> None:
    plan = plan_from_thought(BRAIN.think("open premiere").thought)
    assert [(a.engine, a.action) for a in plan.actions()] == [("PREMIERE", "OPEN")] and len(plan.steps) == 1


def test_metadata_and_capabilities() -> None:
    executor = PremiereExecutor(FakeLauncher(LaunchResult(LaunchKind.RUNNING)))  # type: ignore[arg-type]
    assert executor.metadata.engine == "PREMIERE" and executor.capabilities == CAPABILITIES == {"OPEN"}


@pytest.mark.parametrize("action", ["CLOSE", "RUN", "CREATE"])
def test_t04_other_actions_are_refused_and_nothing_is_started(action: str) -> None:
    launcher = FakeLauncher(LaunchResult(LaunchKind.RUNNING))
    result = PremiereExecutor(launcher).execute(Action("PREMIERE", action))  # type: ignore[arg-type]
    assert (result.outcome, result.partial) == (ActionOutcome.REFUSED, PartialChanges.NO)
    assert result.message == not_capable_message("PREMIERE", action) and launcher.calls == 0


# -- T-12 answers (FR-PR-07, FR-PR-08; AA-P3) --------------------------------------------------


@pytest.mark.parametrize("launch, outcome, text", [
    (LaunchResult(LaunchKind.RUNNING, with_project=True), ActionOutcome.COMPLETED, STARTED_WITH_PROJECT),
    (LaunchResult(LaunchKind.EXITED_OK, exit_code=0, with_project=True), ActionOutcome.COMPLETED, STARTED_WITH_PROJECT),
    (LaunchResult(LaunchKind.RUNNING), ActionOutcome.COMPLETED, STARTED_ALONE),
    (LaunchResult(LaunchKind.NOT_CONFIGURED), ActionOutcome.REFUSED,
     f"Premiere is not configured, so nothing was started. Please set the Premiere program in {CONFIG}."),
    (LaunchResult(LaunchKind.INVALID_CONFIG, "premiere.json is not valid JSON"), ActionOutcome.REFUSED,
     f"Premiere.json is not valid JSON, so nothing was started. Please check {CONFIG}."),
    (LaunchResult(LaunchKind.START_FAILED, "Windows could not start the Premiere program"), ActionOutcome.REFUSED,
     f"Windows could not start the Premiere program, so nothing was started. Please check {CONFIG}."),
    (LaunchResult(LaunchKind.EXITED_ERROR, exit_code=3), ActionOutcome.FAILED, EXITED_ERROR.format(code=3)),
])
def test_t12_answers(launch: LaunchResult, outcome: ActionOutcome, text: str) -> None:
    result = result_for(launch, CONFIG)
    assert result.outcome is outcome and result.message == text and result.partial is PartialChanges.NO


def test_t12_no_completed_answer_claims_the_project_opened() -> None:
    for message in (STARTED_WITH_PROJECT, STARTED_ALONE):
        lowered = message.lower()
        assert "opened" not in lowered and "is open." not in lowered and "loaded" not in lowered
    assert "cannot confirm that the project is open" in STARTED_WITH_PROJECT


# -- T-14 executor placement, T-15 shutdown, composition ---------------------------------------


def test_t14_executor_never_starts_processes_itself() -> None:
    tree = ast.parse(Path(premiere_module.__file__).read_text(encoding="utf-8"))
    names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    modules = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert not names & {"subprocess", "os"} and "subprocess" not in modules
    assert "integrations.video_editing.premiere_launcher" in modules


def test_t15_shutdown_never_touches_premiere() -> None:
    launcher = FakeLauncher(LaunchResult(LaunchKind.RUNNING))
    PremiereExecutor(launcher).shutdown()  # type: ignore[arg-type]
    assert launcher.calls == 0


def test_composition_registers_premiere_with_open(tmp_path: Path) -> None:
    from eren.core.facade import create_default_facade

    facade = create_default_facade(mission_store=MissionStore(tmp_path / "m.json"), files_root=tmp_path / "files")
    executor = facade._missions._registry._executors["PREMIERE"]  # noqa: SLF001 - composition check
    assert isinstance(executor, PremiereExecutor) and executor.capabilities == {"OPEN"}


# -- end to end ---------------------------------------------------------------------------------


class Running:
    def poll(self):
        return None


def _mission(tmp_path: Path, text: str, spawn, *, project: bool = True):
    exe = tmp_path / "Adobe Premiere Pro.exe"
    exe.write_bytes(b"MZ")
    edit = tmp_path / "My Edit.prproj"
    edit.write_bytes(b"x")
    config = tmp_path / "premiere.json"
    config.write_text(json.dumps({"executable": str(exe), "project": str(edit) if project else ""}), encoding="utf-8")
    registry = ExecutorRegistry()
    registry.add(PremiereExecutor(PremiereLauncher(config, spawn=spawn, check=0.05, poll=0.01)))
    manager = MissionManager(registry, MissionStore(tmp_path / "missions.json"))
    manager.start()
    try:
        mission_id = manager.submit(plan_from_thought(BRAIN.think(text).thought))
        assert wait_for(lambda: any(m.id == mission_id for m in manager.view().history), timeout=10)
        return next(m for m in manager.view().history if m.id == mission_id), exe, edit
    finally:
        manager.stop()


def test_end_to_end_open_premiere_starts_it_with_the_project(tmp_path: Path) -> None:
    calls = []
    mission, exe, edit = _mission(tmp_path, "open my premiere project",
                                  lambda args, folder: (calls.append(list(args)), Running())[1])
    assert mission.status is MissionStatus.COMPLETED and mission.actions[0].message == STARTED_WITH_PROJECT
    assert calls == [[str(exe), str(edit)]]


def test_end_to_end_close_premiere_is_refused(tmp_path: Path) -> None:
    calls = []
    mission, _, _ = _mission(tmp_path, "close premiere", lambda args, folder: (calls.append(args), Running())[1])
    assert mission.actions[0].outcome == ActionOutcome.REFUSED.value and calls == []
