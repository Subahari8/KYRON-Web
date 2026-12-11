"""M6 phase 1: the Blender command/result contract and its two-stage classification (ADR-005 r9)."""

from __future__ import annotations

import itertools
import json
from datetime import datetime, timezone

import pytest

from shared.contracts import blender as c

CMD = c.new_command("CREATE", {"primitive": "CUBE", "quantity": 2, "material": "RED"},
                    command_id="a" * 32, nonce="n" * 32, now=datetime(2026, 12, 11, tzinfo=timezone.utc))


def obj(i: int, *, primitive: str = "CUBE", material: str | None = "RED") -> dict:
    return {"identity": 100 + i, "name": f"KYRON Cube.{i}", "primitive": primitive, "mesh": 200 + i,
            "material": material, "material_identity": 300 if material else None}


def post(objects=(), *, performed=True, calls=4, modified=(), data=None) -> dict:
    objects = list(objects)
    if data is None:
        data = [{"identity": o["mesh"], "kind": "mesh", "name": "m"} for o in objects]
    return {"performed": performed, "scene_changing_calls": calls, "new_objects": objects,
            "modified_objects": list(modified), "new_data": data}


def result(status: str, phase: str, partial: str, postconditions: dict, **extra) -> dict:
    base = {"contract_version": c.CONTRACT_VERSION, "id": CMD.id, "nonce": CMD.nonce, "operation": "CREATE", "status": status,
            "phase": phase, "partial": partial, "message": "m", "postconditions": postconditions}
    base.update(extra)
    return base


def completed() -> dict:
    objs = [obj(0), obj(1)]
    return result("completed", "after_changes", "no", post(objs), applied=[o["name"] for o in objs])


def test_command_json_round_trip_and_expiry():
    data = json.loads(CMD.to_json())
    assert data["contract_version"] == "2" and data["id"] == "a" * 32 and data["operation"] == "CREATE"
    assert data["expires_at"] == "2026-12-11T00:00:15+00:00"
    assert data["parameters"] == {"primitive": "CUBE", "quantity": 2, "material": "RED"}


@pytest.mark.parametrize("params, ok", [
    ({"primitive": "CUBE", "quantity": 1}, True),
    ({"primitive": "PLANE", "quantity": 20, "material": "RED_METAL"}, True),
    ({"primitive": "CUBE", "quantity": 1, "material": "METAL"}, True),
    ({"primitive": "CAMERA", "quantity": 1}, False),
    ({"primitive": "CUBE", "quantity": 0}, False),
    ({"primitive": "CUBE", "quantity": 21}, False),
    ({"primitive": "CUBE", "quantity": True}, False),
    ({"primitive": "CUBE", "quantity": 1, "material": "METAL_RED"}, False),
    ({"primitive": "CUBE", "quantity": 1, "location": 1}, False),
    ("CUBE", False),
])
def test_create_parameters(params, ok):
    assert (c.create_parameters_problem(params) is None) is ok


def test_valid_completed_is_row_a1():
    k = c.classify_result(CMD, completed())
    assert (k.kind, k.row) == (c.ResultClass.VALID, "A-1")


@pytest.mark.parametrize("field, value", [("contract_version", "1"), ("id", "b" * 32), ("nonce", "x"), ("operation", "MOVE")])
def test_stage1_mismatch_is_non_matching(field, value):
    data = completed()
    data[field] = value
    assert c.classify_result(CMD, data).kind is c.ResultClass.NON_MATCHING


@pytest.mark.parametrize("mutate", [
    lambda d: d.pop("message"),
    lambda d: d.update(extra=1),
    lambda d: d.update(status=1),
    lambda d: d["postconditions"].pop("new_data"),
    lambda d: d["postconditions"]["new_objects"][0].pop("mesh"),
])
def test_schema_failures_are_non_matching(mutate):
    data = completed()
    mutate(data)
    assert c.classify_result(CMD, data).kind is c.ResultClass.NON_MATCHING
    assert c.classify_result(CMD, "not a dict").kind is c.ResultClass.NON_MATCHING


