# KYRON Desktop V1
## Architecture Decision Log (ADR)

---

# Document Information

| Field | Value |
|------|------|
| Document | Architecture Decision Log |
| Version | 1.4.0 |
| Status | Living Document |
| Project | KYRON Desktop V1 |
| Owner | Project Owner |
| Architecture Authority | ChatGPT |
| Final Approval | Project Owner (see `docs/Constitution/KYRON_CONSTITUTION.md`) |
| Last Updated | 2026-12-05 |

---

# Purpose

The Architecture Decision Log (ADR) records every significant architectural decision made during the development of KYRON Desktop V1.

Its purpose is to preserve:

- The decision
- The reason for the decision
- The alternatives considered
- The long-term consequences

This document is the authoritative history of architectural decisions.

---

# ADR Status

| Status | Meaning |
|---------|---------|
| Proposed | Under discussion |
| Approved | Official architecture |
| Superseded | Replaced by another ADR |
| Deprecated | No longer recommended |
| Rejected | Considered but not adopted |

---

# Numbering

- **ADR-nnn** identifies an Architecture Decision Record file in `docs/Architecture_Bible/ADR/`. An ADR number is used here only for the decision that has that file.
- **ED-nnn** identifies an engineering or governance decision recorded only in this log, without a separate ADR file.
- Until 2026-12-04 the log-only decisions below were numbered ADR-001 to ADR-008. Those numbers collided with different ADR files (for example log entry "ADR-005 Architecture Ownership" against the file ADR-005 "Engine SDK Standard"), so they were renumbered ED-001 to ED-008 with unchanged content:

| Former log number | Current number | Title |
|---|---|---|
| ADR-001 | ED-001 | Package-Based Development |
| ADR-002 | ED-002 | Dependency Injection Architecture |
| ADR-003 | ED-003 | Frozen Repository Structure |
| ADR-004 | ED-004 | One Package per Codex Cycle |
| ADR-005 | ED-005 | Architecture Ownership |
| ADR-006 | ED-006 | Queue-Based Blender Integration |
| ADR-007 | ED-007 | Intent-Based Desktop Navigation |
| ADR-008 | ED-008 | V1 Scope Freeze |

# ADR File Index

| ADR | Title | Status | File |
|---|---|---|---|
| ADR-001 | Queue-Based Bridge | Approved (recorded as "Accepted") | `ADR-001-Queue-Based-Bridge.md` |
| ADR-002 | UCP Central Router | Approved (recorded as "Accepted") | `ADR-002-UCP-Central-Router.md` |
| ADR-003 | Provider Abstraction | Approved (recorded as "Accepted") | `ADR-003-Provider-Abstraction.md` |
| ADR-004 | Workspace-Oriented Desktop | Approved (recorded as "Accepted") | `ADR-004-Workspace-Oriented-Desktop.md` |
| ADR-005 | Engine SDK Standard | Approved (recorded as "Accepted") | `ADR-005-Engine-SDK-Standard.md` |
| ADR-006 | Memory Architecture | Approved (recorded as "Accepted") | `ADR-006-Memory-Architecture.md` |
| ADR-007, ADR-008 | Not assigned | — | — |
| ADR-009 | Runtime/Application Lifecycle Reconciliation | Approved; amended for RT-001 by Addendum A and application-wide by Addendum B (shutdown order) | `ADR-009-Runtime-Application-Lifecycle-Reconciliation.md` |

Approval and amendment follow `docs/Constitution/KYRON_CONSTITUTION.md` §4 and §7: the Architecture Authority drafts and reviews; the Project Owner approves.

---

# ADR Template

Every architecture decision follows this format. Log-only engineering or governance decisions use the same format with an ED-nnn number.

---

## ADR-XXX

### Title

...

### Status

Approved

### Date

YYYY-MM-DD

### Context

What problem required this decision?

### Decision

Describe the architecture decision.

### Alternatives Considered

- Option A
- Option B
- Option C

### Consequences

Positive:

-

Negative:

-

### Related Documents

-

---

# Approved Decisions

---

## ED-001

### Title

Package-Based Development

### Status

Approved

### Context

Large feature branches become difficult to review and maintain.

### Decision

KYRON Desktop V1 will be implemented one package at a time.

Each package requires:

