# RT-001 — G2 Readiness Record

**Date:** 2026-12-06. **Prepared by:** Claude (implementing agent, A-6), at the Project Owner's instruction ("Yes, prepare them"), for the Architecture Authority's gate verification and the Project Owner's G2 decision.
**Status:** evidence record only. It does **not** authorize implementation; it does not request or grant G2.
**Basis:**
- V1 Freeze 1.4.0 (A-4 R6) §4.5 "Readiness for G2" and §4.6 steps 4–9;
- Constitution §4 ("Implementation authorization — Gate verification by the Architecture Authority … Approved by: Project Owner, explicitly, per package");
- Definition of Done 1.1.0, "Definition of Ready".

---

## 1. Package and baseline

| Item | Value |
|---|---|
| Package | RT-001 "Runtime Foundation" |
| Approved specification | v1.7.0: `docs/packages/RT-001/G1_2026-12-06/RT-001_RELOCATION_SPECIFICATION_v1.7.0_DRAFT_r3.md`, SHA-256 `89afd7f0b732efc3c33baacfcbbc641e48eacb59bb4903e4554f384d64954c3a` (G1 approved 2026-12-06, GR-1) |
| Annexes | Mapping `cb37d11b…`, edit inventory `518ec00b…`, test traceability `83071b3d…` |
| **Recorded baseline commit** | `KYRON_UNIFIED` `main` at **`02d7f7e5424d99d56be92f29e2a89f2c225aacbe`** |
| Source | KYRON `rt001/implementation` at `7485b607a0c315fc56c07dc70f9ff0b402d45af0` (read-only) |
| Governance records in effect | GR-1 `8ed375cd…`; Decision Log 1.6.0 (ED-017) `da57b0b8…`; Package Index Revision 2 `d849c54d…`; Blueprint Revision 2.3 `705c7425…`; approval record `e164117a…` |

## 2. Readiness for G2 (A-4 §4.5)

| Item (A-4 §4.5) | Result | Evidence |
|---|---|---|
| Architecture decisions documented. ADR-005 review applies only to executor-contract packages; ADR-002 addendum applies only to routing packages | **Met** | ADR-011 R2.4 and the adopted ADR set (Decision Log 1.6.0). RT-001 defines no executor contract and implements no routing (specification §Prerequisites) |
| Specification reviewed by the Architecture Authority and approved by the Project Owner (version and SHA-256 recorded) | **Met** | GR-1 §2 |
| Repository validated: validator passes on the recorded baseline commit, output recorded here | **Met** | §4, check C3 |
| Source snapshots verified again | **Met** | §4, check C2 |
| Definition of Ready met | **Met, except the G2 item itself** | §3 |
| Coding standards: for RT-001's relocation, RT-001's approved KPS non-functional requirements and the skeleton conventions (A-7) | **Met** | Reuse only. No new code; formatting is unchanged by rule (edit classes E-1 and E-2) |
| Prerequisite decisions decided | **Met** | B-0 is this G2. The governance-record sequence (specification §Sequence, step 5) is complete: GR-1, GR-2, GR-3 and Blueprint 2.3 approved and committed or in place |
| **Architecture Authority gate verification** (A-4 §4.6 step 4; Constitution §4) | **Open** | Requested in `RT-001_G2_GATE_VERIFICATION_REQUEST_2026-12-06.md` |

## 3. Definition of Ready (DoD 1.1.0)

| DoR item | Result | Evidence |
|---|---|---|
| Approved KPS exists | Met | GR-1 |
| Implementation explicitly authorized by the Project Owner | **Open** | That is G2 itself |
| Dependencies are satisfied | Met | The 16-module closure is self-contained (specification §Dependency finding); `ConfigManager` is within the package (D-3); no reconstruction package is required first |
| Files to modify identified | Met | Specification §Files; mapping rows 1–29; §5 below |
| Acceptance criteria defined | Met | Specification §Acceptance Criteria (G2) and §Approved expected test count |
| Architecture references listed | Met | Specification §Architecture References |
| Reviewer assigned | Met | A-4 R6 §4.7: the Architecture Authority performs the per-package DoD §9 Architecture, Documentation, Code and Testing reviews (Q-A4-9), on the §4.6 step 7 review package |

## 4. Pre-implementation checks (executed 2026-12-06 09:30 UTC, read-only)

