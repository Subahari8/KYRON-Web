"""M6 phase 6: the negation guard (Owner decision OD-5) and the queued-cancel persistence fix (OD-6, former H-8)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from eren.brain.brain import Brain
from eren.brain.knowledge import KnowledgeBase
from eren.conversation.handler import NEGATED_MESSAGE, OutcomeKind, RequestHandler
from tests.eren.execution.support import GateExecutor, manager_with, plan, wait_for


@pytest.fixture(scope="module")
def handler() -> RequestHandler:
    return RequestHandler(Brain(KnowledgeBase()))


@pytest.mark.parametrize("text", [
    "don't create a cube in blender",
    "dont create a cube in blender",
    "Don’t create a red cube in Blender",
    "do not create a cube in blender",
    "never create a cube in blender",
    "create not a cube in blender",
    "don't open blender",
])
def test_negated_commands_are_refused(handler: RequestHandler, text: str) -> None:
    outcome = handler.handle(text)
    assert (outcome.kind, outcome.message) == (OutcomeKind.NEGATED, NEGATED_MESSAGE)


@pytest.mark.parametrize("text", ["create a red cube in blender", "create 2 cubes in blender", "open blender",
                                  "create a cube in blender, nothing else"])
def test_plain_commands_are_still_understood(handler: RequestHandler, text: str) -> None:
    assert handler.handle(text).kind is OutcomeKind.UNDERSTOOD


def test_negation_without_a_command_is_still_not_understood(handler: RequestHandler) -> None:
    assert handler.handle("I do not know").kind is OutcomeKind.NOT_UNDERSTOOD


def test_cancelled_queued_mission_is_on_disk_while_the_worker_is_blocked(tmp_path: Path) -> None:
    gate = GateExecutor("A")
    gate.release.clear()
    manager = manager_with(tmp_path, gate)
    manager.start()
    try:
        manager.submit(plan("A", goal="FIRST"))
        assert gate.entered.wait(5)
        queued = manager.submit(plan("A", goal="SECOND"))
        assert manager.cancel(queued) is True
        stored = json.loads((tmp_path / "missions.json").read_text(encoding="utf-8"))
        statuses = {m["id"]: m["status"] for m in stored["history"] + stored.get("unfinished", [])}
        assert statuses[queued] == "cancelled"  # saved now, not after the blocked action ends
    finally:
        gate.release.set()
        assert wait_for(lambda: manager.view().active is None)
        manager.stop()
