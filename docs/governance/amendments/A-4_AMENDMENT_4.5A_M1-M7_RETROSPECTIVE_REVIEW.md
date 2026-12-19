# A-4 Amendment — §4.5A Consolidated Retrospective Review for M1 to M7 (PROPOSED)

> **PENDING PROJECT OWNER APPROVAL — NOT EFFECTIVE.** After approval this text stays as it is; the Project Owner's approval record, not this banner, establishes that it is in effect.

| Field | Value |
|---|---|
| Amends | A-4 Revision 6, `docs/governance/amendments/A-4_V1_FREEZE_1.4.0_AMENDMENT_R6.md`, SHA-256 `39ab284a25a6a0bee82e43609d505cc78e10255d542ba1b7c266725f830c1111`. One section is added after §4.5; **A-4's text is not edited** |
| Revision | Draft 0.4, 2026-12-19. Replaces draft 0.3 (`42f5410729ea6e96fed037ef8fdd624ccb9894d0d67708081bb4a979b50d4a06`), which is kept in `reviewed_r0.3\`, draft 0.2 (`1365f5d76f193a3b83bd9896335ea82762bede46831a870da9a05b64d34ab019`), which is kept in `reviewed_r0.2\`, and draft 0.1 (`6b21e1de35da31f7370ed7c5203c03fbe0b676ceffbf3dca8b3bc4e36e4c223f`), which is kept in `V1_Scope_Decisions_2026-12-19\` |
| Drafted by | Claude (A-6), for the Project Owner |
| Authority position | Q9: "APPROVED IN PRINCIPLE — OWNER AMENDMENT REQUIRED" (`docs/governance/records/AA_RULING_RECORD_V1_SCOPE_AND_ADDENDUM_C_2026-12-19.md`). Review of draft 0.2: **APPROVED WITH REQUIRED CORRECTIONS** (as relayed, 2026-12-19; `AA_RULING_RECORD_A-4_AMENDMENT_4.5A_2026-12-19.md`). The one required correction, item 7, is applied word for word. The Authority's final clarification on the experimental status (same date and record, §4) is added at the end of item 7, word for word. **This is not Project Owner approval** |
| Effective | Only when the Project Owner approves this exact file by its SHA-256 and the approval is recorded in the Architecture Decision Log (Constitution §4, governance documents) |
| Evidence | `M1-M7_EVIDENCE_INVENTORY.md`, `M1-M7_IMPLEMENTATION_FILES_SHA256.md` |

## 1. Reason

M1 to M7 were built under recorded experimental bypasses. None has passed all the gates of A-4 §4.5. On 2026-12-11 the Authority ruled that one baseline decision may not replace those gates, and left open "a properly governed amendment to the gate policy". This amendment allows **one review with seven separate assessments and seven separate decisions.**

## 2. Proposed wording

The text between the lines is the whole amendment.

---

**§4.5A Consolidated retrospective review for M1 to M7**

1. **Scope.** This section applies only to these modules, as built on `experimental/m1-m6`:

   | Module | As-built commit |
   |---|---|
   | M1 Boot and Foundation; M2 Desktop UI Core; M3 EREN Core and Facade; M4 Mission Manager; M5 Read-only File Discovery | `4fdf0a7253d51a46b7c2efa1f38d0f7d53c87177` |
   | M6 Blender Integration (CREATE) | `c2779a5f9298657e888e93b61396865319d38200` and `b1d0ecb58483640b2158772c9d2d922656d1809e` |
   | M7 Godot Integration | `0f6bfcc2972461017e03e83eefd04b7b2329f22b` |

   Every other package follows §4.5 unchanged. This section sets no precedent.

2. **What is permitted.** One consolidated retrospective review may cover M1 to M7 in place of seven separate review cycles.

3. **Separate assessment.** The review contains one entry for each module. Each entry records:
   1. the module's identity;
   2. its package identity, where one exists, or "not assigned";
   3. the as-built specification, with its SHA-256;
   4. the implementation file list, with the SHA-256 of each file;
   5. the provenance evidence;
   6. the automated test results;
   7. the manual acceptance evidence;
   8. the known defects, limitations and exceptions;
   9. the Architecture Authority's disposition;
   10. the Project Owner's explicit approval or rejection.

4. **Missing evidence.** Evidence that does not exist is recorded as missing. Evidence made during the review carries its real date and is marked as retrospective.

5. **Separate decisions.** The Architecture Authority gives a disposition for each module. After that, the Project Owner approves or rejects each module by name. No module is approved by implication, by silence, or by the approval of another module. A rejected or undecided module does not block the others.

6. **No backdating.** Every decision carries the date on which it is made. The records continue to state that the module was implemented under an experimental bypass and which gates of §4.5 it had not passed at that time.

7. **Effect of an approval.** An approval under this section constitutes the Project Owner's acceptance of the module, as built, following retrospective review, notwithstanding the historical non-completion of applicable §4.5 gates. It does not deem any missed gate to have been passed, does not grant G1 or G2, and authorizes no implementation. From the date of that approval, the module is no longer classified as experimental and its status becomes 'Retrospectively approved — as built'. For M1 to M5, this supersedes the experimental-status condition in AD-0. Historical non-completion of applicable G1/G2 gates remains recorded and is not treated as having been passed.

8. **Acceptance and closure.** The Project Owner's earlier hands-on acceptance is evidence. It is neither an approval under this section nor a formal closure. A module is formally closed only if the Project Owner says so expressly for that module.

9. **Package identity.** This section assigns no package ID. A module without an ID is recorded as "not assigned". An ID is assigned only by a separate, explicit Project Owner decision.

10. **GD-001.** M7 keeps its actual status until its own entry is decided: package ID and G1 granted on 2026-12-11; specification not approved; G2 not granted; closure not recorded.

11. **As built.** The review changes no source code or tests. A defect or a needed change is recorded, and any correction goes to a package under §4.5.

12. **Later packages.** Changes that later packages made to these files are covered by those packages' own approvals. Closed packages stay closed.

13. **Not included.** This section authorizes no commit, merge, push, tag, release or production routing.

---

## 3. What stays in force

§4.5 for every other package; §4.6 step 7 and §4.7 (the Authority's Architecture, Documentation, Code and Testing reviews); §4.7A; §4.8 rules 1 to 13; the AD-0 ruling, as history.

## 4. Decision requested from the Project Owner

The Authority has reviewed the wording. Approve, approve with changes, or reject this exact file. **Approval permits the review to be prepared.** It approves no module, package ID, specification, G1 or G2.
