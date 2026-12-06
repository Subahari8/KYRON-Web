# RT-001 G1 — Correction Report r3

**Date:** 2026-12-06. **Prepared by:** Claude.
**Scope:** only the Architecture Authority's r2 findings AA-R2-01 and AA-R2-02, plus the directly related citation correction below.
**Not done:**
- no code written or changed, and no commit, merge, push or tag;
- no approved governance document modified;
- no r1 or r2 file modified;
- no change to the relocation design, the TSV annexes, or decisions D-1 to D-11.

## Files

| File | Change | Reason |
|---|---|---|
| `RT-001_RELOCATION_SPECIFICATION_v1.7.0_DRAFT_r3.md` | New (copy of r2 with the edits below) | AA-R2-01, AA-R2-02 |
| `RT-001_G1_AA_REVIEW_REQUEST_r3_2026-12-06.md` | New | Final-review request; asks the AA to close or retain both findings |
| `RT-001_G1_CORRECTION_REPORT_r3_2026-12-06.md` | New | This report |
| `MANIFEST_SHA256_r2.txt` | New: an unchanged copy of the r2 manifest | Keeps r2's manifest |
| `MANIFEST_SHA256.txt` | Regenerated | Covers all package files |

## Specification edits, r2 → r3

| Location | Edit | Finding |
|---|---|---|
| Header | r3 revision note (r2 SHA-256 cited) | — |
| Version rule; D-10 row; governance-section intro | Constitution §7.5 citation replaced: §7.5 covers ADR text; non-editing of approved files rests on the baseline manifest and the step 0.4 approval record §3 | AA-R2-02 (accuracy of cited authority) |
| D-12 row | Options B-1/B-2/B-3. **B-1 marked UNRESOLVED.** r2's recommendation of B-1 and its Blender precedent withdrawn; **B-3 recommended** | AA-R2-02 |
| Effect table, Blueprint row | Treatment now points to the authority section instead of asserting B-1 | AA-R2-02 |
| Records table | GR-1: created **after** the PO's G1 decision; no separate approval (it records the decision). GR-2: "takes effect (§7.4)" removed; GR-2 is a log entry. GR-2/GR-3 timing: step 4 | AA-R2-01 |
| "Order" paragraph | Replaced by **§Sequence of the governance records** (steps 1–5, as the AA specified) with two cited rule notes (§4 KPS-approval recording; §7.4 scope) | AA-R2-01 |
| New **§GR-1 authority over Blueprint R2.2** | The affected passages listed. Established: §3, §4, §2 item 2 with A-8. Unresolved: B-1. Blender precedent analysed and found not to apply. B-3 explained | AA-R2-02 |

## Corrections to earlier drafts disclosed

1. **Blender precedent (r2, D-12):** misapplied. In that case the Blueprint stayed unchanged because the final decision matched it.
2. **Constitution §7.4 (r2, GR-2):** misapplied. It covers ADRs and addenda.
3. **Constitution §7.5 (r1 and r2):** cited for approved non-ADR files, which it does not cover.

## Effect on the draft Owner approval request

`RT-001_G1_OWNER_APPROVAL_REQUEST_DRAFT_r2_2026-12-06.md` is kept unchanged. It is superseded on two points, and the final request, issued after the AA's final review, will reflect both:
- D-12 is now B-3;
- the GR line becomes "GR-1 records your decision; GR-2, GR-3 and Blueprint Revision 2.3 are prepared for AA review and your approval".

## Verification

Recorded in the closing report of this step:
- the manifest verifies, including the review-folder copy;
- the r1 and r2 files are unchanged against the r2 manifest;
- no `.py` file was created or changed;
- `KYRON_UNIFIED` HEAD is still `cf657e7`, with no new commit.
