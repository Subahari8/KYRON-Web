KYRON Desktop V1 — Architecture Authority Decision Package
ADR-005 Executor Contract Review r5 → r6
Authority: Architecture Authority (AA)
Review basis: `EXECUTOR_CONTRACT_REVIEW_ADR-005_DRAFT_2026-12-11_r5.md`
Decision status: APPROVE WITH CHANGES
Scope: Architecture review and proposed V1 disposition only
Implementation authorization: NOT GRANTED
Project Owner approval: NOT GRANTED
Part 1 — AQ-1 through AQ-10: Explicit AA Decisions
AQ-1 — Formal Addendum or ADR-011 Resolution?
AA Decision: Formal ADR-005 V1 Disposition Addendum required.
The reduced V1 executor interface departs from the approved ADR-005 SDK requirements. An ADR-011 resolution alone is insufficient to amend ADR-005.
The reduced interface must be explicitly documented through a formal V1 disposition addendum, reviewed by the AA, approved by the Project Owner, and formally recorded before becoming effective.
AQ-2 — Defer `get_status()`, `health_check()`, and Engine States?
AA Decision: AGREE — defer in V1.
There is no current V1 consumer requiring these interfaces. V1 shall not implement unused lifecycle, health-check, or continuous engine-state monitoring machinery.
The V1 interface may be reduced to:

* `metadata`
* `capabilities`
* `execute(request)`
* `shutdown()`

AQ-3 — Are Four `ActionOutcome` Values Sufficient?
AA Decision: AGREE.
The four values are sufficient:

* `COMPLETED`
* `FAILED`
* `REFUSED`
* `OUTCOME_UNKNOWN`

Outcome classification must remain strictly evidence-based.
A timeout after possible publication must not be classified as `FAILED` or `REFUSED` without the required evidence. Ambiguous publication or execution must remain `OUTCOME_UNKNOWN`.
AQ-4 — Execution and Shutdown Bounds
AA Decision: AGREE WITH CLARIFICATION.
Retain the proposed bounds:

* General executor action ceiling: 30 seconds.
* Blender KYRON wait: 15 seconds plus a margin not exceeding 2 seconds.
* KYRON shutdown bound: 5 seconds.

The implementation must demonstrate that these bounds are honored.
These bounds do not authorize force-killing Blender or the host application. Shutdown must preserve the existing timeout, withdrawal, and uncertainty safeguards.
AQ-5 — Capability Names: Code or Knowledge Data?
AA Decision: Capability names shall be fixed in executor code for V1.
Knowledge data may describe capabilities, but it must not grant, dynamically expand, or override executor capabilities.
The approved registry and fixed allow-list remain authoritative.
AQ-6 — Relationship to ADR-002 Addendum
AA Decision: Separate but prerequisite for production routing.
ADR-005 review does not approve ADR-002.
The relevant ADR-002 addendum must be approved before production routing through the V1 registry is authorized.
This decision does not grant G1 or G2.
AQ-7 — R-2 Destructive Capability Restriction
AA Decision: AGREE — retain at the shared executor-contract level.
Destructive capabilities remain prohibited unless separately authorized by an explicit Project Owner decision.
A package-specific specification cannot silently override R-2.
AQ-8 — Timeout Handling, §4.5
AA Decision: AGREE WITH r5 SAFEGUARDS.
Preserve the r5 timeout, grace-period, withdrawal, and expiry rules.
Specifically:

* Failed withdrawal is not proof that a command was never published.
* Absence of a command file is not proof that it was never published.
* Ambiguous publication or execution must remain `OUTCOME_UNKNOWN`.
* A command already claimed by Blender cannot be assumed stopped.
* Late results shall not re-grade or change the mission outcome in V1.
* Mission records shall not be resumed or automatically reconciled in V1.

