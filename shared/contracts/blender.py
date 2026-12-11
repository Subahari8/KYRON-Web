"""Blender command and result contract (M6; ADR-005 r9 §4.5, §4.7, §4.8; r11 CR-1/CR-2).

One JSON file per command (r9 §4.5, Owner decision OD-1 A) and one JSON file
per result. This module defines both shapes, the fixed value lists and the
two-stage result classification (r9 R-13):

* stage 1 (V-1 to V-5): does the result belong to this command? If not it is
  ``NON_MATCHING`` and is ignored;
* stage 2 (V-6, V-7): is the matching result an allowed row of the §4.8 matrix
  with the evidence that row requires (CREATE only)? If not it is
  ``INCONSISTENT`` (row B-8).

Standard library only (validator rule V-5). The Blender add-on cannot import
KYRON, so it carries its own copy of the constants; a drift test keeps the
two identical.

r11: contract version "2" (the owner-marker claim/withdraw protocol is not
compatible with version 1), and the fixed undo notice the add-on adds to a
result's message when its after-change undo push failed (§4.6 item 2, CL-1).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum

CONTRACT_VERSION = "2"  # r11 CR-1: owner-marker protocol
UNDO_UNAVAILABLE = "Undo may not be available for this command."  # r11 §4.6 item 2: informational only
OPERATIONS = ("CREATE",)
PRIMITIVES = ("CUBE", "SPHERE", "CYLINDER", "CONE", "PLANE")
COLORS = ("RED", "GREEN", "BLUE", "BLACK", "WHITE", "YELLOW", "ORANGE", "PURPLE", "PINK", "GRAY", "BROWN")
MATERIAL_KINDS = ("METAL", "WOOD", "GLASS", "PLASTIC", "RUBBER", "STONE", "CONCRETE", "MARBLE", "GOLD", "SILVER")
MAX_QUANTITY = 20
COMMAND_LIFETIME_SECONDS = 15

REASON_CODES = ("expired", "unsupported_version", "unsupported_operation", "invalid_parameters", "precheck_failed")
ERROR_CODES = ("operator_error", "internal_error", "postcheck_error", "postcondition_mismatch")
UNKNOWN_REASONS = ("postcheck_failed", "unclassified_changes")

# Allowed (error_code, partial, unknown_reason) combinations for failed results (r9 §4.7 tables).
FAILED_COMBINATIONS = frozenset(
    {(e, "no", None) for e in ("operator_error", "internal_error", "postcondition_mismatch")}
    | {(e, "yes", None) for e in ("operator_error", "internal_error", "postcondition_mismatch")}
    | {(e, "unknown", "postcheck_failed") for e in ("operator_error", "internal_error", "postcheck_error")}
    | {(e, "unknown", "unclassified_changes") for e in ("operator_error", "internal_error", "postcondition_mismatch")}
)

# Allowed rows A-1 to A-5 (r9 §4.8). Every other status/phase/partial combination is X-1 to X-5.
ALLOWED_ROWS = {
    ("completed", "after_changes", "no"): "A-1",
    ("rejected", "before_changes", "no"): "A-2",
    ("failed", "after_changes", "no"): "A-3",
    ("failed", "after_changes", "yes"): "A-4",
    ("failed", "after_changes", "unknown"): "A-5",
}

COMMAND_ID = re.compile(r"^[0-9a-f]{32}$")
REQUIRED_FIELDS = ("contract_version", "id", "nonce", "operation", "status", "phase", "partial", "message", "postconditions")
OPTIONAL_FIELDS = ("reason_code", "error_code", "unknown_reason", "applied")
MESSAGE_LIMIT = 200


def material_preset_is_valid(preset: str) -> bool:
    """Return whether ``preset`` is ``COLOR``, ``KIND`` or ``COLOR_KIND`` from the allow-lists."""
    if preset in COLORS or preset in MATERIAL_KINDS:
        return True
    color, _, kind = preset.partition("_")
    return color in COLORS and kind in MATERIAL_KINDS


def create_parameters_problem(parameters: object) -> str | None:
    """Return why CREATE ``parameters`` are invalid, or ``None`` when they are valid (r9 PC-6)."""
    if not isinstance(parameters, dict):
        return "parameters must be an object"
    unknown = set(parameters) - {"primitive", "quantity", "material"}
    if unknown:
        return "unknown parameter"
    if parameters.get("primitive") not in PRIMITIVES:
        return "primitive not in the allow-list"
    quantity = parameters.get("quantity")
    if not isinstance(quantity, int) or isinstance(quantity, bool) or not 1 <= quantity <= MAX_QUANTITY:
        return f"quantity must be 1 to {MAX_QUANTITY}"
    material = parameters.get("material")
    if material is not None and (not isinstance(material, str) or not material_preset_is_valid(material)):
        return "material not in the allow-list"
    return None


@dataclass(frozen=True)
class BlenderCommand:
    """One command for the Blender add-on (r9 §4.5 step 1)."""

    id: str
    nonce: str
    operation: str
    parameters: dict[str, object]
    expires_at: str
    contract_version: str = CONTRACT_VERSION

    def to_json(self) -> str:
        """Return the command file content."""
        return json.dumps(
            {
                "contract_version": self.contract_version,
                "id": self.id,
                "nonce": self.nonce,
                "operation": self.operation,
                "expires_at": self.expires_at,
                "parameters": self.parameters,
            },
            sort_keys=True,
        )


def new_command(operation: str, parameters: dict[str, object], *, command_id: str, nonce: str,
                now: datetime | None = None) -> BlenderCommand:
    """Build a command that expires ``COMMAND_LIFETIME_SECONDS`` after ``now`` (UTC)."""
    created = now if now is not None else datetime.now(timezone.utc)
    expires = (created + timedelta(seconds=COMMAND_LIFETIME_SECONDS)).astimezone(timezone.utc)
    return BlenderCommand(id=command_id, nonce=nonce, operation=operation, parameters=dict(parameters),
                          expires_at=expires.isoformat())


class ResultClass(str, Enum):
    """How a result file was classified (r9 R-13)."""

    NON_MATCHING = "non_matching"
    INCONSISTENT = "inconsistent"
    VALID = "valid"


@dataclass(frozen=True)
class Classification:
    """The classification of one result file."""

    kind: ResultClass
    row: str | None = None
    problem: str = ""
    result: dict[str, object] = field(default_factory=dict)


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _schema_problem(data: object) -> str | None:
    """V-1: known field names, value types, and the fields required in every row (r9 PC-9)."""
    if not isinstance(data, dict):
        return "not an object"
    unknown = set(data) - set(REQUIRED_FIELDS) - set(OPTIONAL_FIELDS)
    if unknown:
        return "unknown field"
    if any(name not in data for name in REQUIRED_FIELDS):
        return "required field missing"
    for name in ("contract_version", "id", "nonce", "operation", "status", "phase", "partial", "message"):
        if not isinstance(data[name], str):
            return f"{name} must be a string"
    for name in ("reason_code", "error_code", "unknown_reason"):
        if name in data and not isinstance(data[name], str):
            return f"{name} must be a string"
    if "applied" in data and not (isinstance(data["applied"], list) and all(isinstance(x, str) for x in data["applied"])):
        return "applied must be a list of names"
    post = data["postconditions"]
    if not isinstance(post, dict) or set(post) != {"performed", "scene_changing_calls", "new_objects", "modified_objects", "new_data"}:
        return "postconditions malformed"
    if not isinstance(post["performed"], bool) or not _is_int(post["scene_changing_calls"]) or post["scene_changing_calls"] < 0:
        return "postconditions values malformed"
    for obj in post["new_objects"] if isinstance(post["new_objects"], list) else [None]:
        if not (isinstance(obj, dict) and set(obj) == {"identity", "name", "primitive", "mesh", "material", "material_identity"}
                and _is_int(obj["identity"]) and isinstance(obj["name"], str) and isinstance(obj["primitive"], str)
                and (obj["mesh"] is None or _is_int(obj["mesh"]))
                and (obj["material"] is None or isinstance(obj["material"], str))
                and (obj["material_identity"] is None or _is_int(obj["material_identity"]))):
            return "new_objects malformed"
    if not (isinstance(post["modified_objects"], list) and all(_is_int(x) for x in post["modified_objects"])):
        return "modified_objects malformed"
    for item in post["new_data"] if isinstance(post["new_data"], list) else [None]:
        if not (isinstance(item, dict) and set(item) == {"identity", "kind", "name"} and _is_int(item["identity"])
                and item["kind"] in ("mesh", "material") and isinstance(item["name"], str)):
            return "new_data malformed"
    return None


def _data_used(post: dict) -> bool:
    used = {o["mesh"] for o in post["new_objects"]} | {o["material_identity"] for o in post["new_objects"]}
    return all(item["identity"] in used for item in post["new_data"])


def _applied_matches(data: dict, post: dict) -> bool:
    return sorted(data.get("applied", [])) == sorted(o["name"] for o in post["new_objects"])


def evidence_c(params: dict, post: dict) -> bool:
    """E-C: exactly the requested objects, each correct, nothing else changed."""
    objs = post["new_objects"]
    return (len(objs) == params["quantity"]
            and all(o["primitive"] == params["primitive"] for o in objs)
            and all(o["material"] == params.get("material") for o in objs)
            and not post["modified_objects"] and _data_used(post))


def evidence_f0(post: dict) -> bool:
    """E-F0: no scene change from this action remains (not proof none happened transiently, G-2)."""
    return not post["new_objects"] and not post["modified_objects"] and not post["new_data"]


def evidence_f1(params: dict, post: dict) -> bool:
    """E-F1: a correct subset of the request remains, and E-C does not hold."""
    objs = post["new_objects"]
    return (1 <= len(objs) <= params["quantity"]
            and all(o["primitive"] == params["primitive"] for o in objs)
            and all(o["material"] in (params.get("material"), None) for o in objs)
            and not post["modified_objects"] and _data_used(post)
            and not evidence_c(params, post))


def classify_result(command: BlenderCommand, data: object) -> Classification:
    """Classify one result file for ``command`` (r9 R-13; CREATE evidence, §4.8)."""
    problem = _schema_problem(data)
    if problem is not None:
        return Classification(ResultClass.NON_MATCHING, problem=f"V-1 {problem}")
    assert isinstance(data, dict)
    for name, check in (("contract_version", "V-2"), ("id", "V-3"), ("nonce", "V-4"), ("operation", "V-5")):
        if data[name] != getattr(command, name):
            return Classification(ResultClass.NON_MATCHING, problem=f"{check} {name} differs")
    bad = lambda why: Classification(ResultClass.INCONSISTENT, problem=why, result=data)  # noqa: E731
    row = ALLOWED_ROWS.get((data["status"], data["phase"], data["partial"]))
    if row is None:
        return bad("V-6 combination not allowed (X-1 to X-5)")
    if len(data["message"]) > MESSAGE_LIMIT:
        return bad("V-6 message too long")
    present = {name for name in ("reason_code", "error_code", "unknown_reason") if name in data}
    required = {"A-1": set(), "A-2": {"reason_code"}, "A-3": {"error_code"}, "A-4": {"error_code"},
                "A-5": {"error_code", "unknown_reason"}}[row]
    if present != required:
        return bad("V-6 required or forbidden code field")
    post = data["postconditions"]
    params = command.parameters
    if row == "A-2":
        ok = (data["reason_code"] in REASON_CODES and post["performed"] is False and post["scene_changing_calls"] == 0
              and evidence_f0(post) and not data.get("applied"))
        return Classification(ResultClass.VALID, row, result=data) if ok else bad("V-7 E-R")
    if data["operation"] != "CREATE" or create_parameters_problem(params) is not None:
        return bad("V-7 no evidence rules for this operation")
    if post["scene_changing_calls"] < 1:
        return bad("V-7 no scene-changing call reported")
    if row == "A-1":
        ok = post["performed"] is True and evidence_c(params, post) and _applied_matches(data, post)
        return Classification(ResultClass.VALID, row, result=data) if ok else bad("V-7 E-C")
    combo = (data["error_code"], data["partial"], data.get("unknown_reason"))
    if combo not in FAILED_COMBINATIONS:
        return bad("V-6 error_code/partial/unknown_reason combination not allowed")
    if row == "A-3":
        ok = post["performed"] is True and evidence_f0(post) and not data.get("applied")
        return Classification(ResultClass.VALID, row, result=data) if ok else bad("V-7 E-F0")
    if row == "A-4":
        ok = post["performed"] is True and evidence_f1(params, post) and _applied_matches(data, post)
        return Classification(ResultClass.VALID, row, result=data) if ok else bad("V-7 E-F1")
    if data["unknown_reason"] == "postcheck_failed":
        ok = post["performed"] is False
    else:
        ok = post["performed"] is True and not evidence_f0(post) and not evidence_f1(params, post)
    return Classification(ResultClass.VALID, row, result=data) if ok else bad("V-7 E-FU")
