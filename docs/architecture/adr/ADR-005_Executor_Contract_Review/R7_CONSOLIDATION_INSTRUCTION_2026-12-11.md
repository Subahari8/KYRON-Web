KYRON Desktop V1 — FINAL CONSOLIDATED ADR-005 REVISION (r7)
Objective
Prepare ADR-005 Executor Contract Review r7 as the final consolidated correction revision.
We are closing this review. Do not create another incremental revision cycle. Incorporate every accepted Architecture Authority (AA) decision, technical clarification, reference correction, and consistency fix in one pass.
The r7 document must be internally consistent, complete, and ready for final AA verification and subsequent Project Owner decision.
Authoritative inputs
Use the actual files:

1. `EXECUTOR_CONTRACT_REVIEW_ADR-005_DRAFT_2026-12-11_r6.md`
2. `ADR-005_r5_to_r6_CHANGELOG.md`
3. `ADR-005_r6_VERIFICATION_REPORT.md`
4. `AA_DECISION_PACKAGE_ADR-005_r5_REVIEW_2026-12-11.md`

The AA decision package has SHA-256:
`7ff8bd6b32f26f7907ccb5706de2ac45447d42d9c904255a70978ba43a9d489f`
If any source is unavailable or its hash does not match, stop and report the discrepancy. Do not reconstruct missing decisions.
PART A — APPLY ALL FINAL AA DECISIONS
1. AQ-1 through AQ-10
Preserve all ten AA decisions recorded in r6 §5.1.

* Do not reopen or reinterpret settled decisions.
* Preserve the exact r5 question wording.
* Preserve accepted positions and required-change classifications.
* Maintain traceability to the affected clauses.
* Do not claim the AA decisions themselves constitute Project Owner approval.

2. G-1 and G-2
Preserve both as accepted and resolved.
G-1
Absence of a command file is not proof that it was never published. Ambiguous publication must remain `OUTCOME_UNKNOWN` unless positive evidence establishes non-publication.
G-2
`FAILED` with `partial=NO` means no scene changes from this action remain after the post-check. It does not mean no transient change occurred.
Do not reopen these decisions.
3. PC-1 through PC-10 — ACCEPTED
Apply the proposed technical clarifications in r6 §5.2 to the V1 CREATE contract.

* Retain the exhaustive `error_code` list.
* Retain the exhaustive `unknown_reason` list.
* Retain the complete allowed outcome combinations.
* Retain the required and forbidden field rules.
* Retain the CREATE-specific evidence matrix.
* Retain the evidence rules for E-C, E-R, E-F0, E-F1 and E-FU.
* Retain the result validation rules and consistency behavior.

Important: `ID.session_uid` availability must be verified against the supported Blender versions before implementation. Document this as an implementation prerequisite, not as an unresolved ADR-005 decision.
4. PC-11 — ACCEPTED
V1 shall not reconcile late results.

* No mission re-grading.
* No automatic mission-history append stating “Blender later reported”.
* No late-result mechanism that increases certainty of the original mission outcome.

Preserve the late-result cleanup and logging behavior already defined in r6, provided it does not change mission certainty.
5. PC-12 — ACCEPTED
Accept the proposed V1 CREATE behavior:

* Validate the complete command before the first scene change.
* Use one undo step.
* No automatic rollback.
* Report partial changes honestly.
* Preserve `partial=NO`, `YES`, and `UNKNOWN` semantics.
* Do not claim automatic rollback or complete reversibility.

Any details already defined in r6 must be retained unless they directly contradict these accepted decisions.
6. PC-13 and AD-1 through AD-3 — ACCEPTED
Apply all three proposed addendum reference corrections in r6 §6.2.
The final addendum must refer to the revision that is actually reviewed and approved.

* Replace stale references to r5 where they would make r5 appear to be the effective contract.
* Use the appropriate r6/r7 or later approved revision wording.
* Preserve the substance of the AA-proposed addendum.
* Do not silently change its governance effect.

7. PC-14 — ACCEPTED
Apply all consistency corrections listed in r6.
Verify alignment among:

* S-1 and S-10;
* the enum comments;
* the reduced V1 interface;
* the lifecycle restrictions;
* the accepted AQ decisions;
* the normative outcome matrix.

Do not rewrite unrelated content.
8. Withdrawal grace period — ACCEPTED
The 1-second withdrawal grace period is accepted as the bounded V1 proposal.

* Retain the 1-second grace period.
* Ensure it remains within the maximum 2-second margin.
* Ensure the entire wait and withdrawal procedure stays within the agreed execution bound.
* Do not create an unbounded retry or wait.