- Approved KPS
- Codex implementation
- Review
- Tests
- Merge

### Consequences

Positive

- Small reviews
- Easier testing
- Better traceability

Negative

- More documentation

---

## ED-002

### Title

Dependency Injection Architecture

### Status

Approved

### Context

Subsystems must remain loosely coupled.

### Decision

Dependency Injection is mandatory throughout the project.

No subsystem may instantiate unrelated services directly.

### Consequences

Positive

- Testability
- Flexibility
- Maintainability

---

## ED-003

### Title

Frozen Repository Structure

### Status

Approved

### Context

Changing folder structures during development causes unnecessary churn.

### Decision

Repository structure is frozen after V1 Freeze.

### Consequences

Positive

- Stable imports
- Stable documentation
- Stable tooling

---

## ED-004

### Title

One Package per Codex Cycle

### Status

Approved

### Context

Large implementation requests reduce review quality.

### Decision

Each Codex session implements only one approved package.

### Consequences

Positive

- Easier reviews
- Better quality
- Predictable progress

---

## ED-005

### Title

Architecture Ownership

### Status

Approved

### Context

Architecture and implementation have different responsibilities.

### Decision

Architecture decisions are made by the Project Owner with architectural review.

Codex implements only approved architecture.

### Approval status of this entry

- **Approved (unchanged):** the Status "Approved" and the two-sentence Decision above are the original approved text; only the entry number changed (formerly ADR-005).
- **Approved by the Project Owner on 2026-12-04:** the clarification below, added the same day.

### Clarification (2026-12-04) — approved by the Project Owner (2026-12-04)

The detail of the decision above is defined by `docs/Constitution/KYRON_CONSTITUTION.md`: ADRs, ADR amendments and governance documents are approved by the Project Owner after Architecture Authority review. Within an already approved scope, the Architecture Authority may independently decide only internal implementation details, internal naming and non-behavioral refactoring, subject to the Project Owner's final approval and override. Changes to architecture boundaries, public interfaces, dependencies, security, safety, scope, acceptance criteria, governance or implementation authorization, and any other material decision, require the Project Owner's explicit approval; when it is uncertain whether a decision is material, it is treated as material. The Project Owner resolves disputes about decision ownership. (The Project Owner confirmed this Decision Log as the authoritative copy on 2026-12-04 under OD-4.)

### Consequences

Positive

- Prevents architecture drift
- Clear ownership

---

## ED-006

### Title

Queue-Based Blender Integration

### Status

Approved

### Context

Direct use of Blender APIs throughout the project would tightly couple KYRON to Blender.

### Decision

External systems communicate with Blender through the queue → bridge → adapter pipeline.

Only the Blender-side execution layer interacts with the Blender Python API.

### Consequences

Positive

- Loose coupling
- Easier testing
- Cleaner architecture
- Future engine integrations follow the same pattern

---

## ED-007

### Title

Intent-Based Desktop Navigation

### Status

Approved

### Context

Traditional application launchers organize tools by software rather than user goals.

### Decision

KYRON's desktop is organized around user intent (Create, Develop, Record, Learn, Projects, System) instead of specific applications.

### Consequences

Positive

- Better user workflow
- Easier expansion
- Assistant-centered experience

---

## ED-008

### Title

V1 Scope Freeze

### Status

Approved

### Context

Feature creep delays releases and destabilizes planning.

### Decision

After V1 Freeze, no new V1 features may be added without explicit approval.

All new ideas are recorded in the V2 Backlog.

### Consequences

Positive

- Predictable delivery
- Stable milestones
- Reduced technical debt

---

## ADR-009

### Title

Runtime/Application Lifecycle Reconciliation

### Status

Approved

### Date

2026-10-30

### Context

KYRON contained separate application and runtime lifecycle paths. The active
application entry point used `ApplicationContext` and `StartupManager`, while
RT-001 provided a separate `RuntimeBootstrap` and `Runtime` lifecycle path.
This risked duplicate service-container, configuration, logging, health, and
shutdown ownership.

### Decision

Adopt Option B from
`docs/Architecture_Bible/ADR/ADR-009-Runtime-Application-Lifecycle-Reconciliation.md`
— **ADR-009, Runtime/Application Lifecycle Reconciliation**.

