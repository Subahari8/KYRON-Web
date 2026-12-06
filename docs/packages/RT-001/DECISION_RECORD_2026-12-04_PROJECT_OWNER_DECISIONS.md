# RT-001 — Project Owner Decision Record: NA Items, Engineering Review Gaps and Shutdown Order

**Recorded:** 2026-12-04, from the Project Owner's direction "KYRON RT-001 — Formalize Project Owner Decisions and Prepare the Authorization Path".
**Basis:** the RT-001 consolidated Project Owner decision package (2026-12-04), reviewed by the Architecture Authority (ChatGPT) as stated by the Project Owner; Constitution §4 (material decisions need the Project Owner's explicit approval).
**Takes effect:** when this record is committed with Project Owner authorization. Until then it is a prepared record of agreed direction.
**Implementation Status:** Not authorized.

Decision IDs are those of the consolidated decision package. "Deferral" means a deliberate V1 deferral, not an omission.

## 1. Governance

| ID | Decision |
|---|---|
| P-0 | The consolidated decision package is the starting point for these decisions; the Project Owner states that the Architecture Authority (ChatGPT) reviewed it. |
| P-1 | Codex is designated as the Engineering Reviewer for RT-001. A new Engineering Review is commissioned after this record and the KPS updates are committed. No review verdict is recorded before Codex performs the review. |
| NA-8 | The Engineering Review is a separate gate before implementation authorization (gate 4), recorded in this package. The Definition of Done is unchanged. |
| SD-1 | ADR-009 Addendum B (`docs/Architecture_Bible/ADR/ADR-009_Addendum_B_Shutdown_Order.md`) adopts the shutdown order `Runtime.stop()` at most once → remaining application-level cleanup → `LogManager.shutdown()` last, exactly once; LogManager stays available during Runtime and application cleanup. ADR-009's own text is unchanged. Recorded in the Architecture Decision Log. |

## 2. Runtime lifecycle and errors

| ID | Decision |
|---|---|
| L-1 | Legal transitions: `Created → Initializing → Starting → Running → Stopping → Stopped` or `Failed`; `Initializing → Failed` and `Starting → Failed` (cleanup happens within the failing state); a fault while `Running` goes `Running → Stopping → Failed`. No other transition is legal. |
| L-2 | An illegal transition raises `RuntimeLifecycleError`. |
| L-3 | `start()` in any state other than `Created` raises `RuntimeLifecycleError`. |
| NA-1 | `stop()` while `Stopping` is a no-op. |
| E-1 | Error hierarchy: base class `RuntimeFoundationError` (in `core/runtime/exceptions`) with subclasses `RuntimeLifecycleError`, `RuntimeDependencyError` (Bootstrap and member-list validation) and `RuntimeStopError` (E-3). Application-level errors, kept outside the Runtime package: `ApplicationStartupError` (ST-3; also a second `StartupManager.start()`, B3), `ServiceNotFoundError` (SC-3), `DuplicateServiceError` (SC-2) and `ShutdownInProgressError` (SM-7, B1). An empty registration name raises Python's built-in `ValueError` (B3). No class shadows Python's built-in `RuntimeError`. |
| NA-4 | Cleanup failures are attached to the original exception object as `cleanup_errors`; that same object is re-raised, so its identity and type are preserved. |
| E-3 | `stop()` from `Running` completes all member cleanup. If every member shutdown succeeded it ends in `Stopped` and returns normally; if any failed it ends in `Failed` and then raises one `RuntimeStopError` carrying the failures in `cleanup_errors`. ShutdownManager catches it, records it and continues (SM-6). |
| M-1 | Runtime members expose synchronous `shutdown() -> None`, called at most once and only after a successful `initialize()`. |

## 3. Threading and faults

| ID | Decision |
|---|---|
| C-1 | V1 Runtime, ShutdownManager and StartupManager methods execute on the Runtime owner thread (the thread that created Runtime). Runtime core takes no locks and imports no Qt. "Immediately" in AD-OI-7 is measured from Runtime's receipt of the report. Faults originating on other threads reach Runtime only through one application-layer adapter that uses queued delivery to call `report_fault()` on the owner thread; this is not fault monitoring. ApplicationContext owns the adapter. |
| C-2 | **Deferral:** handling of faults that arrive after the Qt event loop has exited is deferred from V1, because no V1 worker-thread caller is identified (NA-5: no V1 members). It must be decided before any worker-thread caller is added. |
| NA-2 | `report_fault()` raises `RuntimeLifecycleError` in `Created`, `Initializing` and `Starting`; in `Stopping`, `Stopped` and `Failed` it records the fault as a secondary error and starts no new cleanup. |
| NA-3 | **Deferral:** the application's reaction to Runtime reaching `Failed` is deferred from V1. Interim behaviour: the application keeps running and the failure is visible through `state()`, `health()` and the log. |

## 4. Composition and validation

| ID | Decision |
|---|---|
| G-1 | ApplicationContext creates and owns ShutdownManager. `main.py` calls `ShutdownManager.shutdown()` through ApplicationContext in `finally`. StartupManager attaches Runtime to ShutdownManager once Runtime is constructed (SM-7). |
| NA-5 | ApplicationContext composes the Runtime member list and StartupManager passes it to RuntimeBootstrap. **Deferral:** V1 has no Runtime members; the V1 Freeze scope list names "Runtime" but no specific Runtime member. A member is added only by a later approved decision. |
| NA-6 | **Deferral:** ServiceContainer dependency declarations and validation are excluded from V1. ADR-009's Required Follow-up item on dependency declarations is deferred, not withdrawn; ADR-009 is not edited. Canonical names remain governed by AD-P-1. |
| NA-10 | ApplicationContext and ServiceContainer never register themselves in the container. |
| NA-11 | The Runtime constructor rejects duplicate members (object identity) with `RuntimeDependencyError`. |
| NA-12 | RuntimeBootstrap validates, before constructing Runtime, that each dependency is present and conforms to its expected type or protocol, that the member list is a sequence whose members expose callable `initialize` and `shutdown`, and that LifecycleManager is in `Created`. `Initializing` rechecks the preconditions that can change between construction and `start()`. **Interpretation of "mismatched" in AD-P-4:** a dependency or member that does not conform to its expected interface. Identity of shared dependencies is guaranteed by the composer and proven by T-001. |

## 5. Logging and startup

| ID | Decision |
|---|---|
| NA-7 | Logging is set up once per launch in two stages: `configure()` installs built-in defaults before configuration loads; `apply_settings()` runs at most once, after configuration loads successfully and before RuntimeBootstrap. Repeated or out-of-order calls raise an error. Default output: stderr plus a size-rotated file. Retention: 30 days, with size limits. |
| NA-7a | **Decided:** logs are written to a per-user application folder for KYRON, not to the repository `logs/` folder (Project Owner, 2026-12-04, after being told no per-user data-directory convention exists in the code); 30-day retention. On Windows the folder is `%LOCALAPPDATA%\KYRON\logs` (per-user, non-roaming), confirmed by the Project Owner. Size limits: 10 MB per log file and 5 rotated files, confirmed by the Project Owner. |
| L-4 | StartupManager logs the startup error before calling ShutdownManager. |
| NA-9 | A startup error returns exit code 1. |

## 5a. Audit rectification decisions (2026-12-04)

| ID | Decision |
|---|---|
| B1 | Registering a ShutdownManager cleanup callback after shutdown has started raises `ShutdownInProgressError`, an application-level error (SM-7). |
| B2 | While Runtime is `Running`, `report_fault()` does not raise because of cleanup failures. They are kept in `cleanup_errors` on the reported error object, and Runtime logs the fault and its cleanup failures. |
| B3 | A second `StartupManager.start()` call raises `ApplicationStartupError` (ST-1). Registering a service under an empty name raises `ValueError` (SC-2). |
| B4 | StartupManager triggers ApplicationContext's metadata-application step after Runtime reaches `Running`, at the ST-2 sequence position (AC-5). The lifecycle order is unchanged. |
| D1 | The post-implementation review in `07_ACCEPTANCE_CRITERIA.md` means the Definition of Done §9 reviews; it is not a separate Engineering Review gate. Gate 4 remains the Engineering Review by Codex before implementation authorization. |

## 5b. Architecture Authority decision on C4 (2026-12-04)

The Architecture Authority approved the file locations recommended by Codex in the Gate 4 Engineering Review (`ENGINEERING_REVIEW_GATE_4_2026-12-04.md`, finding ER-RT001-G4-001), as relayed by the Project Owner:

| Item | Location |
|---|---|
| Private queued owner-thread fault adapter (C-1) | `core/application_context.py` |
| `ApplicationStartupError` | `core/startup/startup_manager.py` |
| `ServiceNotFoundError`, `DuplicateServiceError` | `core/service_container.py` |
| `ShutdownInProgressError` | `core/shutdown/shutdown_manager.py` |

No separate adapter subsystem or generic error package is created; FR-023 (no Qt in Runtime) and FR-024 (application errors outside the Runtime package) are unchanged.

## 6. Documentation corrections recorded with these decisions

RC-1 (`05_IMPLEMENTATION_PLAN.md` step 2 no longer schedules SC-5 or SC-6), RC-3 (shutdown-order conflict resolved through Addendum B), RC-4 (logging contracts), RC-5 (decisions above reflected in requirements, architecture, interfaces, contracts, tests and acceptance criteria), RC-6 (ADR-009 Required Follow-up cited for NA-6), RC-7 (Addendum A §8 crosswalk) and RC-8 (definition of "mismatched"). Audit documentation fixes C1–C3 and C5–C8, and the E3 note, are applied; C4 is deferred to the Engineering Review (§7).

## 7. Not decided here

- The Engineering Review (gate 4) is recorded separately by Codex in `ENGINEERING_REVIEW_GATE_4_2026-12-04.md` (APPROVED WITH CONDITIONS); it is not a decision of this record.
- The OD-1 clean worktree (gate 6) is recorded separately in `GATE_6_OD1_BASELINE_RECORD_2026-12-04.md`.
- Implementation authorization (gate 7): pending.
- C4 was deferred to the Engineering Review; it is now decided by the Architecture Authority (§5b).