PART B — FULL CONTRACT CONSISTENCY REVIEW
Do not merely apply text replacements. Inspect the entire r6 document and verify these conditions.
Outcome and evidence consistency

1. `COMPLETED` only comes from valid CREATE success evidence.
2. `REFUSED` requires positive evidence that no change was applied.
3. `FAILED` only comes from valid application-side failure evidence.
4. `OUTCOME_UNKNOWN` is used whenever evidence cannot establish the outcome.
5. Matching-but-inconsistent results remain `OUTCOME_UNKNOWN`.
6. Non-matching results are ignored.
7. `partial` remains tri-state.
8. All outcome/partial combinations are explicitly permitted or forbidden.
9. Every `error_code` and `unknown_reason` is exhaustively defined.
10. Required and forbidden fields are consistent across the field table, matrix, and evidence definitions.
11. CREATE evidence remains operation-specific.
12. No CREATE evidence rule is generalized to future operations.

Timeout, publication and shutdown consistency

1. Preserve G-1.
2. Preserve withdrawal and expiry safeguards.
3. Failed withdrawal is not proof of execution or non-execution.
4. Ambiguous publication remains uncertain.
5. Late results do not re-grade or reconcile the mission.
6. Shutdown does not force-kill Blender or the host application.
7. The 15-second Blender wait, maximum 2-second margin, 30-second general ceiling, and 5-second shutdown bound remain coherent.
8. The 1-second withdrawal grace period is bounded.

Destructive-action restriction
Preserve R-2.

* No destructive capability is authorized by this review.
* No automatic rollback is permitted in V1.
* Any future destructive operation requires separate explicit Project Owner authorization.

PART C — DOCUMENT AND GOVERNANCE REQUIREMENTS
Document status
The final r7 document must remain:
DRAFT — Pending Final Architecture Authority Verification and Project Owner Decision
Do not label it approved or effective.
Approval boundaries
This revision does NOT authorize:

* Project Owner approval;
* ADR-005 effectiveness;
* ADR-002 approval;
* G1 or G2;
* M6 implementation;
* executor implementation;
* Blender integration implementation;
* repository source modifications;
* commits, merges, or pushes;
* phase transitions.

Preserve unrelated content

* No broad rewrite for style.
* No removal of safety requirements.
* No changes to unrelated governance decisions.
* No invention of missing evidence or approvals.
* Maintain traceability for every change.

PART D — REQUIRED DELIVERABLES
Create these files:

1. `EXECUTOR_CONTRACT_REVIEW_ADR-005_DRAFT_2026-12-11_r7.md`
2. `ADR-005_r6_to_r7_FINAL_CHANGELOG.md`
3. `ADR-005_r7_FINAL_VERIFICATION_REPORT.md`
4. Update `MANIFEST_SHA256_v7.txt` to include the current review-folder artifacts as appropriate.

Changelog
The changelog must identify:

* Every changed section.
* The exact AA decision or accepted clarification supporting the change.
* Whether the change is normative, editorial, or reference correction.
* Any unchanged sections verified during the consistency review.

Verification report
The verification report must include:

* AQ-1 through AQ-10 status.
* G-1 and G-2 preservation status.
* PC-1 through PC-14 incorporation status.
* AD-1 through AD-3 status.
* Withdrawal grace-period status.
* Outcome matrix verification.
* CREATE evidence verification.
* Timeout/shutdown verification.
* Governance-boundary verification.
* Source-file SHA-256 values.
* r7 SHA-256 value.
* Verification commands and their results.

Run full-document checks. Do not rely only on string-match scripts.
If any check fails, correct the document before delivery.
PART E — FINAL REPORT
Return a concise final report with:

* Exact r7 file path.
* SHA-256.
* Changelog and verification report paths and hashes.
* Manifest path and hash.
* Confirmation all AA decisions were incorporated.
* Confirmation G-1 and G-2 remain resolved.
* Confirmation all outcome/evidence matrices are internally consistent.
* Confirmation the 1-second grace period is bounded.
* Confirmation no source implementation, Project Owner approval, commit, merge, or push occurred.
* Any actual remaining blocker.

Final instruction
This is intended to be the last consolidated revision before final AA verification.
Do not create r8 or another incremental draft.
If a genuine contradiction or blocker remains that cannot be resolved from the accepted decisions, report it explicitly and stop. Do not silently invent a decision.
Otherwise, finish r7 and its verification artifacts in one pass, then return the actual files for final AA verification.
