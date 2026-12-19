"""Adapter: turn one approved KYRON command into Blender work and a result (M6; ADR-005 r9, r11).

Order (ADR-005 r11 §4.6 items 1-4, §4.7, §4.8):

1. validate the whole command before any change; a problem gives ``rejected``
   with a ``reason_code`` (row A-2);
2. take the before-snapshot; a failure gives ``rejected`` / ``precheck_failed``
   (PC-3 as corrected by r11 CR-2);
3. dispatch through a fixed table to the executor (no ``eval``);
4. (r11 CR-2, CL-1) if at least one scene-changing call was made, including when
   the executor failed after a change, push one undo step; a failed push only
   adds "Undo may not be available for this command." to the message;
5. take the after-snapshot (the post-check), compare identities, and report
   the row the evidence supports (A-1, A-3, A-4 or A-5).

An error in the add-on's own code before the first scene-changing call has no
``reason_code``: no result is written and KYRON's deadline procedure decides
(r9 CC-12). Blender modules are passed in, so tests can use a fake ``bpy``.

Reworked from ErenAI ``Engines/BlenderBridge/command_executor.py`` (snapshot
S-ERN-1): the ``if``-chain over thirteen actions becomes a one-entry table.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any  # bpy and bmesh exist only inside Blender, so no precise type is available

from .contract import CONTRACT_VERSION, OPERATIONS, UNDO_UNAVAILABLE, create_parameters_problem
from .executors.create import BlenderCallError, Creator

UNDO_MESSAGE = "KYRON: CREATE"
EXECUTORS = {"CREATE": Creator}  # fixed mapping; never eval


def _base(command: dict) -> dict:
    return {name: command[name] for name in ("contract_version", "id", "nonce", "operation")}


def _empty_post(performed: bool = False, calls: int = 0) -> dict:
    return {"performed": performed, "scene_changing_calls": calls, "new_objects": [], "modified_objects": [],
            "new_data": []}


def rejected(command: dict, reason: str, message: str) -> dict:
    """Return a ``rejected`` result (row A-2): nothing was changed."""
    return dict(_base(command), status="rejected", phase="before_changes", partial="no", reason_code=reason,
                message=message, postconditions=_empty_post())


def snapshot(bpy: Any) -> dict:
    """Identities and state of objects, meshes and materials (r9 PC-4 scope)."""
    objects = {}
    for obj in bpy.data.objects:
        data = obj.data
        slots = tuple(slot.material.session_uid if slot.material is not None else None for slot in obj.material_slots)
        matrix = tuple(round(value, 6) for row in obj.matrix_world for value in row)
        collections = tuple(sorted(c.name for c in obj.users_collection))
        objects[obj.session_uid] = (obj, (data.session_uid if data is not None else None, slots, matrix, collections))
    return {
        "objects": objects,
        "meshes": {m.session_uid: m for m in bpy.data.meshes},
        "materials": {m.session_uid: m for m in bpy.data.materials},
    }


def compare(before: dict, after: dict, creator: Creator) -> dict:
    """Build ``postconditions`` from two snapshots (identities, never names)."""
    new_objects = []
    for uid, (obj, _) in after["objects"].items():
        if uid in before["objects"]:
            continue
        material = obj.active_material
        name = material.name if material is not None else None
        preset = name[len("KYRON "):] if name is not None and name.startswith("KYRON ") else name
        new_objects.append({
            "identity": uid, "name": obj.name, "primitive": creator.primitive_of.get(uid, "UNKNOWN"),
            "mesh": obj.data.session_uid if obj.data is not None else None,
            "material": preset, "material_identity": material.session_uid if material is not None else None,
        })
    modified = [uid for uid, (_, state) in before["objects"].items()
                if uid not in after["objects"] or after["objects"][uid][1] != state]
    new_data = [{"identity": uid, "kind": kind, "name": item.name}
                for kind, key in (("mesh", "meshes"), ("material", "materials"))
                for uid, item in after[key].items() if uid not in before[key]]
    return {"performed": True, "scene_changing_calls": creator.scene_changing_calls, "new_objects": new_objects,
            "modified_objects": modified, "new_data": new_data}


def _data_used(post: dict) -> bool:
    used = {o["mesh"] for o in post["new_objects"]} | {o["material_identity"] for o in post["new_objects"]}
    return all(item["identity"] in used for item in post["new_data"])


def _e_c(params: dict, post: dict) -> bool:
    objs = post["new_objects"]
    return (len(objs) == params["quantity"] and all(o["primitive"] == params["primitive"] for o in objs)
            and all(o["material"] == params.get("material") for o in objs)
            and not post["modified_objects"] and _data_used(post))


def _e_f0(post: dict) -> bool:
    return not post["new_objects"] and not post["modified_objects"] and not post["new_data"]


def _e_f1(params: dict, post: dict) -> bool:
    objs = post["new_objects"]
    return (1 <= len(objs) <= params["quantity"] and all(o["primitive"] == params["primitive"] for o in objs)
            and all(o["material"] in (params.get("material"), None) for o in objs)
            and not post["modified_objects"] and _data_used(post) and not _e_c(params, post))


def push_undo(bpy: Any) -> None:
    """Push one undo step after the command's scene changes (r11 §4.6 item 2, CL-1)."""
    manager = getattr(bpy.context, "window_manager", None)
    windows = list(manager.windows) if manager is not None else []
    if windows:
        with bpy.context.temp_override(window=windows[0]):
            bpy.ops.ed.undo_push(message=UNDO_MESSAGE)
    else:
        bpy.ops.ed.undo_push(message=UNDO_MESSAGE)


