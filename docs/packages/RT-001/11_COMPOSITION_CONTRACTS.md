# RT-001 — Composition-Layer Contracts

**Version:** 1.6.2 (approved architecture baseline)
**Status:** Specified per Project Owner decision OD-3 — pending the mandatory Engineering Review (OD-2); implementation NOT authorized

Tags: **[ADR-009]**, **[Decision §n]**, **[AD-x]**, **[OD-n]** mark clauses taken from an approved source. **[Spec]** marks clauses written here to make the contract concise and testable; they are not approved until the Engineering Review confirms them. **[NA-n]** marks an unresolved ambiguity (see `05_IMPLEMENTATION_PLAN.md`). Scope is limited to RT-001's frozen V1 scope.

## 1. ApplicationContext — FR-018

| ID | Contract | Source | Test |
|---|---|---|---|
| AC-1 | Constructed once per launch by `main.py`, from the `QApplication` | ADR-009 | T-032 |
| AC-2 | Owns exactly one ServiceContainer and the shared ConfigManager, LogManager and LifecycleManager; creates or receives them; also creates and owns ShutdownManager (G-1), composes the Runtime member list (NA-5; empty in V1) and owns the owner-thread fault adapter (C-1), a private collaborator in `core/application_context.py` (C4) | ADR-009; G-1; NA-5; C-1 | T-032, T-041 |
| AC-3 | Is the single place where container registrations happen (centralized composition); lifecycle members never self-register | AD-P-2 | T-032 |
| AC-4 | Registers a service only when an identified consumer resolves it from the container; keys exist only where that need exists | AD-P-3, AD-P-1 | T-032 |
| AC-5 | Holds application metadata (name, organization, version) read from configuration and applies it to the `QApplication` once, when StartupManager triggers that step after Runtime reaches `Running` (ST-2); this is where version metadata lives | AD-OI-8; [Spec] for "once"; B4 (Project Owner decision, 2026-12-04) for the trigger | T-027, T-032 |
| AC-6 | Holds application startup status (stage, started, error), separate from Runtime health | ADR-009 | T-032 |
| AC-7 | Has no lifecycle behaviour of its own (no start/stop); Runtime and Bootstrap never import it | [Spec]; ADR-009 boundary | T-016, T-032 |

## 2. ServiceContainer — FR-019

