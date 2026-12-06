# RT-001 G1 — Correction Report r2

**Date:** 2026-12-06. **Prepared by:** Claude.
**Trigger:** the Architecture Authority's preliminary review of DRAFT r1: corrections 1–5, relayed by the Project Owner.
**Constraints kept:**
- Everything is uncommitted, and no code was written or implemented.
- No approved governance document was modified, and no r1 file was modified.
- The original repositories were only read.

## New files (r1 files kept unchanged)

| File | Reason |
|---|---|
| `RT-001_RELOCATION_SPECIFICATION_v1.7.0_DRAFT_r2.md` | Revised specification (corrections 1–5) |
| `RT-001_RELOCATION_MAPPING_r2.tsv` | Correction 5. The same 34 rows, source commit `7485b60` and SHA-256 values as r1; the generator recomputed each hash from the git blob and asserted equality with r1. Added columns: row, phase, tests_collected |
| `RT-001_EDIT_INVENTORY_r2.tsv` | Corrections 4 and 5. All 108 lines now carry a class (E-1 / E-2 required / E-2 candidate, retained / No change / E-1 with target set at RT-004's G1), the **exact text after the edit**, and the reason. The generator stops on any unclassified line |
| `RT-001_TEST_TRACEABILITY_r2.tsv` | Correction 2. 198 collected test IDs (193 RT-001 + 5 ConfigManager) mapped one-to-one to destination IDs, with package and category |
| `RT-001_G1_AA_REVIEW_REQUEST_r2_2026-12-06.md` | Supersedes the r1 request. Maps each correction to where it was applied. AA-Q4 withdrawn; AA-Q7 and AA-Q8 added |
| `RT-001_G1_OWNER_APPROVAL_REQUEST_DRAFT_r2_2026-12-06.md` | Keeps the draft approval request consistent with D-11, D-12, the expected G2 count and the GR records |
| `RT-001_G1_CORRECTION_REPORT_r2_2026-12-06.md` | This report |
| `MANIFEST_SHA256_r1.txt` | An unchanged copy of the r1 manifest, kept before the manifest was regenerated |

## Changed file

| File | Change |
|---|---|
| `MANIFEST_SHA256.txt` | Regenerated to cover every file in the package (r1 and r2) |

## Specification changes, r1 → r2

| Section | Change | Correction |
|---|---|---|
| Header, Document Information | r2 status line. Package name corrected to "Runtime Foundation" (r1 said "Runtime Bootstrap", which was wrong), with the reduced scope stated | 3 |
| Version rule | Points to the new governance section | 1 |
| Dependent Packages | "RT-004" is a working label; its ID is assigned at its own G1 (Package Index §3) | 1 |
| Files | Refers to the mapping r2 TSV; hashes confirmed identical | 5 |
| Edit classes | Counts corrected: RT-001 E-1 62 (r1: 63), RT-004 18 + 4 (r1: 24). Added the classes "E-2 candidate, retained" (5) and "No change" (1 / 2). Module-prefix table. Exact text-after in the inventory. Total: 76 changed RT-001 lines in 16 files | 4 |
| E-2 retained | The 4 test-internal logger names are kept unchanged per the Architecture Authority; AA-Q4 withdrawn | 4 |
| RT-004 E-2 | Marked "recorded for completeness, not authorized by this package" | 1, 4 |
| Testing | New §Test traceability (179 carried / 14 deferred / 5 ConfigManager / 22 tools) and §Approved expected test count (184 package tests; full run 206). Items 2–3 tied to the traceability and inventory TSVs | 2 |
| G1 acceptance criteria | D-1 to D-12; added G1-11 (governance records) and G1-12 (traceability and count) | 1, 2 |
| Decisions | D-2 recommendation refers to GR-1 to GR-3. D-6 restated against the complete inventory. **New D-11** (package name) and **D-12** (Blueprint treatment) | 1, 3, 4 |
| New §Governance effect of the deferral | Document-by-document effect, and the exact records GR-1 (Owner decision record), GR-2 (Decision Log 1.6.0, ED-017) and GR-3 (Package Index new version), with timing: before RT-001's G2 is requested | 1 |
| New §Package naming | Reasons for keeping the ID and name; proposed name of the deferred package | 3 |
| Review Checklist | Points to the r2 AA request | — |

## Corrections to r1 facts disclosed

1. Package name: "Runtime Foundation", not "Runtime Bootstrap".
2. E-1 import counts: RT-001 62, not 63; RT-004 18 plus 4, not 24. r1 counted imports of `tests.qt_app` and `main`, which keep their paths.

## Verification

All checks were run after r2 was written:
- every spec hash prefix matches the TSV;
- no control characters in any file;
- the manifest verifies, including the review-folder copy;
- `KYRON_UNIFIED`: `pytest` 22 passed; the validator reports 0 findings; the snapshots verify (1,397 files);
- HEAD is still `cf657e7`, and the only untracked item is this package folder;
- the originals are unchanged.