No late-result mechanism may increase the certainty of the original mission outcome.
AQ-9 — FAILED, REFUSED, and Partial-Change Semantics, §§4.6 and 4.8
AA Decision: AGREE WITH THE NORMATIVE MATRIX, WITH REQUIRED SPECIFICATION CHANGES.
The evidence-based distinction among `FAILED`, `REFUSED`, and `OUTCOME_UNKNOWN` is accepted.
The tri-state partial field is accepted:

* `NO`
* `YES`
* `UNKNOWN`

The following meanings must remain:

* `REFUSED`: evidence establishes that nothing was changed by the action.
* `FAILED` with `partial=NO`: the post-check establishes that no scene changes from this action remain. It does not prove no transient change ever occurred.
* `FAILED` with `partial=YES`: some intended changes remain.
* `FAILED` with `partial=UNKNOWN`: the application cannot establish what remains.
* `OUTCOME_UNKNOWN`: the available evidence cannot establish the action outcome.

The complete allowed `error_code` list must be enumerated. Examples are not a complete list.
Each code must have a defined meaning, allowed context, required evidence, and required/forbidden fields.
AQ-10 — Application-Side Confirmation, §§4.7 and 4.8
AA Decision: AGREE WITH CHANGES.
The atomic result-writing mechanism and two-stage result validation are acceptable for a single-user personal-use V1.
The following must be preserved:

* Atomic result writing.
* Matching command ID.
* Matching nonce.
* Matching operation.
* Required postcondition evidence.
* Strict validation against the normative outcome matrix.
* Non-matching results are ignored.
* Matching-but-inconsistent results produce `OUTCOME_UNKNOWN`.
* Late results are not accepted as evidence for the original action.

The confirmation mechanism is not a security boundary.
The `unknown_reason` list and all required/forbidden field combinations must be exhaustive.
CREATE evidence is not automatically sufficient for future operations. Each future operation must define its own evidence requirements before its capability can be enabled.
Part 2 — G-1 and G-2 Preservation
G-1 — Ambiguous Publication
AA Status: ACCEPTED / RESOLVED.
Preserve the following principle:
Absence of a command file does not prove that it was never published.
A command may have been claimed or processed even if the command file is no longer present. `REFUSED` requires positive evidence of non-publication or another explicitly valid refusal condition.
Otherwise, the outcome must remain `OUTCOME_UNKNOWN`.
G-2 — Partial = NO
AA Status: ACCEPTED / RESOLVED.
Preserve the following meaning:
`FAILED` with `partial=NO` means no scene changes from this action remain after the post-check.
It does not mean that no transient scene change occurred during the attempt.
The user-facing explanation must not claim “nothing changed” in this case.
These two decisions must not be reopened unless a genuine contradiction in r5/r6 is identified and documented.
Part 3 — Proposed Exact §6 Addendum
ADR-005 V1 Disposition Addendum — Reduced Executor Contract
1. Purpose and scope
This addendum establishes a reduced Engine SDK contract for KYRON Desktop V1.
It applies to the V1 executor interface reviewed in the Executor Contract Review (ADR-005) r5, dated 2026-12-11.
This disposition is limited to V1. It does not replace ADR-005 for future versions or authorize capabilities outside the approved V1 scope.
2. V1 interface disposition
For KYRON Desktop V1, the executor interface may use the reduced contract defined in the reviewed ADR-005 r5 document:

* `metadata`
* `capabilities`
* `execute(request)`
* `shutdown()`

The V1 contract does not require `initialize()`, `get_status()`, or `health_check()`.
The lifecycle is limited to composition-time construction, use during mission execution, and shutdown during EREN stop.
3. V1 architecture constraints
The V1 executor contract shall preserve the applicable constraints of ADR-011 and the V1 Freeze:

* No UCP-managed lifecycle, continuous engine-state monitoring, discovery, plugins, or automatic retry.
* Executors shall not call the facade or other executors.
* Application-specific transport, queue and bridge responsibilities shall remain within `integrations/<app>`.
* Execution shall occur only on the mission worker.
* Registration shall occur only through the approved composition function.
* Destructive capabilities remain prohibited unless separately authorized by the Project Owner.

