"""M6 phase 4: the KYRON Bridge add-on (Bridge Server -> Adapter -> Executors) against a fake bpy.

Every result the add-on writes is cross-checked with KYRON's own r9 classifier
(``shared.contracts.blender.classify_result``): it must be VALID in the expected row.
"""

from __future__ import annotations

import ast
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from integrations.blender.addon.kyron_bridge import adapter, bridge_server
from integrations.blender.addon.kyron_bridge import contract as addon_contract
from shared.contracts import blender as kyron_contract
from tests.integrations.fake_blender import FakeBmesh, FakeBpy


@pytest.fixture(autouse=True)
def _fresh_bridge_session():
    bridge_server._owned.clear()  # each test is a fresh Blender session (r11 M-1)
    yield
    bridge_server._owned.clear()

ADDON = Path(adapter.__file__).resolve().parent
NOW = datetime(2026, 12, 11, 12, 0, tzinfo=timezone.utc)


def command(params=None, **override) -> kyron_contract.BlenderCommand:
    cmd = kyron_contract.new_command("CREATE", params or {"primitive": "CUBE", "quantity": 2, "material": "RED"},
                                     command_id="c" * 32, nonce="d" * 32, now=NOW)
    return cmd if not override else kyron_contract.BlenderCommand(**{**cmd.__dict__, **override})


def run(bpy: FakeBpy, cmd: kyron_contract.BlenderCommand, now: datetime = NOW):
    result = adapter.handle(json.loads(cmd.to_json()), bpy=bpy, bmesh=FakeBmesh(bpy.failures), now=now)
    return result, (kyron_contract.classify_result(cmd, result) if result is not None else None)


def test_create_two_red_cubes_is_row_a1_and_pushes_one_undo_step():
    bpy = FakeBpy()
    user = bpy.add_user_object()
    result, k = run(bpy, command())
    assert (k.kind, k.row) == (kyron_contract.ResultClass.VALID, "A-1")
    assert bpy.undo_pushes == ["KYRON: CREATE"]
    created = [o for o in bpy.data.objects if o is not user]
    assert len(created) == 2 and all(o.active_material.name == "KYRON RED" for o in created)
    assert [o.location for o in created] == [(0.0, 0.0, 0.0), (2.5, 0.0, 0.0)]
    assert result["applied"] == [o.name for o in created]


def test_existing_kyron_material_is_reused_not_duplicated():
    bpy = FakeBpy()
    run(bpy, command())
    result, k = run(bpy, command())
    assert k.row == "A-1" and len([m for m in bpy.data.materials if m.name.startswith("KYRON RED")]) == 1


@pytest.mark.parametrize("cmd, reason", [
    (command(contract_version="1"), "unsupported_version"),  # r11 test 6: the pre-marker protocol
    (command(operation="DELETE"), "unsupported_operation"),
    (command({"primitive": "CAMERA", "quantity": 1}), "invalid_parameters"),
    (command({"primitive": "CUBE", "quantity": 99}), "invalid_parameters"),
    (command(expires_at="not a time"), "invalid_parameters"),
])
def test_rejections_change_nothing(cmd, reason):
    bpy = FakeBpy()
    result, k = run(bpy, cmd)
    assert result["status"] == "rejected" and result["reason_code"] == reason
    assert list(bpy.data.objects) == [] and bpy.undo_pushes == []
    if cmd.contract_version == kyron_contract.CONTRACT_VERSION and cmd.operation == "CREATE":
        assert k.row == "A-2"


def test_expired_command_is_rejected():
    bpy = FakeBpy()
    result, k = run(bpy, command(), now=NOW + timedelta(seconds=16))
    assert (result["reason_code"], k.row) == ("expired", "A-2")
    assert list(bpy.data.objects) == []


def test_failed_undo_push_keeps_the_outcome_and_adds_the_notice():  # r11 test 7 (CR-2; AA: informational)
    bpy = FakeBpy()
    bpy.undo_fails = True
    result, k = run(bpy, command())
    assert k.row == "A-1" and len(bpy.data.objects) == 2
    assert result["message"] == "Created 2 objects. " + kyron_contract.UNDO_UNAVAILABLE
    assert "error_code" not in result


def test_failed_before_snapshot_is_precheck_failed_and_pushes_nothing():  # r11 PC-3
    bpy = FakeBpy()
    real = adapter.snapshot
    adapter.snapshot = lambda b: (_ for _ in ()).throw(RuntimeError("snapshot failed"))
    try:
        result, k = run(bpy, command())
    finally:
        adapter.snapshot = real
    assert (result["reason_code"], k.row) == ("precheck_failed", "A-2") and bpy.undo_pushes == []


