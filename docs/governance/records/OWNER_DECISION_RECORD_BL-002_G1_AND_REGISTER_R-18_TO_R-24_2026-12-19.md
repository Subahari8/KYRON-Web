# Owner Decision Record — BL-002 G1, and Register Rows R-18 to R-24 (2026-12-19)

**Recorded by:** Claude (A-6). Not placed in the repository yet.

## 1. Project Owner's decisions (verbatim, 2026-12-19)

~~~~text
I grant G1 for package BL-002, "Blender add-on type-hint correction", with the scope described in §2 of the package request.

I approve Functionality Register rows R-18 to R-24 exactly as presented in §5.

G1 authorizes preparation of the package specification only. It does not approve the specification, grant G2, authorize implementation, or authorize any source-code or test modifications.

Proceed with the short specification and submit it for Architecture Authority review. Do not initiate another broad governance review.
~~~~

## 2. Decision 1: G1

| Field | Value |
|---|---|
| Package | **BL-002** "Blender add-on type-hint correction", V1 area 9. The ID is assigned with this G1 |
| Scope | §2 of `M6_CORRECTION_PACKAGE_REQUEST_2026-12-19.md` (SHA-256 `33ea6ae85ace57cc72c7dd2e11b89fd5ce7e404e9ede6e0cd2183d5672ef977d`) |
| Permits | Preparing the specification only |
| Not granted | Specification approval, G2, implementation, changes to source code or tests |
| Baseline | `experimental/m1-m6`, `f5fc7e07dc76b41f1d1fdde8e5933c893ef40041` |

M6 itself gets no package ID.

## 3. Decision 2: register rows, approved exactly as worded

| R-18 | **Blender CREATE**: primitive objects (CUBE, SPHERE, CYLINDER, CONE, PLANE), quantity 1–20, optional colour and/or material preset, created in the open scene through Queue Client → command queue → Bridge Server → Adapter → Executors → Blender API | ErenAI `Engines/BlenderBridge/Executors/create_executor.py`, `material_executor.py` (S-ERN-1) | **Included in V1 as built** (M6, retrospectively approved 2026-12-19 with one condition). Production routing is not authorized. Blender **5.1.x only** (OD-7). Known limitations: objects placed at the origin may overlap existing ones; Edit-Mode undo untested; an add-on reload at the wrong moment gives "outcome unknown" | OD-3, OD-7; ADR-005 r9 as corrected by r11; A-4 §4.5A; ED-028; `docs/provenance/M6-BLENDER-INTEGRATION.md` |
| R-19 | Blender automation by generated Python scripts (Path A) | ErenAI `Engines/Blender/*` | Not carried forward | OD-2 (B-1 = Path B); ADR-005 r9 R-2 |
| R-20 | Delete and duplicate objects | ErenAI `Engines/BlenderBridge/Executors/delete_executor.py`, `duplicate_executor.py` | Not carried forward in V1 (destructive; separate Project Owner decision needed, r9 R-2) | OD-9; ADR-005 r9 R-2, AQ-7 |
| R-21 | Hide, unhide, select; create camera; create light; modifiers | ErenAI `Engines/BlenderBridge/Executors/hide_executor.py`, `unhide_executor.py`, `select_executor.py`, `camera_executor.py`, `light_executor.py`, `modifier_executor.py` | Deferred (outside "create / move / rotate / scale / material basics") | OD-9; A-4 R6 §3 row 9 |
| R-22 | Move, rotate, scale (including the transform helper), and editing the materials of existing objects | ErenAI `Engines/BlenderBridge/Executors/move_executor.py`, `rotate_executor.py`, `scale_executor.py`, `transform_executor.py` | Deferred to V2 | OD-3, OD-9; ADR-005 r9 R-3, AQ-10; A-4 R6 §3 row 9; ADR-011 Addendum C §1 (ED-026) |
| R-23 | Operator dispatch by `eval(operator)` on queue data | ErenAI `Engines/BlenderBridge/Executors/create_executor.py` (line 74) | Not carried forward (replaced by a fixed mapping) | OD-9; ADR-005 r9 R-2 |
| R-24 | Starting or closing Blender from KYRON ("open blender", "close blender") | KYRON Brain commands OPEN/CLOSE with target BLENDER | Excluded in M6 (refused: "BLENDER cannot OPEN yet") | OD-4 |

**Placement pending:** the register in the repository does not contain these rows yet. The rows and a Package Index row for BL-002 are placed with this package's records, on the Owner's authorization.
