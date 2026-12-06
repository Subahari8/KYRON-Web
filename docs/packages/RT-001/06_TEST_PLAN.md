# RT-001 — Test Plan

**Version:** 1.6.2 (approved architecture baseline)
**Status:** Planned; no tests written or run — implementation NOT authorized

Tests assert identities, counts, ordering, states and root-cause preservation. Member doubles implement synchronous `initialize() -> None` plus shutdown (Decision §2). Expected results that rest on **[Spec]** clauses are confirmed at the Engineering Review.

| ID | Scenario | Expected evidence | Req |
|---|---|---|---|
| T-001 | Production composition | One Runtime; exact shared dependency identities | FR-001 |
| T-002 | Container ownership and registration | One container owned by ApplicationContext; duplicate names rejected; Bootstrap registers nothing; members never self-register; no service registered without a consumer | FR-002, FR-003 |
| T-003 | Missing or mismatched dependency | Bootstrap raises `RuntimeDependencyError` before constructing Runtime for a missing or non-conforming dependency; no fallback object is created (NA-12) | FR-005 |
| T-004 | Test/tool factory | Separate, explicitly scoped; not reachable as a production default | FR-005 |
| T-005 | One-time initialization | Logging configured and configuration loaded once; Bootstrap repeats neither | FR-004, FR-005 |
| T-006 | Lifecycle ownership | Only Runtime drives the shared LifecycleManager | FR-006 |
| T-007 | Explicit membership and order | Members initialize in injected order; container registrations never become members | FR-007, FR-008 |
| T-008 | Initialization failure | Failing member cleans its own partial work and is not shut down; earlier members cleaned in reverse order; later members untouched; Runtime ends `Failed` | FR-009 |
| T-009 | Cleanup error during stop | Each initialized member attempted once in reverse order; failures reported; Runtime ends `Failed` | FR-010 |
| T-010 | Logger ownership | Runtime never calls `LogManager.shutdown()`; logging works during Runtime cleanup | FR-010, FR-013 |
| T-011 | Multiple shutdown triggers | `Runtime.stop()` at most once and `LogManager.shutdown()` once across exit, startup failure, `aboutToQuit`, `finally` | FR-013 |
| T-012 | Stop failure | Application cleanup and final log shutdown still run | FR-013 |
| T-013 | Startup failure before Runtime exists | `Runtime.stop()` skipped; application cleanup runs; LogManager usable during it; log shutdown last, once; original failure preserved | FR-013 |
| T-014 | Combined errors | Original startup exception stays primary; cleanup failures recorded separately (attached as `cleanup_errors` on the same exception object, NA-4) | FR-009 |
| T-015 | Health ownership | `Runtime.health()` works with no container registration; HealthService is not a member | FR-012 |
| T-016 | Import boundaries | Runtime and Bootstrap import no Qt/UI/desktop code and not ApplicationContext | FR-015 |
| T-017 | Terminal states | Successful stop → `Stopped`; cleanup failure → `Failed`; LifecycleManager agrees | FR-010, FR-011 |
| T-018 | `accepting_work` | True only in `Running`; false in every other state | FR-011 |
| T-019 | Member list validation | Empty list valid; the same object twice rejected by the Runtime constructor with `RuntimeDependencyError` (NA-11); two equal but distinct instances accepted | FR-007 |
| T-020 | `Running` gate | `Running` never reached while any member has not initialized successfully | FR-008 |
| T-021 | Member statuses | Statuses follow the transition table in `02_ARCHITECTURE.md`, including members never attempted (`not_started`) and failed members (`init_failed`, `stop_failed`) | FR-012 |
| T-022 | Shutdown order | Runtime stop → application cleanup → log shutdown last; LogManager configured once and shut down once | FR-013, FR-014 |
| T-023 | Bootstrap does not initialize or shut down | Construction and validation call no member's `initialize()` or shutdown and shut down no resource | FR-005 |
| T-024 | LogManager during application cleanup | Cleanup callbacks that log succeed; their messages are recorded before the final shutdown | FR-013, FR-014 |
| T-025 | Health excludes registrations and version | With non-member services registered, `Runtime.health()` lists only members, the lifecycle state and the overall status; no version | FR-012 |
| T-026 | Operational fault while `Running` | `report_fault()` → `accepting_work` false at once; initialized members cleaned in reverse order; reported fault primary; cleanup failures recorded in `cleanup_errors` on the reported error; `report_fault()` does not raise because of cleanup failures; the fault and its cleanup failures are logged (B2); state `Failed` | FR-016 |
| T-027 | Interface scope | Runtime has no `restart()`; lifecycle interface has no `version()`; application version available from ApplicationContext metadata | FR-017 |
| T-028 | `stop()` by state | `Created` no-op; `Initializing`/`Starting` raise `RuntimeLifecycleError`; `Running` shuts down; `Stopped`/`Failed` no-op; `Stopping` no-op (NA-1) | FR-011 |
| T-029 | Overall health | Healthy only while `Running` with every member `initialized`; unhealthy in every other case; empty list healthy while `Running` | FR-012 |
| T-030 | Initialization phases | `Initializing` rechecks the preconditions that can change after construction (NA-12); member `initialize()` calls happen only in `Starting`, in order | FR-008 |
| T-031 | No second cleanup after a fault | After a fault has ended in `Failed`, `stop()` performs no cleanup and calls no member shutdown | FR-016 |
| T-032 | ApplicationContext contract | AC-1–AC-7 | FR-002, FR-003, FR-018 |
| T-033 | ServiceContainer contract | SC-1–SC-5 (SC-5: no self-registration, NA-10); SC-6 deferred from V1 (NA-6), not tested; an empty name raises `ValueError` and a duplicate raises `DuplicateServiceError` (B3) | FR-003, FR-019 |
| T-034 | ShutdownManager contract | SM-1–SM-7, including `ShutdownInProgressError` when cleanup is registered after shutdown has started (B1) and recording of any exception from `Runtime.stop()` (SM-6) | FR-013 |
| T-035 | StartupManager contract | ST-1–ST-5: the ADR-009 order — one-time logging/configuration initialization → RuntimeBootstrap → `Runtime.start()` reaches `Running` → StartupManager triggers ApplicationContext's metadata application (B4) → theme loaded → main window created; assert Runtime is `Running` before metadata is applied and before the theme loads; a second `start()` raises `ApplicationStartupError` (B3); failure recording; startup error logged before shutdown (L-4); `ApplicationStartupError` chaining the original | FR-020 |
| T-036 | `main.py` contract | MP-1–MP-4: creation order, event-loop exit code, exit code 1 on startup error (NA-9), shutdown in `finally` | FR-001, FR-021 |
| T-037 | LogManager contract | LM-1–LM-5: `configure()` once before configuration loads; `apply_settings()` at most once after a successful load and before Bootstrap; repeated or out-of-order calls raise; one record appears once per destination; usable until shutdown; idempotent final shutdown; stderr plus size-rotated file with 30-day retention in `%LOCALAPPDATA%\KYRON\logs` on Windows, 10 MB per file, 5 rotated files (NA-7a); if configuration loading fails, `apply_settings()` is not called, the default logging stays active and the failure is logged | FR-014 |
| T-038 | Illegal transitions | Every transition outside the legal graph raises `RuntimeLifecycleError`; legal paths include `Initializing → Failed`, `Starting → Failed` and `Running → Stopping → Failed` | FR-022 |
| T-039 | `start()` outside `Created` | Raises `RuntimeLifecycleError` in every state other than `Created` | FR-022 |
| T-040 | Stop failure reporting | From `Running`, a failing member shutdown: all cleanup completes, Runtime ends `Failed`, then one `RuntimeStopError` is raised with the failures in `cleanup_errors`; with no failures Runtime ends `Stopped` and returns normally | FR-010 |
| T-041 | Owner-thread fault delivery | A fault reported from a worker thread through the ApplicationContext adapter reaches `report_fault()` on the owner thread by queued delivery | FR-023 |
| T-042 | Error hierarchy | `RuntimeLifecycleError`, `RuntimeDependencyError` and `RuntimeStopError` subclass `RuntimeFoundationError`; application-level errors live in their owning modules outside the Runtime package (C4); no class named `RuntimeError` is defined | FR-024 |
| T-043 | Unrelated registrations untouched | With non-member services registered in the container, stopping Runtime shuts down no container registration (Addendum A §8 item 7) | FR-007 |

## Addendum A §8 crosswalk (RC-7)

| §8 item | Tests |
|---|---|
| 1. Members initialize in injected order | T-007 |
| 2. Only successfully initialized members enter the cleanup record | T-008, T-021 |
| 3. Cleanup in reverse successful-initialization order | T-008, T-009 |
| 4. A member that fails initialization is not shut down by Runtime | T-008 |
| 5. Earlier members are cleaned up after a later initialization failure | T-008 |
| 6. A cleanup failure does not stop remaining members' shutdown | T-009 |
| 7. Runtime does not shut down unrelated container registrations | T-043 |
| 8. Runtime does not perform final LogManager shutdown | T-010 |
| 9. Repeated shutdown requests do not repeat member cleanup | T-011, T-028, T-031 |
| 10. ShutdownManager continues after Runtime cleanup failure | T-012, T-040 |

## Execution order (after authorization)

Focused Runtime and lifecycle tests; composition-layer contract tests (T-032–T-037); integration of ApplicationContext, StartupManager and ShutdownManager; regression of existing suites; architecture and import checks; whole-suite and project-health runs required for review.

Reference tests (untracked) cover standalone Bootstrap and Runtime with fallback construction; they are reworked, not migrated.
