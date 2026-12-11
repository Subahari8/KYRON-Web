"""M6 phase 5: the Blender executor (r9 outcomes and messages) and end-to-end missions through the queue.

End to end: Mission Manager -> BlenderExecutor -> Queue Client -> real queue folders -> a simulated
Bridge Server thread (the add-on's ``process_one`` with a fake bpy). No Blender is started.
"""

from __future__ import annotations

import threading
from pathlib import Path

import pytest

from eren.engines.blender import (
    CLAIM_OBSERVED,
    FAILED_NO,
    INCONSISTENT,
    UNRESOLVED,
    WITHDRAWN,
    BlenderExecutor,
    parameters_from,
)
from eren.execution.history import MissionStore
from eren.execution.mission_manager import MissionManager
from eren.execution.models import MissionStatus
from eren.execution.registry import ActionOutcome, ExecutorRegistry, PartialChanges
from eren.planning.plan import Action, Plan, Step
from integrations.blender.addon.kyron_bridge import bridge_server
from integrations.blender.queue_client import BlenderQueueClient, Delivery, DeliveryKind
from tests.eren.execution.support import wait_for
from tests.integrations.fake_blender import FakeBmesh, FakeBpy

RED_CUBES = Action("BLENDER", "CREATE", (("quantity", 2), ("color", "RED"), ("object", "CUBE")))


class FakeClient:
    def __init__(self, delivery: Delivery) -> None:
        self.delivery = delivery
        self.sent: list[tuple[str, dict]] = []
        self.shutdowns = 0

    def submit(self, operation: str, parameters: dict) -> Delivery:
        self.sent.append((operation, parameters))
        return self.delivery

    def shutdown(self) -> None:
        self.shutdowns += 1


def test_metadata_and_capabilities():
    executor = BlenderExecutor(FakeClient(Delivery(DeliveryKind.UNRESOLVED)))  # type: ignore[arg-type]
    assert executor.metadata.engine == "BLENDER" and executor.metadata.action_timeout == 15.0
    assert executor.capabilities == frozenset({"CREATE"})


@pytest.mark.parametrize("details, expected", [
    ((("object", "CUBE"),), {"primitive": "CUBE", "quantity": 1}),
    ((("quantity", 3), ("color", "RED"), ("material", "METAL"), ("object", "SPHERE")),
     {"primitive": "SPHERE", "quantity": 3, "material": "RED_METAL"}),
    ((("material", "WOOD"), ("object", "PLANE")), {"primitive": "PLANE", "quantity": 1, "material": "WOOD"}),
])
def test_parameters_from_brain_details(details, expected):
    params, problem = parameters_from(Action("BLENDER", "CREATE", details))
    assert (params, problem) == (expected, None)


@pytest.mark.parametrize("details", [(("object", "CAMERA"),), (("object", "CUBE"), ("quantity", 50)), ()])
def test_invalid_requests_are_refused_before_sending(details):
    client = FakeClient(Delivery(DeliveryKind.UNRESOLVED))
    result = BlenderExecutor(client).execute(Action("BLENDER", "CREATE", details))  # type: ignore[arg-type]
    assert (result.outcome, result.partial) == (ActionOutcome.REFUSED, PartialChanges.NO)
    assert client.sent == []


def _result(row: str, **extra) -> Delivery:
    return Delivery(DeliveryKind.VALID, row=row, result=extra)


