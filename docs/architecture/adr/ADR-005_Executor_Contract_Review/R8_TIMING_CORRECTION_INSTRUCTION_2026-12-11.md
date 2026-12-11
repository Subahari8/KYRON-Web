Claude Instruction — ADR-005 r7 Targeted Timing Correction
Project: KYRON Desktop V1
Document: `EXECUTOR_CONTRACT_REVIEW_ADR-005_DRAFT_2026-12-11_r7.md`
Review Authority: ChatGPT — Architecture Authority (AA)
Task: Resolve the single outstanding substantive blocker identified in the AA review.
1. Objective
Revise ADR-005 r7 to resolve the timing-guarantee issue identified in the final AA review.
The current contract specifies:

* Execution deadline: 15 seconds.
* Grace margin: maximum 2 seconds.
* Total expected limit: 17 seconds.
* A single filesystem operation cannot be interrupted.

However, the deadline procedure includes multiple filesystem operations, and their individual completion times are not explicitly bounded.
Consequently, the document cannot currently substantiate a strict 17-second total execution guarantee.
2. Required Correction
Make one focused correction to the timing contract.
Choose the technically defensible approach:
Option A — Bounded Strategy
Define a credible, enforceable strategy that establishes bounds for the deadline procedure, including the individual filesystem operations involved.
OR
Option B — Revised Guarantee
Revise the contract's timing language so it accurately distinguishes:

* The execution deadline.
* The grace period.
* The enforceable timing guarantees.
* The limitations caused by non-interruptible filesystem operations.

Do not claim a strict 17-second completion guarantee unless the contract provides a technically credible basis for enforcing it.
Select the approach that is most defensible for KYRON Desktop V1's lightweight, personal-use architecture.
3. Mandatory Safeguards
Preserve all existing safeguards, including:

* Shutdown behavior.
* Cancellation and withdrawal safeguards.
* Retry limitations.
* State verification requirements.
* `OUTCOME_UNKNOWN` whenever the execution outcome cannot be reliably established.
* No false claims of successful execution.
* Existing accepted Architecture Authority decisions AQ-1 through AQ-10.
* Existing accepted PC-1 through PC-14 and AD-1 through AD-3.
* G1/G2 requirements.
* The accepted 1-second grace-related provision, except where the targeted correction requires precise clarification.

Do not weaken safety, reliability, or outcome-verification requirements to make the timing guarantee appear achievable.
4. Scope Restrictions
This is a targeted correction, not a new review cycle.
Do not:

* Reopen already accepted architectural decisions.
* Introduce new requirements unrelated to the timing blocker.
* Redesign the executor architecture.
* Modify implementation source code.
* Begin implementation.
* Commit, merge, or push.
* Request another broad architecture review.

5. Required Deliverables
Create:

1. ADR-005 r8 — corrected contract.
2. A concise r7-to-r8 changelog identifying exact sections changed and the reason.
3. A focused verification report demonstrating how the timing issue was resolved.

The verification report must explicitly answer:

* Is the 17-second total guarantee still claimed?
* If yes, how is it technically enforced?
* If no, what exactly is guaranteed, and what remains unbounded?
* How are non-interruptible filesystem operations handled?
* Does `OUTCOME_UNKNOWN` remain mandatory when the outcome cannot be verified?

Update the review manifest and hashes if required by the established review process.
6. Final Reporting
Report:

* Exact output file paths.
* SHA-256 hashes.
* Sections changed.
* Chosen timing approach and technical justification.
* Verification results.
* Confirmation that no source code or implementation files were modified.

Do not declare AA approval.
The revised artifact will be submitted to the Architecture Authority for one final targeted review.
Proceed with this correction only.