| # | Check | Result |
|---|---|---|
| C1 | `KYRON_UNIFIED` HEAD, status, remotes | `02d7f7e5…`; 0 status lines (clean, no untracked files); 0 remotes |
| C2 | `tools/provenance_check.py --verify-snapshots` | "0 finding(s); 0 manifest entr(y/ies); 1397 snapshot file(s) verified" |
| C3 | `tools/architecture_validator.py` on `02d7f7e` | "0 finding(s), 0 allowed secret marker(s)" |
| C4 | `pytest` in `KYRON_UNIFIED` | 22 passed |
| C5 | Governance baseline manifest | 46 of 46 match |
| C6 | Source blob hashes at `7485b60` vs mapping annex | 34 rows, 0 mismatches |
| C7 | Destination paths of rows 1–29, the 4 markers and `docs/provenance/RT-001.md` | 0 already present |
| C8 | Source worktree | HEAD `7485b607…`; 0 status lines |
| C9 | Source tests at `7485b60`: 193 RT-001 + 5 ConfigManager, run read-only (`-B`, no cache) | **198 passed**; worktree still clean afterwards |
| C10, C11 | ErenAI working tree; KYRON original checkout | Unchanged against their integrity baselines |

**These checks are repeated immediately before implementation starts, after G2.** Any change from these results stops the work for the Project Owner's review.

## 5. Implementation scope (from the approved specification; nothing added)

- **Create by reuse:** mapping rows 1–29.
  - 12 RT-001 source files to `desktop/system/…`;
  - `config_manager.py` to `shared/configuration/`;
  - `config/settings/settings.json`;
  - `tests/__init__.py` and `tests/qt_app.py`;
  - 13 test and helper files to `tests/desktop/system/…` and `tests/shared/configuration/`.
- **Create new:** 4 empty markers (`tests/desktop/__init__.py`, `tests/desktop/system/__init__.py`, `tests/shared/__init__.py`, `tests/shared/configuration/__init__.py`) and `docs/provenance/RT-001.md`.
- **Modify:** `docs/provenance/provenance_manifest.json` (entries only).
- **Allowed differences:** exactly the 76 RT-001 lines of `RT-001_EDIT_INVENTORY_r2.tsv`, with its exact text-after. These 13 files must be byte-identical to their sources: specification §Testing item 5.
- **Expected results:**
  - **184** package tests passed (179 RT-001 + 5 ConfigManager);
  - **206** passed in the full suite, with 0 failed, skipped or errors;
  - collected test IDs equal to the traceability annex;
  - a clean mechanical diff;
  - validator and provenance checker at 0 findings; snapshots verified; originals unchanged.
- **Excluded:**
  - mapping rows 30–34 (RT-004);
  - the `shared/configuration` combine work;
  - any behaviour change, refactoring or formatting;
  - historical records, `tools/`, `tests/tools/`, and every file committed before `02d7f7e` apart from `provenance_manifest.json`;
  - any commit, merge or push.

## 6. Rollback procedure

The specification has no rollback section. This procedure follows its §Files and §Stop Rule and A-4 §4.7 (AA-13). It **does not change the specification**.

1. **Nothing is committed during implementation.** Commits need the Project Owner's separate authorization (§4.7), so `02d7f7e` stays the last known-good state throughout.
2. **The footprint is fully enumerable:**
   - new files at the paths of §5 only;
   - one modified tracked file, `docs/provenance/provenance_manifest.json`;
   - no other tracked file changes.

   `git status` after implementation must show exactly this set; anything else is a STOP.
3. **To roll back,** restore `docs/provenance/provenance_manifest.json` to `02d7f7e` and delete exactly the new files listed in step 2 (and any empty new directories). Both actions discard work, so under A-4 §4.7 (AA-13) **each needs the Project Owner's explicit approval of that specific action** at the time. Claude proposes the exact command list and does not run it unasked. No `git reset`, `git clean`, stash or force operation is used.
4. **After rollback:** `git status` is clean at `02d7f7e`; checks C2–C5 are repeated and must give the results in §4.
5. **Unaffected by any rollback:** the source repository and worktree (read-only), the snapshots and manifests, the review folders, and all committed governance records.

## 7. Risks during implementation (from the specification's Risks, with controls)

| Risk | Control |
|---|---|
| Unintended edit beyond the inventory | Every line edit is checked against the inventory text-after; byte check for the 13 identical files; mechanical diff; STOP on deviation |
| Test collection changes when the test markers are added (D-9) | Collected IDs compared with the traceability annex; 22 tool tests must still be collected and pass |
| A ConfigManager default-path or `settings.json` effect | The depth is unchanged (`parents[2]`); covered by the 5 ConfigManager tests and the application-context tests |
| Logger and module names change (disclosed in the specification) | The expected E-2 literals are already inventoried; no other assertion changes |
| Environment drift | The Phase 0 `.venv` (Python 3.12.10, PyQt6 6.12.1, pytest 8.4.2) is used unchanged; no installation |

## 8. After implementation (not authorized by G2 alone)

1. The review package (A-4 §4.6 step 7) goes to the Architecture Authority for the DoD §9 reviews: the full diff, test commands and logs, validator, boundary, secret and provenance outputs.
2. The relocation record (decision D-10) is prepared.
3. The commit follows only with the Project Owner's explicit authorization.
