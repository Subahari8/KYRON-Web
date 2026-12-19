# M6 Blender Integration (CREATE) — As-built Specification

> **RETROSPECTIVE — FOR REVIEW UNDER A-4 §4.5A. NOT APPROVED.** Written on 2026-12-19, after the implementation. It describes what was built and adds no requirement. Requirement labels are references inside this document, not package IDs.

| Field | Value |
|---|---|
| Package identity | Not assigned (`BL-001` proposed only) |
| As-built commit | `c2779a5f9298657e888e93b61396865319d38200` and `b1d0ecb58483640b2158772c9d2d922656d1809e` |
| Version | 1.0, as-built, 2026-12-19 |
| Prepared by | Claude (A-6), from the committed source and tests |
| Earlier draft | `BL-001_SPECIFICATION_DRAFT.md` v0.1.0, SHA-256 `ba53a4b43b280ee13897a10ecb0e124a356a32fc94b3648cebd788c83740794a`, never approved. This document is that text, corrected for r11 and later decisions. The draft is not edited |


In the text below, "BL-001" is the draft's working label, not an assigned ID.

## 00 — Overview and package definition

| Field | Value |
|---|---|
| Purpose | Let the user create primitive objects in a running Blender 5.1.x by typed request, with an evidence-based outcome |
| Area | 9 Blender Integration (V1 Freeze 1.4.0 / A-4 §3 row 9) |
| Cross-area | Area 8 Execution Engine: the executor registry aligned with ADR-005 r9 (r9 §4.2–4.4), required by the first real executor |
| Source baseline | `main` `5b1221b` + M1–M5 (C2 `4fdf0a7`); implementation `c2779a5` and the r11 change `b1d0ecb` on `experimental/m1-m6` |
| Owner decisions | OD-1 to OD-11 (2026-12-11; `KYRON_Review\M6_Blender_Preparation_2026-12-11\PO_M6_DECISION_2026-12-11.md`): recorded in the M6 review folder |

## 01 — Requirements

**Functional requirements:**

| ID | Requirement | Implementation | Tests |
|---|---|---|---|
| FR-BL-01 | A typed CREATE request for Blender becomes a mission whose action runs through the Blender executor | `eren/engines/blender.py`; registration in `eren/core/facade.py` (`create_default_facade`) | `tests/eren/engines/test_blender_executor.py` (end to end) |
| FR-BL-02 | CREATE parameters: `primitive` ∈ {CUBE, SPHERE, CYLINDER, CONE, PLANE}; `quantity` 1–20; optional `material` = COLOR, KIND or COLOR_KIND from the allow-lists | `shared/contracts/blender.py`; add-on `contract.py` | `tests/shared/test_blender_contract.py`; drift test |
| FR-BL-03 | One JSON file per command under `%LOCALAPPDATA%\KYRON\blender\{inbox,processing,outbox,withdrawn}` (OD-1; ADR-011 D9). **r11:** owner markers `inbox\<id>.owner` | `integrations/blender/queue_client.py` | `tests/integrations/test_blender_queue_client.py` |
| FR-BL-04 | Publication rule (G-1): REFUSED only before the publication rename is attempted (B-3); otherwise treated as published (B-12) | `queue_client.py` | Same |
| FR-BL-05 | Timing T-1 to T-5 (15 s wait, cutoff ≤ 17 s, 1 s grace, admission checks); deadline procedure D-1 to D-6. **r11:** KYRON withdraws a command only after creating the owner marker exclusively, and only while the command is still in the inbox (M-1 to M-8) | `queue_client.py` | Same (fake clock, simulated blocking call); `tests/integrations/test_blender_owner_markers.py` |
| FR-BL-06 | Two-stage result validation (R-13, V-1 to V-8) against the §4.8 matrix and CREATE evidence E-C to E-FU | `shared/contracts/blender.py` | `test_blender_contract.py` (all 18 combinations) |
| FR-BL-07 | Outcomes and messages per r9 §4.6. **r11:** a withdrawal is REFUSED, "nothing was changed"; interim rule OD-10 has ended | `eren/engines/blender.py` | `test_blender_executor.py` |
| FR-BL-08 | Blender add-on: claim by rename, **r11: only after creating its own owner marker**; one atomic result per command; never overwrite; no result for an unreadable command; fixed mapping (no `eval`); data API only; before-snapshot; one undo step, **r11: after the last change, before the post-check**; post-check by identity (`ID.session_uid`) | `integrations/blender/addon/kyron_bridge/*` | `tests/integrations/test_blender_addon.py` (fake `bpy`) |
| FR-BL-09 | Refusals: an action outside the capabilities ("open/close blender", OD-4), invalid parameters (B-2) and negated requests (OD-5) | Registry, executor, `eren/conversation/handler.py` | `test_r9_alignment.py`, `test_blender_executor.py`, `test_m6_fixes.py` |
| FR-BL-10 | Registry aligned with r9: B-1, R-8 (exception → OUTCOME_UNKNOWN), B-11, R-11, record outcome/partial/applied | `eren/execution/{registry,mission_manager,models,history}.py` | `tests/eren/execution/test_r9_alignment.py` |
| FR-BL-11 | A cancelled queued mission is saved immediately (OD-6) | `mission_manager.py` | `test_m6_fixes.py` |

**Non-functional requirements:**

