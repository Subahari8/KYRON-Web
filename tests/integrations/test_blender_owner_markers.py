"""M6 r11 migration: owner markers (ADR-005 r11 CR-1, M-1 to M-8) and undo placement (CR-2, CL-1).

Test numbers refer to the correction package (revision 2) §3 tests 1 to 15 and the final review's
tests 16 to 19 (FR-03), required by the Architecture Authority's disposition of 2026-12-11.
Tests 3, 6, 7 and 16 are in ``test_blender_queue_client.py`` / ``test_blender_addon.py``;
test 8 is the Project Owner's live check in Blender 5.1.2; test 9 is the full suite.
"""

from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from eren.engines.blender import BlenderExecutor
from eren.execution.history import MissionStore
from eren.execution.mission_manager import MissionManager
from eren.execution.models import MissionStatus
from eren.execution.registry import ActionOutcome, ExecutorRegistry, PartialChanges
from eren.planning.plan import Action, Plan, Step
from integrations.blender.addon.kyron_bridge import adapter, bridge_server
from integrations.blender.queue_client import BlenderQueueClient, DeliveryKind, FileOps
from shared.contracts import blender as kyron_contract
from tests.eren.execution.support import GateExecutor, manager_with, plan, wait_for
from tests.integrations.fake_blender import FakeBmesh, FakeBpy
from tests.integrations.test_blender_queue_client import PARAMS, bridge_answer, bridge_marker, make, the_command

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _fresh_bridge_session():
    bridge_server._owned.clear()
    yield
    bridge_server._owned.clear()


def publish(root: Path, *, expires: datetime | None = None, command_id: str = "c" * 32) -> kyron_contract.BlenderCommand:
    cmd = kyron_contract.new_command("CREATE", {"primitive": "CUBE", "quantity": 1}, command_id=command_id,
                                     nonce="d" * 32, now=(expires or NOW + timedelta(seconds=15)) - timedelta(seconds=15))
    (root / "inbox").mkdir(parents=True, exist_ok=True)
    (root / "inbox" / f"{cmd.id}.json").write_text(cmd.to_json(), encoding="utf-8")
    return cmd


def add_on(root: Path, bpy: FakeBpy | None = None, now: datetime = NOW) -> str | None:
    bpy = bpy or FakeBpy()
    return bridge_server.process_one(root, bpy, FakeBmesh(bpy.failures), now=now)


# -- test 1: marker arbitration ----------------------------------------------------------------