| ID | Contract | Source | Test |
|---|---|---|---|
| SC-1 | One instance per application, owned by ApplicationContext; no second container | ADR-009 | T-033 |
| SC-2 | `register(name, service)` rejects an empty name and a name already registered (`ValueError` for an empty name, `DuplicateServiceError` for a duplicate; E-1, B3) | ADR-009 (duplicates rejected); [Spec] for empty names; B3 (Project Owner decision, 2026-12-04) for the error types | T-033 |
| SC-3 | `resolve(name)` returns the exact registered object; an unknown name raises `ServiceNotFoundError` (E-1) | [Spec] | T-033 |
| SC-4 | Never initializes, starts or shuts down a service; registration order is never used for Runtime lifecycle | Decision §3 | T-007, T-033 |
| SC-5 | ApplicationContext and ServiceContainer never register themselves in the container | NA-10 (Project Owner decision, 2026-12-04) | T-033 |
| SC-6 | Dependency declarations and validation are excluded from V1 (deferral; ADR-009's Required Follow-up is deferred, not withdrawn) | NA-6 (Project Owner decision, 2026-12-04) | — (not implemented in V1) |

## 3. ShutdownManager — FR-013

| ID | Contract | Source | Test |
|---|---|---|---|
| SM-1 | `shutdown()` is idempotent: the first call runs the sequence, later calls do nothing | ADR-009 | T-011, T-034 |
| SM-2 | Sequence: `Runtime.stop()` at most once, if a Runtime was constructed → application cleanup → `LogManager.shutdown()` last, exactly once | Decision §7; AD-OI-4; ADR-009 Addendum B | T-022, T-034 |
| SM-3 | If no Runtime was constructed, `Runtime.stop()` is skipped; cleanup and final log shutdown still run | AD-OI-4 | T-013 |
| SM-4 | Application cleanup callbacks run in reverse registration order and continue after individual failures; failures are logged | ADR-009 ("must not prevent later required cleanup"); [Spec] for order and for "failures are logged" | T-012, T-034 |
| SM-5 | LogManager stays usable for Runtime and application cleanup | Decision §7 | T-010, T-024 |
| SM-6 | Never replaces an earlier startup root cause; cleanup failures are recorded, not raised over it; any exception from `Runtime.stop()`, including `RuntimeStopError` (E-3), is caught, recorded and does not stop later steps | Decision §2; ADR-009 | T-014, T-034 |
| SM-7 | Is created and owned by ApplicationContext (G-1) and learns about the Runtime only after it is constructed, through an explicit attach call by StartupManager; registering cleanup after shutdown has started raises `ShutdownInProgressError` | [Spec]; B1 (Project Owner decision, 2026-12-04) for the error | T-034 |

## 4. StartupManager — FR-020

| ID | Contract | Source | Test |
|---|---|---|---|
| ST-1 | `start()` runs once; a second call raises `ApplicationStartupError` | [Spec]; B3 (Project Owner decision, 2026-12-04) for the error | T-035 |
| ST-2 | Order (ADR-009 Startup Sequence steps 3–7): one-time logging and configuration initialization → RuntimeBootstrap with the injected dependencies and member list → `Runtime.start()` reaches `Running` → StartupManager triggers ApplicationContext's metadata-application step (AC-5, B4) → theme loaded → main window created and shown. Runtime is `Running` before metadata is applied and the theme is loaded | ADR-009 Startup Sequence steps 3–7; [Spec] only for configuring logging before loading configuration within the one-time initialization step | T-005, T-035 |
| ST-3 | On any startup failure: record it in ApplicationContext status, log it (L-4), run `ShutdownManager.shutdown()`, then raise `ApplicationStartupError` chaining the original exception (E-1) | ADR-009; AD-OI-4 | T-013, T-035 |
| ST-4 | Connects `QApplication.aboutToQuit` to `ShutdownManager.shutdown()` once | ADR-009 | T-011, T-035 |
| ST-5 | Passes the ApplicationContext-composed Runtime member list to RuntimeBootstrap; V1 has no members (deliberate deferral) | NA-5 (Project Owner decision, 2026-12-04) | T-035 |

## 5. `main.py` — FR-021

| ID | Contract | Source | Test |
|---|---|---|---|
| MP-1 | Creates `QApplication`, ApplicationContext and StartupManager, in that order | ADR-009 | T-036 |
| MP-2 | On successful startup, runs the event loop and returns its exit code | ADR-009 | T-036 |
| MP-3 | On a startup error, returns exit code 1 | NA-9 (Project Owner decision, 2026-12-04) | T-036 |
| MP-4 | Always calls `ShutdownManager.shutdown()` through ApplicationContext (G-1) in `finally`; idempotency (SM-1) keeps it to one run | ADR-009 | T-011, T-036 |

## 6. LogManager — FR-014

| ID | Contract | Source | Test |
|---|---|---|---|
| LM-1 | Set up once per launch by StartupManager in two stages: `configure()` installs built-in defaults before configuration loads; repeated or out-of-order `configure()` or `apply_settings()` calls raise, unlike LM-4's second `shutdown()` call, which does nothing | ADR-009; NA-7 (Project Owner decision, 2026-12-04) | T-005, T-037 |
| LM-2 | `apply_settings()` applies the logging settings at most once, after configuration loads successfully and before RuntimeBootstrap | NA-7 | T-037 |
| LM-3 | Usable from `configure()` until final shutdown, including during Runtime and application cleanup | Decision §7 | T-010, T-024, T-037 |
| LM-4 | `shutdown()` flushes and closes output; it is called only by ShutdownManager and only once; a second call does nothing | Decision §7; [Spec] for "second call does nothing" | T-022, T-037 |
| LM-5 | Output to stderr plus a size-rotated file; 30-day retention; log folder `%LOCALAPPDATA%\KYRON\logs` on Windows; 10 MB per file, 5 rotated files | NA-7; NA-7a (Project Owner decision, 2026-12-04) | T-037 |