| ID | Requirement | Evidence |
|---|---|---|
| NFR-BL-01 | The chain Queue Client → command queue → Bridge Server → Adapter → Executors → Blender API; EREN never imports `bpy` or Blender-side executors | Validator V-6; EREN boundary tests |
| NFR-BL-02 | No new third-party dependency (standard library only) | `pyproject.toml` unchanged; add-on imports only the standard library, `bpy` and `bmesh` |
| NFR-BL-03 | No runtime data in the repository (D9); logs contain ids and outcomes only, never user text (D16) | Code review; queue under `%LOCALAPPDATA%` |
| NFR-BL-04 | Never kills Blender or the host application; no destructive Blender call (R-1, R-2) | Static add-on tests (no delete, save, quit or render) |
| NFR-BL-05 | Typical CREATE completes in about 1 s; a closed Blender ends within about 15–17 s (admission-check bounds) | Live: 0.59 s / 0.61 s; 15.08 s |

## 02 — Architecture mapping

| Chain | File | Layer |
|---|---|---|
| (EREN executor, r9) | `eren/engines/blender.py` | `eren` |
| Queue Client | `integrations/blender/queue_client.py` | `integrations` (imports `shared` only) |
| Command queue | `%LOCALAPPDATA%\KYRON\blender\` | Runtime data |
| Bridge Server | `integrations/blender/addon/kyron_bridge/bridge_server.py` | Add-on (only place for `bpy`) |
| Adapter | `…/kyron_bridge/adapter.py` | Add-on |
| Executors | `…/kyron_bridge/executors/create.py` | Add-on |
| Contract | `shared/contracts/blender.py` (+ add-on copy, drift-tested) | `shared` |

## 03 — Environment and supported versions

Windows 11; KYRON on Python 3.12.10 (`.venv`, PyQt6 6.12.1, pytest 8.4.2). **Blender 5.1.x only** (OD-7; verified on 5.1.2, bundled Python 3.13.9). The add-on is installed by the user from `kyron_bridge.zip`.

## 04 — Interfaces and contract references

- **ADR-005 r9** §§4.2–4.8, R-1 to R-13, T-1 to T-5, D-1 to D-6, §4.8 matrix (in effect; Decision Log 1.8.0). **As corrected by r11** (CR-1 and CR-2 with CL-1 and CL-2): adopted by the Authority 2026-12-11, approved by the Owner, implemented in `b1d0ecb`. Contract version "2".
- **ADR-011** D9, D10, D11, D15, D16.
- **ADR-002 / ADR-001 V1 addenda:** approved and recorded 2026-12-12 (Decision Log 1.9.0).
- **ED-006:** queue → bridge → adapter pipeline.

## 05 — Approved scope and explicit exclusions

**In scope:** CREATE as in FR-BL-02, Blender 5.1.x, personal use.

**Excluded** (rows R-19 to R-24 were proposed and never adopted):
- Path A (generated scripts);
- delete and duplicate;
- hide, unhide, select, camera, light, modifiers;
- move, rotate, scale, and material editing of existing objects (V2, Addendum C);
- `eval` dispatch;
- launching or closing Blender;
- OBS, Godot and Premiere;
- V2/V3, commercial and cloud features.

## 06 — Test specification

| Test file | Tests |
|---|---|
| `tests/shared/test_blender_contract.py` | 36 |
| `tests/eren/execution/test_r9_alignment.py` | 12 |
| `tests/integrations/test_blender_queue_client.py` | 16 |
| `tests/integrations/test_blender_addon.py` | 22 |
| `tests/eren/engines/test_blender_executor.py` | 22 |
| `tests/eren/test_m6_fixes.py` | 13 |

The table gives the counts at `c2779a5`: 121 new tests, full suite 926. **At `b1d0ecb`:** one more file, `tests/integrations/test_blender_owner_markers.py`; full suite 959. Plus the validator (V-1 to V-7), the provenance check (`--verify-snapshots`) and the live acceptance OD-11.

## 07 — Acceptance criteria

1. The full suite passes; validator 0 findings; provenance 0 findings, from a clean export of the package commit.
2. All FR and NFR evidence is present.
3. The Project Owner hands-on test OD-11 is passed. **Met 2026-12-11;** after r11, 8 of 8 live tests passed.
4. No `bpy` outside the add-on; no `eval`/`exec` in the add-on.
5. The tests required by CR-1 and CR-2 are present and pass. **Met at `b1d0ecb`.**

## 08 — Known-risk register

| # | Risk | Mitigation |
|---|---|---|
| K-1 | One Ctrl+Z removes several consecutive commands (r9 §4.6) | **Resolved by r11** (CR-2) |
| K-2 | A rename is not a mutually exclusive claim/withdraw arbiter on Windows | **Resolved by r11** (CR-1) |
| K-3 | Objects placed at the origin may overlap | Documented; any change is a new behaviour decision |
| K-4 | `withdrawn\` files accumulate | Housekeeping item |
| K-5 | Edit-Mode undo untested; only 5.1.2 verified | Documented |
| K-7 | Reloading the add-on between marker and claim gives "outcome unknown" | By design (M-1) |
| K-8 | 10 functions in the add-on have no complete type hints (static check of 2026-12-19) | Recorded as a deviation; not corrected here |
| K-6 | Routing not production-authorized until the ADR-002/001 addenda are recorded | The addenda were recorded on 2026-12-12. Production routing still needs its own authorization |

## 09 — Rollback and recovery

- `main` (`5b1221b`) is untouched. BL-001 is not merged.
- C2 (`4fdf0a7`) is the accepted M1–M5 state. Byte-for-byte pre-M6 copies of all changed files: `KYRON_Review\M6_Blender_Preparation_2026-12-11\preservation\`.
- **After a merge:** roll back with `git revert` of `b1d0ecb`, then `c2779a5`, which needs the Project Owner's authorization.
- **Runtime:** disable the add-on in Blender; the queue folder can be emptied by the user.

## Provenance

`docs/provenance/M6-BLENDER-INTEGRATION.md` (27 entries, snapshot S-ERN-1); the manifest total is 157; 0 findings.
