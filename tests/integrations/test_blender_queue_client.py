"""M6 phase 3: the Blender Queue Client (ADR-005 r9 §4.5 publication, T-1 to T-5, D-1 to D-6, B-3/B-12; r11 CR-1).

A fake clock advances only through ``sleep``; a simulated bridge acts on the queue
folders at given times. No Blender and no real waiting are involved.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from integrations.blender.queue_client import BlenderQueueClient, Delivery, DeliveryKind, FileOps, default_queue_root
from shared.contracts.blender import CONTRACT_VERSION

PARAMS = {"primitive": "CUBE", "quantity": 1, "material": "RED"}


class Clock:
    def __init__(self) -> None:
        self.t = 0.0
        self.hooks: list[tuple[float, Callable[[], None]]] = []

    def __call__(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.t += max(seconds, 0.001)
        due = [h for h in self.hooks if h[0] <= self.t]
        self.hooks = [h for h in self.hooks if h[0] > self.t]
        for _, hook in due:
            hook()


class Files(FileOps):
    def __init__(self, clock: Clock) -> None:
        self.clock = clock
        self.fail_write = False
        self.replace_hook: Callable[[Path, Path], None] | None = None
        self.create_hook: Callable[[Path], None] | None = None
        self.read_block = 0.0
        self.calls: list[tuple[float, str]] = []

    def write_new(self, path: Path, text: str) -> None:
        self.calls.append((self.clock.t, "write"))
        if self.fail_write:
            raise PermissionError("denied")
        super().write_new(path, text)

    def create_exclusive(self, path: Path, identity: str) -> None:
        self.calls.append((self.clock.t, "create"))
        if self.create_hook is not None:
            self.create_hook(path)
        super().create_exclusive(path, identity)

    def replace(self, source: Path, target: Path) -> None:
        self.calls.append((self.clock.t, f"replace {source.parent.name}->{target.parent.name}"))
        if self.replace_hook is not None:
            self.replace_hook(source, target)
            return
        super().replace(source, target)

    def read_text(self, path: Path) -> str:
        self.calls.append((self.clock.t, "read"))
        if self.read_block and path.exists():
            self.clock.t += self.read_block  # a blocked call: time passes inside it
        return super().read_text(path)


def make(tmp_path: Path) -> tuple[BlenderQueueClient, Clock, Files]:
    clock = Clock()
    files = Files(clock)
    client = BlenderQueueClient(tmp_path / "blender", clock=clock, sleep=clock.sleep, files=files)
    return client, clock, files


def the_command(client: BlenderQueueClient, folder: str = "inbox") -> dict:
    [name] = [n for n in (client.root / folder).iterdir() if n.suffix == ".json"]
    return json.loads(name.read_text(encoding="utf-8"))


def bridge_marker(client: BlenderQueueClient, command_id: str, content: bytes = b"bridge") -> bool:
    """The add-on's exclusive owner-marker creation (r11 CR-1); ``False`` if the marker exists."""
    try:
        with open(client.root / "inbox" / f"{command_id}.owner", "xb") as handle:
            handle.write(content)
    except FileExistsError:
        return False
    return True


def bridge_answer(client: BlenderQueueClient, *, claim: bool = True, **override: object) -> Callable[[], None]:
    """Simulated Bridge Server: own the command (marker), claim it, write one result, remove the processing file."""

    def act() -> None:
        cmd = the_command(client)
        if not bridge_marker(client, cmd["id"]):
            return  # KYRON owns it: never claimed
        processing = client.root / "processing" / f"{cmd['id']}.json"
        (client.root / "inbox" / f"{cmd['id']}.json").replace(processing)
        if not claim:
            return
        obj = {"identity": 7, "name": "KYRON Cube", "primitive": "CUBE", "mesh": 8, "material": "RED",
               "material_identity": 9}
        result = {"contract_version": CONTRACT_VERSION, "id": cmd["id"], "nonce": cmd["nonce"], "operation": "CREATE",
                  "status": "completed", "phase": "after_changes", "partial": "no", "message": "done",
                  "applied": ["KYRON Cube"],
                  "postconditions": {"performed": True, "scene_changing_calls": 4, "new_objects": [obj],
                                     "modified_objects": [], "new_data": [{"identity": 8, "kind": "mesh", "name": "m"}]}}
        result.update(override)
        (client.root / "outbox" / f"{cmd['id']}.json").write_text(json.dumps(result), encoding="utf-8")
        processing.unlink()

    return act


