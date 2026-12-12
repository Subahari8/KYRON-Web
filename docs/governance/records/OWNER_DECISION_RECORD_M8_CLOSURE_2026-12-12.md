# Project Owner Decision Record — M8 / OBS-001 Closure (2026-12-12)

**Recorded by:** Claude, at the Project Owner's instruction. Claude records; it does not decide.

**Project Owner's closure decision (verbatim):**

> I formally close M8 / OBS-001: OBS Recording Integration, committed as `f838339bcabc2c57f15184e51c65c4bc6a3ee266` on branch `experimental/m1-m6`, with experimental acceptance dated 2026-12-12.
>
> I confirm the delivered scope and final state documented in `C7_CLOSURE_RECORD_TEMPLATE_2026-12-12.md`.
>
> I accept limitations L-1 and L-2 and acknowledge deferred items F-3, F-4, FR-OBS-09, native chapters, Premiere export, camera, OBS launch, and the OBS-001 G2 Decision Log entry. FR-OBS-09 remains subject to a future explicit scope decision and Architecture Authority D14.
>
> No merge to `main`, push, production routing, release, or M9 commencement is authorized by this closure.

## 1. What is closed

**M8 / package OBS-001 "OBS Recording Integration"** (V1 area 11, with scope amendment M8-D17, timestamp markers).
- **Committed** in **`f838339bcabc2c57f15184e51c65c4bc6a3ee266`** (C6, parent `0f6bfcc2972461017e03e83eefd04b7b2329f22b`) on `experimental/m1-m6`.
- **Closure recording:** this commit (C7). `main` is unchanged.

## 2. Gates and records

| Item | Record |
|---|---|
| Package ID, G1 | M8-D1 (b), 2026-12-11 |
| Specification | OBS-001 v0.3.2, SHA-256 `c0233cfb3b77e246fb30497def06cd8bafd8ba76dac1bb647eac6dc8d4452a79` (approved 2026-12-12) |
| Owner approvals 1–10 | `docs/governance/records/OWNER_APPROVAL_RECORD_M8_OBS-001_GOVERNANCE_2026-12-12.md` |
| G2 (retroactive) | `docs/governance/records/OWNER_DECISION_RECORD_OBS-001_G2_2026-12-12.md` |
| Experimental acceptance | 2026-12-12; record kept outside the repository: `KYRON_Review\M8_OBS_Integration_2026-12-11\OWNER_DECISION_RECORD_M8_EXPERIMENTAL_ACCEPTANCE_2026-12-12.md` |
| Decision Log | 1.9.0 (living): ED-021 (D13, deferred decision), ED-022 (D17) |
| Package Index | Revision 3: OBS-001 row, G2 granted; status wording corrected in this commit (committed in `f838339`; recorded in Decision Log 1.9.0) |
| Functionality register | Option B: R-27 included (experimental), R-28 to R-33 deferred or not carried forward |
| Verification at C6 | Clean export of `f838339`: 1,186 tests passed; validator 0 findings; provenance 0 findings |

## 3. Final state

- **Delivered** (experimental, personal use):
  - OBS connection (password from Windows Credential Manager, never logged);
  - start, stop and scene switching;
  - recording sessions;
  - timestamp markers at OBS's own recording time, stored only in `session.json`;
  - the association check of the running recording (F-1).
- **Accepted limitations:** L-1 (pause), L-2 (fast restart).
- **Deferred:**
  - F-3, F-4;
  - FR-OBS-09 recording organization (ED-021, deferred decision; Architecture Authority M8-D14 open);
  - native chapters, Premiere export, camera, OBS launch;
  - the Decision Log entry for OBS-001's G2.
- **Not production:** no merge to `main`, no production routing, no release.
- **No M9 work has started.**