def _undo_step(bpy: Any) -> bool:
    """Push the command's undo step; ``False`` if the push failed (it never changes the outcome)."""
    try:
        push_undo(bpy)
    except Exception:  # noqa: BLE001 - r11 §4.6 item 2: a failed push is reported as information only
        return False
    return True


def handle(command: dict, *, bpy: Any, bmesh: Any, now: datetime | None = None) -> dict | None:
    """Run one claimed command and return its result, or ``None`` when no result may be written.

    r11 CL-1: the undo step is pushed in every path in which at least one
    scene-changing call was made, including a failure after a change, and always
    before the post-check; with no scene-changing call, no undo step is pushed.
    """
    if command["contract_version"] != CONTRACT_VERSION:
        return rejected(command, "unsupported_version", "Unsupported KYRON contract version.")
    if command["operation"] not in OPERATIONS:
        return rejected(command, "unsupported_operation", "This operation is not supported.")
    try:
        expires = datetime.fromisoformat(str(command.get("expires_at")))
        if expires.tzinfo is None:
            raise ValueError("naive time")
    except ValueError:
        return rejected(command, "invalid_parameters", "The command has no valid expiry time.")
    if (now or datetime.now(timezone.utc)) > expires:
        return rejected(command, "expired", "The command expired before Blender picked it up.")
    params = command.get("parameters")
    if create_parameters_problem(params) is not None:
        return rejected(command, "invalid_parameters", "The command parameters are not valid.")
    try:
        before = snapshot(bpy)
    except Exception:  # noqa: BLE001 - r11 PC-3: a failed before-snapshot changes nothing
        return rejected(command, "precheck_failed", "Blender could not prepare the command.")

    creator = EXECUTORS[command["operation"]](bpy, bmesh)
    error_code = None
    try:
        creator.run(params)
    except BlenderCallError:
        error_code = "operator_error"
    except Exception:  # noqa: BLE001 - the add-on's own code failed
        error_code = "internal_error"
    if creator.scene_changing_calls == 0:
        return None  # r9 CC-12: an own-code error before any change has no reason code; write no result
    undo_pushed = _undo_step(bpy)  # r11 CL-1: after the last change, before the post-check
    result = _after_changes(command, params, before, creator, error_code, bpy)
    if not undo_pushed:  # informational only: the outcome and partial stay as the evidence shows
        result["message"] = f"{result['message']} {UNDO_UNAVAILABLE}"
    return result


def _after_changes(command: dict, params: dict, before: dict, creator: Creator, error_code: str | None,
                   bpy: Any) -> dict:
    """Run the post-check and build the result row (r9 §4.8 A-1, A-3 to A-5)."""
    try:
        post = compare(before, snapshot(bpy), creator)
    except Exception:  # noqa: BLE001 - the post-check could not finish
        result = dict(_base(command), status="failed", phase="after_changes", partial="unknown",
                      error_code=error_code or "postcheck_error", unknown_reason="postcheck_failed",
                      message="Blender could not check the result.",
                      postconditions=_empty_post(performed=False, calls=creator.scene_changing_calls))
        return result
    names = [o["name"] for o in post["new_objects"]]
    if error_code is None and _e_c(params, post):
        count = len(names)
        return dict(_base(command), status="completed", phase="after_changes", partial="no",
                    message=f"Created {count} object{'s' if count != 1 else ''}.", applied=names, postconditions=post)
    error_code = error_code or "postcondition_mismatch"
    if _e_f0(post):
        return dict(_base(command), status="failed", phase="after_changes", partial="no", error_code=error_code,
                    message="Blender reported an error. No scene changes from this action remain.",
                    applied=[], postconditions=post)
    if _e_f1(params, post):
        return dict(_base(command), status="failed", phase="after_changes", partial="yes", error_code=error_code,
                    message=f"Blender reported an error after creating {len(names)} of {params['quantity']} objects.",
                    applied=names, postconditions=post)
    return dict(_base(command), status="failed", phase="after_changes", partial="unknown", error_code=error_code,
                unknown_reason="unclassified_changes", message="Blender reported an error. Some changes may remain.",
                applied=names, postconditions=post)
