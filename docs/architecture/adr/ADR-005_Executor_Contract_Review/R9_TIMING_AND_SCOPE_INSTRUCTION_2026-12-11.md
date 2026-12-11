Claude Instruction — ADR-005 r8 Timing Correction and V1 Scope Clarification
Project
KYRON Desktop V1
Repository:
`C:\Users\Admin\Documents\KYRON_UNIFIED`
Review folder:
`C:\Users\Admin\Documents\KYRON_Review\M6_Executor_Contract_Review_2026-12-11\`
Objective
Revise ADR-005 Executor Contract from r8 to the next revision, addressing the remaining Architecture Authority timing blocker.
Also clarify the distinction between executor deadlines and user-requested readiness workflows.
This is a narrowly scoped DOCUMENT-ONLY correction.
1. Correct the Remaining Timing Issue
The current r8 wording makes an absolute guarantee that no filesystem operation starts at or after the 17-second cutoff.
However, the monotonic-clock check and actual filesystem operation initiation are separate events. OS scheduling delays may occur between them.
Revise the wording to state accurately:

* KYRON initiates a filesystem operation only when its immediately preceding monotonic-clock check observes that the applicable cutoff has not been reached.
* This admission check does not mathematically guarantee that the operation's actual initiation occurs before the cutoff.
* Scheduling latency may cause the operation to begin after the cutoff.
* Do not claim a strict absolute start-time guarantee that the implementation cannot enforce.

Update all correlated references, including T-2, summaries, requirements, tables, and verification criteria.
Preserve all other accepted timing rules.
2. Clarify Executor Deadlines vs User-Requested Readiness
Consider this simple example:
The user says:
"Eren, start GTA 5."
KYRON/Eren should:

1. Save ongoing work where supported and safe.
2. Prepare the system for gaming.
3. Coordinate the shutdown or suspension of relevant background tasks.
4. Release resources where appropriate.
5. Check whether required preparation tasks have completed.
6. Notify the user when the system is ready.

Expected notification:
"Your system is ready. You can start GTA 5."
Important distinction
Executor deadlines and user-requested readiness are different concepts.

* Executor deadlines define bounded executor behavior and shutdown responsiveness.
* User-requested readiness determines whether KYRON can honestly report that preparation is complete.

Deadline expiration must not automatically mean:

* Work was successfully completed.
* Work was safely saved.
* An in-flight operation was abandoned.
* The system is ready for gaming.

For example, if a supported application is saving a project and the operation takes longer than 17 seconds, KYRON must not blindly terminate the operation or claim it has completed.
The contract should distinguish safe cancellation, unresolved in-flight operations, and readiness reporting.
If the readiness workflow belongs in another architecture document, make only the minimum clarification in ADR-005 and identify the appropriate document for the fuller workflow.
Do not unnecessarily expand ADR-005.
3. V1 Scope Boundary
KYRON Desktop V1 is being built for the project owner's current PC and personal use.
Do not add advanced task-priority management, autonomous activity switching, or context-aware transition systems as V1 requirements.
These capabilities may be considered for V2 or V3 after hardware upgrades.
Keep V1 lightweight, practical, and limited to its approved scope.
4. Future Module Decisions — Ask the Project Owner First
For any other module or feature that requires a new behavioral decision, do not assume how the project owner wants it to work.
Before defining the behavior or proceeding toward implementation:

1. Explain the feature in simple language.
2. Give a short, realistic example of how it would work.
3. Ask the project owner what behavior they expect.
4. Wait for the owner's answer.
5. Only then proceed with the corresponding design or implementation planning.

Do not ask unnecessary questions about already approved decisions.
This instruction applies to future modules and features. It does not authorize Claude to expand the scope of the current ADR-005 correction.
5. Preserve Existing Decisions

* Preserve accepted AQ-1 through AQ-10 decisions.
* Preserve existing accepted architecture and scope.
* Do not introduce unrelated architecture changes.
* Do not weaken necessary executor shutdown safety.
* Do not introduce unlimited waiting that can hang KYRON.
* Do not claim arbitrary filesystem or application operations can be forcibly interrupted safely.

6. Verification
After revision:

* Verify all affected timing statements are consistent.
* Verify no unenforceable absolute timing guarantee remains.
* Verify deadline expiration does not automatically imply successful completion or readiness.
* Verify unresolved operations are handled truthfully.
* Update the changelog and verification report.
* Generate updated hashes and manifest entries where applicable.
* Run appropriate document-level checks.

7. Restrictions
This task is DOCUMENT-ONLY.
Do not:

* Modify implementation source code.
* Begin implementation.
* Commit, merge, or push.
* Authorize a phase transition.
* Declare ADR-005 approved or effective.
* Treat this instruction as Project Owner approval.

8. Deliverables
Provide:

1. Revised ADR-005 draft.
2. Changelog describing exact corrections.
3. Verification report with pass/fail results.
4. Updated manifest and SHA-256 hashes, where required.
5. Concise summary of changes and remaining issues.

The document must remain explicitly pending Architecture Authority review and Project Owner approval.
Do not make assumptions to force a passing result. Report unresolved technical limitations honestly.