4. Required safety and outcome rules
The executor contract shall retain the normative rules R-1 through R-13 and the timeout, outcome, validation, and evidence requirements in §§4.2–4.8 of the reviewed r5 document.
In particular:

* `COMPLETED` requires valid application confirmation.
* `REFUSED` requires evidence that the action was not applied.
* `FAILED` requires a valid application-side failure result.
* `OUTCOME_UNKNOWN` shall be used whenever the available evidence cannot establish the outcome.
* A timeout, failed withdrawal, missing file, or ambiguous publication shall not be treated as proof that the application did or did not execute the command.
* Partial changes shall remain tri-state: `NO`, `YES`, or `UNKNOWN`.
* Atomic result writing and two-stage result validation are mandatory.
* No automatic retry or automatic rollback is permitted in V1.

5. Package-specific evidence
The outcome-consistency matrix in §4.8 is normative for the CREATE operation specified for M6.
Any additional operation or capability shall define its required evidence, allowed outcome combinations, and validation rules in its package specification before that capability is enabled.
6. Governance effect
This addendum is a proposed amendment to ADR-005 for V1 only.
It becomes effective only after:

1. Architecture Authority review;
2. explicit Project Owner approval;
3. authorization to record the amendment; and
4. its formal entry in the Architecture Decision Log.

This addendum does not approve the ADR-002 addendum, grant G1 or G2, authorize M6 implementation, approve any destructive capability, or authorize commits, merges, or pushes.
All other requirements of ADR-005 remain in effect unless explicitly modified by this addendum.
Part 4 — Required Technical Clarifications for r6
The following items are required changes. They are not permission to invent architecture decisions.
TC-1 — Exhaustive `error_code` List
The r6 document must enumerate every permitted `error_code`.
For each code, define:

* Meaning.
* Triggering condition.
* Valid `status` and `phase`.
* Allowed `partial` value.
* Required evidence.
* Required fields.
* Forbidden fields.

If the AA has not explicitly decided the precise list, Claude shall mark the list as a proposed technical clarification requiring AA review.
TC-2 — Exhaustive `unknown_reason` List
The r6 document must enumerate all permitted `unknown_reason` values.
For each value, define:

* Meaning.
* Valid context.
* Allowed `status`, `phase`, and `partial` combination.
* Required evidence.
* Required and forbidden fields.

Do not create a value that conflicts with the normative outcome matrix.
TC-3 — CREATE Evidence Rules
The evidence requirements for CREATE must be exhaustive.
The document must specify required fields and validation rules for:

* E-C
* E-R
* E-F0
* E-F1
* E-FU

Any proposed technical detail not settled by the AA must be marked as a proposed clarification requiring AA review.
TC-4 — Normative Matrix Consistency
The allowed and forbidden combinations in the outcome matrix must remain consistent with AQ-3, AQ-8, AQ-9, AQ-10, G-1, and G-2.
Do not weaken the requirements for uncertainty, timeout, withdrawal, expiry, partial changes, or result validation.
Part 5 — Governance and Implementation Boundaries
This decision package is an Architecture Authority review artifact only.
It does NOT:

* Grant Project Owner approval.
* Make ADR-005 effective.
* Approve ADR-002.
* Grant G1 or G2.
* Authorize M6 implementation.
* Authorize executor or Blender integration implementation.
* Authorize source-code modifications.
* Authorize commits, merges, or pushes.
* Authorize a phase transition.

The current AA verdict is:
APPROVE WITH CHANGES — ADR-005 r5 is not fully approved.
The next required action is to prepare ADR-005 r6, incorporate the decisions and addendum above, close the specified technical gaps, and return the actual r6 artifact to the Architecture Authority for re-review.
No Project Owner approval shall be recorded until the AA completes that re-review.