`ApplicationContext` and `StartupManager` remain the canonical application
composition and startup entry point. `RuntimeBootstrap` is the lower-level
generic Runtime constructor/initializer and receives shared dependencies by
injection.

`ApplicationContext` owns the canonical `ServiceContainer` and shared runtime
collaborators. `Runtime` exclusively drives lifecycle transitions and owns
generic runtime health. `ShutdownManager` coordinates idempotent application
shutdown, invokes `Runtime.stop()` once, and owns final logger shutdown.

The full ADR defines the approved ownership, startup, shutdown, partial-failure
cleanup, service-registration, and scope-exclusion rules.

### Consequences

Positive

- One canonical application composition path.
- One canonical service container.
- Runtime remains independent from Qt and desktop APIs.
- Explicit one-time configuration/logging initialization and shutdown ownership.

Negative

- RT-001 KPS and implementation require later reconciliation before integration.
- Startup/shutdown integration tests must be expanded before implementation is
  approved.

### Related Documents

- `docs/Architecture_Bible/ADR/ADR-009-Runtime-Application-Lifecycle-Reconciliation.md`
- `docs/Implementation_Packages/RT-001_Runtime_Bootstrap/`
- `docs/Engineering/09_DEPENDENCY_MATRIX.md`
- `docs/Engineering/11_V1_FREEZE.md`

---

## ADR-009 Addendum A

### Title

Runtime Service Initialization and Cleanup Ordering (RT-001)

### Status

Approved for the RT-001 architecture baseline, as amended (Architecture Authority, 2026-12-04)

### Decision

Within RT-001, Runtime cleans up only successfully initialized members, in reverse successful-initialization order; this takes precedence over ADR-009's reverse-registration-order wording within RT-001 only. HealthService is Runtime-internal and not a lifecycle member.

### Related Documents

- `docs/Implementation_Packages/RT-001_Runtime_Bootstrap/ADR-009_Addendum_A.md`
- `docs/Implementation_Packages/RT-001_Runtime_Bootstrap/ARCHITECTURE_AUTHORITY_DECISION_2026-12-04.md`
- `docs/Implementation_Packages/RT-001_Runtime_Bootstrap/DECISION_RECORD_2026-12-04_OPEN_ITEMS.md`

---

## ADR-009 Addendum B

### Title

Application Shutdown Order

### Status

Approved by the Project Owner (2026-12-04) under decision SD-1; drafted by the Architecture Authority with Claude Code assistance, and reviewed by the Architecture Authority

### Date

2026-12-04

### Decision

Application shutdown runs `Runtime.stop()` at most once, then the remaining application-level cleanup, then `LogManager.shutdown()` last, exactly once; LogManager stays available during Runtime and application cleanup. Supersedes ADR-009's reconciled trace (lines 145–148) and Shutdown Sequence steps 5–6 for the whole application; ADR-009's own text is unchanged.

### Related Documents

- `docs/Architecture_Bible/ADR/ADR-009_Addendum_B_Shutdown_Order.md`
- `docs/Implementation_Packages/RT-001_Runtime_Bootstrap/DECISION_RECORD_2026-12-04_PROJECT_OWNER_DECISIONS.md` (SD-1)

---

## ED-010

### Title

KYRON Constitution — Governance and Decision Rights

### Status

Approved by the Project Owner (2026-12-04); drafted under explicit Project Owner authorization

### Date

2026-12-04

### Context

Governing documents named the Architecture Authority inconsistently (ChatGPT alone, or "ChatGPT + Project Owner"), several required approval without naming an approver (including RT-001 Decision §9: "Any broader ADR amendment shall require separate approval"), and no document said who resolves disputes about decision ownership.

### Decision

Adopt `docs/Constitution/KYRON_CONSTITUTION.md`. The Project Owner holds final approval, issues implementation authorization, approves ADRs and ADR amendments after Architecture Authority review, is the default approver where a document names none, explicitly approves every material architecture, governance, scope, safety and implementation decision, and resolves disputes about decision ownership. The Architecture Authority role is held by ChatGPT alone.

### Consequences

Positive

- Every approval has a named approver.
- Decision-ownership disputes have a defined resolution path.

Negative

- Older documents must be read through the Constitution where their approval wording is passive.

### Related Documents