def test_default_root_is_under_local_app_data(isolated_local_app_data: Path) -> None:
    assert default_queue_root() == isolated_local_app_data / "KYRON" / "blender"


def test_margin_above_two_seconds_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        BlenderQueueClient(tmp_path, margin=2.5)


def test_valid_result_is_delivered_and_consumed(tmp_path: Path) -> None:
    client, clock, _ = make(tmp_path)
    clock.hooks.append((1.0, bridge_answer(client)))
    delivery = client.submit("CREATE", PARAMS)
    assert (delivery.kind, delivery.row) == (DeliveryKind.VALID, "A-1")
    assert list((client.root / "outbox").iterdir()) == []
    assert clock.t < 2.0


def test_command_file_content(tmp_path: Path) -> None:
    client, clock, _ = make(tmp_path)
    seen: list[dict] = []
    clock.hooks.append((0.5, lambda: seen.append(the_command(client))))
    client.submit("CREATE", PARAMS)
    cmd = seen[0]
    assert cmd["operation"] == "CREATE" and cmd["parameters"] == PARAMS and cmd["contract_version"] == "2"
    assert len(cmd["id"]) == 32 and len(cmd["nonce"]) == 32 and cmd["expires_at"].endswith("+00:00")


def test_write_failure_before_publication_is_not_published(tmp_path: Path) -> None:
    client, _, files = make(tmp_path)
    files.fail_write = True
    assert client.submit("CREATE", PARAMS).kind is DeliveryKind.NOT_PUBLISHED  # B-3
    assert list((client.root / "inbox").iterdir()) == []


def test_ambiguous_publication_continues_as_published(tmp_path: Path) -> None:
    client, clock, files = make(tmp_path)

    def rename_then_fail(source: Path, target: Path) -> None:
        FileOps.replace(files, source, target)
        files.replace_hook = None
        raise PermissionError("reported failure after the rename")

    files.replace_hook = rename_then_fail
    clock.hooks.append((1.0, bridge_answer(client)))
    assert client.submit("CREATE", PARAMS).kind is DeliveryKind.VALID  # B-12: decided like any published command


def test_non_matching_result_is_ignored_then_withdrawn(tmp_path: Path) -> None:
    client, clock, _ = make(tmp_path)

    def foreign() -> None:
        cmd = the_command(client)
        bad = {"id": cmd["id"], "nonce": "other"}
        (client.root / "outbox" / f"{cmd['id']}.json").write_text(json.dumps(bad), encoding="utf-8")

    clock.hooks.append((1.0, foreign))
    delivery = client.submit("CREATE", PARAMS)
    assert delivery.kind is DeliveryKind.WITHDRAWN  # D-2 with M-3 (r11): KYRON's marker, command still in the inbox
    assert len(list((client.root / "withdrawn").iterdir())) == 1
    assert (client.root / "inbox" / f"{the_command(client, 'withdrawn')['id']}.owner").read_text() == "kyron"
    assert 15.0 <= clock.t < 17.0


def test_inconsistent_result_ends_the_wait(tmp_path: Path) -> None:
    client, clock, _ = make(tmp_path)
    clock.hooks.append((1.0, bridge_answer(client, partial="yes")))  # completed/yes: X-2
    delivery = client.submit("CREATE", PARAMS)
    assert delivery.kind is DeliveryKind.INCONSISTENT
    assert clock.t < 2.0