def test_error_on_the_second_object_is_failed_yes():
    bpy = FakeBpy()
    bpy.failures.fail["meshes.new"] = 2
    result, k = run(bpy, command())
    assert (result["status"], result["partial"], result["error_code"], k.row) == ("failed", "yes", "operator_error", "A-4")
    assert len(result["applied"]) == 1


def test_error_on_the_first_call_leaves_nothing_failed_no():
    bpy = FakeBpy()
    bpy.failures.fail["meshes.new"] = 1
    result, k = run(bpy, command({"primitive": "CUBE", "quantity": 1}))
    assert (result["status"], result["partial"], k.row) == ("failed", "no", "A-3")
    assert result["message"] == "Blender reported an error. No scene changes from this action remain."


def test_unused_new_material_is_unclassified():
    bpy = FakeBpy()
    bpy.failures.fail["meshes.new"] = 1  # the material was created first, then the mesh failed
    result, k = run(bpy, command({"primitive": "CUBE", "quantity": 1, "material": "BLUE"}))
    assert (result["partial"], result["unknown_reason"], k.row) == ("unknown", "unclassified_changes", "A-5")


def test_failed_post_check_is_postcheck_failed():
    bpy = FakeBpy()
    calls = {"n": 0}
    real = adapter.snapshot

    def flaky(b):
        calls["n"] += 1
        if calls["n"] == 2:
            raise RuntimeError("post-check failed")
        return real(b)

    adapter_snapshot = adapter.snapshot
    adapter.snapshot = flaky
    try:
        result, k = run(bpy, command())
    finally:
        adapter.snapshot = adapter_snapshot
    assert (result["error_code"], result["unknown_reason"], k.row) == ("postcheck_error", "postcheck_failed", "A-5")


def test_own_code_error_before_any_change_writes_no_result(monkeypatch):
    bpy = FakeBpy()

    class Broken(adapter.Creator):
        def run(self, parameters):
            raise TypeError("bug before any Blender call")

    monkeypatch.setitem(adapter.EXECUTORS, "CREATE", Broken)
    result, _ = run(bpy, command())
    assert result is None  # r9 CC-12


# -- Bridge Server ----------------------------------------------------------------------------


def publish(root: Path, cmd: kyron_contract.BlenderCommand, name: str | None = None) -> Path:
    (root / "inbox").mkdir(parents=True, exist_ok=True)
    path = root / "inbox" / (name or f"{cmd.id}.json")
    path.write_text(cmd.to_json(), encoding="utf-8")
    return path


def test_bridge_claims_one_command_writes_one_result_and_cleans_up(tmp_path):
    bpy, cmd = FakeBpy(), command()
    publish(tmp_path, cmd)
    assert bridge_server.process_one(tmp_path, bpy, FakeBmesh(bpy.failures), now=NOW) == cmd.id
    result = json.loads((tmp_path / "outbox" / f"{cmd.id}.json").read_text(encoding="utf-8"))
    assert kyron_contract.classify_result(cmd, result).row == "A-1"
    assert [p.name for p in (tmp_path / "inbox").iterdir()] == [f"{cmd.id}.owner"]  # r11 M-5: never removed by the add-on
    assert (tmp_path / "inbox" / f"{cmd.id}.owner").read_bytes() == b"bridge"
    assert list((tmp_path / "processing").iterdir()) == []
    assert bridge_server.process_one(tmp_path, bpy, FakeBmesh(bpy.failures), now=NOW) is None


def test_bridge_ignores_temporary_and_foreign_names(tmp_path):
    bpy, cmd = FakeBpy(), command()
    publish(tmp_path, cmd, name=f"{cmd.id}.json.tmp")
    publish(tmp_path, cmd, name="notes.json")
    assert bridge_server.process_one(tmp_path, bpy, FakeBmesh(bpy.failures), now=NOW) is None
    assert sorted(p.name for p in (tmp_path / "inbox").iterdir()) == sorted([f"{cmd.id}.json.tmp", "notes.json"])


def test_unreadable_command_gets_no_result(tmp_path):
    bpy = FakeBpy()
    (tmp_path / "inbox").mkdir(parents=True)
    (tmp_path / "inbox" / ("e" * 32 + ".json")).write_text("{broken", encoding="utf-8")
    assert bridge_server.process_one(tmp_path, bpy, FakeBmesh(bpy.failures), now=NOW) == "e" * 32
    assert not (tmp_path / "outbox" / ("e" * 32 + ".json")).exists()
    assert (tmp_path / "processing" / ("e" * 32 + ".json")).exists()  # claimed, no result: KYRON sees D-4