- `docs/Constitution/KYRON_CONSTITUTION.md`
- `docs/Implementation_Packages/RT-001_Runtime_Bootstrap/GOVERNANCE_RESOLUTION_2026-12-04.md`

---

## ED-011

### Title

V1 Freeze Readiness Ruling

### Status

Approved by the Project Owner (2026-12-04) after Architecture Authority review (approved with minor wording conditions, applied; `docs/Engineering/ARCHITECTURE_AUTHORITY_REVIEW_ED011_2026-12-04.md`); Implementation Engineer sign-off pending

### Date

2026-12-04

### Context

The V1 Freeze readiness checklist required eight project-wide items before any implementation. Four are status trackers that are not committed or current, and `docs/04_CODING_STANDARD.md` exists but is not finalized, so the checklist blocked RT-001 even though RT-001's dependencies and readiness are recorded in its own KPS and Definition of Ready.

### Decision

Amend `docs/Engineering/11_V1_FREEZE.md` to version 1.2.0: the readiness checklist applies per package; the Engineering Board, Package Index, Milestones and Dependency Matrix are status records, not prerequisites; "Repository validated" means `tools/architecture_validator.py` passes on the package's recorded OD-1 baseline, with the output recorded; for RT-001 only, the coding rules are its KPS non-functional requirements, the Review Checklist and the Definition of Done; this exception does not extend to any other package, and `docs/04_CODING_STANDARD.md` must be finalized before a second V1 implementation package is authorized. All other applicable Definition of Ready requirements remain mandatory.

### Consequences

Positive

- RT-001 readiness is judged on recorded package evidence.

Negative

- The coding standard and the trackers remain outstanding work for later packages.

### Related Documents

- `docs/Engineering/11_V1_FREEZE.md`
- `docs/Engineering/07_DEFINITION_OF_DONE.md`
- `docs/Engineering/ARCHITECTURE_AUTHORITY_REVIEW_ED011_2026-12-04.md` (Architecture Authority review)

---

## ED-012

### Title

Alternate Implementation Engineer for RT-001 During Codex Unavailability

### Status

Approved by the Project Owner (2026-12-05, decision A1, with Project Owner decisions 1–7 as drafted). Architecture Authority review: Revision 2 was reviewed by the Architecture Authority and its corrections are applied in this text; final Architecture Authority review of this text (Revision 3), including the V1 Freeze 1.3.0 changes: SUBSTANTIVELY ACCEPTABLE — no further revision required (2026-12-05, provided by the Project Owner). The Project Owner's approval (A1) was given before this final review was provided; the review required no change. The review does not authorize any commit, issue gate 7, authorize implementation or approve Codex's V1-wide sign-off. Takes effect when recorded (decision 2).

### Date

2026-12-05

### Context

The Constitution (§3) defines the Implementation Engineer as "Codex, or another implementing agent designated by the Project Owner". The V1 Engineering Freeze (version 1.2.0) names Codex as Implementation Engineer and records Codex's sign-off as pending; its status is "Pending Implementation Engineer Sign-off". The V1 Freeze states that "After this document is approved, development transitions from planning to implementation" and that once it is approved KYRON enters "Codex Implementation Mode". ED-001, ED-004 and ED-005 also refer to Codex by name.

Codex is unavailable for approximately one month (Project Owner, 2026-12-05). Codex's last review of ED-011 raised findings IE-ED011-001 to IE-ED011-003; the corrections were applied, and the Project Owner directed that a fresh independent review take place before sign-off. That review cannot take place while Codex is unavailable.

RT-001 has met gates 1 to 6. Its implementation authorization (gate 7) is blocked by the pending V1 Freeze sign-off and by other open items recorded in the RT-001 Gate 7 record.

Under Constitution §2 the Constitution ranks above the V1 Freeze and the Decision Log, and an approved decision record supersedes earlier text on the same matter within its stated scope. A Project Owner designation under Constitution §3 is therefore permitted. Because the designation changes who signs for RT-001 implementation start and who implements RT-001, and creates an exception to the V1 Freeze, it is material (Constitution §4) and is recorded here.

### Decision

1. Designation. Under Constitution §3, the Project Owner designates Claude (Claude Code, Anthropic) as an alternate Implementation Engineer for RT-001 Runtime Bootstrap only. Codex remains the named Implementation Engineer for KYRON Desktop V1 and for every other package.

