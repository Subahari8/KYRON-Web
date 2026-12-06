# RT-001 — Implementation Plan

**Version:** 1.6.2 (approved architecture baseline)
**Status:** Planning only — implementation NOT authorized (Decision §10)

## Gates before implementation authorization

1. Open items OI-1 to OI-9 and proposals P-1 to P-4 decided. ✔ (2026-12-04, `DECISION_RECORD_2026-12-04_OPEN_ITEMS.md`)
2. Composition-layer contracts documented (OD-3). ✔ Specified in `11_COMPOSITION_CONTRACTS.md`; [Spec] clauses await step 4.
3. New ambiguities NA-1 to NA-12 resolved or explicitly deferred by the responsible authority. ✔ Decided or explicitly deferred by the Project Owner in `DECISION_RECORD_2026-12-04_PROJECT_OWNER_DECISIONS.md` (2026-12-04; effective when committed).
4. Engineering Review completed and recorded (OD-2, mandatory). ✔ Recorded by Codex in `ENGINEERING_REVIEW_GATE_4_2026-12-04.md` (verdict **APPROVED WITH CONDITIONS**; effective when committed). Review conditions 1–2 (C4 locations; test range) are resolved in KPS v1.6.1; conditions 3–4 are gates 6 and 7.
5. Governing documents (ADR-009, Architecture Decision Log, Definition of Done) validated and their authoritative copies confirmed before controlled integration (OD-4). Inspection findings: `REFERENCES.md`. ✔ Confirmed by the Project Owner on 2026-12-04: after copy verification (`GOVERNANCE_RESOLUTION_2026-12-04.md` §3), the Project Owner confirmed the copies on the integration baseline (ADR-009 unchanged; Decision Log 1.1.0 and Definition of Done 1.1.0, whose corrected text the Project Owner also approved) as the authoritative copies. This gate does not depend on the ADR-009 shutdown-order conflict or on Decision §9. The integrated copies were committed on `main` in `cd90bd6` (2026-12-04) with Project Owner authorization.
6. Dedicated clean worktree created from a recorded baseline commit (OD-1). ✔ Worktree `KYRON-rt001-implementation` on branch `rt001/implementation` created from baseline `27638a7` and verified clean; recorded in `GATE_6_OD1_BASELINE_RECORD_2026-12-04.md` (effective when committed).
7. Separate implementation authorization issued by the Project Owner (Decision §10; KYRON Constitution §4). ✔ Gate 7 issued on 2026-12-05 (Project Owner decision B1); recorded in `GATE_7_IMPLEMENTATION_AUTHORIZATION_2026-12-05.md` (commit `5fba1db`).

## Closed items (record of decisions)

| ID | Question | Decision | Source |
|---|---|---|---|
| OI-1 | `stop()` before `Running` | `Created` no-op; `Initializing`/`Starting` raise `RuntimeLifecycleError`; `Running` begins shutdown; `Stopped`/`Failed` no-op | AD-OI-1 |
| OI-2 | Duplicate member definition | Object identity (`is`); equal but distinct instances allowed | AD-OI-2 |
| OI-3 | Member health values | `not_started`, `initialized`, `init_failed`, `stopped`, `stop_failed`; healthy only while `Running` with every member `initialized` | AD-OI-3 |
| OI-4 | Startup failure before Runtime exists | Skip `Runtime.stop()`; continue cleanup; LogManager usable; LogManager shut down last, once; original failure preserved | AD-OI-4 |
| OI-5 | Member initialization state | `Initializing` validation/preparation; `Starting` member initialization; `Running` after all succeed | AD-OI-5 |
| OI-6 | Clean baseline | Dedicated clean worktree from a recorded baseline commit | OD-1 |
| OI-7 | Faults while `Running` | Stop work, reverse cleanup, fault primary, cleanup failures recorded, end `Failed`, no second cleanup | AD-OI-7 |
| OI-8 | `restart()` / `version()` | Both excluded; version in application/package metadata | AD-OI-8 |
| OI-9 | Engineering Review | Mandatory and recorded before implementation authorization | OD-2 |
| P-1 | Canonical keys | Not inherited from v1.3.1; defined only where the container design requires them | AD-P-1 |
| P-2 | Self-registration | Centralized composition; lifecycle members never self-register | AD-P-2 |
| P-3 | Registration without consumer | Approved: unused services are not registered | AD-P-3 |
| P-4 | Bootstrap validation | Approved: explicit validation before startup; clear failure; no fallbacks | AD-P-4 |

## Ambiguities NA-1 to NA-12 (decisions: `DECISION_RECORD_2026-12-04_PROJECT_OWNER_DECISIONS.md`)

