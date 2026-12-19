# KYRON Desktop V1
## Architecture Decision Log (ADR)

> **DECISION LOG 1.15.0 — PROPOSED — PENDING PROJECT OWNER APPROVAL — NOT EFFECTIVE.** Prepared 2026-12-19 to record the results of the retrospective review of M1 to M7. Base: Decision Log **1.14.0**, the living Decision Log (`08_ARCHITECTURE_DECISION_LOG_1.14.0.md`, SHA-256 `f84ed6a0b515c595beee42c8999b8c2240debb13d421860f8055ce32b56af73b`), which is **not edited**. This version is 1.14.0 unchanged, except: this banner; the Version and Last Updated rows; the recorded approval status of ED-027 (heading and one status line); **one new entry, ED-028** (before "Decision Rules"); and the Change Log rows 1.15.0 and 1.14.0. It takes effect, and becomes the living Decision Log, only on the Project Owner's explicit approval of this exact file; the approval record, not this banner, establishes that. Other draft or pending texts carried in this file are not adopted by that approval.
>
> **DECISION LOG 1.14.0 — PROPOSED — PENDING PROJECT OWNER APPROVAL — NOT EFFECTIVE.** Prepared 2026-12-19 to record the A-4 amendment §4.5A. Base: Decision Log **1.13.0**, the living Decision Log (`08_ARCHITECTURE_DECISION_LOG_1.13.0.md`, SHA-256 `4c8c7dd11638dc8ae2ccb08a4a366fb89bc931f7b6fe6bd863791351104d7397`), which is **not edited**. This version is 1.13.0 unchanged, except: this banner; the Version and Last Updated rows; the status of Addendum C in the ADR File Index row ADR-011; the recorded approval status of ED-026 (heading and one status line); **one new entry, ED-027** (before "Decision Rules"); and the Change Log rows 1.14.0 and 1.13.0. It takes effect, and becomes the living Decision Log, only on the Project Owner's explicit approval of this exact file; the approval record, not this banner, establishes that. Other draft or pending texts carried in this file are not adopted by that approval.
>
> **DECISION LOG 1.13.0 — PROPOSED — PENDING PROJECT OWNER APPROVAL — NOT EFFECTIVE.** Prepared 2026-12-19 to record the approved ADR-011 Addendum C. Base: Decision Log **1.12.0**, the living Decision Log (`08_ARCHITECTURE_DECISION_LOG_1.12.0.md`, SHA-256 `bdba34176f9ed2958719a9d73008338995727eb80f72edbfd8531203c5d70faf`), which is **not edited**. This version is 1.12.0 unchanged, except: this banner; the Version and Last Updated rows; the ADR File Index row ADR-011 (Addendum B's recorded status, and Addendum C); the recorded approval status of ED-025; **one new entry, ED-026** (before "Decision Rules"); and the Change Log rows 1.13.0 and 1.12.0. It takes effect, and becomes the living Decision Log, only on the Project Owner's explicit approval of this exact file; the approval record, not this banner, establishes that. Other draft or pending texts carried in this file are not adopted by that approval.
>
> **DECISION LOG 1.12.0 — PROPOSED (DRAFT REVISION 6) — PENDING ARCHITECTURE AUTHORITY RE-REVIEW AND PROJECT OWNER APPROVAL — NOT EFFECTIVE.** Prepared 2026-12-18 for local AI runtime management (Owner decisions D-1 to D-5 of 2026-12-18). Draft revision 1 (`f4d52dcd…`, `superseded_r1\`) draft revision 2 (`0357cf91…`, `superseded_r2\`) draft revision 3 (`eed654ee…`, `superseded_r3\`) draft revision 4 (`c7b37fa9…`, `superseded_r4\`) and draft revision 5 (`7ab82ee268faf6c3cef4a126f661aaa9bfc7d4c96c2ab0a19cb417e5f071c6b6`, `superseded_r5\`) are preserved in `KYRON_Review\Local_AI_Runtime_Manager_2026-12-18\`; revision 2 applied the Authority's corrections RC-02 to RC-07 (relayed 2026-12-18); revision 3 updated ED-025 to Addendum B Revision 0.3; revision 4 updated ED-025 to Addendum B Revision 0.4 (proposed design for RC-08; not resolved); revision 5 updated the references to Addendum B Revision 0.5; revision 6 records the Authority's consolidated ruling of 2026-12-18 in ED-025 and cites Addendum B Revision 0.6. **Base (verified, RC-02):** Decision Log **1.11.0** (`08_ARCHITECTURE_DECISION_LOG_1.11.0.md`, SHA-256 `82a24b0c6ba659090c3568b806c7b7c1bcb4b61aa260185585fede748c9e25e9`), which is **not edited**. It is the living Decision Log by the Project Owner's approval of 2026-12-17, `docs/governance/records/OWNER_APPROVAL_RECORD_VI-001_V2_DEFERRAL_2026-12-17.md` (SHA-256 `61a289ba7df9caccdec841b384fe1fdab005eba27703807a371ff49674b8caa0`), whose verbatim text includes "3. Make Decision Log 1.11.0 the living Decision Log." That approval covered **entry ED-024 and the lines needed to record it** and "adopts no other draft, proposed or pending content carried in those files"; under that record's procedure, the banners and "[on approval]"/"[pending]" markers inside 1.11.0 were left as approved, and the record, not the markers, establishes the status. **This version is 1.11.0 unchanged, except:** this banner; the Version and Last Updated rows; the ADR File Index row ADR-011 (Addendum A's effective status recorded; proposed Addendum B); the ED-024 heading and one recorded-status line at the start of its Status section (the original status text is kept); the Change Log row of 1.11.0 (approval date and record); **one new entry, ED-025** (before "Decision Rules"); and one Change Log row. Other markers carried from earlier versions (for example ED-022, ED-023 and older Change Log rows) are kept as recorded and are not re-stated here. **ED-025 is PROPOSED.** This version takes effect, and becomes the living Decision Log, only on the Project Owner's explicit approval after the Architecture Authority's re-review; revising it does not make it effective. 1.11.0's own banner text below is kept as recorded.
>
> **DECISION LOG 1.11.0 — PENDING PROJECT OWNER APPROVAL — NOT EFFECTIVE.** Prepared 2026-12-17 for the deferral of on-request screen analysis to V2. Base: Decision Log **1.10.0**, the living Decision Log (`08_ARCHITECTURE_DECISION_LOG_1.10.0.md`, SHA-256 `c0cfe791746e1f4ac045b1e5efcf39f72a52969b08462046de61e2ff532214ea`), which is **not edited**. This version is 1.10.0 unchanged, except: this banner; the Version and Last Updated rows; the ADR File Index row ADR-011 (Addendum A); **one new entry, ED-024** (before "Decision Rules"); and one Change Log row. Architecture Authority impact review: APPROVED WITH REQUIRED CORRECTIONS (as relayed; applied). It takes effect, and becomes the living Decision Log, only on the Project Owner's explicit approval. 1.10.0's own banner text below is kept as recorded.
>
> **DRAFT 1.10.0 — NOT EFFECTIVE.** Prepared 2026-12-12 on the Project Owner's authorization of steps i to iii (visual design recording). Base: Decision Log **1.9.0**, the living Decision Log (`08_ARCHITECTURE_DECISION_LOG_1.9.0.md`, SHA-256 `841f93f241ec807bb95feefc958268ad72aa5bc01286c5f759a3a7f6846215fb`; `docs/governance/records/OWNER_APPROVAL_RECORD_M8_OBS-001_GOVERNANCE_2026-12-12.md` item 1), which is **not edited**. This draft is 1.9.0 unchanged, except: this banner; the Version and Last Updated rows; **one new entry, ED-023** (before "Decision Rules"); and one Change Log row. **ED-022** is carried forward exactly as it stands in 1.9.0 ("APPROVED — RECORDING PENDING"); it is an **unrelated pending item** and is not resolved, altered or reinterpreted here. **Pending:** Architecture Authority review of this draft; then the Project Owner's approval. Formal architecture effectiveness of ED-023 is **not established** until then. 1.9.0's own banner text below is kept as recorded.
>
> **DRAFT 1.9.0 (draft revision 4) - NOT EFFECTIVE.** Prepared 2026-12-12. **Revision 4** applies the Project Owner's approvals 1–6 of 2026-12-12 (`KYRON_Review\M8_OBS_Integration_2026-12-11\OWNER_APPROVAL_RECORD_M8_APPROVALS_1-6_2026-12-12.md`): ADR-002 addendum r4 and ADR-001 addendum r3 **approved by the Project Owner** (authoritative ADR-001 copy confirmed; adapter exceptions accepted within AA-3's boundaries); ADR-005 r11 approval **confirmed**; ED-021/ED-022 numbering approved; **ED-021 (M8-D13) recorded as a deferred decision, not an effective scope change**. **Recording authorization remains pending** (approval 7); until recorded, none of these takes effect. Draft revision 3 (`cbff076850b8b4a74cba3817e7d61567a02b4547af78023dcb617ba4f9439424`) is preserved unchanged. Revision 3 notes: Draft revision 3 applies the Architecture Authority's disposition AA-5 (`KYRON_Review\M6_r11_Migration_2026-12-11\evidence\KYRON_AA_DISPOSITION_M6_2026-12-11.md` (SHA-256 `aea56ad2299b927a071a872723200540af33ef2868d36a8b13fcae7952c07c1b`)): the ADR-002 and ADR-001 addenda and ADR-005 r11 are recorded as **Architecture Authority-adopted drafts** (AA-1 to AA-3), not as approved or effective; the adapter exceptions are recorded as accepted in principle by the Authority within AA-3's limited scope, Owner acceptance pending; CL-1, CL-2, the informational undo-push handling and contract version "2" are added to the ADR-005 r11 section; AD-0 is recorded as **NO** with PD-8 option (a) pending (r2 contained no baseline-adoption entry, so nothing is removed); and, on the Project Owner's instruction of 2026-12-12, the proposed entries ED-021 (M8-D13) and ED-022 (M8-D17) are added. Every Project Owner approval, authoritative-copy confirmation, recording authorization, package ID, G1/G2, production-routing authorization and merge authorization remains **pending**. Draft revision 2 (`78d2160bf4881c0203ac6f474678b0e22426888933a83ad9da5350411e22a10f`) and revision 1 (`614ccc5705975dcb980cb8a23ee792da7077b611491de395dd406e26be5a8bf8`) are preserved unchanged. Version 1.8.0 (`08_ARCHITECTURE_DECISION_LOG_1.8.0.md`, SHA-256 `1d3d4733db2d1042e22dc7edf7b42ac6477f1ee9c87a96cbd6b61c299261a777`) is the living log and is not edited. Entry numbers ED-019 and ED-020 are not used here: both appear in unapproved drafts and are not reused; ED-021 and ED-022 are proposed (Project Owner to confirm). Version number: the unapproved draft ED-019 (`drafts/08_ARCHITECTURE_DECISION_LOG_1.8.0_DRAFT.md`) was to be rebased onto 1.9.0 (D-1); whichever is approved first takes 1.9.0 and the other is rebased (Project Owner decision).

---

# Document Information

| Field | Value |
|------|------|
| Document | Architecture Decision Log |
| Version | 1.15.0 (proposed; pending Project Owner approval). Living version until then: 1.14.0 |
| Status | Living Document |
| Project | KYRON Desktop V1 |
| Owner | Project Owner |
| Architecture Authority | ChatGPT |
| Final Approval | Project Owner (see `docs/Constitution/KYRON_CONSTITUTION.md`) |
| Last Updated | 2026-12-19 (1.15.0, proposed) |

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
| ADR-001 | Queue-Based Bridge | Approved (recorded as "Accepted"); [Architecture Authority-adopted; APPROVED by the Project Owner 2026-12-12; effective on recording of 1.9.0] amended for V1 by the ADR-001 V1 Addendum | `ADR-001-Queue-Based-Bridge.md` |
| ADR-002 | UCP Central Router | Approved (recorded as "Accepted"); [Architecture Authority-adopted; APPROVED by the Project Owner 2026-12-12; effective on recording of 1.9.0] amended for V1 by the ADR-002 V1 Addendum | `ADR-002-UCP-Central-Router.md` |
| ADR-003 | Provider Abstraction | Approved (recorded as "Accepted") | `ADR-003-Provider-Abstraction.md` |
| ADR-004 | Workspace-Oriented Desktop | Approved (recorded as "Accepted") | `ADR-004-Workspace-Oriented-Desktop.md` |
| ADR-005 | Engine SDK Standard | Approved (recorded as "Accepted"); amended for V1 by the V1 Disposition Addendum (2026-12-11); [Architecture Authority-adopted with CL-1/CL-2; Owner approval CONFIRMED 2026-12-12; effective on recording of 1.9.0] contract corrected by r11 (CR-1, CR-2) | `ADR-005-Engine-SDK-Standard.md`; `ADR-005_V1_Disposition_Addendum_Reduced_Executor_Contract.md` |
| ADR-006 | Memory Architecture | Approved (recorded as "Accepted") | `ADR-006-Memory-Architecture.md` |
| ADR-007, ADR-008 | Not assigned | — | — |
| ADR-010 | Not assigned. Drafts R1–R3 were never recorded; withdrawn by ADR-011 | — | — |
| ADR-009 | Runtime/Application Lifecycle Reconciliation | Approved; amended for RT-001 by Addendum A and application-wide by Addendum B (shutdown order) | `ADR-009-Runtime-Application-Lifecycle-Reconciliation.md` |
| ADR-011 | Unified KYRON Platform with EREN as an Internal AI Engine, Reconstructed in `KYRON_UNIFIED` | Approved by the Project Owner (2026-12-05, decision A-3); takes effect when this entry is recorded; V1 scope amended by Addendum A (screen analysis Deferred to V2; in effect since 2026-12-17, `OWNER_APPROVAL_RECORD_VI-001_V2_DEFERRAL_2026-12-17.md`); and by Addendum B (local AI runtime management; in effect since 2026-12-18, `OWNER_APPROVAL_RECORD_AI-011_STAGE2_G1_SPEC_2026-12-18.md`); Addendum C (V1 scope completion) approved by the Project Owner and in effect since 2026-12-19 (`OWNER_APPROVAL_RECORD_ADR-011_ADDENDUM_C_2026-12-19.md`, `OWNER_APPROVAL_RECORD_DECISION_LOG_1.13.0_2026-12-19.md`) | `ADR-011-Unified-KYRON-Platform.md` (Revision 2.4, SHA-256 `8452bb6760fa5ad3ff9459d5bf0cb256e1a7dbf9a59f252ddee84e63282b8d97`); `ADR-011_Addendum_A_Screen_Analysis_Deferred_to_V2.md` (Revision 1.0, SHA-256 `fd0df794da4afc2078043a0ee0d336a9a52827a7ebc2e0aa2a65646684691101`); `ADR-011_Addendum_B_Local_AI_Runtime_Management.md` (Revision 0.6, SHA-256 `fb6b39c4e94e033ad05387ed34111f95489fae24052853ae37623eca33a13bcb`); `ADR-011_Addendum_C_V1_Scope_Completion.md` (Revision 0.4, SHA-256 `beef9d63aa5605d78de6961dbf922c759f6032b098f253d2bcf0bbb769d5f694`) |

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

# KYRON_UNIFIED entries (DRAFT 1.5.0)

**Path note.** The entries above cite paths in the original KYRON repository. In `KYRON_UNIFIED`, the same documents are in `docs/governance/`, `docs/architecture/adr/` and `docs/packages/RT-001/`. Each location and its source hash is listed in `docs/governance/adoption/GOVERNANCE_BASELINE_SOURCES.tsv`.

**Source records** for the entries below (all in `docs/governance/records/`): the Owner decision record of 2026-12-05 (`7b05e779...`), its Supplement 1 (`30b50bde...`), the Phase 0 step 0.1 approval record (`e897b7ca...`) and its Supplement 1 (`14fc00d4...`).

---

## ADR-011

### Title

Unified KYRON Platform with EREN as an Internal AI Engine, Reconstructed in `KYRON_UNIFIED`

### Status

Approved by the Project Owner (2026-12-05, decision A-3), after Architecture Authority review. Takes effect when this entry is recorded (Constitution §7.4)

### Date

2026-12-05

### Context

KYRON Desktop and ErenAI were separate codebases. The Project Owner directed a unified platform, reconstructed in a new repository.

### Decision

Adopt `docs/architecture/adr/ADR-011-Unified-KYRON-Platform.md` (Revision 2.4, SHA-256 `8452bb6760fa5ad3ff9459d5bf0cb256e1a7dbf9a59f252ddee84e63282b8d97`), unchanged. The approval sets architectural direction only. It does not amend ADR-002 or ADR-001: their V1 dispositions are separate addenda (PROPOSED), to be approved and recorded before G2 of the first package that implements request routing.

### Related Documents

- `docs/architecture/adr/ADR-011-Unified-KYRON-Platform.md`
- `docs/governance/records/OWNER_DECISION_RECORD_PHASE0_PREREQUISITES_2026-12-05.md`

---

## ED-013

### Title

V1 Engineering Freeze 1.4.0 for `KYRON_UNIFIED`

### Status

Approved by the Project Owner (2026-12-05, decision A-4). Takes effect when recorded. A-3, A-5 and A-6 are approved (A-5 condition confirmed 2026-12-06), as its §1 requires

### Date

2026-12-05

### Decision

V1 Freeze 1.4.0 is V1 Freeze 1.3.0 (`docs/governance/11_V1_FREEZE.md`, unchanged) as amended by `docs/governance/amendments/A-4_V1_FREEZE_1.4.0_AMENDMENT_R6.md` (A-4 Revision 6, SHA-256 `39ab284a25a6a0bee82e43609d505cc78e10255d542ba1b7c266725f830c1111`), unchanged. No consolidated 1.4.0 text is written (step 0.4 decision G-2). The amendment includes the Project Owner's decisions Q-A4-1 to Q-A4-9. The items marked in it for the Project Owner's confirmation are resolved: AA-04 and AA-14 are approved (ED-016), and AA-09 is approved (ED-016).

### Related Documents

- `docs/governance/11_V1_FREEZE.md`
- `docs/governance/amendments/A-4_V1_FREEZE_1.4.0_AMENDMENT_R6.md`

---

## ED-014

### Title

Governance adoption for `KYRON_UNIFIED` (A-5)

### Status

Approved by the Project Owner: conditionally on 2026-12-05; condition (Architecture Authority review) reported closed and confirmed on 2026-12-06 ("Yes, confirmed")

### Date

2026-12-06

### Decision

The governance baseline is adopted by the Blueprint §4A.1 mechanism. Approvals do not transfer automatically. The documents are copied byte-identical with hashes (`docs/governance/adoption/GOVERNANCE_BASELINE_MANIFEST.sha256`). The classification of each legacy decision (retained, re-scoped, superseded, repository-specific) is `docs/governance/adoption/A-5_ADOPTION_RECONCILIATION_R4.md`, unchanged. The authoritative copies of the untracked documents were confirmed by the Project Owner (`docs/governance/adoption/AUTHORITATIVE_SOURCE_INVENTORY.md`). Recorded with it, verbatim:

- **C-8:** "Approved conditionally. Preserve applicable technical review criteria. Do not transfer the legacy Gate 4 as a new authorization gate. RT-001 relocation remains subject to its applicable G1/G2 requirements."
- **C-9:** "Approved for Codex-specific use only. It must not govern Claude's implementation workflow for KYRON_UNIFIED." (`docs/governance/templates/05_CODEX_PROMPT_TEMPLATE.md`)
- **C-10:** "Approved conditionally as a reusable structural template. The implementation-agent field must be configurable. Do not hardcode Codex as the implementer for new KYRON_UNIFIED specifications." The revision (`docs/governance/templates/04_KPS_TEMPLATE.md`, SHA-256 `cbb0a844f20cd953eda9705eb4544cac922fb63ed4c4364c70ed64f5c5dc8f87`) was approved, so the condition is met. Its version is **1.1.0**. The template file is kept byte-identical as approved; this entry records the version

---

## ED-015

### Title

Implementing agent for `KYRON_UNIFIED` (A-6)

### Status

Approved by the Project Owner (2026-12-05, decision A-6)

### Date

2026-12-05

### Decision

Claude (Claude Code) is designated primary implementing agent for `KYRON_UNIFIED` under V1 Freeze 1.4.0 (A-4 R6) §4.7: specification only after G1; implementation only after G2 and within the approved specification; no commit, merge, push, remote creation or release without the Project Owner's explicit approval; destructive and history-rewriting operations only with explicit approval. Codex is the final independent auditor only (A-4 R6 §4.7A). Constitution §3 ("another implementing agent designated by the Project Owner") applies. ED-012 remains the record of the original repository.

---

## ED-016

### Title

`KYRON_UNIFIED` Phase 0 prerequisite decisions

### Status

Approved by the Project Owner (dates per item)

### Date

2026-12-05 to 2026-12-06

### Decision

This entry **records and summarizes** decisions the Project Owner has already approved, as set out in the source records listed at the start of this section. Only text in quotation marks is verbatim; the rest is a summary, and the source records govern.

| Item | Decision recorded | Date |
|---|---|---|
| A-1 | Destination `C:\Users\Admin\Documents\KYRON_UNIFIED`, repository name `KYRON_UNIFIED` | Date not separately recorded (given by the Project Owner; Blueprint Revision 2.1) |
| A-2 | Source baselines (KYRON `7485b60` code, `f875bed` governance; ErenAI `3509a41` + snapshot S-ERN-1; KYRON untracked state in S-KYR-1); snapshots under `KYRON_UNIFIED_SOURCES` | 2026-12-05 |
| A-7 | Skeleton conventions: lowercase package names; ADR-011 D3 layout including `eren/ai`, `eren/conversation`, `eren/vision`, `eren/files`, `shared/storage`; Python 3.12.10, PyQt6, pytest; screen grab in `eren/vision/` | 2026-12-05 |
| A-8 | RT-001 relocated by reuse, in principle; the relocation itself runs as package RT-001 through G1 and G2 | 2026-12-05 |
| AA-04 | Power commands, after confirmation, are missions | 2026-12-05 |
| AA-09 | Prefix `UIK` for area 2 (Desktop Foundation); new packages `UIK-<NNN>` | 2026-12-05 |
| AA-14 | Screen capture deleted after the answer and on every failure path; leftovers deleted at the next start | 2026-12-05 |
| Blender phase | "Keep Blender in Phase 7." | 2026-12-05 |
| Blueprint | Blueprint Revision 2.2 approved (planning document; SHA-256 `a277b8f700aaa11fa1f5c69ff9290a0415de5bf1f60db2aaed66cafcc26221a7`) | Reported 2026-12-06 |
| Phase 0 | "Phase 0 has now received explicit Owner authorization." Step by step; authorizes no package | 2026-12-06 |

---

## ED-017

### Title

RT-001 relocation scope; startup and entry point deferred to a separate Phase 2 package; RT-001 test count 193

### Status

Approved by the Project Owner (2026-12-06, RT-001 G1 decision): "I approve RT-001 Relocation Specification v1.7.0 Draft r3 for G1. I accept the recommended decisions D-1 through D-12 as presented in r3, including D-12 option B-3."

### Date

2026-12-06

### Decision

Source record: `docs/governance/records/OWNER_DECISION_RECORD_RT-001_G1_2026-12-06.md` (GR-1), which governs. Summary:

- **G1 approved** for RT-001 ("Runtime Foundation", ID and name kept, D-11): specification v1.7.0, file `docs/packages/RT-001/G1_2026-12-06/RT-001_RELOCATION_SPECIFICATION_v1.7.0_DRAFT_r3.md`, SHA-256 `89afd7f0b732efc3c33baacfcbbc641e48eacb59bb4903e4554f384d64954c3a`, with its r2 annexes (mapping, edit inventory, test traceability). Source: KYRON `7485b60`.
- **Scope (D-2, R-A):** RT-001 relocates by reuse, in Phase 1, 12 RT-001 source files to `desktop/system/` and 179 tests. `startup_manager.py`, `main.py`, their 14 tests and FR-020/FR-021 move to a separate Phase 2 package (working label RT-004; ID assigned at its own G1), because `startup_manager.py` depends on `WindowManager` and `MainWindow` from `desktop/ui`.
- **Test count (D-1):** 193 RT-001 tests at `7485b60` (192 was counted at `d14c3e0`, before the F2 regression test); 179 in RT-001, 14 in RT-004.
- **Dependency (D-3):** `ConfigManager` reused unchanged at `shared/configuration/config_manager.py` within RT-001, with its 5 tests.
- **Edits (D-6):** only the 76 inventoried line edits (62 import, 14 module-path literal).
- **Expected G2 result:** 184 RT-001 package tests; full run 206 passed.
- **Precedence (D-12, B-3):** as a later approved decision (Constitution §2 item 2), GR-1 supersedes A-8 (ED-016) within its scope (RT-001 relocation scope and test count); relocation by reuse is unchanged. The conflicting Blueprint Revision 2.2 passages are corrected by Blueprint Revision 2.3 (Architecture Authority review, Project Owner approval).
- **Not authorized:** implementation, G2, commits, merges, pushes. RT-001's G2 is requested only after GR-1, this entry (GR-2), the new Package Index version (GR-3) and Blueprint Revision 2.3 are approved and in place.

### Related Documents

- `docs/governance/records/OWNER_DECISION_RECORD_RT-001_G1_2026-12-06.md`
- `docs/packages/RT-001/G1_2026-12-06/RT-001_RELOCATION_SPECIFICATION_v1.7.0_DRAFT_r3.md`
- Package Index, new version (GR-3); Blueprint Revision 2.3

---

## ED-018

### Title

RT-001 G2: implementation of specification v1.7.0, deviation DV-1, relocation record (D-10)

### Status

Approved by the Project Owner (2026-12-06): G2 — "I authorize G2 for package RT-001 "Runtime Foundation": implement specification v1.7.0 (SHA-256 `89afd7f0b732efc3c33baacfcbbc641e48eacb59bb4903e4554f384d64954c3a`) at baseline `02d7f7e`, per G2 readiness record `87535a0edbe1fa05d59343c15d92d56a11b852b96d25516f67d9f40c97956893`, within the approved scope, acceptance criteria, rollback procedure and exclusions." DV-1 — "Approve DV-1". Architecture Authority: gate verification passed; DoD §9 Architecture, Code, Testing and Documentation reviews recommended PASS (both as relayed by the Project Owner).

### Date

2026-12-06

### Decision

Source records, which govern: `docs/packages/RT-001/G2_READINESS_2026-12-06/RT-001_G2_READINESS_RECORD_2026-12-06.md`; `docs/packages/RT-001/G2_2026-12-06/RT-001_DV-1_DEVIATION_RECORD_DRAFT_2026-12-06.md` (`59283ed2…`) and `RT-001_DV-1_APPROVAL_RECORD_2026-12-06.md` (`e3b1fbc2…`); `docs/packages/RT-001/RT-001_RELOCATION_RECORD_2026-12-06.md` (D-10, `38f8688d…`); `docs/provenance/RT-001.md`. Summary:

- **Implemented** under G2, at baseline `02d7f7e`, from KYRON `7485b60`: mapping rows 1–29 reused (12 RT-001 files to `desktop/system/`, `ConfigManager` to `shared/configuration/`, settings, tests), 4 test package markers, the provenance record and 29 provenance-manifest entries; exactly the 76 inventoried edits.
- **DV-1 (approved):** the only exception to the protected-file scope — `tests/tools/test_provenance_check.py` line 175, `assert stats["entries"] == 0` → `== 29`. Specification v1.7.0 unchanged. Maintenance rule: a package that changes the number of provenance entries updates this literal and lists the file in its specification.
- **Verified:** full suite 206 passed (0 failed, skipped or errors); RT-001 package 184 passed; test-ID traceability complete; mechanical diff 76/76 with 13 byte-identical files; validator 0 findings; provenance check 0 findings, 29 entries, 1,397 snapshot files; governance baseline 46/46.
- **Deferred within V1:** `startup_manager.py`, `main.py`, their 14 tests and FR-020/FR-021 (planned Phase 2 package, working label RT-004; ED-017).
- **Not authorized by this entry:** any commit, merge or push; each needs the Project Owner's explicit authorization.

### Related Documents

- `docs/packages/RT-001/RT-001_RELOCATION_RECORD_2026-12-06.md`
- `docs/packages/RT-001/G2_2026-12-06/RT-001_DV-1_DEVIATION_RECORD_DRAFT_2026-12-06.md`
- `docs/packages/RT-001/G2_2026-12-06/RT-001_DV-1_APPROVAL_RECORD_2026-12-06.md`
- `docs/provenance/RT-001.md`

---

## ADR-005 V1 Disposition Addendum

### Title

Reduced Executor Contract (KYRON Desktop V1)

### Status

Approved by the Project Owner (2026-12-11) after Architecture Authority approval of the Executor Contract Review r9 ("AA APPROVED — ADR-005 r9", as relayed by the Project Owner); recording authorized by the Project Owner (2026-12-11, governance closure package revision 2). **Takes effect with this entry** (Constitution §7.4). V1 only.

### Date

2026-12-11

### Decision

For KYRON Desktop V1, the executor interface is reduced to `metadata`, `capabilities`, `execute(request)` and `shutdown()`; `initialize()`, `get_status()` and `health_check()` are not required. The executor contract retains rules R-1 to R-13 and the timeout, outcome, validation and evidence requirements of §§4.2–4.8 of the Executor Contract Review r9 (SHA-256 `4f7e63d5592e79e983a2143e0b383ca7d4faebda09087234d96ce0a9723674b5`). The §4.8 outcome-consistency matrix is normative for the CREATE operation; any other operation defines its own evidence before its capability is enabled. Destructive capabilities remain prohibited unless separately authorized by the Project Owner. ADR-005's text is unchanged (Constitution §7.5); all other ADR-005 requirements remain in effect unless modified by the addendum.

### Note (informational)

The approved r9 review addresses the executor-contract subject matter associated with ADR-011 Q-4 (AA-08). This statement does not formally close Q-4, does not modify ADR-011 and does not change its "Deferred" status; formal closure remains pending under the procedure governing ADR-011's open questions.

### Not decided by this entry

The ADR-002 addendum (ADR-011 Q-2; prerequisite for production routing, AQ-6) and the ADR-001 addendum; formal closure of ADR-011 Q-4; implementation of any kind; G1 or G2; phase transitions; commits, merges or pushes.

### Related Documents

- `docs/architecture/adr/ADR-005_V1_Disposition_Addendum_Reduced_Executor_Contract.md`
- `docs/architecture/adr/ADR-005_Executor_Contract_Review/EXECUTOR_CONTRACT_REVIEW_ADR-005_DRAFT_2026-12-11_r9.md`
- `docs/architecture/adr/ADR-005_Executor_Contract_Review/MANIFEST_SHA256.txt`
- `docs/governance/records/OWNER_APPROVAL_RECORD_ADR-005_r9_EXECUTOR_CONTRACT_2026-12-11.md`
- `docs/governance/records/OWNER_APPROVAL_RECORD_ADR-005_GOVERNANCE_CLOSURE_2026-12-11.md`

---

## ADR-002 V1 Addendum — UCP disposition (PROPOSED)

### Status

**ARCHITECTURE AUTHORITY-ADOPTED DRAFT — NOT IN EFFECT.** Text: `ADR-002_ADDENDUM_PROPOSED_V1_UCP_DISPOSITION_2026-12-11_r4.md` (SHA-256 `bf409d48f9b33f350d2ecf4f565461f2613614193470ffd238d529b27b15555c`).

**Architecture Authority (AA-2, `KYRON_Review\M6_r11_Migration_2026-12-11\evidence\KYRON_AA_DISPOSITION_M6_2026-12-11.md` (SHA-256 `aea56ad2299b927a071a872723200540af33ef2868d36a8b13fcae7952c07c1b`)):** "Adopt r4 as the Architecture Authority's §7.1 draft for Project Owner review. Confirm its §11 impact review in principle: ADR-001 is affected and requires its separate formal disposition. [...] This AA adoption is not Project Owner approval, recording, G1/G2 authorization, or production-routing authorization."

**Project Owner approval:** **APPROVED 2026-12-12** (approval 3, `KYRON_Review\M8_OBS_Integration_2026-12-11\OWNER_APPROVAL_RECORD_M8_APPROVALS_1-6_2026-12-12.md`): "ADR-002 Addendum r4: APPROVED. I acknowledge its stated consequence of clearing the M6 Blender G2 gate. This approval does not authorize additional implementation, commits, or unrelated work." **Recording authorization:** pending. Takes effect only when recorded (Constitution §7.4). Gate (AA-2): approved and recorded before BL-001 G2 and before production routing; for OBS-001, also before its G2 (Architecture Authority B-7, relayed 2026-12-12).

### Decision (proposed)

In `KYRON_UNIFIED` V1 the UCP is not implemented. Mission Actions are dispatched by the executor registry and direct requests by the EREN facade; these two paths replace UCP routing for V1 only. ADR-002's text is unchanged and remains the long-term decision.

---

## ADR-001 V1 Addendum — Queue-Based Bridge disposition (PROPOSED)

### Status

**ARCHITECTURE AUTHORITY-ADOPTED DRAFT — NOT IN EFFECT.** Text: `ADR-001_ADDENDUM_PROPOSED_V1_DISPOSITION_2026-12-11_r3.md` (SHA-256 `6e754b4b3745b6835168fea3f6532348c0e2119bd9c71d082383bc9ce05b2bf3`).

**Architecture Authority (AA-3, `KYRON_Review\M6_r11_Migration_2026-12-11\evidence\KYRON_AA_DISPOSITION_M6_2026-12-11.md` (SHA-256 `aea56ad2299b927a071a872723200540af33ef2868d36a8b13fcae7952c07c1b`)):** "Adopt r3 as the Architecture Authority's §7.1 draft for Project Owner review. Disposition the OBS client, Godot launcher, and Premiere launcher exceptions as **accepted in principle, limited to the V1 adapter-isolation proposal**: each must remain isolated under `integrations/<app>` and be reached only from `eren/engines`. This is not permission for production routing or for bypassing applicable package, review, security, or approval gates. The addendum remains proposed/not in effect until the Project Owner approves it and authorizes recording. The Project Owner must also confirm the authoritative ADR-001 copy, as identified in the request package."

**Project Owner approval:** **APPROVED 2026-12-12** (approval 4, `KYRON_Review\M8_OBS_Integration_2026-12-11\OWNER_APPROVAL_RECORD_M8_APPROVALS_1-6_2026-12-12.md`): "ADR-001 Addendum r3: APPROVED. I confirm the identified repository copy as authoritative and accept the documented OBS, Godot, and Premiere adapter exceptions, subject to their stated architectural boundaries. This does not authorize Premiere implementation or M9 commencement." **Authoritative ADR-001 copy confirmed:** `docs/architecture/adr/ADR-001-Queue-Based-Bridge.md`, SHA-256 `31a61724a9a4fbcf4aad8b61211eeb73b7c74d7e8ff287d5bc480144e6bbc63c`. **Recording authorization:** pending.

### Decision (proposed)

For V1, "The Runtime communicates only with UCP" does not apply as written; its intent is kept (desktop → EREN facade; only the mission worker calls `integrations`). Blender meets "Queue and Bridge" through Queue Client → command queue → Bridge Server → Adapter → Executors → Blender API. The OBS client and the Godot and Premiere launchers are adapter exceptions **accepted in principle by the Architecture Authority, limited to the V1 adapter-isolation proposal** (each isolated under `integrations/<app>` and reached only from `eren/engines`; AA-3); **accepted by the Project Owner on 2026-12-12 within those boundaries** (approval 4); recording this addendum records that acceptance.

---

## ADR-005 V1 Disposition Addendum — Correction 1 (PROPOSED)

### Status

**ARCHITECTURE AUTHORITY-ADOPTED WITH CLARIFICATIONS — NOT IN EFFECT.** Text: Executor Contract Review r11 (proposed; SHA-256 `2ed17d38989e4ff4552e50164baf87c2ec7c21f86d208cd05204932793841c35`), correcting r9 by CR-1 (owner-marker claim/withdraw arbiter, with owner-marker rules M-1 to M-8 for ownership, crashes, stale markers and cleanup) and CR-2 (undo step after the change). r10 was reviewed and not approved. Until approved and recorded, r9 remains the effective contract.

**Architecture Authority (AA-1, `KYRON_Review\M6_r11_Migration_2026-12-11\evidence\KYRON_AA_DISPOSITION_M6_2026-12-11.md` (SHA-256 `aea56ad2299b927a071a872723200540af33ef2868d36a8b13fcae7952c07c1b`)):** "Architecture Authority adopts proposed ADR-005 r11 for submission to the Project Owner's approval and recording. r9 remains effective until the Project Owner approves and the adopted decision is properly recorded." With:

- **CL-1 (required), added to §4.6 item 2:** "The undo step is pushed in every path in which at least one scene-changing call was made, including when the executor fails after a change, and always before the post-check. If no scene-changing call was made, no undo step is pushed."
- **CL-2 (adopted), replacing the §4.5 D-4 message:** "Blender may have taken the command but did not answer within 15 seconds. It may or may not have changed the scene, and it may still finish."
- **Failed after-change undo push:** "report as informational text in the user message (the proposed 'Undo may not be available for this command' wording), not as a new `error_code`. The push failure does not itself alter the evidence-based action outcome; preserve the outcome/partial classification from the application evidence. The implementation must not imply that undo is guaranteed."
- **Contract version:** "adopt `"2"` for `CONTRACT_VERSION`."
- **Implementation tests:** FR-03 cases added as tests 16–19; tests M-2 to M-8 remain mandatory.

**Project Owner approval:** **CONFIRMED 2026-12-12** (approval 5, `KYRON_Review\M8_OBS_Integration_2026-12-11\OWNER_APPROVAL_RECORD_M8_APPROVALS_1-6_2026-12-12.md`): "ADR-005 r11: CONFIRMED. I confirm the existing Owner approval record, provided the referenced artifact and approval record match." Condition checked: the r11 in the Authority's M6 transmittal is byte-identical to `2ed17d38…`; the earlier approval evidence was the statement in `M6_R11_CLOSEOUT_REPORT.md` (no formal record existed), and this confirmation is the formal approval record. **Recording authorization:** pending. Until recorded, r9 remains the effective contract.

---

## Architecture Authority disposition AD-0 — M1–M5 baseline adoption: NO (recorded as an Authority disposition)

### Status

**ARCHITECTURE AUTHORITY DISPOSITION (AA-4), recorded under AA-5 item 3.** Not a Project Owner decision. Source: `KYRON_Review\M6_r11_Migration_2026-12-11\evidence\KYRON_AA_DISPOSITION_M6_2026-12-11.md` (SHA-256 `aea56ad2299b927a071a872723200540af33ef2868d36a8b13fcae7952c07c1b`).

### Disposition

> "A single baseline-adoption decision may **not** replace the retroactive package gates for M1–M5 under the cited A-4 R6 §4.5 and Constitution governance as presented in this package. [...] Therefore the M1–M5 baseline adoption proposal r2 is **not adopted**. Project Owner PD-8 should proceed with option (a): retroactive package gates per module. M1–M5 remain experimental until those gates are satisfied. This decision does not prohibit the Owner from requesting a properly governed amendment to the gate policy."

### Consequences

- The M1–M5 baseline adoption proposal is **not** a proposed adopted decision in this log. It is retained as history: `KYRON_Review\M6_Production_Readiness_2026-12-11\G_M1-M5_baseline_adoption\M1-M5_BASELINE_ADOPTION_PROPOSAL_r2.md` (SHA-256 `76313725cb490b9ca8e6f957b128b8f1fb2ad5db01e652eb30f5b78358ffef80`).
- **PD-8: option (a)**, retroactive package gates per module (package ID, specification approval, G1, G2), as directed by the Authority. **The Project Owner's decision on PD-8 is pending.**
- No package ID, G1 or G2 for M1–M5 is granted by this entry.

---

## ED-021 (DEFERRED DECISION)

### Title

M8 decision D13 — moving the exact OBS recording into its KYRON session folder: recorded as a deferred decision (not an effective scope change)

### Status

**Approved by the Project Owner for recording as a DEFERRED DECISION** (approval 6, 2026-12-12, `KYRON_Review\M8_OBS_Integration_2026-12-11\OWNER_APPROVAL_RECORD_M8_APPROVALS_1-6_2026-12-12.md`): "ED-021 / ED-022 / D13: APPROVED with D13 recorded as a DEFERRED DECISION. Do not record it as an effective scope change. Implementation remains deferred, and the scope can be reconsidered through a future explicit Owner decision." **Recording:** [PENDING the Project Owner's authorization, approval 7].

### Date

Decision D13: 2026-12-11. Deferral: 2026-12-12. Recording: [on approval].

### Context

V1 Freeze 1.4.0 (A-4 R6) row 16 excludes "File move/copy/download processing (B-6)", and row 11 limits OBS to "Connect, start/stop recording, scene switch, recording-session naming". After the M8 live tests, the Owner adopted the established recording workflow (M8-D12: OBS records to its own path). M8-D13 (2026-12-11) proposed a narrow amendment for moving the exact recording into its session folder; the Architecture Authority's ADR-level decision on the file move (M8-D14) was requested and remains open.

### Decision

M8-D13 as originally decided (`PO_M8_DECISIONS_D12-D16_2026-12-11.md`, quoted for the record):

> **M8-D13 (a)** — **Narrow V1 scope amendment** (A-4 rule 7; a partial decision of B-6): moving **only the exact recording returned by OBS**, **only into its corresponding KYRON session folder**, **only after the Project Owner's confirmation**. No overwriting. The original must remain intact until the destination is verified. **All other file movement remains outside V1** (R-15)

**is recorded as a DEFERRED DECISION and NOT as an effective scope change** (Owner approval 6, 2026-12-12), following the Owner's deferral of 2026-12-12 (`PO_M8_DECISIONS_FINDINGS_2026-12-12.md`): "Recording-file organization: DEFER OUTSIDE THE CURRENT M8 IMPLEMENTATION SCOPE. FR-OBS-09 remains unimplemented. Any future implementation requires the M8-D14 Architecture Authority decision and appropriate scope approval."

### Consequences

- **V1 scope is unchanged:** A-4 R6 row 16's exclusion and functionality-register row R-15 ("Open (pending decision B-6)") stand.
- FR-OBS-09 (organize) is not implemented and not authorized.
- Reconsideration requires a **future explicit Owner decision** on scope **and** the Architecture Authority's M8-D14 decision.

### Related Documents

- `KYRON_Review\M8_OBS_Integration_2026-12-11\PO_M8_DECISIONS_D12-D16_2026-12-11.md`
- `…\PO_M8_DECISIONS_FINDINGS_2026-12-12.md`
- `…\OWNER_APPROVAL_RECORD_M8_APPROVALS_1-6_2026-12-12.md`
- `…\AA_REQUEST_M8-D14_RECORDING_ORGANIZE_2026-12-11.md`
- `…\OBS-001_SPECIFICATION_DRAFT_v0.2.0.md` (FR-OBS-09 text, reference only); `…_v0.3.1.md` §1

---

## ED-022 (APPROVED — RECORDING PENDING)

### Title

M8 scope amendment D17: OBS timestamp markers in V1 (OBS-001 v0.3), stored only in the session's `session.json`

### Status

**Approved by the Project Owner** (numbering and text as drafted; approval 6, 2026-12-12, `KYRON_Review\M8_OBS_Integration_2026-12-11\OWNER_APPROVAL_RECORD_M8_APPROVALS_1-6_2026-12-12.md`). Owner decisions M8-D17 to M8-D22, 2026-12-11.

**Recording:** [PENDING the Project Owner's authorization].

**Authority:**
- B-5 (relayed): "D13/D17 scope changes must be recorded before G2."
- B-3 and B-4 (relayed): the specification chain is accepted, and its content accepted with required corrections.

### Date

Decision: 2026-12-11. Recording: [on approval].

### Context

- A-4 R6 §3 row 11 excludes "Further OBS features".
- M8-D8 had deferred clip marking (register row R-27) to V2.

### Decision

Recorded as given (`PO_M8_DECISIONS_D17-D22_2026-12-11.md`):

> **M8-D17 (a)** — Include timestamp markers in V1 OBS integration, **within M8 as OBS-001 v0.3**. **This reverses M8-D8 for R-27** ("deferred to V2") and is a **V1 scope amendment** (A-4 rule 7; row 11 "further OBS features") limited to markers stored in KYRON's own session

**With:**
- **D18 (a):** flexible marker phrases with optional notes;
- **D19 (a):** OBS's own recording time, verified live;
- **D20:** `session.json` is the single authoritative marker store, with no `markers.txt`;
- **D21 (a):** refuse markers for recordings not started through KYRON;
- **D22 (a):** no native OBS chapters.

**Later Owner decisions** (`PO_M8_DECISIONS_FINDINGS_2026-12-12.md`):
- F-1 fix authorized and implemented (association of the running recording with the session);
- F-2 interpretation accepted (mission history is the command record);
- the pause limitation accepted.

### Consequences

- V1 area 11 includes timestamp markers with OBS's `outputDuration` as the only time source, an optional note of at most 100 characters (never logged), sequential ids, atomic storage in `session.json`, and refusal for unassociated recordings (FR-OBS-10 to FR-OBS-15).
- **Excluded:** `markers.txt` or any global store; native chapters; Premiere marker export (future); editing or deleting markers.
- The implementation exists uncommitted on `experimental/m1-m6`. **This entry authorizes no G2, commit or production routing.**

### Related Documents

- `KYRON_Review\M8_OBS_Integration_2026-12-11\PO_M8_DECISIONS_D17-D22_2026-12-11.md`
- `…\PO_M8_DECISIONS_FINDINGS_2026-12-12.md`
- `…\OBS-001_SPECIFICATION_DRAFT_v0.3.0.md`, `…_v0.3.1.md` (and the corrected successor, `…_v0.3.2.md`)
- `…\FUNCTIONALITY_REGISTER_PROPOSED_M8_r3.md` (row R-27)
- `…\AA_DECISIONS_M8_B1-B8_RELAYED_2026-12-12.md`

---

---

## ED-023 (PROPOSED — PENDING ARCHITECTURE AUTHORITY REVIEW AND PROJECT OWNER APPROVAL)

### Title

Visual design direction for the post-V1 release (Owner decisions O-1 to O-8 and F-1 to F-7)

### Status

**PROPOSED.** Owner decisions made and recorded (`docs/governance/records/OWNER_DECISION_RECORD_VISUAL_DESIGN_2026-12-12.md`). Architecture Authority disposition on reconciliation record r2: **APPROVED FOR FORMAL GOVERNANCE PROCESS** (`KYRON_Review\Visual_Design_Review_2026-12-12\AA_DECISIONS_VISUAL_DESIGN_r2_2026-12-12.md`). This entry takes effect only when this Decision Log version is approved by the Project Owner after Architecture Authority review and recorded. **Implementation is not authorized.**

### Context

The Project Owner approved a visual design direction for KYRON Desktop (O-1 to O-8, `Visual Design Owner Decision Record.md`), reconciled with the effective architecture in reconciliation record r2 and the corrections sheet, with decisions F-1 to F-7 and G-2 (2026-12-12). The Owner Decision Record is the authoritative statement of the decisions (F-1).

### Decision

For a **post-V1 release** (F-7), the desktop design direction is:

- **O-1** Fixed sidebar with the seven ADR-004 workspaces plus workspace shortcuts; intent-based routing limited to **navigation and context selection**. Routing never starts a mission, executes an application operation, performs a consequential or destructive action, or initiates a computer-control workflow. Routing is specified in a separate post-V1 package.
- **O-2 / O-7** A floating, contextual Conversation Dock on every workspace; no persistent bottom input; no top-bar command field; no EREN navigation item; no full-screen EREN route; the Dock is an overlay, not an eighth workspace. Proposed shortcut: `Ctrl+K` opens or closes the Dock when no text-entry field has focus; a focused text field keeps its normal behaviour (to be validated on the target environment).
- **O-3** A compact, read-only Mission Summary Strip on all seven workspaces; full Mission Center on Home; no duplicated mission controls.
- **O-4** Seven distinct, subtle workspace accents within the neon identity, separate from semantic status colours; token names and values decided at package level.
- **O-5** Workspace names unchanged (ADR-004).
- **O-6** EREN Core on Home only; no core, mini-core or standalone emblem elsewhere; the Dock visually distinct from the Core.
- **O-8** No additional global Messages icon; no Current Mission dropdown in the top bar; no additional per-workspace global status bars; Record metrics remain inside Record; the top bar and status bar are specified afresh against KYRON_UNIFIED, not the unavailable UIK-01 Blueprint.

### Alternatives considered

Recorded in reconciliation records r1 and r2 and the Owner Decision Record (options per decision; F-1 to F-7 choices).

### Consequences

- **No ADR change:** ADR-004 and ADR-011 unchanged; no new ADR (Authority §2).
- **V1 unchanged:** A-4 R6, the V1 Freeze and Q-A4-4 (Learn placeholder) are not amended; no V1 scope expansion.
- **Closed packages:** AI-010 and MM-004 remain closed and unchanged in V1; a post-V1 package must name the behaviour it supersedes and pass G1, specification approval and G2 (Authority §7).
- **V2 Backlog (G-2):** the direction is intended to be routed to the V2 Backlog under Engineering Rule 8; no V2 Backlog document exists in `KYRON_UNIFIED`, so **no backlog entry exists yet; establishing the V2 Backlog artifact is a future prerequisite**.
- **Packages:** every implementation (routing, accent tokens, top bar and status bar, Dock, workspace hubs) needs its own package and gates under A-4 R6 §4.5; package-level proposals (seven tokens, C-12 layout, `Ctrl+K` handling) remain subject to review there.

### Date

2026-12-12 (Owner decisions and Authority disposition); effective date: [on approval of this Decision Log version].

### Related Documents

- `docs/governance/records/OWNER_DECISION_RECORD_VISUAL_DESIGN_2026-12-12.md`
- `KYRON_Review\Visual_Design_Review_2026-12-12\AA_DECISIONS_VISUAL_DESIGN_r2_2026-12-12.md`
- `…\Visual Design Architecture Reconciliation Record r2.md` (SHA-256 `fa546cf550e2c498f1d4323b09cb2af966ed61b0cf613eb60942a02590def81f`)
- `…\Visual Design Package Corrections Sheet.md` (SHA-256 `8cb41a8ae9df9a0d73950f334e9660808fa6475132ab0d2c956262e8de85de0b`)
- `Visual KYRON.zip` (SHA-256 `6186b14ee576f7f3d9f4b05c39d6cd9023103a59a682b24776eb5d4e45421b75`), member `Visual Design Owner Decision Record.md`

---

## ED-024 (APPROVED — IN EFFECT SINCE 2026-12-17)

### Title

On-request screen analysis and its image input deferred from V1 to V2 (V1 scope change through ADR-011 Addendum A)

### Status

**Recorded status (1.12.0):** approved by the Project Owner on 2026-12-17 and in effect (`docs/governance/records/OWNER_APPROVAL_RECORD_VI-001_V2_DEFERRAL_2026-12-17.md`). The status text below is kept as recorded in 1.11.0.

**PENDING PROJECT OWNER APPROVAL.** The Project Owner's decision is recorded (`docs/governance/records/OWNER_DECISION_RECORD_VI-001_V2_DEFERRAL_2026-12-17.md`). Architecture Authority impact review: **APPROVED WITH REQUIRED CORRECTIONS**, as relayed by the Project Owner on 2026-12-17; the corrections are applied. **The scope change becomes effective only on the Project Owner's explicit approval** of ADR-011 Addendum A and this Decision Log version.

### Context

Q-A4-5 (2026-12-05) added on-request screen analysis to V1, with image input for a local vision model (A-4 R6 §3 rows 6 and 7; ADR-011 D13). The investigation of 2026-12-17 measured up to 4,852 MiB of graphics memory for `qwen2.5vl:7b` on the Project Owner's 6 GB graphics card. A simulated game froze for 1.1 to 2.4 seconds whenever less memory was free. Real games, OBS and editing programs were not tested.

### Decision

On-request screen analysis, and image input for it, are **Deferred to V2**, as stated in ADR-011 Addendum A, `ADR-011_Addendum_A_Screen_Analysis_Deferred_to_V2.md`, **Revision 1.0**.

### Alternatives considered

- Build it with strict resource limits: KYRON would refuse whenever the graphics card is busy, and sometimes on a normal desktop.
- Use less of the graphics card: about 56 seconds and about 4 GB of RAM per analysis.
- Use only the processor: 76 seconds in one test, with 0.5 GB of RAM left free.

### Consequences

- **V1:** text chat, the local Ollama provider, per-task models and web commands are unchanged. No code changes. The order of the remaining V1 items is unchanged.
- **Documents:** ADR-011 and A-4 R6 are not edited; they are read with Addendum A. Functionality-register row R-34 records the deferral.
- **Package status:** proposed identifier VI-001 — never formally assigned. Retained as a historical reference to the Screen Analysis investigation and its V2 handoff. No G1 was granted and no package was opened.
- **V2:** every V2 candidate is non-binding. Nothing here approves V2 scope or implementation. Cloud vision needs a separate Owner decision and a security review.
- **V2 Backlog:** no such document exists in `KYRON_UNIFIED` (ED-023, G-2); this entry does not create one.

### Date

- **Owner decision:** 2026-12-17.
- **Effective date:** the date of the Project Owner's explicit approval, stated in the approval record.

### Related Documents

- `docs/architecture/adr/ADR-011_Addendum_A_Screen_Analysis_Deferred_to_V2.md`, Revision 1.0 (SHA-256 `fd0df794da4afc2078043a0ee0d336a9a52827a7ebc2e0aa2a65646684691101`)
- `docs/governance/records/OWNER_DECISION_RECORD_VI-001_V2_DEFERRAL_2026-12-17.md` (SHA-256 `b20240f95b5dbc94ae6e32d2eadd0ce07312e869d7ea4e3d58844c8fc7d02cda`)
- `docs/governance/records/AA_RULING_RECORD_VI-001_V2_DEFERRAL_2026-12-17.md`
- `docs/governance/FUNCTIONALITY_REGISTER.md`, row R-34
- `KYRON_Review\V2_Handoff_VI-001_Screen_Analysis_2026-12-17\` (evidence and V2 handoff)

---

## ED-025 (APPROVED — IN EFFECT SINCE 2026-12-18)

### Title

Local AI runtime management added to V1 area 7: KYRON starts and owns a local Ollama server when none answers, keeps the general-conversation model loaded during the session and unloads it on every normal exit (V1 scope change through ADR-011 Addendum B)

### Status

**Recorded status (1.13.0):** approved by the Project Owner on 2026-12-18 and in effect (`docs/governance/records/OWNER_APPROVAL_RECORD_AI-011_STAGE2_G1_SPEC_2026-12-18.md`). The status text below is kept as recorded in 1.12.0.

**PROPOSED.** The Project Owner's decisions D-1 to D-5 of 2026-12-18 are recorded (`docs/governance/records/OWNER_DECISION_RECORD_LOCAL_AI_RUNTIME_2026-12-18.md`). Architecture Authority first review, as relayed by the Project Owner on 2026-12-18: **"APPROVED WITH REQUIRED CORRECTIONS — ARCHITECTURE PROPOSAL STAGE ONLY. AI-011 IS NOT READY FOR G1"** (RC-01 to RC-07; corrections applied in Addendum B Revisions 0.2 to 0.6 and draft revisions 2 to 6 of this version). **Consolidated ruling of 2026-12-18 (as relayed): "APPROVED WITH REQUIRED CORRECTIONS — ARCHITECTURE PROPOSAL ACCEPTED IN PRINCIPLE"**: Q-C4 approved with required corrections (applied); Q-C5, Q-C6, Q-C7 approved; E-1: Addendum B alone is sufficient, **no A-4 R6 or V1 Freeze amendment required**. RC-08 resolved at the architecture level. Re-review: **[pending]**. **The scope change, and the scope-limited supersession of M9-D4, become effective only on the Project Owner's explicit approval** of ADR-011 Addendum B and this Decision Log version.

### Context

M9-D4 and AI-010 FR-AI-12 say KYRON never launches Ollama. On 2026-12-18 Windows started KYRON about 30 s before Ollama's own Startup shortcut, so a first chat was refused; and Ollama unloads a model after 5 minutes without requests. `llama3.2:3b` measured 2,561,000,078 bytes, all in video memory, on the Owner's 6 GB graphics card.

### Decision

Local AI runtime management is added to V1 area 7, as stated in ADR-011 Addendum B, Revision 0.6:
- D-1: KYRON starts Ollama when absent and owns what it starts (Windows job object, never ending by name).
- D-2: the Owner removes Ollama's own Startup shortcut, manually and reversibly.
- D-3: the general-conversation model is loaded only while KYRON's window is shown (owned server at start-up; external server with the first message, E1: Owner decision Q-17 approved as O-2, Authority Q-C7 approved) and, once loaded and confirmed, stays loaded (`keep_alive: -1`), including Rest Mode.
- D-4: unload on every normal exit, **including when the Ollama server is external**; another program using that model loses it.
- D-5: at most 90 s of visible time for availability.
- Separately: at most 60 s per load attempt (after availability; readiness can take about 150 s of visible time and is not guaranteed within 90 s) and at most 3 s for shutdown cleanup.

**SY-003 AC-7 (Authority correction RC-08):** while the window is hidden (X or Rest), neither KYRON nor an Ollama it owns performs preparation work. An owned server that is still preparing is **terminated** through KYRON's job object and started again when the window is shown (Q-16 approved as O-1; Authority Q-C5 approved). KYRON never preloads on an external server (E1; Q-C7 approved). After READY, the owned server holding the model while hidden was measured at 0.13 to 0.27 s of CPU per 60 s and ruled compatible with AC-7 (Q-C6 approved); **D-3 and AC-7 unchanged**. Runtime requests use a minimal standard-library raw-socket HTTP client, abandoned by a non-blocking `close()` (Q-C4 approved with required corrections). No automatic restart (Q-8 approved as O-3). One dedicated AI runtime worker (D15 addition). No automatic restart (Owner decision Q-8 pending). SY-003 is not amended. M9-D4 is superseded only within this scope. Separate package (proposed ID AI-011, assigned at G1).

### Alternatives considered

- Detect and prepare only, never starting a process (Report B Option 1) — not chosen (D-1).
- Keep Ollama's own Startup shortcut as the starter — two owners would race for port 11434.
- Run runtime jobs on the mission or request worker — a 90 s wait would block them.
- Continue preparation while hidden under SY-003 FR-ST-11's "work already running" — would reinterpret AC-7.
- Keep an owned server preparing while hidden (Revision 0.3) — not accepted by the Authority (RC-08).
- Suspend the owned process — undocumented operating-system calls; risk during GPU work.
- Keep M9-D4 unchanged — the first chat after sign-in would keep failing.

### Consequences

- **V1:** SY-003's start-up, briefing, tray, Rest Mode and shutdown behaviour are preserved. About 2.5 GB of video memory is held while KYRON runs; no safety claim is made for games or OBS.
- **D-4:** clarified by the Owner's approved clarification of 2026-12-18 (O-5). **Limits:** abnormal termination cannot unload an external server's model (L-1); a normal exit during a first-chat load on an external server may leave it loaded until its 5-minute expiry (L-2); an unresponsive server means no confirmed unload (L-3).
- **AC-7 consequence:** hidden before READY → the model loads only after KYRON is shown again (L-4).
- **Documents:** ADR-011, Addendum A, A-4 R6, AI-010's records and SY-003's specification and implementation are not edited; they are read with Addendum B.
- **Architecture:** a new adapter folder `integrations/ollama`; one more EREN thread (D15); step (e) in EREN's stop path.
- **Functionality register:** no row.
- **Sequence:** Authority re-review → Owner approval of Addendum B and this version → Package Index R9 → G1 → specification approval → SY-003 accepted and committed → G2 → implementation.
- **Not authorized by this entry:** G1, G2, implementation, commits.

### Date

- **Owner decisions:** 2026-12-18.
- **Effective date:** the date of the Project Owner's explicit approval, stated in the approval record.

### Related Documents

- `docs/architecture/adr/ADR-011_Addendum_B_Local_AI_Runtime_Management.md`, Revision 0.6 (SHA-256 `fb6b39c4e94e033ad05387ed34111f95489fae24052853ae37623eca33a13bcb`)
- `docs/governance/records/OWNER_DECISION_RECORD_LOCAL_AI_RUNTIME_2026-12-18.md` (SHA-256 `7b3725f406876b98a9565622d928cafc4933b579fea621e6304ab5134418d631`)
- `KYRON_Review\M9_AI_Platform_2026-12-12\PO_M9_DECISIONS_D1-D6_2026-12-12.md` (M9-D4; SHA-256 `39cbb00a27dc6232b407c92611f0b200cfc4e6ec2c179ad1d79d46540a9e7dbf`)
- `KYRON_Review\Local_AI_Runtime_Manager_2026-12-18\` (specification draft v0.1.5, probe report, Authority review package, questions and G1 readiness Revision 6)
- `docs/governance/records/OWNER_DECISION_RECORD_AI-011_O-1_TO_O-7_2026-12-18.md` (Owner decisions O-1 to O-7)

---

## ED-026 (APPROVED — IN EFFECT SINCE 2026-12-19)

### Title

V1 scope decisions finalized: local push-to-talk voice, language understanding inside the Brain, desktop notifications, shutdown and sleep, with remaining items deferred or kept outside V1.

### Status

**Recorded status (1.14.0):** approved by the Project Owner on 2026-12-19 and in effect (`docs/governance/records/OWNER_APPROVAL_RECORD_DECISION_LOG_1.13.0_2026-12-19.md`). The status text below is kept as recorded in 1.13.0.

**ADR-011 Addendum C, Revision 0.4, was approved by the Project Owner on 2026-12-19** (`docs/governance/records/OWNER_APPROVAL_RECORD_ADR-011_ADDENDUM_C_2026-12-19.md`). Architecture Authority impact review: **APPROVED WITH REQUIRED CORRECTIONS**, as relayed on 2026-12-19; the corrections and the later clarifications (relayed in summary) are applied. **The addendum takes effect when the Project Owner approves this Decision Log version and it is recorded** (Constitution §7.4).

### Context

Several V1 areas of A-4 R6 §3 were open or only partly built: voice waited for decision B-11; in a routing test of 2026-12-19, misspelled commands were not understood (0 of 10) and informal requests only partly (4 of 12); notifications and power commands were not built; Blender transformations, icons and animations were listed but not built. The Project Owner decided the final V1 scope on 2026-12-19.

### Decision

As stated in ADR-011 Addendum C, Revision 0.4:

- **Voice:** hold-to-talk speech input and speech output, local only. Audio capture and playback in `desktop`; recognition in `eren`. Online speech services are excluded, which settles B-11. No engine is approved.
- **Language understanding:** inside the existing Brain, deterministic, with the outcomes CERTAIN, UNCERTAIN and NO MATCH. Uncertain interpretation never runs. Corrected consequential requests need confirmation; exact commands keep their behaviour. Closed-package behaviour is extended only where a new package names it. No Semantic Engine.
- **Notifications:** mission failed or interrupted; mission completed while the window is hidden or inactive.
- **Power:** shutdown and sleep, with the mandatory safeguards. **Q-A5 is conditionally approved; probe P-E is outstanding.**
- **V2:** wake word, continuous listening, advanced voice, voice-based volume control; additional animations and icons; moving, rotating, scaling and changing materials of existing Blender objects; restart; lock.
- **Outside V1:** hibernate, sign out; typed or spoken file discovery and advanced file intelligence (no V2 commitment).

### Alternatives considered

- An AI model that interprets commands — it would decide actions.
- A separate Semantic Engine — it would duplicate the Brain.
- Audio libraries inside `eren` — more dependencies than Qt in `desktop`.
- Windows dictation — it needs an online service.

### Consequences

- Clauses S-1 to S-14 of A-4 R6 and ADR-011 are superseded as listed in Addendum C §2. Neither document is edited.
- Voice follows successful integration of language understanding.
- **Functionality register:** no row changes with this entry. New rows need their own Owner approval.
- **Separate decision:** the A-4 amendment for M1 to M7.
- **Not authorized by this entry:** package IDs, G1, G2, implementation, speech engines, dependencies, PC probes, commits, merges or pushes.

### Date

- **Owner decisions and approval of Addendum C:** 2026-12-19.
- **Effective:** when this Decision Log version is approved and recorded, as stated in that approval record.

### Related Documents

- `docs/architecture/adr/ADR-011_Addendum_C_V1_Scope_Completion.md`, Revision 0.4 (SHA-256 `beef9d63aa5605d78de6961dbf922c759f6032b098f253d2bcf0bbb769d5f694`)
- `docs/governance/records/OWNER_APPROVAL_RECORD_ADR-011_ADDENDUM_C_2026-12-19.md`
- `KYRON_Review\V1_Scope_Decisions_2026-12-19\AA_RULING_RECORD_V1_SCOPE_AND_ADDENDUM_C_2026-12-19.md` (SHA-256 `20680598b171290f0a5c966b92ca72aee6caf20373e7b69fa0085d36ab1ffafa`)
- `KYRON_Review\V1_Scope_Decisions_2026-12-19\OWNER_DECISION_RECORD_V1_SCOPE_2026-12-19_DRAFT.md` (SHA-256 `8104e1f8a432b2f9e9d681cf1222cfa385a2eb86576a044c24ed7fb502412beb`)

---

## ED-027 (APPROVED — IN EFFECT SINCE 2026-12-19)

### Title

One consolidated retrospective governance review for M1 to M7, with a separate assessment and decision for each module (A-4 amendment §4.5A)

### Status

**Recorded status (1.15.0):** approved by the Project Owner on 2026-12-19 and in effect (`docs/governance/records/OWNER_APPROVAL_RECORD_A-4_4.5A_AND_DECISION_LOG_1.14.0_2026-12-19.md`). The text below is kept as recorded in 1.14.0, including its "Present state".

**PROPOSED. Project Owner approval of A-4 §4.5A, revision 0.4: [pending].** Architecture Authority: approved in principle (Q9); draft 0.2 **APPROVED WITH REQUIRED CORRECTIONS**; final clarification on the experimental status; all as relayed by the Project Owner on 2026-12-19, and applied in revision 0.4. The Authority's rulings are not Project Owner approval.

**Effective-date condition:** §4.5A takes effect only when the Project Owner has approved the exact amendment file by its SHA-256 **and** this Decision Log version, and both are recorded (Constitution §4). The approval record states the date.

### Context

M1 to M7 were implemented under recorded experimental bypasses and accepted by the Project Owner in hands-on tests, without passing all gates of A-4 §4.5. The Authority's disposition AD-0 (2026-12-11) did not allow one baseline decision to replace the gates for M1 to M5, and left open a properly governed amendment to the gate policy.

### Decision

As stated in A-4 §4.5A, revision 0.4:

- **One review, seven entries.** Each module has its own evidence, Authority disposition and explicit Project Owner approval or rejection. No approval by implication and no backdating. Missing evidence stays recorded as missing.
- **Effect of an approval (item 7).** It is the Project Owner's acceptance of the module as built. No missed gate is deemed to have been passed, and no G1 or G2 is granted.
- **The Authority's consolidated clarification.** From the date of that approval the module is no longer classified as experimental, and its status becomes "Retrospectively approved — as built". For M1 to M5 this supersedes the experimental-status condition in AD-0. It applies to M1 to M7.
- **G1 and G2 history stays different for each module.** M1 to M6: neither was granted. M7 (`GD-001`): G1 was granted on 2026-12-11, G2 was not.
- **Acceptance is not closure.** A module is formally closed only if the Project Owner says so expressly for that module.
- **No package ID** is assigned. M1 to M6 stay "not assigned".

### Present state

**No module is approved or closed under §4.5A. The review has not started.** M1 to M7 stay experimental until each is approved by name.

### Alternatives considered

- Separate retroactive gates for each module (PD-8 option (a)) — seven review cycles for the same evidence.
- One baseline decision for all modules — not allowed by AD-0.
- No retrospective review — the modules would stay without a formal decision.

### Consequences

- A-4 Revision 6 is not edited; it is read with §4.5A. §4.5 applies unchanged to every other package.
- The text of AD-0 above is not edited. Once this entry is effective, pending decision PD-8 is settled by this route.
- **Not authorized by this entry:** approval or closure of any module, package IDs, G1, G2, implementation, production routing, commits, merges, pushes, tags or releases.

### Date

- **Authority rulings:** 2026-12-19, as relayed.
- **Effective:** see the effective-date condition above.

### Related Documents

- A-4 amendment §4.5A, revision 0.4: `KYRON_Review\M1-M7_Retrospective_Governance_2026-12-19\A-4_AMENDMENT_4.5A_M1-M7_RETROSPECTIVE_REVIEW_DRAFT_r0.4.md` (SHA-256 `5f5a3202338933291caaf4e65e24c1aef7816acbbba202424d33e4490d43cd9a`)
- Authority ruling record: `KYRON_Review\M1-M7_Retrospective_Governance_2026-12-19\AA_RULING_RECORD_A-4_AMENDMENT_4.5A_2026-12-19.md` (SHA-256 `4493d150dde827004d6b5eb03b2dd82d35ede4d0a637762f7be6915085f5e270`)
- Evidence inventory: `KYRON_Review\M1-M7_Retrospective_Governance_2026-12-19\M1-M7_EVIDENCE_INVENTORY.md` (SHA-256 `3e0631f45f5c3e05bba8c5b9536a207d0919e70b37406efbc4e6c02f0d406d3e`)
- `docs/governance/amendments/A-4_V1_FREEZE_1.4.0_AMENDMENT_R6.md` (SHA-256 `39ab284a25a6a0bee82e43609d505cc78e10255d542ba1b7c266725f830c1111`)

---

## ED-028 (PROPOSED — PENDING PROJECT OWNER APPROVAL — NOT EFFECTIVE)

### Title

Results of the retrospective review of M1 to M7: seven approvals as built, six closures, and M6 open with a condition (A-4 §4.5A)

### Status

**The Project Owner's decisions recorded here were made on 2026-12-19** and stand in their own records. **The recording of them in this log: PROPOSED; Project Owner approval [pending].** Architecture Authority: one disposition for each module, as relayed on 2026-12-19; the Authority's full text is not on file.

### Context

A-4 §4.5A (ED-027) allowed one consolidated retrospective review of M1 to M7, with a separate assessment and decision for each module.

### Decision

| Module | Package ID | Authority's disposition | Owner's approval as built | Formal closure |
|---|---|---|---|---|
| M1, M2, M3, M4, M5 | Not assigned | Approved, each | Approved, each by name, 2026-12-19 | **Closed 2026-12-19** |
| M6 Blender Integration (CREATE) | Not assigned | Approved with conditions | Approved with conditions, 2026-12-19 | **Open** |
| M7 Godot Integration | `GD-001` | Approved | Approved, 2026-12-19 | **Closed 2026-12-19** |

- **Condition on M6:** the ten incomplete type hints in the Blender add-on are corrected before final V1 release.
- **Functionality Register:** rows R-25 and R-26 (not carried forward) are approved. They confirm decision M7-D5.
- **Gates, as history:** G1, G2 and specification approval were never granted for M1 to M6. For M7, G1 was granted on 2026-12-11; G2 and specification approval were not. None is deemed to have been passed.

### Alternatives considered

- Close M6 now and carry the condition as a release blocker — not chosen by the Owner.
- Close M7 before deciding R-25 and R-26 — not chosen by the Owner.

### Consequences

- The approved modules are no longer classified as experimental (ED-027).
- The recorded gaps are carried forward: missing original reports, test steps and logs; file versions not in Git; and the Authority's ruling on file only as relayed dispositions.
- A change to a closed module needs a new package.
- **Open:** M6's correction package, M6's closure, and register rows R-18 to R-24.
- **Not authorized by this entry:** package IDs, G1, G2, implementation, production routing, commits, merges, pushes, tags or releases.

### Date

- **Owner decisions:** 2026-12-19.
- **This entry is effective:** when this Decision Log version is approved and recorded.

### Related Documents

- `docs/governance/records/OWNER_DECISION_RECORD_M1-M7_RETROSPECTIVE_APPROVAL_2026-12-19.md` (SHA-256 `70056e017199c4aa90eacd736fc478c211db9a31a4dd68cf9919ecdc83c97fa2`)
- `docs/governance/records/AA_RULING_RECORD_M1-M7_RETROSPECTIVE_REVIEW_2026-12-19.md` (SHA-256 `194961bcce07aa41c4be9897f1e9d999643d0a6e2aa8989b0c4b51fe7008d211`)
- `docs/governance/records/FORMAL_CLOSURE_RECORD_M1-M5_2026-12-19.md` (SHA-256 `53aed2dd4cada70b8280107599cb5c73f92f31221b5a507082191571416c9d83`)
- `docs/governance/records/FORMAL_CLOSURE_RECORD_M7_GD-001_2026-12-19.md` (SHA-256 `c6dd6c9c3c2a78ed17f36089bfedc808f77e3e83ace50cc056a18effb89c6b0a`)
- `docs/governance/records/OWNER_APPROVAL_RECORD_REGISTER_R-25_R-26_2026-12-19.md` (SHA-256 `145075caa9a0c167378e19ac7a739b6d4f5f1647883c8da107c211a985f3b50a`)
- `docs/packages/M1-M7_RETROSPECTIVE_2026-12-19/` (review record, as-built specifications, file hashes, evidence)
- `docs/governance/PACKAGE_INDEX_R11.md` (SHA-256 `6372fcf9901e257eb70139192a76445e08eb08772e03177776ecc8ce0f5245a9`)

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
| 1.15.0 | [on approval] | PROPOSED. Adds ED-028 (results of the retrospective review of M1 to M7); records the approval of 1.14.0 and ED-027 (2026-12-19) in the ED-027 heading, its status line and the 1.14.0 row. 1.14.0 text otherwise unchanged apart from the banner and the Version and Last Updated rows. Architecture Authority: module dispositions as relayed; this entry's text not separately reviewed. Approved by the Project Owner: [pending] |
| 1.14.0 | 2026-12-19 | PROPOSED. Adds ED-027 (A-4 amendment §4.5A, revision 0.4: consolidated retrospective review for M1 to M7); records the approval of 1.13.0 and ED-026 (2026-12-19) in the ED-026 heading, its status line, the ADR-011 index row and the 1.13.0 row. 1.13.0 text otherwise unchanged apart from the banner and the Version and Last Updated rows. Architecture Authority: amendment reviewed; this entry's text not separately reviewed. Approved by the Project Owner: 2026-12-19, and made the living Decision Log (`docs/governance/records/OWNER_APPROVAL_RECORD_A-4_4.5A_AND_DECISION_LOG_1.14.0_2026-12-19.md`; status recorded in 1.15.0) |
| 1.13.0 | 2026-12-19 | PROPOSED. Adds ED-026 (V1 scope completion, through ADR-011 Addendum C Revision 0.4, approved by the Project Owner 2026-12-19) and the Addendum C reference in the ADR File Index; records the approval of 1.12.0 and ED-025 (2026-12-18) in the ED-025 heading, its status line, the ADR-011 index row and the 1.12.0 row. 1.12.0 text otherwise unchanged apart from the banner and the Version and Last Updated rows. Architecture Authority: Addendum C reviewed; this entry's text not separately reviewed. Approved by the Project Owner: 2026-12-19, and made the living Decision Log (`docs/governance/records/OWNER_APPROVAL_RECORD_DECISION_LOG_1.13.0_2026-12-19.md`; status recorded in 1.14.0) |
| 1.12.0 | 2026-12-18 | PROPOSED (draft revision 6). Adds ED-025 (local AI runtime management added to V1 area 7, through ADR-011 Addendum B Revision 0.6; Authority ruling of 2026-12-18 recorded) and the proposed Addendum B reference in the ADR File Index; records the approval of 1.11.0 and ED-024 (2026-12-17) in the ED-024 heading, its status line, the ADR-011 index row and the 1.11.0 row. 1.11.0 text otherwise unchanged apart from the banner and the Version and Last Updated rows. Architecture Authority first review: APPROVED WITH REQUIRED CORRECTIONS (as relayed, 2026-12-18; applied). Re-review: [pending]. Approved by the Project Owner: 2026-12-18, ED-025 and the lines needed to record it, and made the living Decision Log (`docs/governance/records/OWNER_APPROVAL_RECORD_AI-011_STAGE2_G1_SPEC_2026-12-18.md`; status recorded in 1.13.0) |
| 1.11.0 | 2026-12-17 | Adds ED-024 (on-request screen analysis and its image input Deferred to V2, through ADR-011 Addendum A Revision 1.0) and the Addendum A reference in the ADR File Index. 1.10.0 text otherwise unchanged apart from the banner and the Version and Last Updated rows. Architecture Authority impact review: APPROVED WITH REQUIRED CORRECTIONS (as relayed, 2026-12-17; applied). Approved by the Project Owner: 2026-12-17, ED-024 and the lines needed to record it, and made the living Decision Log (`docs/governance/records/OWNER_APPROVAL_RECORD_VI-001_V2_DEFERRAL_2026-12-17.md`; status recorded in 1.12.0) |
| 1.10.0 | [on approval] | DRAFT. Adds ED-023 (visual design direction for the post-V1 release, Owner decisions O-1 to O-8 and F-1 to F-7; Architecture Authority disposition APPROVED FOR FORMAL GOVERNANCE PROCESS). ED-022 carried forward unchanged (unrelated pending item). 1.9.0 text otherwise unchanged apart from the banner and the Version and Last Updated rows. Architecture Authority review: [pending]. Approved by the Project Owner: [pending] |
| 1.9.0 | [on approval] | DRAFT (revision 4). Owner approvals 1–6 of 2026-12-12 applied: ADR-002 addendum r4 and ADR-001 addendum r3 approved (copy confirmed; adapter exceptions accepted within AA-3); ADR-005 r11 approval confirmed; ED-021 (M8-D13) recorded as a deferred decision, not an effective scope change; ED-022 approved. Content otherwise as revision 3: Adds: ADR-002 V1 Addendum and ADR-001 V1 Addendum as Architecture Authority-adopted drafts (AA-2, AA-3; adapter exceptions accepted in principle by the Authority, limited scope); ADR-005 V1 Addendum Correction 1 (r11) adopted by the Authority with CL-1/CL-2, informational undo-push handling and contract version "2" (AA-1); Authority disposition AD-0 = NO with PD-8 option (a) pending (AA-4); ED-021 (M8-D13, deferred decision) and ED-022 (M8-D17 timestamp markers); ADR File Index rows ADR-001, ADR-002, ADR-005 marked accordingly. 1.8.0 text otherwise unchanged apart from the banner and the Version and Last Updated rows. Architecture Authority: AA-5 (confirm in principle, revise before Owner approval) applied. Approved by the Project Owner: [pending, approval 7]. Recording authorized: [pending] |
| 1.8.0 | 2026-12-11 | Recorded the ADR-005 V1 Disposition Addendum (Reduced Executor Contract; Executor Contract Review r9, SHA-256 `4f7e63d5…`), with an informational note on ADR-011 Q-4 that does not close it; ADR File Index row ADR-005 updated. 1.7.0 text otherwise unchanged apart from the banner and the Version and Last Updated rows. Architecture Authority: r9 approved. Approved by the Project Owner: 2026-12-11 (governance closure package revision 2). |
| 1.7.0 | [on approval] | DRAFT. Added ED-018 (RT-001 G2: implementation of specification v1.7.0, DV-1, relocation record D-10). 1.6.0 text otherwise unchanged apart from the banner and the Version and Last Updated rows. Architecture Authority review: [pending]. Approved by the Project Owner: [pending] |
| 1.6.0 | [on approval] | DRAFT (GR-2). Added ED-017 (RT-001 G1: relocation scope, deferral of startup and entry point to a separate Phase 2 package, test count 193; Owner decision record GR-1 governs). 1.5.0 text otherwise unchanged apart from the banner and the Version and Last Updated rows. Architecture Authority review: [pending]. Approved by the Project Owner: [pending] |
| 1.5.0 | [on approval] | DRAFT. `KYRON_UNIFIED` continuation: ADR File Index rows ADR-010 and ADR-011; entries ADR-011, ED-013 (V1 Freeze 1.4.0), ED-014 (governance adoption, C-8 to C-10), ED-015 (implementing agent), ED-016 (Phase 0 prerequisite decisions, summarized); KPS template C-10 revision version 1.1.0. 1.4.0 text otherwise unchanged. Architecture Authority review: [pending]. Approved by the Project Owner: [pending] |
| 1.4.0 | 2026-12-05 | Recorded ED-012 (alternate Implementation Engineer for RT-001 only during Codex unavailability; limited V1 Freeze exception for RT-001 implementation start only; Codex's V1-wide sign-off and Code and Testing reviews remain required before merge; procedure for Codex's return during implementation). Approved by the Project Owner (2026-12-05). Architecture Authority final review of Revision 3: SUBSTANTIVELY ACCEPTABLE — no further revision required (2026-12-05, provided by the Project Owner). |
| 1.3.0 | 2026-12-04 | Recorded ED-011 (V1 Freeze readiness ruling): Architecture Authority review approved with minor wording conditions (applied; `docs/Engineering/ARCHITECTURE_AUTHORITY_REVIEW_ED011_2026-12-04.md`); approved by the Project Owner (2026-12-04); Context corrected from the Implementation Engineer review (IE-ED011-002): `docs/04_CODING_STANDARD.md` exists but is not finalized; Implementation Engineer sign-off pending. |
| 1.2.0 | 2026-12-04 | Recorded ADR-009 Addendum B (application-wide shutdown order; Project Owner decision SD-1). |
| 1.1.0 | 2026-12-04 | Under explicit Project Owner authorization: renumbered log-only decisions ADR-001–ADR-008 to ED-001–ED-008 to remove collisions with ADR files; added the ADR file index, the ED-005 clarification, ADR-009 Addendum A and ED-010 (KYRON Constitution); named the Project Owner as final approver. Approved by the Project Owner on 2026-12-04. |
| 1.0.0 | YYYY-MM-DD | Initial Architecture Decision Log |