2. Duration. The designation takes effect when this entry is approved by the Project Owner and recorded. It ends when the first of the following occurs:
   - RT-001 is merged into `main`;
   - the Project Owner revokes the designation;
   - the Project Owner records, under decision 10, that Codex takes over RT-001.
   Codex becoming available does not by itself end the designation; only the Project Owner's recorded decision under decision 10 does. The Project Owner may revoke or narrow the designation at any time. It does not extend to any other package.

3. Limited V1 Freeze exception (RT-001 only).
   - This decision establishes a limited exception, for RT-001 only, to the V1 Freeze's general requirement that development transitions from planning to implementation after the V1 Freeze is approved, and to the statement that KYRON enters "Codex Implementation Mode" once the V1 Freeze is approved.
   - Under the exception, RT-001 implementation may start before Codex's V1-wide sign-off, once the alternate's limited sign-off (decision 4) and every gate 7 requirement are met and the Project Owner explicitly authorizes implementation.
   - The exception is not approval of the V1 Freeze as a whole. It does not change the V1 Freeze status, which stays pending Codex's sign-off. It does not authorize, and cannot be used to authorize, any other implementation package.

4. Effect of the alternate's sign-off (option A).
   - The alternate's recorded sign-off satisfies only the Implementation Engineer sign-off requirement for authorizing the start of RT-001 implementation under decision 3.
   - It does not approve the V1 Engineering Freeze as a whole and does not replace or stand in for Codex's V1-wide sign-off.
   - Codex's V1-wide sign-off remains pending. It is required before RT-001 is merged into `main` and before any other V1 package is authorized.

5. Sign-off is a review, not a formality. The alternate reviews V1 Freeze 1.2.0 and ED-011 as they apply to RT-001, including the corrections made for IE-ED011-001 to IE-ED011-003, and records its findings and verdict in `docs/Engineering/IMPLEMENTATION_ENGINEER_REVIEW_V1_FREEZE_RT001_2026-12-05.md`. Any unresolved finding means there is no sign-off.

6. Independence safeguards.
   a. Disclosure. The alternate (Claude) prepared or drafted several of the governance documents it would review, including corrections in the Constitution, the V1 Freeze 1.1.0 and 1.2.0 changes, ED-011, the RT-001 KPS revisions and gate records, and the draft Coding Standard. Its sign-off record repeats this disclosure.
   b. The alternate does not review its own implementation. It performs none of the Definition of Done §9 reviews of RT-001 and completes no Review Checklist section for RT-001.
   c. Codex performs the independent Code and Testing reviews of RT-001 before merge.
   d. Any unresolved finding blocks approval: of the alternate's sign-off, of any review, and of the merge.
   e. The Architecture Authority reviews this designation before it is approved. The Architecture Authority reviews the alternate's sign-off record before it is relied on for gate 7.

7. Reviewer responsibilities for RT-001.
   - Architecture Authority (ChatGPT): Architecture review and Documentation review, completing Review Checklist sections 1 (Scope), 2 (Architecture), 5 (API), 7 (Documentation) and 10 (Acceptance).
   - Codex: Code review and Testing review, completing Review Checklist sections 3 (Repository), 4 (Code Quality), 6 (Testing), 8 (Security) and 9 (Performance).
   - The Review Checklist workflow order (Architecture, Code, Testing, Documentation, Approval, Merge) and its rule that no review stage is skipped apply unchanged. No review required by the Review Checklist or the Definition of Done is waived, shortened or reassigned because Codex is temporarily unavailable. Reviews that Codex performs wait for Codex.

8. Codex references (limited substitution).
   - Only for RT-001, and only while this designation is in effect, references to Codex as the implementing agent in ED-001 ("Codex implementation"), ED-004 ("Each Codex session implements only one approved package"), ED-005 ("Codex implements only approved architecture") and the V1 Freeze implementation workflow ("Codex Implementation Mode", "Implement with Codex") apply to the alternate.
   - Every constraint in ED-001, ED-004, ED-005 and the V1 Freeze remains fully applicable to the alternate: one approved package, approved architecture only, no architecture decisions, no scope changes, and stop and escalate if an architecture, dependency or structure change is needed.
   - No other package and no V1-wide responsibility is transferred. Codex's V1-wide sign-off, Codex's role for every other package, and Codex's reviewer roles in decision 7 stay with Codex.
   - This is not a blanket amendment. The approved text of ED-001, ED-004, ED-005 and the V1 Freeze is not changed by this decision, except for the V1 Freeze 1.3.0 record of this decision.