| ID | Question | Where it arises |
|---|---|---|
| NA-1 | What `stop()` does while `Stopping` (a re-entrant call); AD-OI-1 lists every other state | FR-011; `02_ARCHITECTURE.md` |
| NA-2 | What `report_fault()` does when Runtime is not `Running` (for example `Starting`, `Stopping`, or after `Failed`) | FR-016 |
| NA-3 | What the application does after Runtime enters `Failed` during operation (keep running, inform the user, or exit) | FR-016 |
| NA-4 | The form in which cleanup failures are recorded alongside the primary error (attribute, notes, or exception group) | FR-009, FR-016 |
| NA-5 | Where the Runtime member list is composed (ApplicationContext or StartupManager) and which members V1 actually has; none is identified today | FR-020 (ST-5) |
| NA-6 | Whether ServiceContainer dependency declarations and validation are part of V1 (ADR-009's Required Follow-up calls for them) | FR-019 (SC-6) |
| NA-7 | LogManager repeat-configure semantics, and log destination, format and rotation | FR-014 (LM-1, LM-5) |
| NA-8 | How the mandatory "Engineering Review" (OD-2) maps to the Definition of Done, whose review checklist lists Architecture, Code, Testing and Documentation reviews but no Engineering Review | OD-2; DoD §9 |
| NA-9 | The exact non-zero exit code for a startup error (proposed 1) | FR-021 (MP-3) |
| NA-10 | AD-P-2 prohibits self-registration by lifecycle members; whether ApplicationContext or ServiceContainer registering themselves is also prohibited is implied by centralized composition but not stated | FR-019 (SC-5) |
| NA-11 | Who is responsible for rejecting duplicate lifecycle members: RuntimeBootstrap or Runtime? (`02_ARCHITECTURE.md` and `04_INTERFACES.md` of v1.5.0 assigned it differently) | FR-007; `02_ARCHITECTURE.md` §Runtime lifecycle; `04_INTERFACES.md` Runtime/RuntimeBootstrap; T-019 |
| NA-12 | How dependency validation is divided between RuntimeBootstrap (AD-P-4: explicit validation before startup) and Runtime's `Initializing` state (AD-OI-5: dependency validation), particularly if ServiceContainer dependency declarations are excluded from V1 under NA-6 | FR-005, FR-008; `02_ARCHITECTURE.md` §Runtime lifecycle; `04_INTERFACES.md` Runtime/RuntimeBootstrap; T-003, T-030; related to NA-6 |

### Resolution status (Project Owner, 2026-12-04)

| ID | Status | Decision |
|---|---|---|
| NA-1 | Decided | `stop()` while `Stopping` is a no-op |
| NA-2 | Decided | Raise `RuntimeLifecycleError` in `Created`/`Initializing`/`Starting`; record a secondary error without new cleanup in `Stopping`/`Stopped`/`Failed` |
| NA-3 | Deferred from V1 | Application keeps running; failure visible through `state()`, `health()` and the log |
| NA-4 | Decided | `cleanup_errors` attached to the original exception; same object re-raised |
| NA-5 | Decided / deferred | ApplicationContext composes the list; no V1 members |
| NA-6 | Deferred from V1 | Dependency declarations excluded; ADR-009 follow-up deferred, not withdrawn |
| NA-7 | Decided | Two-stage setup; repeated or out-of-order calls raise; stderr plus size-rotated file; 30-day retention. Logs in `%LOCALAPPDATA%\KYRON\logs` on Windows; 10 MB per file, 5 rotated files (NA-7a) |
| NA-8 | Decided | Engineering Review is a separate gate before implementation authorization (gate 4) |
| NA-9 | Decided | Exit code 1 |
| NA-10 | Decided | No self-registration by ApplicationContext or ServiceContainer |
| NA-11 | Decided | Runtime constructor rejects duplicates (`RuntimeDependencyError`) |
| NA-12 | Decided | Bootstrap: presence and interface conformance; `Initializing`: preconditions that can change before `start()`. "Mismatched" (AD-P-4) means not conforming to the expected interface |

## Proposed sequence (after authorization)

1. Production LogManager (LM-1–LM-5; two-stage setup, NA-7). Log folder `%LOCALAPPDATA%\KYRON\logs`; 10 MB per file, 5 rotated files; 30-day retention (NA-7a).
2. ServiceContainer (SC-1–SC-5; SC-6 dependency declarations deferred from V1, NA-6), then ApplicationContext (AC-1–AC-7), including ShutdownManager ownership (G-1) and the owner-thread fault adapter (C-1).
3. Error hierarchy (E-1); member interface (`initialize()`, `shutdown()`; M-1); LifecycleManager with the legal transition graph (L-1, L-2); Runtime (member list with duplicate rejection, `start()` and `stop()` rules, fault reporting, cleanup, `RuntimeStopError`) and HealthService. No V1 members are added (NA-5).
4. Injection-only RuntimeBootstrap with presence and interface-conformance validation (NA-12); separate scoped test factory.
5. ShutdownManager (SM-1–SM-7).
6. StartupManager (ST-1–ST-5) and `main.py` (MP-1–MP-4).
7. Tests T-001–T-043; then focused, integration, regression, architecture and project-health checks.
8. Review against `07_ACCEPTANCE_CRITERIA.md`; exact file report; approvals before any integration.

Each step is reworked from the reference source, never copied wholesale (Decision §8).

## Out of scope

Event, Capability, Mission, Memory, Conversation, AI, Provider, Engine and UCP integration; desktop redesign; a second container or DI framework; a fault-monitoring subsystem (AD-OI-7); UIK-02a, UIK-02b, Blender and every other package (ADR-009 exclusions; V1 freeze). Deferred from V1 by Project Owner decision: Runtime members (NA-5), ServiceContainer dependency declarations (NA-6), handling of faults after the event loop exits (C-2), and the application's reaction to Runtime `Failed` (NA-3).
