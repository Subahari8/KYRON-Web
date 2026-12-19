# M6 Correction Package — Request to the Project Owner (2026-12-19)

> **REQUEST ONLY.** No package ID, G1, specification, G2 or implementation exists for this work. No code has been changed. Prepared by Claude (A-6).

**Repository:** `experimental/m1-m6` at `f5fc7e07dc76b41f1d1fdde8e5933c893ef40041`.
**Why:** the Owner's condition on M6: ten incomplete type hints in the Blender add-on are corrected before final V1 release. It needs a package under A-4 §4.5 (§4.5A item 11).

## 1. The ten functions (checked today)

All are in `integrations/blender/addon/kyron_bridge/`.

| # | File and line | Function | Missing |
|---|---|---|---|
| 1 | `adapter.py`:50 | `snapshot` | `bpy` |
| 2 | `adapter.py`:112 | `push_undo` | `bpy` |
| 3 | `adapter.py`:123 | `_undo_step` | `bpy` |
| 4 | `adapter.py`:132 | `handle` | `bpy`, `bmesh` |
| 5 | `adapter.py`:176 | `_after_changes` | `bpy` |
| 6 | `bridge_server.py`:78 | `process_one` | `bpy`, `bmesh` |
| 7 | `executors/create.py`:54 | `__init__` | `bpy`, `bmesh` |
| 8 | `executors/create.py`:59 | `_call` | `function`, `args`, `kwargs` and return type |
| 9 | `executors/create.py`:66 | `_mesh` | return type |
| 10 | `executors/create.py`:88 | `_material` | return type |

## 2. Proposed scope

**In scope: type hints only.**

| File | Change |
|---|---|
| `adapter.py`, `bridge_server.py`, `executors/create.py` | Hints on the ten functions, and one import, `from typing import Any`, with a short reason |
| `tests/integrations/test_blender_addon.py` | (a) Allow `typing` in the list of modules the add-on may import. (b) One new test: every add-on function has complete hints |
| `docs/provenance/` | One short record for this package |

**Why `Any`:** `bpy` and `bmesh` exist only inside Blender, and the tests use stand-ins. No precise type is available without a new dependency.

**Why a test must change:** `test_addon_imports_nothing_from_kyron` allows only a fixed list of modules, and `typing` is not on it. `typing` is part of Python's standard library. The rule itself, that the add-on imports nothing from KYRON, stays.

**Out of scope:** any change in behaviour, messages, undo, the command contract (version "2" stays), new Blender functions, and every other module.

## 3. Effect and risk

- **Behaviour:** none expected. All three files already use `from __future__ import annotations`, so Python does not evaluate the hints when a function runs. The only new statement that runs is the import.
- **Your installed add-on:** it is identical to the repository today and keeps working. After the change the files differ, so a new `kyron_bridge.zip` should be installed once to keep them equal.
- **Rollback:** revert one commit.

## 4. Verification planned

1. The new hint test fails before the change and passes after it.
2. The full suite, both validators and a clean copy pass.
3. A comparison of the code without its hints shows no other change.
4. **Short hands-on check by the Owner** in Blender 5.1.x, after installing the new add-on: create a red cube, then press Ctrl+Z once.

## 5. Register rows R-18 to R-24

They were proposed on 2026-12-11 and never adopted. Five are still correct. **R-18 and R-22 are outdated and are corrected below:** R-18 listed two problems that r11 solved, and R-22 pointed to a later V1 decision that is now V2 (Addendum C).

| # | Capability | Source | Disposition | Decision reference |
|---|---|---|---|---|
| R-18 | **Blender CREATE**: primitive objects (CUBE, SPHERE, CYLINDER, CONE, PLANE), quantity 1–20, optional colour and/or material preset, created in the open scene through Queue Client → command queue → Bridge Server → Adapter → Executors → Blender API | ErenAI `Engines/BlenderBridge/Executors/create_executor.py`, `material_executor.py` (S-ERN-1) | **Included in V1 as built** (M6, retrospectively approved 2026-12-19 with one condition). Production routing is not authorized. Blender **5.1.x only** (OD-7). Known limitations: objects placed at the origin may overlap existing ones; Edit-Mode undo untested; an add-on reload at the wrong moment gives "outcome unknown" | OD-3, OD-7; ADR-005 r9 as corrected by r11; A-4 §4.5A; ED-028; `docs/provenance/M6-BLENDER-INTEGRATION.md` |
| R-19 | Blender automation by generated Python scripts (Path A) | ErenAI `Engines/Blender/*` | Not carried forward | OD-2 (B-1 = Path B); ADR-005 r9 R-2 |
| R-20 | Delete and duplicate objects | ErenAI `Engines/BlenderBridge/Executors/delete_executor.py`, `duplicate_executor.py` | Not carried forward in V1 (destructive; separate Project Owner decision needed, r9 R-2) | OD-9; ADR-005 r9 R-2, AQ-7 |
| R-21 | Hide, unhide, select; create camera; create light; modifiers | ErenAI `Engines/BlenderBridge/Executors/hide_executor.py`, `unhide_executor.py`, `select_executor.py`, `camera_executor.py`, `light_executor.py`, `modifier_executor.py` | Deferred (outside "create / move / rotate / scale / material basics") | OD-9; A-4 R6 §3 row 9 |
| R-22 | Move, rotate, scale (including the transform helper), and editing the materials of existing objects | ErenAI `Engines/BlenderBridge/Executors/move_executor.py`, `rotate_executor.py`, `scale_executor.py`, `transform_executor.py` | Deferred to V2 | OD-3, OD-9; ADR-005 r9 R-3, AQ-10; A-4 R6 §3 row 9; ADR-011 Addendum C §1 (ED-026) |
| R-23 | Operator dispatch by `eval(operator)` on queue data | ErenAI `Engines/BlenderBridge/Executors/create_executor.py` (line 74) | Not carried forward (replaced by a fixed mapping) | OD-9; ADR-005 r9 R-2 |
| R-24 | Starting or closing Blender from KYRON ("open blender", "close blender") | KYRON Brain commands OPEN/CLOSE with target BLENDER | Excluded in M6 (refused: "BLENDER cannot OPEN yet") | OD-4 |

In plain words: creating objects is in V1. AI-written scripts, delete and duplicate, unsafe command dispatch, and starting or closing Blender are not. Hiding, cameras, lights and modifiers are deferred. Moving, rotating, scaling and changing materials are V2.

## 6. Decisions requested

| # | Decision | Proposed wording |
|---|---|---|
| 1 | **G1**, with the package ID | "I grant G1 for package BL-002 'Blender add-on type-hint correction', scope as in §2. G1 does not approve the specification or authorize implementation." |
| 2 | **Register rows** | "I approve register rows R-18 to R-24 exactly as worded in §5." |

**About the ID:** `BL-002` is the first Blender number not used in any document. `BL-001` was proposed for M6 itself and is not reused, to avoid confusion. Assigning `BL-002` gives M6 no ID.

## 7. After G1

1. Claude prepares one short specification.
2. The Architecture Authority reviews it and, in the same reply, confirms G2 readiness.
3. The Owner approves the specification and grants G2. Both can be in one message, as two separate decisions.
4. Claude implements and verifies. The Authority reviews the evidence.
5. The Owner does the short Blender check, accepts the package and authorizes the commit.
6. The Owner decides on closing BL-002 and M6.