9. What this decision does not do.
   - It does not authorize RT-001 implementation. Gate 7 still requires every item in the RT-001 Gate 7 record, including Project Owner KPS approval, [Spec] clause acceptance, reviewer designation, baseline validator evidence, Definition of Ready evidence, gate verification by the Architecture Authority (Constitution §4) and the Project Owner's explicit authorization.
   - It does not record, imply or replace any Codex approval. Codex's Gate 4 Engineering Review (APPROVED WITH CONDITIONS) and the IE-ED011 findings are unchanged.
   - It does not change ED-011: the interim coding-standard rule still applies to RT-001 only, and `docs/04_CODING_STANDARD.md` must still be finalized before a second V1 implementation package is authorized.
   - It does not authorize any commit, merge or push. Each requires the Project Owner's explicit authorization (Constitution §4).

10. Codex return during RT-001 implementation.
    a. Notice. When Codex becomes available, the Project Owner notifies the alternate in the working session. Until that notice, the alternate continues within the authorized scope.
    b. Pause at a safe checkpoint. On notice, the alternate starts no new step of the RT-001 implementation sequence (`05_IMPLEMENTATION_PLAN.md` §Proposed sequence, steps 1–8). A safe checkpoint is the end of the step in progress. If that step cannot be finished without further design or a decision, the checkpoint is the moment of notice, and the step is reported as incomplete. After the checkpoint the alternate makes no further edits until decision 10d is recorded.
    c. Checkpoint report. At the checkpoint the alternate records, in the implementation worktree only: completed and incomplete steps; every file created or modified; the actual output of the test commands run at the checkpoint (no result is claimed for tests not run); known defects and open questions; and the exact Git state (HEAD and status). The alternate does not commit, revert, discard or stash anything without the Project Owner's explicit authorization; the Project Owner may authorize a checkpoint commit on `rt001/implementation`.
    d. Project Owner decision. The Project Owner decides, explicitly, one of:
       - (i) Codex takes over the remaining RT-001 scope; or
       - (ii) the alternate completes the already-authorized RT-001 scope.
       There is no default. Implementation stays paused until the decision is recorded.
    e. Recording. The decision is recorded in `docs/Implementation_Packages/RT-001_Runtime_Bootstrap/RESPONSIBILITY_TRANSFER_RECORD_[DATE].md`, stating: the decision, its date, the checkpoint commit or exact Git state, the checkpoint report, and who is Implementation Engineer for the remaining scope. The Gate 7 record cites it. Committing the record requires the Project Owner's authorization. Under (i) the designation ends on recording (decision 2); under (ii) it continues.
    f. Validity of completed work. Work completed by the alternate within the authorized scope remains valid work product of the same gate 7 authorization; it is neither discarded nor approved by the transfer. All of it is subject to the full reviews in decision 7. Codex's Code and Testing reviews cover all RT-001 code and tests, whoever wrote them. The gate 7 authorization continues for the same scope only; the transfer adds no scope and waives no review. Under (i), Codex's V1-wide sign-off is still required before merge (decision 4); Codex continuing the work is not itself that sign-off.

### Conditions summary for RT-001

| Step | Conditions |
|---|---|
| Implementation start (gate 7) | This decision approved and recorded; the alternate's sign-off record complete with no unresolved findings and reviewed by the Architecture Authority; every other gate 7 item complete, including Architecture Authority gate verification; the Project Owner's explicit implementation authorization. |
| Codex return during implementation | Decision 10: pause at a safe checkpoint, checkpoint report, the Project Owner's explicit decision, recorded transfer record. |
| Merge into `main` | Codex's V1-wide sign-off; Definition of Done §9 reviews approved (Architecture and Documentation by the Architecture Authority, Code and Testing by Codex) with every Review Checklist section completed; no unresolved findings; no Critical or Major findings; the Project Owner's explicit merge authorization. |

### Alternatives Considered

