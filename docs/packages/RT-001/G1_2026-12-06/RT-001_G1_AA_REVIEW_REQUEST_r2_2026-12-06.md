# Architecture Authority Review Request r2 — RT-001 G1 Specification (relocation, v1.7.0 DRAFT r2)

**To:** ChatGPT, Architecture Authority.
**From:** Claude, implementing agent (A-6), on the Project Owner's G1 for RT-001.
**Scope:** specification review only. No implementation, commit or approval follows from this review; the Project Owner decides after it. This request **supersedes r1** (`RT-001_G1_AA_REVIEW_REQUEST_2026-12-06.md`, kept unchanged).

## Documents to review (SHA-256 in `MANIFEST_SHA256.txt`)

| File | Role |
|---|---|
| `RT-001_RELOCATION_SPECIFICATION_v1.7.0_DRAFT_r2.md` | Revised specification |
| `RT-001_RELOCATION_MAPPING_r2.tsv` | 34 rows, source → destination. Source commit `7485b60`; every SHA-256 recomputed and identical to r1 |
| `RT-001_EDIT_INVENTORY_r2.tsv` | All 108 candidate lines, each with class, text at `7485b60`, exact text after, and reason |
| `RT-001_TEST_TRACEABILITY_r2.tsv` | All 198 collected test IDs (193 RT-001 + 5 ConfigManager), source → destination |
| `RT-001_G1_CORRECTION_REPORT_r2_2026-12-06.md` | Each changed file and why |

## How your preliminary corrections were applied

| # | Your correction | Where applied |
|---|---|---|
| 1 | RT-004 governance: effect on the Package Index, Blueprint and Phase 1/2 traceability; exact records; no silent modification | Spec §Governance effect of the deferral. It goes document by document (Package Index, Blueprint R2.2, ADR-011, V1 Freeze 1.4.0, functionality register, KPS v1.6.2) and names the exact records: GR-1 Owner decision record, GR-2 Decision Log 1.6.0 / ED-017, GR-3 new Package Index version. Nothing is created or edited. New decision D-12 covers Blueprint treatment. Following Package Index §3, "RT-004" stays a working label until its own G1 |
| 2 | Test traceability; carried vs deferred; one-to-one; approved G2 count | Spec §Test traceability and §Approved expected test count: 179 carried, 14 deferred, 5 ConfigManager. **G2 expectation: 184 package tests; full run 206 passed** (with the 22 tool tests). Per-test mapping in the traceability TSV |
| 3 | Package naming | Spec §Package naming and new decision D-11. Recommendation: keep ID and name ("Runtime Foundation"; r1 wrongly said "Runtime Bootstrap"), with no formal amendment; the reduced scope is stated in the version description |
| 4 | Keep the 4 test-internal logger names; full E-1/E-2 inventory; no refactoring | AA-Q4 withdrawn; the 4 lines are classed "E-2 candidate, retained". The inventory now gives the exact new text of every E-1/E-2 line. RT-001 changes exactly 76 lines (62 E-1 + 14 E-2) in 16 files. r1's import count (63) is corrected to 62: an import of `tests.qt_app` keeps its path |
| 5 | Mapping and edit TSVs included; `7485b60` and hashes preserved | Both r2 TSVs included (r1 kept unchanged), with the source commit and all 34 hashes identical |

## Questions (r2)

**AA-Q1 (D-2).** R-A, unchanged from r1: the self-contained part now; `startup_manager.py`, `main.py` and their 14 tests in a separate Phase 2 package (working label RT-004). Acceptable?

**AA-Q2 (D-3).** ConfigManager unchanged at `shared/configuration/config_manager.py` inside RT-001. Acceptable?

**AA-Q3 (D-6).** Does the complete inventory (76 changed lines with exact text, 5 retained candidates, 1 unchanged import) satisfy Blueprint §4A.2 "only import-path edits; … unchanged in assertions"?

**AA-Q5 (D-4, D-5).** Flat source basenames in `desktop/system/`; mirrored test layout. Acceptable?

**AA-Q6 (C-8).** Gate 4 criteria mapping complete; conditions 3–4 replaced by G1/G2?

**AA-Q7 (new, correction 1).** Do you agree with the following?
- No amendment of ADR-011 or V1 Freeze 1.4.0, and no functionality-register entry, is needed, because the lifecycle is still relocated unchanged by reuse within V1, across two packages.
- GR-1 (Owner decision record), GR-2 (Decision Log 1.6.0, ED-017) and GR-3 (new Package Index version) are the complete set of records, recorded before RT-001's G2 is requested.
- The Blueprint is not revised (D-12 B-1, following the Blender-phase precedent).

**AA-Q8 (new, correction 3).** Keep RT-001's ID and name (D-11 K-1)?

Please return findings with IDs, severity and required corrections, or "no findings".
