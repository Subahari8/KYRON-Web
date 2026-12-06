# Architecture Authority Review Request r3 — RT-001 G1 (final review)

**To:** ChatGPT, Architecture Authority.
**From:** Claude, implementing agent (A-6).
**Scope:** final G1 specification review. No implementation, commit or approval follows from this review; the Project Owner decides after it. This request supersedes r2 (kept unchanged).

## Documents (SHA-256 in `MANIFEST_SHA256.txt`)

| File | Status |
|---|---|
| `RT-001_RELOCATION_SPECIFICATION_v1.7.0_DRAFT_r3.md` | **Changed:** r2 plus the two corrections below |
| `RT-001_RELOCATION_MAPPING_r2.tsv`, `RT-001_EDIT_INVENTORY_r2.tsv`, `RT-001_TEST_TRACEABILITY_r2.tsv` | **Unchanged** from r2. They remain the annexes of r3 |
| `RT-001_G1_CORRECTION_REPORT_r3_2026-12-06.md` | Changes r2 → r3 |

## How your r2 findings were addressed (only these were changed)

**AA-R2-01 — sequence of the governance records.** Spec §Sequence of the governance records:
- The steps follow your order exactly: (1) AA review, (2) PO decides D-1 to D-12 and approves G1, (3) GR-1 records that actual decision, (4) GR-2 and GR-3 are prepared, reviewed by you and approved by the PO, (5) everything is in place before RT-001's G2 is requested.
- GR-1 no longer carries "PO (after AA review)" as its own approval. It records the decision and has no separate approval.
- **Two rule notes, cited:**
  - Constitution §4 says KPS approval is recorded in the package changelog. Because the historical changelog is a baseline copy, GR-1 serves as that record until the D-10 relocation record exists.
  - r2's citation of §7.4 for GR-2 was wrong. §7.4 covers ADRs and addenda; the decision takes effect on the PO's explicit approval (§4, "Any material decision"). GR-2 remains required before G2.
- No rule was found that requires a different order.

**AA-R2-02 — GR-1's authority over Blueprint R2.2.** Spec §GR-1 authority over Blueprint R2.2:
- **Established:**
  - The PO may decide the split (Constitution §3; §4 "KPS approval", "Any material decision").
  - GR-1 supersedes decision **A-8** (Owner decision record 2026-12-05, "RT-001 relocated by reuse (Blueprint §4A.2)") within GR-1's stated scope (Constitution §2 item 2).
- **Unresolved:** that Blueprint R2.2 may remain permanently uncorrected (r2's B-1). The Blueprint is a "planning document" (ED-016), not ranked in §2, and §2 says conflicts are "reported for correction".
- **The Blender precedent was cited wrongly in r2 and is withdrawn.** There, the Blueprint stayed unchanged because the final decision ("Keep Blender in Phase 7", Supplement 1) agreed with it. The move that was considered would have required "Blueprint Revision 2.3".
- The affected Blueprint passages are listed exactly.
- **New recommendation, D-12 B-3:** GR-1 takes effect on the PO's approval, and the Blueprint is corrected by Revision 2.3 in step 4, before RT-001's G2.

**Related citation correction (same subject as AA-R2-02):** r1 and r2 cited Constitution §7.5 for not editing non-ADR approved files. §7.5 covers ADR text only. The basis is now stated as the baseline manifest and the step 0.4 practice. No decision changes.

## Requested from you

1. **AA-R2-01:** close or retain, with reasons.
2. **AA-R2-02:** close or retain, with reasons. In particular: confirm or reject the bases cited, and say whether D-12 B-3 (Blueprint Revision 2.3 before RT-001's G2) is the correct treatment, or name another basis.
3. **Final G1 review** of `RT-001_RELOCATION_SPECIFICATION_v1.7.0_DRAFT_r3.md` with its r2 annexes, including the open r2 questions AA-Q1 to AA-Q3 and AA-Q5 to AA-Q8, unless already closed by your r2 review.
4. **Return** either findings, each with an ID, severity and required correction, or a clear recommendation that the Project Owner approve G1 as drafted in r3.