- Wait for Codex. No governance change; RT-001 implementation waits about one month.
- Rule that Implementation Engineer sign-off is not required for RT-001. Rejected: it removes a governance requirement in order to make an authorization valid.
- Treat the earlier Codex IE-ED011 review as sign-off. Rejected: it produced findings, not sign-off, and the Project Owner required a fresh review.
- Designate the alternate for all of V1. Not recommended: wider than needed, and it reduces independent review across every package.
- Let the alternate's sign-off fully replace Codex's (option B under decision 4). Not supported by the Architecture Authority review: it would approve the V1 Freeze as a whole without Codex.
- On Codex's return, automatically transfer RT-001 to Codex. Not adopted: the Architecture Authority asked for a Project Owner decision, and an automatic switch mid-step risks incomplete work.

### Consequences

Positive

- RT-001 implementation can be authorized without waiting for Codex, once the other gate 7 items are complete.
- Codex's independent Code and Testing reviews and V1-wide sign-off are preserved as merge conditions.
- A Codex return during implementation follows a defined procedure.

Negative

- The alternate's sign-off is not fully independent, because it prepared several of the reviewed documents; this is disclosed and mitigated by Architecture Authority review and Codex's pre-merge reviews.
- Code written before Codex's review may need rework.
- RT-001 cannot be merged before Codex returns.
- Additional governance records to maintain.

### Related Documents

- `docs/Constitution/KYRON_CONSTITUTION.md` (§2, §3, §4)
- `docs/Engineering/11_V1_FREEZE.md`
- `docs/Engineering/07_DEFINITION_OF_DONE.md`
- `docs/Engineering/06_REVIEW_CHECKLIST.md` (not yet on `main`)
- `docs/Implementation_Packages/RT-001_Runtime_Bootstrap/05_IMPLEMENTATION_PLAN.md`
- `docs/Implementation_Packages/RT-001_Runtime_Bootstrap/GATE_7_IMPLEMENTATION_AUTHORIZATION_2026-12-05.md`

---

# Decision Rules

Every new ADR must include:

- Context
- Decision
- Alternatives
- Consequences
- Status
- Date

Architecture changes are not valid until documented here.

Every new ADR, ADR amendment and governance decision is approved by the Project Owner after Architecture Authority review (`docs/Constitution/KYRON_CONSTITUTION.md` §4 and §7).

---

# Related Documents

- 01_MASTER_ENGINEERING_BOARD.md
- 02_PACKAGE_INDEX.md
- 03_MILESTONES.md
- 09_DEPENDENCY_MATRIX.md
- 11_V1_FREEZE.md

---

# Change Log

| Version | Date | Description |
|----------|------|-------------|
| 1.4.0 | 2026-12-05 | Recorded ED-012 (alternate Implementation Engineer for RT-001 only during Codex unavailability; limited V1 Freeze exception for RT-001 implementation start only; Codex's V1-wide sign-off and Code and Testing reviews remain required before merge; procedure for Codex's return during implementation). Approved by the Project Owner (2026-12-05). Architecture Authority final review of Revision 3: SUBSTANTIVELY ACCEPTABLE — no further revision required (2026-12-05, provided by the Project Owner). |
| 1.3.0 | 2026-12-04 | Recorded ED-011 (V1 Freeze readiness ruling): Architecture Authority review approved with minor wording conditions (applied; `docs/Engineering/ARCHITECTURE_AUTHORITY_REVIEW_ED011_2026-12-04.md`); approved by the Project Owner (2026-12-04); Context corrected from the Implementation Engineer review (IE-ED011-002): `docs/04_CODING_STANDARD.md` exists but is not finalized; Implementation Engineer sign-off pending. |
| 1.2.0 | 2026-12-04 | Recorded ADR-009 Addendum B (application-wide shutdown order; Project Owner decision SD-1). |
| 1.1.0 | 2026-12-04 | Under explicit Project Owner authorization: renumbered log-only decisions ADR-001–ADR-008 to ED-001–ED-008 to remove collisions with ADR files; added the ADR file index, the ED-005 clarification, ADR-009 Addendum A and ED-010 (KYRON Constitution); named the Project Owner as final approver. Approved by the Project Owner on 2026-12-04. |
| 1.0.0 | YYYY-MM-DD | Initial Architecture Decision Log |
