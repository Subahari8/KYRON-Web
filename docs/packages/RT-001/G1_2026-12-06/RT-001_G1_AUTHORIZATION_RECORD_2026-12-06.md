# RT-001 — G1 Authorization and Stage 1 Verification Record

**Date:** 2026-12-06. **Prepared by:** Claude (implementing agent, A-6).

## 1. Authorization

**Source:** the Project Owner's instruction "KYRON_UNIFIED — Phase 1 RT-001: Two-Stage Authorization Workflow" (2026-12-06), quoted:

> "Begin Stage 1 preparation only. First verify snapshot integrity, then prepare the complete RT-001 G1 specification package. Do not begin G2 preparation yet. Do not implement code."

**Recorded as:** G1 for package RT-001 (A-4 §4.5). It authorizes **specification preparation only**.

**It does not authorize:**

- implementation;
- G2 preparation;
- any commit, merge or push;
- any change to the original repositories, the snapshots or the approved texts.

**Constraints restated by the Project Owner (verbatim):**

- "Do not merge G1 and G2 into one approval."
- "Do not bypass the Architecture Authority review."
- "Do not bypass mandatory Owner approvals."
- "Do not bypass the snapshot integrity verification."
- "Do not silently resolve governance conflicts."
- "Do not change approved architecture or specifications without the required approval."
- "Do not modify the original KYRON or ErenAI repositories."

## 2. Snapshot integrity (Blueprint §0.3, §7.1 gate into Phase 1)

| Check | Result |
|---|---|
| `tools/provenance_check.py --verify-snapshots` | "summary: 0 finding(s); 0 manifest entr(y/ies); 1397 snapshot file(s) verified", exit 0 |
| Manifests | S-ERN-1 `c838d517…` (1,083 files) and S-KYR-1 `a788f983…` (314 files), stored separately in `KYRON_UNIFIED_SOURCES\_manifests\` |

The result is identical to the step 0.9 and Phase 0 completion results.

## 3. Repository and Phase 0 evidence

| Check | Result |
|---|---|
| `KYRON_UNIFIED` HEAD | `cf657e7d7d57f70d002550439c63f1fd0965f4a1`, 1 commit, clean status before this package was written, no remote |
| `pytest` | 22 passed |
| Validator | 0 findings, 0 allowed secret markers |
| ErenAI working tree | unchanged against the integrity baseline |
| KYRON original checkout | status unchanged |
| `KYRON-rt001-implementation` | `7485b60`, status clean |

## 4. Source facts gathered (read-only)

- **RT-001 at `7485b60`:** git blobs read and hashed (`RT-001_RELOCATION_MAPPING.tsv`). The import closure was computed from the AST of the blobs.
- **RT-001 tests:** run read-only in the source worktree (`-B`, `PYTHONDONTWRITEBYTECODE=1`, `-p no:cacheprovider`) with the KYRON environment — **193 passed**. The worktree status was clean before and after.

## 5. Findings raised for decision (not resolved here)

| ID | Finding |
|---|---|
| D-1 | 193 tests at `7485b60`, against "192" in ADR-011 and the Blueprint (counted at `d14c3e0`, before the F2 regression test) |
| D-2 | RT-001 as listed in Blueprint §4A.2 is not self-contained: `startup_manager.py` imports `WindowManager` → `MainWindow` → 93 modules |
| D-3 to D-10 | Placement and recording decisions (see the specification) |

## 6. Files in this package (uncommitted)

`docs/packages/RT-001/G1_2026-12-06/`:

- this record;
- `RT-001_RELOCATION_SPECIFICATION_v1.7.0_DRAFT.md`;
- `RT-001_RELOCATION_MAPPING.tsv`;
- `RT-001_EDIT_INVENTORY.tsv`;
- `RT-001_G1_AA_REVIEW_REQUEST_2026-12-06.md`;
- `RT-001_G1_OWNER_APPROVAL_REQUEST_DRAFT_2026-12-06.md`;
- `MANIFEST_SHA256.txt`.

A copy is in `KYRON_Review\Phase1_RT-001_G1_2026-12-06\`.
