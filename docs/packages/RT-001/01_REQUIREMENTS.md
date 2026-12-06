# RT-001 — Requirements

**Version:** 1.6.2 (approved architecture baseline)
**Status:** Approved for formal architecture baseline; open items decided (2026-12-04) — implementation NOT authorized

Requirements describe the target, not the present implementation. Sources: Decision §n (`ARCHITECTURE_AUTHORITY_DECISION_2026-12-04.md`), OD-n / AD-x (`DECISION_RECORD_2026-12-04_OPEN_ITEMS.md`), ADR-009, and contract IDs in `11_COMPOSITION_CONTRACTS.md` (whose **[Spec]** clauses await Engineering Review). Decision IDs such as NA-12, L-1 or E-1 cite `DECISION_RECORD_2026-12-04_PROJECT_OWNER_DECISIONS.md`.

## Functional requirements

- **FR-001 Composition:** `main.py` creates `QApplication`; ApplicationContext and StartupManager are the production composition and startup path; RuntimeBootstrap is not an alternate entry. (ADR-009)
- **FR-002 Ownership:** ApplicationContext owns the single ServiceContainer, the shared config and log managers, and the shared Runtime collaborators including LifecycleManager; duplicate registrations are rejected. (ADR-009)
- **FR-003 Registrations:** centralized composition, so lifecycle members never self-register (AD-P-2); a service is registered only when a consumer uses it (AD-P-3); keys are defined only where the container design requires them, not inherited from KPS v1.3.1 (AD-P-1); RuntimeBootstrap registers nothing (Decision §6); no second container (ADR-009).
- **FR-004 One-time initialization:** StartupManager configures logging and loads configuration once per launch; RuntimeBootstrap repeats neither. (ADR-009; Decision §6)
- **FR-005 Injection-only Bootstrap:** RuntimeBootstrap requires the exact shared dependencies and the member list; explicitly validates them before startup and fails clearly on missing or mismatched dependencies; constructs Runtime only; never loads configuration, initializes logging, registers services, initializes members, shuts down resources, or builds fallbacks; any test/tool factory is separate and explicitly scoped. (Decision §6; AD-P-4) Bootstrap validates presence and interface conformance before constructing Runtime; a "mismatched" dependency is one that does not conform to its expected interface; failures raise `RuntimeDependencyError` (NA-12, E-1).
- **FR-006 Lifecycle ownership:** Runtime alone drives the shared LifecycleManager; StartupManager and ApplicationContext own application startup status. (ADR-009)
- **FR-007 Membership:** explicit ordered member list; empty list valid; duplicates rejected by object identity (`is`), so distinct instances are allowed even if they compare equal; never inferred from container registrations. (Decision §3; AD-OI-2) The Runtime constructor rejects duplicates with `RuntimeDependencyError` (NA-11). ApplicationContext composes the list; V1 has no members (NA-5, deliberate deferral).
- **FR-008 Member initialization:** members expose synchronous `initialize() -> None` and `shutdown() -> None` (M-1). `Initializing` performs dependency validation and startup preparation; `Starting` initializes members in injected order, recording each normal return; `Running` is entered only after all succeed. (Decision §2; AD-OI-5) `Initializing` rechecks the preconditions that can change between construction and `start()` (NA-12).
- **FR-009 Startup failure:** a member whose `initialize()` raises cleans up its own partial work; Runtime cleans earlier initialized members in reverse order; members never attempted are untouched; the original exception stays primary and cleanup failures are recorded separately; Runtime ends in `Failed`. (Decision §2, §4) Cleanup failures are attached to the original exception as `cleanup_errors` and the same object is re-raised (NA-4).
- **FR-010 Runtime stop:** from `Running`, Runtime stops accepting work, shuts down initialized members once each in reverse order, continues after failures; ends `Stopped` if all succeeded; otherwise ends `Failed` and then raises one `RuntimeStopError` carrying the failures in `cleanup_errors` (E-3); never shuts down LogManager. (Decision §2, §4)
- **FR-011 State semantics:** seven states; `accepting_work` true only while `Running`. `stop()` behaviour by state: `Created` no-op; `Initializing` and `Starting` raise `RuntimeLifecycleError`; `Running` begins shutdown; `Stopped` and `Failed` no-op. (Decision §4; AD-OI-1) `stop()` while `Stopping` is a no-op (NA-1). Transition rules: FR-022.
- **FR-012 Health:** HealthService is Runtime-internal and not a member; `Runtime.health()` reports the lifecycle state, an overall status, and one status per member from the fixed set `not_started`, `initialized`, `init_failed`, `stopped`, `stop_failed`; overall is healthy only while `Running` with every member `initialized`; container registrations and version are not reported. (Decision §5; AD-OI-3; AD-OI-8) Status transitions are specified in `02_ARCHITECTURE.md` per the AD-OI-3 instruction.
- **FR-013 Shutdown orchestration:** ShutdownManager runs `Runtime.stop()` at most once if a Runtime was constructed, then application cleanup, then `LogManager.shutdown()` last, exactly once, across every trigger; if startup failed before a Runtime existed, `stop()` is skipped and the rest still runs; LogManager stays usable during cleanup; a stop failure does not prevent later steps; the original startup failure is preserved. Contract SM-1–SM-7; ApplicationContext owns ShutdownManager (G-1). (Decision §7; AD-OI-4; ADR-009 Addendum B)
- **FR-014 Production LogManager:** contract LM-1–LM-5. (Decision §1, §7; NA-7) Logs go to the per-user application folder `%LOCALAPPDATA%\KYRON\logs` on Windows, with 10 MB per file, 5 rotated files and 30-day retention (NA-7a).
- **FR-015 Boundaries:** Runtime and RuntimeBootstrap import no Qt, UI, desktop, Event Core, Provider Manager, engine or business-logic code, and never import ApplicationContext. (ADR-009)
- **FR-016 Operational fault:** a fault reported to Runtime while `Running` makes it stop accepting work immediately, clean up initialized members in reverse order, keep the fault primary, record cleanup failures separately (in `cleanup_errors` on the reported error; `report_fault()` does not raise because of them, and Runtime logs the fault and its cleanup failures, B2), and end in `Failed`; a later `stop()` does not clean up again. Runtime does not monitor for faults: faults reach it only through an explicit report call (`report_fault(error)`, name **[Spec]**) made by members or application code. (AD-OI-7) Outside `Running`, `report_fault()` raises `RuntimeLifecycleError` in `Created`, `Initializing` and `Starting`, and records a secondary error without new cleanup in `Stopping`, `Stopped` and `Failed` (NA-2). The application's reaction to `Failed` is a V1 deferral: it keeps running and the failure is visible through `state()`, `health()` and the log (NA-3). Threading: FR-023.
- **FR-017 Runtime interface scope:** the V1 Runtime interface has no `restart()`; the lifecycle interface has no `version()`; version metadata comes from application metadata (ApplicationContext, AC-5). (AD-OI-8)
- **FR-018 ApplicationContext:** contract AC-1–AC-7. (ADR-009; AD-P-1–P-3; AD-OI-8; OD-3)
- **FR-019 ServiceContainer:** contract SC-1–SC-6. (ADR-009; Decision §3; AD-P-2; OD-3) Self-registration prohibited (NA-10); dependency declarations deferred from V1 (NA-6).
- **FR-020 StartupManager:** contract ST-1–ST-5. (ADR-009; AD-OI-4; OD-3; NA-5; L-4)
- **FR-021 `main.py`:** contract MP-1–MP-4. (ADR-009; OD-3; NA-9: exit code 1)
- **FR-022 Lifecycle transitions:** legal transitions `Created → Initializing → Starting → Running → Stopping → Stopped` or `Failed`, plus `Initializing → Failed`, `Starting → Failed`, and `Running → Stopping → Failed` for an operational fault; any other transition raises `RuntimeLifecycleError`; `start()` outside `Created` raises `RuntimeLifecycleError`. (L-1, L-2, L-3)
- **FR-023 Threading:** Runtime, ShutdownManager and StartupManager methods run on the Runtime owner thread; Runtime takes no locks and imports no Qt; faults from other threads reach `report_fault()` only through the ApplicationContext-owned adapter (a private collaborator in `core/application_context.py`, C4) using queued delivery; handling faults after the event loop exits is a V1 deferral. (C-1, C-2)
- **FR-024 Error model:** `RuntimeFoundationError` with subclasses `RuntimeLifecycleError`, `RuntimeDependencyError` and `RuntimeStopError` in `core/runtime/exceptions`; application-level `ApplicationStartupError`, `ServiceNotFoundError`, `DuplicateServiceError` and `ShutdownInProgressError` outside the Runtime package, each in its owning module (C4: `core/startup/startup_manager.py`, `core/service_container.py`, `core/shutdown/shutdown_manager.py`) (an empty registration name raises Python's `ValueError`, B3); no class shadows Python's built-in `RuntimeError`. (E-1)

## Non-functional requirements

Python 3.12.10 compatible; explicit identity and ownership; deterministic validation and cleanup; typed and independently testable; no second container or DI framework; logging available through all cleanup; reference source reworked, never migrated wholesale (Decision §8); work starts from a dedicated clean worktree at a recorded baseline (OD-1); frozen V1 scope.

## Requirement-to-test traceability

| Requirement | Test IDs |
|---|---|
| FR-001 | T-001, T-036 |
| FR-002 | T-002, T-032 |
| FR-003 | T-002, T-032, T-033 |
| FR-004 | T-005 |
| FR-005 | T-003, T-004, T-005, T-023 |
| FR-006 | T-006 |
| FR-007 | T-007, T-019, T-043 |
| FR-008 | T-007, T-020, T-030 |
| FR-009 | T-008, T-014 |
| FR-010 | T-009, T-010, T-017, T-040 |
| FR-011 | T-017, T-018, T-028 |
| FR-012 | T-015, T-021, T-025, T-029 |
| FR-013 | T-010, T-011, T-012, T-013, T-022, T-024, T-034 |
| FR-014 | T-022, T-024, T-037 |
| FR-015 | T-016 |
| FR-016 | T-026, T-031 |
| FR-017 | T-027 |
| FR-018 | T-032 |
| FR-019 | T-033 |
| FR-020 | T-035 |
| FR-021 | T-036 |
| FR-022 | T-038, T-039 |
| FR-023 | T-041 |
| FR-024 | T-042 |

Every FR-001 to FR-024 maps to at least one test, and every test T-001 to T-043 maps back to at least one FR.
