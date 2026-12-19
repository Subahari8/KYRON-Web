# Architecture Authority Ruling Record — A-4 Amendment §4.5A (2026-12-19)

**Recorded by:** Claude (A-6). Draft record; not placed in the repository.
**Reviewed document:** `A-4_AMENDMENT_4.5A_M1-M7_RETROSPECTIVE_REVIEW_DRAFT_r0.2.md`, SHA-256 `1365f5d76f193a3b83bd9896335ea82762bede46831a870da9a05b64d34ab019` (kept in `reviewed_r0.2\`).
**Disposition:** **APPROVED WITH REQUIRED CORRECTIONS.** It is not Project Owner approval.
**Form of the relay:** by the Project Owner, 2026-12-19. The Authority's own full text was not supplied. The text below is the Project Owner's message, word for word.

## 1. Relay (verbatim)

~~~~text
The Architecture Authority has reviewed:
`A-4_AMENDMENT_4.5A_M1-M7_RETROSPECTIVE_REVIEW_DRAFT_r0.2.md`
Authority disposition: APPROVED WITH REQUIRED CORRECTIONS.
C1 — Package identity:
Approved. M1–M6 may retain the factual status "Not assigned". Do not invent package IDs.
C2 — Retrospective approval:
Approved with clarification.
Replace §4.5A item 7 with this exact wording:
"7. Effect of an approval. An approval under this section constitutes the Project Owner's acceptance of the module, as built, following retrospective review, notwithstanding the historical non-completion of applicable §4.5 gates. It does not deem any missed gate to have been passed, does not grant G1 or G2, and authorizes no implementation."
TASKS:

1. Create revision 0.3 of the amendment.
2. Preserve all other approved wording unchanged.
3. Record the Authority's disposition accurately.
4. Verify compatibility with A-4 Revision 6 and the Constitution.
5. Verify that the M1–M7 evidence inventory remains consistent.
6. Calculate the new SHA-256.
7. Update the manifest.
8. Report the exact changes and verification results.

STRICT LIMITS:

* Do not modify A-4 itself.
* Do not modify any other controlling governance document.
* Do not create package IDs.
* Do not grant G1 or G2.
* Do not approve any module.
* Do not begin the retrospective review.
* Do not modify source code or tests.
* Do not commit, merge, push or tag.

STOP after preparing revision 0.3 and wait for the Project Owner's approval.
~~~~

## 2. Application

| Point | Ruling | Applied |
|---|---|---|
| C1, package identity | Approved. "Not assigned" may stay for M1 to M6; no package IDs are invented | No change: items 3.2 and 9 already say this |
| C2, retrospective approval | Approved with clarification; item 7 replaced | `A-4_AMENDMENT_4.5A_M1-M7_RETROSPECTIVE_REVIEW_DRAFT_r0.3.md`, item 7, word for word |

## 3. Not decided by this ruling

Project Owner approval of the amendment; any module's disposition; package IDs; G1; G2; the start of the review.

---

## 4. Final clarification ruling (2026-12-19), appended

**This section is a separate, later ruling.** §1 to §3 above are unchanged.

**Subject:** the status of a module approved under §4.5A, asked in `AA_CLARIFICATION_REQUEST_4.5A_EXPERIMENTAL_STATUS_2026-12-19.md` (SHA-256 `34c7d13671d03cb34643b14e5aeb42e0634e9bb50c85ffcb13c144f209db4997`) about revision 0.3 (SHA-256 `42f5410729ea6e96fed037ef8fdd624ccb9894d0d67708081bb4a979b50d4a06`).
**Form of the relay:** by the Project Owner, 2026-12-19. The Authority's own full text was not supplied. The text below is the Project Owner's message, word for word.

~~~~text
The Architecture Authority has issued its final clarification on A-4 §4.5A revision 0.3.
Prepare revision 0.4 using the following exact sentence in item 7:
"From the date of that approval, the module is no longer classified as experimental and its status becomes 'Retrospectively approved — as built'. For M1 to M5, this supersedes the experimental-status condition in AD-0. Historical non-completion of applicable G1/G2 gates remains recorded and is not treated as having been passed."
REQUIREMENTS:

1. Preserve all other approved amendment wording.
2. Apply the clarification to M1–M7.
3. Preserve the different historical G1/G2 status of each module.
4. Preserve the distinction between retrospective acceptance and formal closure.
5. Record the Authority clarification as a separate dated ruling.
6. Update the supporting review procedure and manifest.
7. Calculate and verify all SHA-256 hashes.

PREPARE THE NEXT GOVERNANCE STEP AT THE SAME TIME:
Draft the Decision Log update that records:

* Owner approval of A-4 §4.5A revision 0.4 (pending).
* The Authority's consolidated clarification.
* The effective-date condition.
* The fact that no module is yet approved or closed.

Do not create another Authority clarification request. The Authority has already ruled on these questions.
STRICT LIMITS:

* Do not modify A-4 itself.
* Do not place controlling documents in the repository.
* Do not commit or push.
* Do not create package IDs.
* Do not grant G1 or G2.
* Do not begin the M1–M7 retrospective review.
* Do not modify code or tests.

FINAL REPORT:
Return:

1. Revision 0.4.
2. Complete SHA-256.
3. Updated Authority ruling record.
4. Proposed Decision Log update and SHA-256.
5. Verification results.
6. Any genuine unresolved blocker.

STOP for Project Owner approval.
Do not initiate another review cycle unless a genuine contradiction or new evidence requires it.
~~~~

| Subject | Clarification as relayed | Applied in |
|---|---|---|
| Classification after approval | The module is no longer experimental from the date of its approval | `A-4_AMENDMENT_4.5A_M1-M7_RETROSPECTIVE_REVIEW_DRAFT_r0.4.md`, item 7 |
| Status name | "Retrospectively approved — as built" | Item 7 |
| AD-0 | For M1 to M5, its experimental-status condition is superseded. AD-0's text stays as history | Item 7 |
| M1 to M7 | The clarification applies to all seven | Item 7, read with items 1 and 10 |
| G1 and G2 | Historical non-completion stays recorded and is not treated as passed. Each module keeps its own G1 and G2 history | Items 6, 7 and 10 |
| Acceptance and closure | They stay distinct | Item 8, unchanged |

**Not decided by this ruling:** Project Owner approval of the amendment; any module's disposition, approval or closure; package IDs; G1; G2; the start of the review.
