# RT-001 — Relocation Record (decision D-10)

**Date:** 2026-12-06. **Prepared by:** Claude (implementing agent, A-6).
**Status:**
- implementation complete and verified;
- **uncommitted**: the commit needs the Project Owner's explicit authorization;
- the KPS v1.7.0 changelog entry required by D-10 is in §8.

## 1. Package and approvals

| Item | Reference |
|---|---|
| Package | RT-001 "Runtime Foundation" (ID and name kept, D-11) |
| Specification | v1.7.0: `docs/packages/RT-001/G1_2026-12-06/RT-001_RELOCATION_SPECIFICATION_v1.7.0_DRAFT_r3.md`, SHA-256 `89afd7f0b732efc3c33baacfcbbc641e48eacb59bb4903e4554f384d64954c3a`; annexes: mapping `cb37d11b…`, edit inventory `518ec00b…`, test traceability `83071b3d…` |
| G1 | Owner decision record `docs/governance/records/OWNER_DECISION_RECORD_RT-001_G1_2026-12-06.md` (`8ed375cd…`, GR-1); Decision Log 1.6.0, ED-017 (`da57b0b8…`); Package Index Revision 2 (`d849c54d…`); Blueprint Revision 2.3 (`705c7425…`); approval record `docs/governance/records/OWNER_APPROVAL_RECORD_RT-001_GOVERNANCE_RECORDS_2026-12-06.md` (`e164117a…`). Committed in `062adfc` and `02d7f7e`, except Blueprint 2.3, which is kept in the review folder |
| G2 readiness | `docs/packages/RT-001/G2_READINESS_2026-12-06/RT-001_G2_READINESS_RECORD_2026-12-06.md` (`87535a0edbe1fa05d59343c15d92d56a11b852b96d25516f67d9f40c97956893`) and the gate-verification request (`a6161416…`) |
| AA gate verification | "gate verification passed — recommend G2 for RT-001 v1.7.0 at baseline 02d7f7e." (as relayed by the Project Owner) |
| G2 | Project Owner, 2026-12-06, quoted verbatim in `docs/provenance/RT-001.md` |
| DV-1 | `docs/packages/RT-001/G2_2026-12-06/RT-001_DV-1_DEVIATION_RECORD_DRAFT_2026-12-06.md` (`59283ed2…`); approved by "Approve DV-1", recorded in `RT-001_DV-1_APPROVAL_RECORD_2026-12-06.md` (`e3b1fbc2…`) |
| AA DoD §9 reviews | Architecture, Code, Testing and Documentation: **PASS recommended** (as relayed by the Project Owner, 2026-12-06). The Architecture Authority's review text is not held in this repository |

## 2. Scope implemented

- **Source:** KYRON `7485b607a0c315fc56c07dc70f9ff0b402d45af0`, read-only. **Destination baseline:** `02d7f7e5424d99d56be92f29e2a89f2c225aacbe`.
- **Reused (mapping rows 1–29):** 12 RT-001 source files → `desktop/system/…`; `ConfigManager` → `shared/configuration/config_manager.py`; `config/settings/settings.json`; `tests/__init__.py`; `tests/qt_app.py`; 13 test and helper files → `tests/desktop/system/…` and `tests/shared/configuration/`. Per-file source and destination paths and SHA-256 values are in `docs/provenance/RT-001.md` and the mapping annex.
- **Edits:** exactly the **76** inventoried lines (62 E-1 import paths, 14 E-2 module-path literals) in 16 files. The other 13 reused files are byte-identical to their sources.
- **New:** 4 empty test package markers; `docs/provenance/RT-001.md` (`2b18229a…`).
- **Modified tracked files:**
  - `docs/provenance/provenance_manifest.json`: 29 `reuse` entries (`8ccd22c2…`);
  - `tests/tools/test_provenance_check.py`: line 175 only, `== 0` → `== 29`, under DV-1 (`896a60d0…` → `066d1cc4…`).
- **Deferred, not removed:** `core/startup/startup_manager.py`, `main.py`, their 14 tests, and FR-020/FR-021 move to the planned Phase 2 package (working label RT-004; GR-1 D-2).

## 3. Verification (executed 2026-12-06)

| Check | Result |
|---|---|
| Pre-implementation checks C1–C11 | All matched the readiness record. The only difference was the 3 readiness files, untracked at that point |
| Full suite (`python -B -m pytest -q`) | **206 passed**, 0 failed, 0 skipped, 0 errors |
| RT-001 package tests (`tests/desktop tests/shared`) | **184 passed** (179 RT-001 + 5 ConfigManager) |
| Tool tests | 22 passed |
| Test-ID traceability | 184 of 184 destination IDs collected, plus only the 22 tool tests |
| Mechanical diff against `7485b60` | 76 of 76 inventoried edits; 13 of 13 files byte-identical; no other change |
| `tools/architecture_validator.py` | 0 findings, including the D4 boundaries and the secret scan |
| `tools/provenance_check.py --verify-snapshots` | 0 findings; 29 entries; 1,397 snapshot files verified |
| Governance baseline | 46 of 46 match |
| Originals | KYRON source worktree clean at `7485b60`; ErenAI and the KYRON original unchanged |

**Evidence package:** `KYRON_Review\Phase1_RT-001_G2_IMPLEMENTATION_2026-12-06\` (19 files; `MANIFEST_SHA256.txt` `8e045160…`; index `00_REVIEW_PACKAGE_INDEX.md`).

## 4. Deviation

**DV-1** (approved): the only exception to the specification's protected-file scope. It covers one line of `tests/tools/test_provenance_check.py`. The specification v1.7.0 text is unchanged.

**Maintenance rule (DV-1 §4):** any later package that changes the number of provenance entries updates this literal in the same change and lists the file in its specification.

## 5. Observable changes (disclosed in the specification)

- Module paths, exception `__module__` values and logger names change from `core.…` to `desktop.system.…` and `shared.configuration.…`.
- No behaviour change.
- No runnable entry point exists until RT-004 (`main.py`).

## 6. Remaining limitations and open items

1. **Commit:** pending the Project Owner's authorization.
2. **Decision Log entry (D-10):** D-10 requires "a Decision Log entry" at G2 completion. It needs a new Decision Log version, prepared for Architecture Authority review and Project Owner approval (as for 1.6.0). **Not yet prepared.**
3. **AA review texts:** the gate verification and the DoD §9 PASS recommendation are held only as relayed by the Project Owner.
4. **RT-004:** the startup and entry-point package has no ID yet (assigned at its G1). It needs the `desktop/ui` package that provides `ThemeManager`, `WindowManager` and `MainWindow`.
5. **Codex's final audit** (A-4 §4.7A) comes after the whole reconstruction; it is not a gate for RT-001.

## 7. Rollback

Readiness record §6, as extended by DV-1 §4.3: until the commit, any rollback restores the 2 modified tracked files to `02d7f7e` and deletes the listed new files. Each action needs the Project Owner's explicit approval.

## 8. Changelog entry (KPS v1.7.0; the historical `10_CHANGELOG.md` is not edited, D-10)

| Version | Date | Status | Description |
|---|---|---|---|
| 1.7.0 | 2026-12-06 | G1 approved; G2 authorized; implemented and verified; commit pending Owner authorization | Relocation to `KYRON_UNIFIED` by reuse from `7485b60`: paths only (76 inventoried edits), plus the move of FR-020/FR-021 to the planned Phase 2 package (GR-1 D-2); 179 of 193 RT-001 tests carried; DV-1 applied. This record and GR-1 govern |
