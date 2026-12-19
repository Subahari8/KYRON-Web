# BL-002 — Blender Add-on Type-Hint Correction (Specification v0.1.1)

> **DRAFT — FOR ARCHITECTURE AUTHORITY REVIEW AND PROJECT OWNER APPROVAL. No G2. No code has been changed.**

| Field | Value |
|---|---|
| Package | BL-002, V1 area 9. G1 granted 2026-12-19 (`OWNER_DECISION_RECORD_BL-002_G1_AND_REGISTER_R-18_TO_R-24_2026-12-19.md`, SHA-256 `402591ea9b032042edf68facee7b0175adc77d5f6a7a1d2dd9b05e7f26d0021c`) |
| Purpose | Meet the Owner's condition on M6: complete the type hints of ten functions (Definition of Done §3) |
| Baseline | `experimental/m1-m6`, `f5fc7e07dc76b41f1d1fdde8e5933c893ef40041`; full suite 2,044 passed (SY-004 verification; no Python file has changed since) |
| Prepared by | Claude (A-6), 2026-12-19 |
| Revision | v0.1.1 applies the Architecture Authority's one required correction, to FR-4 (`AA_RULING_RECORD_BL-002_SPECIFICATION_2026-12-19.md`). v0.1.0 (SHA-256 `1cef34fd26b9f196ff6b888fa9fbd1a000c91bb23535ba7defcc6b6064cfef3c`) is kept unchanged |

## 1. Files (exactly five)

| File | Change |
|---|---|
| `integrations/blender/addon/kyron_bridge/adapter.py` | One import; five signatures |
| `integrations/blender/addon/kyron_bridge/bridge_server.py` | One import; one signature |
| `integrations/blender/addon/kyron_bridge/executors/create.py` | One import; four signatures |
| `tests/integrations/test_blender_addon.py` | `typing` added to the allowed modules; one new test |
| `docs/provenance/BL-002-BLENDER-TYPE-HINTS.md` | New. No source file is reused, so the provenance manifest does not change |

## 2. Requirements

**FR-1 Import.** Each of the three add-on files gets this line and no other import:

`from typing import Any  # bpy and bmesh exist only inside Blender, so no precise type is available`

**FR-2 Signatures.** Exactly these ten:

~~~~text
 1  adapter.py           def snapshot(bpy: Any) -> dict:
 2  adapter.py           def push_undo(bpy: Any) -> None:
 3  adapter.py           def _undo_step(bpy: Any) -> bool:
 4  adapter.py           def handle(command: dict, *, bpy: Any, bmesh: Any, now: datetime | None = None) -> dict | None:
 5  adapter.py           def _after_changes(command: dict, params: dict, before: dict, creator: Creator, error_code: str | None, bpy: Any) -> dict:
 6  bridge_server.py     def process_one(root: Path, bpy: Any, bmesh: Any, now: datetime | None = None) -> str | None:
 7  executors/create.py  def __init__(self, bpy: Any, bmesh: Any) -> None:
 8  executors/create.py  def _call(self, function: Any, *args: Any, **kwargs: Any) -> Any:
 9  executors/create.py  def _mesh(self, primitive: str) -> Any:
10  executors/create.py  def _material(self, preset: str) -> Any:
~~~~

Number 5 is written on two lines, so that no line is longer than 120 characters.

**FR-3 Allowed modules.** In `test_addon_imports_nothing_from_kyron`, `"typing"` is added to the set for `from … import`. Nothing else in that test changes.

**FR-4 New test.** `test_bl002_functions_have_complete_type_hints` checks **only the ten functions of FR-2**, listed by name: in `adapter.py`, `snapshot`, `push_undo`, `_undo_step`, `handle` and `_after_changes`; in `bridge_server.py`, `process_one`; in `executors/create.py`, `Creator.__init__`, `Creator._call`, `Creator._mesh` and `Creator._material`. It fails if one of them cannot be found, or lacks a parameter or return hint required by FR-2. It sets no requirement for any other function. The existing test `test_addon_imports_nothing_from_kyron` continues to enforce that the add-on imports nothing from KYRON (FR-3).

**NFR-1 No change in behaviour.** Function bodies, messages, undo, outcomes and the command contract (version "2") stay. No new dependency.

**NFR-2 Scope.** No other file, function or module.

## 3. Why `Any`

`bpy` and `bmesh` exist only inside Blender, and the tests use stand-ins. A precise type would need a new dependency. `_call` passes on any Blender function and its result.

## 4. Tests

| # | Check | Expected |
|---|---|---|
| T-1 | The new test on the unchanged add-on | **Fails**, naming the ten functions |
| T-2 | The new test after the change | Passes |
| T-3 | The three files before and after, compared as code without hints and without the one import | Identical |
| T-4 | Full suite | 2,045 passed: 2,044 and the new test |
| T-5 | Architecture validator; provenance check with snapshots | 0 findings each |
| T-6 | T-4 and T-5 from a clean copy | Same results |
| T-7 | **Owner's check** in Blender 5.1.x, with the new add-on installed: create a red cube, then press Ctrl+Z once | The cube appears; one undo removes it |

## 5. Acceptance criteria

1. T-1 to T-6 have the expected results, with full logs.
2. The difference contains only the changes in §1 and §2.
3. T-7 passes.

## 6. Risks and rollback

- **Risk:** very low. The files use `from __future__ import annotations`, so Python does not evaluate the hints when the functions are defined or run. The import is from Python's standard library, which Blender 5.1 includes.
- **Installed add-on:** today's installed copy equals the repository and keeps working. A new `kyron_bridge.zip` is built for T-7. The Owner installs it.
- **Rollback:** revert the one commit, and reinstall the earlier zip.

## 7. Not in this package

Other hints or refactoring, Blender functions, the closure of M6, and production routing.
