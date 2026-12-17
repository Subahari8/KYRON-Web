# Project Owner Decision Record — EX-004 G1 (2026-12-17)

**Recorded by:** Claude, at the Project Owner's instruction. Claude records; it does not decide.

**Question put to the Project Owner:** "Accept the recommended M12 options and grant G1 for EX-004?"

**Project Owner's answer (verbatim):** "Accept all, grant G1"

**G1 as granted** (the proposed statement in `KYRON_Review\M12_Web_Commands_2026-12-17\M12_PREPARATION_PACKAGE_EX-004_2026-12-17.md` §4, SHA-256 `f50242c76b5729903ded3008b184ce10e6b5690633a75523af44424c329c661a`, which the answer adopts):

> "I accept the recommended options M12-D1 to M12-D7 and grant G1 for package EX-004 "Web Commands" (M12), assigning the package ID EX-004. I authorize recording Package Index Revision 7 (PACKAGE_INDEX_PROPOSED_REVISION_7_EX-004.md, SHA-256 5fb12d6106f4b6691e8e295176dcef3ad0ccb4d23c73bb1ce417bfe06a6e9e4f) with the G1 date, and the G1 decision record, in the working tree, and I declare Revision 7 approved as recorded. G1 does not approve the specification and does not authorize implementation, G2, commits, merges or pushes."

## Owner decisions (option (a) of each, package §2)

| # | Decision |
|---|---|
| M12-D1 | Normal gates, as for M9–M11 |
| M12-D2 | The list starts with Google, YouTube, ChatGPT, Gmail, Instagram and Facebook; the user can edit it |
| M12-D3 | "open / launch / start <site>"; "search google for …", "search youtube for …", "search for … on google / youtube" |
| M12-D4 | `%LOCALAPPDATA%\KYRON\web.json`, created once, never overwritten |
| M12-D5 | Addresses typed into a request are refused, with an explanation |
| M12-D6 | Only normal `https` websites: no `http`, files, IP addresses or home-network devices |
| M12-D7 | Package ID EX-004 |

## Basis

| Item | Reference |
|---|---|
| Gate rule | A-4 R6 §4.5 (G1, specification authorization) |
| Readiness | EX-001 to EX-003 are used in S-KYR-1 `docs/Engineering/09_DEPENDENCY_MATRIX.md`; source snapshots verified (provenance 0 findings, 1,397 files), validator 0 and 1,500 tests passed at `27a8c84`; no new dependency; no open B-decision |
| Specification (not approved by G1) | `EX-004_SPECIFICATION_DRAFT_v0.1.0.md`, SHA-256 `55601fdc7d05ac0c6d74c5f8d96bd387c6b3492cc6e991577a1159527bb30d7b` |

## Effect

- **Package ID EX-004 is assigned** to "Web Commands" (V1 area 8), M12, and **G1 is granted**.
- **Package Index Revision 7** (`docs/governance/PACKAGE_INDEX_R7.md`, SHA-256 `531de5d7bb8269d11b280ce4cc0b6c8861ace0b1a219dd8db3863583a951edf0`) is recorded (the proposal with only the G1 date filled in), **declared approved as recorded, and in effect**. Revision 6 (`bbe1a24140edacf923b75b1e0f69bad90b38e0332eac1a610f606981e3e5b428`) is unchanged, as history.
- **Next:** the Architecture Authority's specification review (AA-W1 to AA-W5), then the Owner's specification approval, then G2.

**Not authorized:** specification approval, implementation, test code, G2, commit, merge, push.