def test_existing_result_is_never_overwritten(tmp_path):
    bpy, cmd = FakeBpy(), command()
    publish(tmp_path, cmd)
    (tmp_path / "outbox").mkdir(parents=True)
    (tmp_path / "outbox" / f"{cmd.id}.json").write_text("first", encoding="utf-8")
    bridge_server.process_one(tmp_path, bpy, FakeBmesh(bpy.failures), now=NOW)
    assert (tmp_path / "outbox" / f"{cmd.id}.json").read_text(encoding="utf-8") == "first"
    assert list(bpy.data.objects) == []


def test_tick_never_raises_and_returns_the_interval(monkeypatch):
    monkeypatch.setattr(bridge_server, "process_one", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x")))
    assert bridge_server.tick() == bridge_server.INTERVAL_SECONDS


# -- static checks -------------------------------------------------------------------------------


def _sources() -> dict[str, str]:
    return {p.name: p.read_text(encoding="utf-8") for p in ADDON.rglob("*.py")}


def test_no_eval_exec_or_destructive_calls():
    forbidden = ("eval(", "exec(", "objects.remove", "meshes.remove", "materials.remove", "wm.save", "quit_blender",
                 "render.render", "subprocess", "os.kill")
    for name, text in _sources().items():
        for word in forbidden:
            assert word not in text, (name, word)
    ops_calls = [line.strip() for text in _sources().values() for line in text.splitlines() if "bpy.ops." in line]
    assert all("bpy.ops.ed.undo_push" in line for line in ops_calls), ops_calls


def test_addon_imports_nothing_from_kyron():
    for name, text in _sources().items():
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.ImportFrom) and node.level == 0:
                assert node.module.split(".")[0] in {"__future__", "datetime", "pathlib", "typing"}, (name, node.module)
            if isinstance(node, ast.Import):
                assert all(a.name.split(".")[0] in {"json", "logging", "os", "re", "bpy", "bmesh"} for a in node.names), name


BL002_HINTS = {
    "adapter.py": {
        "snapshot": {"bpy": "Any", "return": "dict"},
        "push_undo": {"bpy": "Any", "return": "None"},
        "_undo_step": {"bpy": "Any", "return": "bool"},
        "handle": {"command": "dict", "bpy": "Any", "bmesh": "Any", "now": "datetime | None", "return": "dict | None"},
        "_after_changes": {"command": "dict", "params": "dict", "before": "dict", "creator": "Creator",
                           "error_code": "str | None", "bpy": "Any", "return": "dict"},
    },
    "bridge_server.py": {
        "process_one": {"root": "Path", "bpy": "Any", "bmesh": "Any", "now": "datetime | None", "return": "str | None"},
    },
    "executors/create.py": {
        "Creator.__init__": {"bpy": "Any", "bmesh": "Any", "return": "None"},
        "Creator._call": {"function": "Any", "args": "Any", "kwargs": "Any", "return": "Any"},
        "Creator._mesh": {"primitive": "str", "return": "Any"},
        "Creator._material": {"preset": "str", "return": "Any"},
    },
}


def test_bl002_functions_have_complete_type_hints():
    """BL-002 FR-4: the exact hints of FR-2 on these ten functions; nothing is required of any other function."""
    problems = []
    for file, expected in BL002_HINTS.items():
        functions = {}
        for node in ast.parse((ADDON / file).read_text(encoding="utf-8")).body:
            if isinstance(node, ast.FunctionDef):
                functions[node.name] = node
            elif isinstance(node, ast.ClassDef):
                functions.update({f"{node.name}.{m.name}": m for m in node.body if isinstance(m, ast.FunctionDef)})
        for name, hints in expected.items():
            if name not in functions:
                problems.append(f"{file}: {name} not found")
                continue
            args = functions[name].args
            parameters = [*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg]
            found = {p.arg: p.annotation for p in parameters if p is not None and p.arg != "self"}
            found["return"] = functions[name].returns
            found = {key: None if hint is None else ast.unparse(hint) for key, hint in found.items()}
            if found != hints:
                problems.append(f"{file}: {name} has {found}, expected {hints}")
    assert problems == []


def test_drift_addon_contract_equals_kyron_contract():
    tree = ast.parse((ADDON / "contract.py").read_text(encoding="utf-8"))
    values = {t.id: ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) for t in n.targets}
    for name in ("CONTRACT_VERSION", "UNDO_UNAVAILABLE", "OPERATIONS", "PRIMITIVES", "COLORS", "MATERIAL_KINDS", "MAX_QUANTITY",
                 "REASON_CODES", "ERROR_CODES", "UNKNOWN_REASONS"):
        assert values[name] == getattr(kyron_contract, name), name
    for params in ({"primitive": "CUBE", "quantity": 1, "material": "RED_METAL"}, {"primitive": "CONE", "quantity": 0}):
        assert (addon_contract.create_parameters_problem(params) is None) == (kyron_contract.create_parameters_problem(params) is None)
