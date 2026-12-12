# Project Owner Decision Record — PR-003 G1 (2026-12-12)

**Recorded by:** Claude, at the Project Owner's instruction. Claude records; it does not decide.

**Question put to the Project Owner:** "Grant G1 for PR-003 as proposed?"

**Project Owner's answer (verbatim):** "Grant G1"

**G1 as granted** (the proposed statement in `KYRON_Review\M11_Premiere_Launch_2026-12-12\M11_PREPARATION_PACKAGE_PR-003_2026-12-12.md` §3, SHA-256 `0bdd3b893184cd8aa11ae61dc2416edfdc2d6a491c3effb802dac6bfd784a710`, which the answer adopts):

> "I grant G1 for package PR-003 "Premiere Launch" (M11), assigning the package ID PR-003, under my decisions M11-D1 to M11-D7. I authorize recording Package Index Revision 6 (PACKAGE_INDEX_PROPOSED_REVISION_6_PR-003_2026-12-12.md, SHA-256 07ae85010a98a343f06c9e883b1ee3744e3343399a869817a4d7f0a927b9b3f4) with the G1 date, and the G1 decision record, in the working tree, and I declare Revision 6 approved as recorded. G1 does not approve the specification and does not authorize implementation, G2, commits, merges or pushes."

## Basis

| Item | Reference |
|---|---|
| Gate rule | A-4 R6 §4.5: G1 (specification authorization) |
| Owner decisions | M11-D1 to M11-D7 ("Accept all", 2026-12-12), listed in the package §2; readiness package `M11_READINESS_AND_INITIATION_PACKAGE.md` §3 |
| G1 readiness | Package ID PR-003 (PR = area 12; PR-001 and PR-002 used in S-KYR-1 `docs/Engineering/09_DEPENDENCY_MATRIX.md`); ErenAI sources match the S-ERN-1 manifest; dependencies identified (ADR-011 D10/D11, ADR-001 r3, ADR-005 r11, ADR-002 r4); no open B-decision |
| Specification (not approved by G1) | `KYRON_Review\M11_Premiere_Launch_2026-12-12\PR-003_SPECIFICATION_DRAFT_v0.1.0.md`, SHA-256 `ead55e3095a06037f978e6a525d9f096415d944f84f698b2082506dbdb65af3e` |

## Effect

- **Package ID PR-003 is assigned** to "Premiere Launch" (V1 area 12), M11.
- **G1 is granted:** the specification, provenance plan and test plan may be prepared and revised.
- **Package Index Revision 6** is recorded (`docs/governance/PACKAGE_INDEX_R6.md`: the proposal with the G1 date filled in, nothing else changed) and **declared approved as recorded, in effect**. Revision 5 (`6f0a395868b6134ab5bee17887b12287b3d1303ccc9b009fdf7660124329c3bf`) and earlier revisions remain unchanged as history.
- **Next:** verification V-1 (whether Premiere opens a `.prproj` passed on its command line); the Architecture Authority's review (AA-P1 to AA-P5); then the Owner's specification approval (version and SHA-256); then G2.

**Not authorized:** specification approval, implementation, test code, G2, commit, merge, push.