@pytest.mark.parametrize("delivery, outcome, partial, text", [
    (_result("A-1", applied=["KYRON Cube", "KYRON Cube.001"]), ActionOutcome.COMPLETED, PartialChanges.NO, "created 2 objects"),
    (_result("A-2", reason_code="expired"), ActionOutcome.REFUSED, PartialChanges.NO, "nothing was changed"),
    (_result("A-3"), ActionOutcome.FAILED, PartialChanges.NO, FAILED_NO),
    (_result("A-4", applied=["KYRON Cube"]), ActionOutcome.FAILED, PartialChanges.YES, "may remove them"),
    (_result("A-5"), ActionOutcome.FAILED, PartialChanges.UNKNOWN, "may remain"),
    (Delivery(DeliveryKind.INCONSISTENT), ActionOutcome.OUTCOME_UNKNOWN, PartialChanges.UNKNOWN, INCONSISTENT),
    (Delivery(DeliveryKind.WITHDRAWN), ActionOutcome.OUTCOME_UNKNOWN, PartialChanges.UNKNOWN, WITHDRAWN),
    (Delivery(DeliveryKind.CLAIM_OBSERVED), ActionOutcome.OUTCOME_UNKNOWN, PartialChanges.UNKNOWN, CLAIM_OBSERVED),
    (Delivery(DeliveryKind.UNRESOLVED), ActionOutcome.OUTCOME_UNKNOWN, PartialChanges.UNKNOWN, UNRESOLVED),
    (Delivery(DeliveryKind.NOT_PUBLISHED), ActionOutcome.REFUSED, PartialChanges.NO, "nothing was changed"),
    (Delivery(DeliveryKind.CLOSED), ActionOutcome.REFUSED, PartialChanges.NO, "shutting down"),
])
def test_evidence_maps_to_r9_outcomes(delivery, outcome, partial, text):
    result = BlenderExecutor(FakeClient(delivery)).execute(RED_CUBES)  # type: ignore[arg-type]
    assert (result.outcome, result.partial) == (outcome, partial)
    assert text.lower() in result.message.lower()
    assert result.is_allowed()


def test_withdrawal_is_never_reported_as_nothing_changed():  # interim rule OD-10
    result = BlenderExecutor(FakeClient(Delivery(DeliveryKind.WITHDRAWN))).execute(RED_CUBES)  # type: ignore[arg-type]
    assert result.outcome is ActionOutcome.OUTCOME_UNKNOWN and "nothing was changed" not in result.message


def test_shutdown_is_passed_to_the_client():
    client = FakeClient(Delivery(DeliveryKind.UNRESOLVED))
    BlenderExecutor(client).shutdown()  # type: ignore[arg-type]
    assert client.shutdowns == 1


# -- end to end through the real queue folders ------------------------------------------------


class Bridge(threading.Thread):
    def __init__(self, root: Path) -> None:
        super().__init__(daemon=True)
        self.root, self.bpy, self.done = root, FakeBpy(), threading.Event()

    def run(self) -> None:
        while not self.done.wait(0.02):
            bridge_server.process_one(self.root, self.bpy, FakeBmesh(self.bpy.failures))


def _mission(tmp_path: Path, action: Action, *, bridge: bool) -> tuple[object, Bridge | None]:
    root = tmp_path / "blender"
    client = BlenderQueueClient(root, wait=2.0, margin=1.0, grace=0.3, poll=0.02)
    registry = ExecutorRegistry()
    registry.add(BlenderExecutor(client))
    manager = MissionManager(registry, MissionStore(tmp_path / "missions.json"))
    runner = Bridge(root) if bridge else None
    if runner:
        runner.start()
    manager.start()
    try:
        mission_id = manager.submit(Plan(goal="g", steps=(Step(title="g", actions=(action,)),)))
        assert wait_for(lambda: any(m.id == mission_id for m in manager.view().history), timeout=15)
        return next(m for m in manager.view().history if m.id == mission_id), runner
    finally:
        manager.stop()
        if runner:
            runner.done.set()
            runner.join(5)


def test_end_to_end_create_two_red_cubes(tmp_path):
    mission, bridge = _mission(tmp_path, RED_CUBES, bridge=True)
    assert mission.status is MissionStatus.COMPLETED
    assert mission.actions[0].outcome == "completed" and len(mission.actions[0].applied) == 2
    assert len(list(bridge.bpy.data.objects)) == 2
    for folder in ("inbox", "processing", "outbox"):
        assert list((tmp_path / "blender" / folder).glob("*.json")) == []


def test_end_to_end_without_blender_is_outcome_unknown(tmp_path):
    mission, _ = _mission(tmp_path, RED_CUBES, bridge=False)
    assert mission.status is MissionStatus.FAILED
    assert (mission.actions[0].outcome, mission.actions[0].partial) == ("outcome_unknown", "unknown")
    assert len(list((tmp_path / "blender" / "withdrawn").glob("*.json"))) == 1