def test_claim_without_result_is_claim_observed(tmp_path: Path) -> None:
    client, clock, _ = make(tmp_path)
    clock.hooks.append((1.0, bridge_answer(client, claim=False)))
    assert client.submit("CREATE", PARAMS).kind is DeliveryKind.CLAIM_OBSERVED  # D-4


def test_command_in_no_folder_is_unresolved(tmp_path: Path) -> None:
    client, clock, _ = make(tmp_path)
    clock.hooks.append((1.0, lambda: (client.root / "inbox" / f"{the_command(client)['id']}.json").unlink()))
    assert client.submit("CREATE", PARAMS).kind is DeliveryKind.UNRESOLVED  # D-5 -> D-6


def test_locked_marker_creation_succeeds_within_grace(tmp_path: Path) -> None:  # r11 test 3 (D-3)
    client, clock, files = make(tmp_path)
    attempts: list[float] = []

    def locked_twice(path: Path) -> None:
        attempts.append(clock.t)
        if len(attempts) < 3:
            raise PermissionError("locked")

    files.create_hook = locked_twice
    assert client.submit("CREATE", PARAMS).kind is DeliveryKind.WITHDRAWN
    assert attempts[-1] - attempts[0] <= 1.0


def test_marker_creation_locked_beyond_grace_is_unresolved(tmp_path: Path) -> None:  # r11 test 3 (D-3 -> D-6)
    client, clock, files = make(tmp_path)

    def always_locked(path: Path) -> None:
        raise PermissionError("locked")

    files.create_hook = always_locked
    assert client.submit("CREATE", PARAMS).kind is DeliveryKind.UNRESOLVED
    assert clock.t <= 15.0 + 1.0 + 0.1  # the 1 s grace, within the 2 s margin


def test_result_read_by_a_call_that_ends_after_the_cutoff_is_not_evidence(tmp_path: Path) -> None:
    client, clock, files = make(tmp_path)
    clock.hooks.append((14.95, bridge_answer(client)))
    files.read_block = 5.0  # the read of the result blocks past the 17 s cutoff
    delivery = client.submit("CREATE", PARAMS)
    assert delivery.kind is DeliveryKind.UNRESOLVED  # T-3: never more certain
    assert delivery.detail == "cutoff"


def test_no_file_operation_is_admitted_after_the_cutoff(tmp_path: Path) -> None:
    client, clock, files = make(tmp_path)

    def always_locked(path: Path) -> None:
        raise PermissionError("locked")

    files.create_hook = always_locked
    client.submit("CREATE", PARAMS)
    assert all(t < 17.0 for t, _ in files.calls)


def test_late_results_are_removed_at_the_next_submit(tmp_path: Path) -> None:
    client, clock, _ = make(tmp_path)
    (client.root / "outbox").mkdir(parents=True)
    (client.root / "outbox" / ("f" * 32 + ".json")).write_text("{}", encoding="utf-8")
    clock.hooks.append((1.0, bridge_answer(client)))
    client.submit("CREATE", PARAMS)
    assert list((client.root / "outbox").iterdir()) == []


def test_shutdown_withdraws_pending_commands_and_refuses_new_ones(tmp_path: Path) -> None:  # r11 test 16
    client, clock, files = make(tmp_path)

    def locked(path: Path) -> None:
        raise PermissionError("locked")

    files.create_hook = locked
    assert client.submit("CREATE", PARAMS).kind is DeliveryKind.UNRESOLVED  # no marker; still in the inbox
    files.create_hook = None
    client.shutdown()  # D-2 with M-3: creates KYRON's marker, sees the command, moves it
    assert list((client.root / "inbox").glob("*.json")) == []
    assert len(list((client.root / "withdrawn").iterdir())) == 1
    assert len(list((client.root / "inbox").glob("*.owner"))) == 1  # removed only when stale (M-5 to M-7)
    assert client.submit("CREATE", PARAMS) == Delivery(DeliveryKind.CLOSED, detail="shut down")  # B-4
    client.shutdown()  # idempotent, never raises