def test_01_claim_and_withdrawal_race_has_exactly_one_owner_every_round(tmp_path: Path) -> None:
    """KYRON's withdrawal and the add-on's claim race on real files; exactly one owns each command."""
    rounds = 300
    for n in range(rounds):
        root = tmp_path / f"r{n}"
        client = BlenderQueueClient(root)
        cmd = publish(root, command_id=f"{n:032x}")
        results: dict[str, str] = {}
        start = threading.Barrier(2)

        def kyron() -> None:
            start.wait()
            results["kyron"] = client._create_marker(cmd.id)

        def blender() -> None:
            start.wait()
            results["bridge"] = "created" if bridge_server._create_marker(root / "inbox" / f"{cmd.id}.owner") else "x"

        threads = [threading.Thread(target=kyron), threading.Thread(target=blender)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(5)
        assert [results["kyron"], results["bridge"]].count("created") == 1, (n, results)
    # The two-process, 2,000-round race on this PC is recorded separately as implementation evidence.


# -- test 2: D-2 with a failing housekeeping move ----------------------------------------------


def test_02_withdrawal_stays_refused_when_the_move_to_withdrawn_fails(tmp_path: Path) -> None:
    client, _, files = make(tmp_path)

    def move_fails(source: Path, target: Path) -> None:
        if target.parent.name == "withdrawn":
            raise PermissionError("locked")
        FileOps.replace(files, source, target)

    files.replace_hook = move_fails
    delivery = client.submit("CREATE", PARAMS)
    assert delivery.kind is DeliveryKind.WITHDRAWN  # B-5: the evidence is KYRON's marker plus the command's presence
    cmd = the_command(client)  # still in the inbox ...
    assert add_on(client.root) is None  # ... but the add-on can never claim it (rule 0a)
    assert (client.root / "inbox" / f"{cmd['id']}.json").exists()


# -- test 4 / test 13: a marker owned by the add-on --------------------------------------------


def test_04_13_after_the_add_on_claims_the_marker_remains_and_kyron_sees_a_claim(tmp_path: Path) -> None:
    client, clock, _ = make(tmp_path)
    clock.hooks.append((1.0, bridge_answer(client, claim=False)))  # marker, claim, no result
    delivery = client.submit("CREATE", PARAMS)
    assert delivery.kind is DeliveryKind.CLAIM_OBSERVED  # D-4 -> OUTCOME_UNKNOWN
    [marker] = (client.root / "inbox").glob("*.owner")
    assert marker.read_bytes() == b"bridge"  # M-5: not removed after the claim, so KYRON could not own it too


def test_04_marker_exists_without_a_claim_is_claim_observed(tmp_path: Path) -> None:
    client, clock, _ = make(tmp_path)
    clock.hooks.append((1.0, lambda: bridge_marker(client, the_command(client)["id"])))  # crashed before rename
    assert client.submit("CREATE", PARAMS).kind is DeliveryKind.CLAIM_OBSERVED


# -- test 5 / test 10: the add-on never processes what it does not own -------------------------


@pytest.mark.parametrize("content", [b"kyron", b"", b"bri", b"\xff\xfe garbage", b"bridge"])
def test_05_10_add_on_never_processes_a_marker_it_did_not_create_in_this_session(tmp_path: Path, content: bytes) -> None:
    """KYRON's marker, an empty or partly written one, or one from an earlier session: never processed."""
    bpy = FakeBpy()
    cmd = publish(tmp_path)
    marker = tmp_path / "inbox" / f"{cmd.id}.owner"
    marker.write_bytes(content)
    assert add_on(tmp_path, bpy) is None
    assert (tmp_path / "inbox" / f"{cmd.id}.json").exists() and not (tmp_path / "outbox" / f"{cmd.id}.json").exists()
    assert marker.read_bytes() == content and list(bpy.data.objects) == []  # never read, changed or removed


def test_10_kyron_treats_any_existing_marker_as_not_its_own(tmp_path: Path) -> None:
    """A crash right after creation leaves an empty marker; KYRON never takes it as ownership (M-1, M-2)."""
    client, clock, _ = make(tmp_path)
    clock.hooks.append((1.0, lambda: (client.root / "inbox" / f"{the_command(client)['id']}.owner").write_bytes(b"")))
    assert client.submit("CREATE", PARAMS).kind is DeliveryKind.CLAIM_OBSERVED  # D-4 -> OUTCOME_UNKNOWN


def test_10_identity_write_failure_still_establishes_ownership(tmp_path: Path, monkeypatch) -> None:
    """M-2: the creator owns the command even if writing its identity fails."""
    client, _, _ = make(tmp_path)
    real_write = __import__("os").write
    monkeypatch.setattr("integrations.blender.queue_client.os.write",
                        lambda fd, data: (_ for _ in ()).throw(OSError("disk full")))
    delivery = client.submit("CREATE", PARAMS)
    monkeypatch.setattr("integrations.blender.queue_client.os.write", real_write)
    assert delivery.kind is DeliveryKind.WITHDRAWN
    assert [m.read_bytes() for m in (client.root / "inbox").glob("*.owner")] == [b""]


# -- test 11: M-3, created but the command is gone ---------------------------------------------


def test_11_created_marker_but_command_gone_is_never_refused(tmp_path: Path) -> None:
    client, clock, _ = make(tmp_path)
    clock.hooks.append((1.0, lambda: (client.root / "inbox" / f"{the_command(client)['id']}.json").unlink()))
    delivery = client.submit("CREATE", PARAMS)
    assert delivery.kind is DeliveryKind.UNRESOLVED  # D-5 -> OUTCOME_UNKNOWN, never WITHDRAWN


def test_11_created_marker_command_in_processing_is_claim_observed(tmp_path: Path) -> None:
    """Something outside the contract removed the add-on's marker after its claim: still never REFUSED."""
    client, clock, _ = make(tmp_path)

    def claim_then_lose_marker() -> None:
        bridge_answer(client, claim=False)()
        next((client.root / "inbox").glob("*.owner")).unlink()

    clock.hooks.append((1.0, claim_then_lose_marker))
    assert client.submit("CREATE", PARAMS).kind is DeliveryKind.CLAIM_OBSERVED


# -- test 12: M-4, ambiguous creation ----------------------------------------------------------


def test_12_ambiguous_creation_then_existing_marker_is_outcome_unknown(tmp_path: Path) -> None:
    client, clock, files = make(tmp_path)

    def created_but_reported_failure(path: Path) -> None:
        files.create_hook = None
        path.write_bytes(b"")  # the file appeared, but the call reports an error
        raise PermissionError("ambiguous")

    files.create_hook = created_but_reported_failure
    assert client.submit("CREATE", PARAMS).kind is DeliveryKind.CLAIM_OBSERVED  # never assumed to be its own


def test_12_add_on_does_not_claim_after_an_ambiguous_creation(tmp_path: Path, monkeypatch) -> None:
    cmd = publish(tmp_path)
    marker = tmp_path / "inbox" / f"{cmd.id}.owner"
    real_open = bridge_server.os.open

    def ambiguous(path, flags, *args):
        Path(path).write_bytes(b"")
        raise PermissionError("ambiguous")

    monkeypatch.setattr(bridge_server.os, "open", ambiguous)
    assert add_on(tmp_path) is None
    monkeypatch.setattr(bridge_server.os, "open", real_open)
    assert add_on(tmp_path) is None  # the marker now exists and is not its own
    assert marker.exists() and (tmp_path / "inbox" / f"{cmd.id}.json").exists()


# -- test 14: stale markers and safe cleanup (M-6, M-7) ----------------------------------------


def _stale_setup(client: BlenderQueueClient) -> dict[str, Path]:
    inbox = client.root / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    paths = {}
    # a: KYRON-owned (this process), command already moved: stale
    paths["a_marker"] = inbox / ("a" * 32 + ".owner")
    client._create_marker("a" * 32)
    # b: add-on marker, command claimed and finished: stale
    paths["b_marker"] = inbox / ("b" * 32 + ".owner")
    paths["b_marker"].write_bytes(b"bridge")
    # c: not owned, command still in the inbox, not expired: never stale
    publish(client.root, command_id="c" * 32, expires=datetime.now(timezone.utc) + timedelta(hours=1))
    paths["c_marker"] = inbox / ("c" * 32 + ".owner")
    paths["c_marker"].write_bytes(b"bridge")
    # e: not owned, leftover command expired: moved, then the marker removed
    publish(client.root, command_id="e" * 32, expires=datetime.now(timezone.utc) - timedelta(minutes=5))
    paths["e_marker"] = inbox / ("e" * 32 + ".owner")
    paths["e_marker"].write_bytes(b"")
    # f: KYRON-owned, its earlier move failed: the move is retried first, then the marker removed
    publish(client.root, command_id="f" * 32, expires=datetime.now(timezone.utc) + timedelta(hours=1))
    client._create_marker("f" * 32)
    paths["f_marker"] = inbox / ("f" * 32 + ".owner")
    return paths


def test_14_cleanup_removes_only_stale_markers_command_file_first(tmp_path: Path) -> None:
    client = BlenderQueueClient(tmp_path / "blender", wait=0.2, margin=0.1, grace=0.05, poll=0.01)
    p = _stale_setup(client)
    order: list[str] = []
    real_remove, real_replace = client._files.remove, client._files.replace
    client._files.remove = lambda path: (order.append(f"remove {path.name}"), real_remove(path))[1]  # type: ignore
    client._files.replace = lambda s, t: (order.append(f"move {s.name}"), real_replace(s, t))[1]  # type: ignore
    client._remove_stale_markers()
    assert not p["a_marker"].exists() and not p["b_marker"].exists()
    assert p["c_marker"].exists() and (client.root / "inbox" / ("c" * 32 + ".json")).exists()  # never stale
    assert not p["e_marker"].exists() and (client.root / "withdrawn" / ("e" * 32 + ".json")).exists()
    assert not p["f_marker"].exists() and (client.root / "withdrawn" / ("f" * 32 + ".json")).exists()
    for cid in ("e" * 32, "f" * 32):
        assert order.index(f"move {cid}.json") < order.index(f"remove {cid}.owner")  # command file first


def test_14_failed_move_keeps_the_marker_and_is_retried(tmp_path: Path) -> None:
    client = BlenderQueueClient(tmp_path / "blender")
    publish(client.root, command_id="f" * 32)
    client._create_marker("f" * 32)
    real = client._files.replace
    client._files.replace = lambda s, t: (_ for _ in ()).throw(PermissionError("locked"))  # type: ignore
    client._remove_stale_markers()
    assert (client.root / "inbox" / ("f" * 32 + ".owner")).exists()  # M-7: stays while the command is in the inbox
    client._files.replace = real  # type: ignore
    client._remove_stale_markers()
    assert not (client.root / "inbox" / ("f" * 32 + ".owner")).exists()


def test_14_a_live_command_is_never_cleaned(tmp_path: Path) -> None:
    client, clock, _ = make(tmp_path)
    seen: list[bool] = []

    def other_submit_pass() -> None:  # a cleanup pass while this command is awaited
        client._remove_stale_markers()
        seen.append(next((client.root / "inbox").glob("*.owner")).exists())

    clock.hooks.append((1.0, bridge_answer(client, claim=False)))
    clock.hooks.append((2.0, other_submit_pass))
    client.submit("CREATE", PARAMS)
    assert seen == [True]


def test_14_cleanup_never_changes_a_recorded_outcome(tmp_path: Path) -> None:
    client, clock, _ = make(tmp_path)
    first = client.submit("CREATE", PARAMS)  # no add-on: KYRON withdraws
    clock.hooks.append((clock.t + 1.0, bridge_answer(client)))
    second = client.submit("CREATE", PARAMS)  # this submit's pass removes the first command's stale marker
    assert first.kind is DeliveryKind.WITHDRAWN and second.kind is DeliveryKind.VALID
    assert len(list((client.root / "inbox").glob("*.owner"))) == 1  # only the second command's marker remains


# -- test 15: restart --------------------------------------------------------------------------


def test_15_a_marker_from_an_earlier_kyron_process_is_not_ownership(tmp_path: Path) -> None:
    earlier = BlenderQueueClient(tmp_path / "blender")
    cmd = publish(earlier.root, expires=datetime.now(timezone.utc) + timedelta(hours=1))
    assert earlier._create_marker(cmd.id) == "created"
    restarted = BlenderQueueClient(tmp_path / "blender")  # a new process: nothing owned
    assert restarted._create_marker(cmd.id) == "exists"  # contents "kyron" are not evidence (M-1, M-2)
    restarted._remove_stale_markers()
    assert (restarted.root / "inbox" / f"{cmd.id}.json").exists()  # not moved before expires_at (M-7)
    assert add_on(restarted.root) is None  # and still never claimable by the add-on


# -- test 17: undo on failure after a change (CL-1) --------------------------------------------


def _run(bpy: FakeBpy, quantity: int) -> dict:
    cmd = kyron_contract.new_command("CREATE", {"primitive": "CUBE", "quantity": quantity, "material": "RED"},
                                     command_id="c" * 32, nonce="d" * 32, now=NOW)
    return adapter.handle(json.loads(cmd.to_json()), bpy=bpy, bmesh=FakeBmesh(bpy.failures), now=NOW)


def test_07_17_undo_is_pushed_after_the_changes_and_before_the_post_check(monkeypatch) -> None:
    bpy = FakeBpy()
    events: list[str] = []
    real_snapshot = adapter.snapshot
    monkeypatch.setattr(adapter, "snapshot", lambda b: (events.append(f"snapshot {len(b.data.objects)}"),
                                                        real_snapshot(b))[1])
    real_push = adapter.push_undo
    monkeypatch.setattr(adapter, "push_undo", lambda b: (events.append(f"undo {len(b.data.objects)}"), real_push(b))[1])
    assert _run(bpy, 2)["status"] == "completed"
    assert events == ["snapshot 0", "undo 2", "snapshot 2"]  # after the last change, before the post-check


def test_17_undo_is_pushed_when_the_executor_fails_after_a_change(monkeypatch) -> None:
    bpy = FakeBpy()
    bpy.failures.fail["meshes.new"] = 2  # the first cube is created, the second fails
    result = _run(bpy, 2)
    assert (result["status"], result["partial"]) == ("failed", "yes") and bpy.undo_pushes == ["KYRON: CREATE"]
    assert kyron_contract.UNDO_UNAVAILABLE not in result["message"]


def test_17_failed_undo_push_after_a_partial_change_keeps_failed_yes(monkeypatch) -> None:
    bpy = FakeBpy()
    bpy.failures.fail["meshes.new"] = 2
    bpy.undo_fails = True
    result = _run(bpy, 2)
    assert (result["status"], result["partial"], result["error_code"]) == ("failed", "yes", "operator_error")
    assert result["message"].endswith(kyron_contract.UNDO_UNAVAILABLE)


def test_17_no_scene_changing_call_pushes_no_undo_step(monkeypatch) -> None:
    bpy = FakeBpy()

    class Broken(adapter.Creator):
        def run(self, parameters):
            raise TypeError("bug before any Blender call")

    monkeypatch.setitem(adapter.EXECUTORS, "CREATE", Broken)
    assert _run(bpy, 1) is None and bpy.undo_pushes == []


# -- test 18: marker creation completing after the cutoff (T-3) --------------------------------


def test_18_marker_created_after_the_cutoff_is_not_evidence_and_keeps_the_command_unclaimable(tmp_path: Path) -> None:
    client, clock, files = make(tmp_path)

    def slow_create(path: Path) -> None:
        clock.t += 5.0  # the call blocks past the 17 s cutoff, then succeeds

    files.create_hook = slow_create
    delivery = client.submit("CREATE", PARAMS)
    assert delivery.kind is DeliveryKind.UNRESOLVED and delivery.detail == "cutoff"  # -> OUTCOME_UNKNOWN
    cmd = the_command(client)
    assert add_on(client.root) is None  # KYRON owns the marker: never claimable
    files.create_hook = None
    client._remove_stale_markers()  # KYRON owns it, so its next pass may move the command (M-7)
    assert (client.root / "withdrawn" / f"{cmd['id']}.json").exists()


# -- test 19: start-up order -------------------------------------------------------------------


def test_19_marker_cleanup_runs_only_after_the_earlier_runs_actions_are_recorded(tmp_path: Path) -> None:
    gate = GateExecutor("A")
    gate.release.clear()
    crashed = manager_with(tmp_path, gate)
    crashed.start()
    earlier = crashed.submit(plan("A", goal="EARLIER RUN"))
    assert gate.entered.wait(5)
    try:
        root = tmp_path / "blender"
        leftover = publish(root, command_id="e" * 32, expires=datetime.now(timezone.utc) - timedelta(minutes=1))
        (root / "inbox" / f"{leftover.id}.owner").write_bytes(b"kyron")  # left by the crashed KYRON process

        class Recording(BlenderQueueClient):
            observed: list[bool] = []

            def _remove_stale_markers(self) -> None:
                stored = MissionStore(tmp_path / "missions.json").load()
                self.observed.append(all(m.id != earlier for m in stored.unfinished) and any(
                    m.id == earlier and m.interrupted for m in stored.history))
                super()._remove_stale_markers()

        client = Recording(root, wait=0.3, margin=0.2, grace=0.05, poll=0.02)
        registry = ExecutorRegistry()
        registry.add(BlenderExecutor(client))
        restarted = MissionManager(registry, MissionStore(tmp_path / "missions.json"))
        assert (root / "inbox" / f"{leftover.id}.owner").exists()  # construction does no queue I/O
        restarted.start()
        try:
            action = Action("BLENDER", "CREATE", (("quantity", 1), ("object", "CUBE")))
            mission = restarted.submit(Plan(goal="g", steps=(Step(title="g", actions=(action,)),)))
            assert wait_for(lambda: any(m.id == mission for m in restarted.view().history), timeout=10)
        finally:
            restarted.stop()
        assert Recording.observed and all(Recording.observed)  # the earlier run was recorded before any cleanup
        assert not (root / "inbox" / f"{leftover.id}.owner").exists()
        assert (root / "withdrawn" / f"{leftover.id}.json").exists()
        history = {m.id: m for m in MissionStore(tmp_path / "missions.json").load().history}
        assert history[earlier].status is MissionStatus.FAILED and history[earlier].interrupted
        assert history[earlier].actions[0].outcome == ActionOutcome.OUTCOME_UNKNOWN.value
    finally:
        gate.release.set()


def test_refused_outcome_from_a_real_withdrawal_is_partial_no(tmp_path: Path) -> None:
    client = BlenderQueueClient(tmp_path / "blender", wait=0.2, margin=0.1, grace=0.05, poll=0.01)
    result = BlenderExecutor(client).execute(Action("BLENDER", "CREATE", (("quantity", 1), ("object", "CUBE"))))
    assert (result.outcome, result.partial) == (ActionOutcome.REFUSED, PartialChanges.NO)