def test_all_18_combinations_are_either_allowed_rows_or_inconsistent():
    allowed = 0
    for status, phase, partial in itertools.product(("completed", "rejected", "failed"),
                                                    ("before_changes", "after_changes"), ("no", "yes", "unknown")):
        if (status, phase, partial) in c.ALLOWED_ROWS:
            allowed += 1
            continue
        data = result(status, phase, partial, post([]), error_code="operator_error")
        assert c.classify_result(CMD, data).kind is c.ResultClass.INCONSISTENT, (status, phase, partial)
    assert allowed == 5


def test_rejected_row_a2_and_its_evidence():
    ok = result("rejected", "before_changes", "no", post([], performed=False, calls=0), reason_code="expired")
    assert c.classify_result(CMD, ok).row == "A-2"
    bad = result("rejected", "before_changes", "no", post([], performed=False, calls=1), reason_code="expired")
    assert c.classify_result(CMD, bad).kind is c.ResultClass.INCONSISTENT
    unknown_code = result("rejected", "before_changes", "no", post([], performed=False, calls=0), reason_code="nope")
    assert c.classify_result(CMD, unknown_code).kind is c.ResultClass.INCONSISTENT


def test_failed_rows_a3_a4_a5():
    f0 = result("failed", "after_changes", "no", post([]), error_code="operator_error")
    assert c.classify_result(CMD, f0).row == "A-3"
    one = [obj(0)]
    f1 = result("failed", "after_changes", "yes", post(one), error_code="operator_error", applied=[one[0]["name"]])
    assert c.classify_result(CMD, f1).row == "A-4"
    fu = result("failed", "after_changes", "unknown", post(one, performed=False), error_code="postcheck_error",
                unknown_reason="postcheck_failed")
    assert c.classify_result(CMD, fu).row == "A-5"
    unclassified = result("failed", "after_changes", "unknown", post([obj(0, primitive="SPHERE")]),
                          error_code="operator_error", unknown_reason="unclassified_changes")
    assert c.classify_result(CMD, unclassified).row == "A-5"


@pytest.mark.parametrize("data", [
    # completed but fewer objects than requested (E-C fails)
    result("completed", "after_changes", "no", post([obj(0)]), applied=["KYRON Cube.0"]),
    # completed but a pre-existing object was modified
    result("completed", "after_changes", "no", post([obj(0), obj(1)], modified=[5]), applied=["KYRON Cube.0", "KYRON Cube.1"]),
    # completed with an unused new data-block
    result("completed", "after_changes", "no", post([obj(0), obj(1)], data=[{"identity": 999, "kind": "mesh", "name": "x"}]),
           applied=["KYRON Cube.0", "KYRON Cube.1"]),
    # failed/no but something remains (E-F0 fails)
    result("failed", "after_changes", "no", post([obj(0)]), error_code="operator_error"),
    # failed/yes with the full correct result (E-C holds, so not E-F1)
    result("failed", "after_changes", "yes", post([obj(0), obj(1)]), error_code="operator_error",
           applied=["KYRON Cube.0", "KYRON Cube.1"]),
    # unclassified_changes whose data proves E-F0 (PC-7)
    result("failed", "after_changes", "unknown", post([]), error_code="operator_error", unknown_reason="unclassified_changes"),
    # postcheck_error with partial no (combination not allowed)
    result("failed", "after_changes", "no", post([]), error_code="postcheck_error"),
    # postcheck_failed with performed true
    result("failed", "after_changes", "unknown", post([]), error_code="operator_error", unknown_reason="postcheck_failed"),
    # forbidden reason_code on a completed result
    dict(completed(), reason_code="expired"),
    # unknown_reason on failed/no
    result("failed", "after_changes", "no", post([]), error_code="operator_error", unknown_reason="postcheck_failed"),
    # no scene-changing call reported on a failed/after_changes result
    result("failed", "after_changes", "no", post([], calls=0), error_code="operator_error"),
])
def test_matching_but_inconsistent_results(data):
    assert c.classify_result(CMD, data).kind is c.ResultClass.INCONSISTENT


def test_failed_combination_table_size():
    assert len(c.FAILED_COMBINATIONS) == 12
    assert all((p == "unknown") == (u is not None) for _, p, u in c.FAILED_COMBINATIONS)
