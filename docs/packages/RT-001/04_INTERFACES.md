# RT-001 — Interfaces and Contracts

**Version:** 1.6.2 (approved architecture baseline)
**Status:** Approved for formal architecture baseline; open items decided (2026-12-04) — implementation NOT authorized

"Approved" contracts come from the Architecture Authority decision (Decision §n), the 2026-12-04 decision record (AD-x / OD-n) or ADR-009. "[Spec]" clauses make a contract testable and await the Engineering Review (OD-2). "[NA-n]" is an unresolved ambiguity. "Reference" describes untracked source that is not approved for migration. Composition-layer contracts are in `11_COMPOSITION_CONTRACTS.md`.

## Runtime member (Decision §2; AD-OI-2, AD-OI-5)

- **Approved:** synchronous `initialize() -> None`; normal return means success; a raised exception means failure and the member cleans up its own partial initialization. Members expose synchronous `shutdown() -> None` (M-1), called by Runtime at most once and only after a successful `initialize()`. Members are distinct by identity: the same object twice is a duplicate; equal but distinct objects are not.
- **Approved:** members never self-register into the container (AD-P-2).
- **Reference:** `RuntimeServiceInterface` declares only `shutdown()`.

## Runtime (Decision §2–§5; AD-OI-1, AD-OI-3, AD-OI-5, AD-OI-7, AD-OI-8)

- **Approved:** explicit ordered member list (empty valid; identity duplicates rejected; never derived from the container); `Initializing` validates dependencies and prepares; `Starting` initializes members in order; `Running` only after all succeed; original startup exception preserved and cleanup failures recorded separately; Runtime never shuts down LogManager.
- **Decided:** the Runtime constructor rejects duplicate members with `RuntimeDependencyError` (NA-11); `Initializing` rechecks the preconditions that can change after construction (NA-12); transitions and `start()` follow L-1–L-3 (FR-022).
- **Approved `stop()`:** `Created` no-op; `Initializing`/`Starting` raise `RuntimeLifecycleError`; `Running` begins shutdown (reverse-order cleanup, `Stopped` or `Failed`); `Stopped`/`Failed` no-op. `Stopping`: no-op (NA-1). A failed member shutdown from `Running` raises `RuntimeStopError` after cleanup (E-3).
- **Approved operational fault:** while `Running`, a reported fault stops work immediately, triggers reverse-order cleanup, stays the primary error, records cleanup failures separately, and ends in `Failed`; a later `stop()` does not clean up again.
- **Fault reporting [Spec]:** `report_fault(error: Exception) -> None` is the only way a fault reaches Runtime; callers are members or application code; Runtime does no monitoring. Outside `Running`: per NA-2 (FR-016). Cleanup failures: `cleanup_errors` on the original exception (NA-4); while `Running`, `report_fault()` does not raise because of them, and Runtime logs the fault and its cleanup failures (B2). Calls come only from the owner thread or through the ApplicationContext adapter (C-1).
- **Approved state snapshot:** `Runtime.state()` exposes the lifecycle state name and `accepting_work` (true only while `Running`).
- **Approved health:** `Runtime.health()` returns the lifecycle state, an overall status (healthy only while `Running` with every member `initialized`) and per-member statuses from `not_started`, `initialized`, `init_failed`, `stopped`, `stop_failed`. Transition rules: `02_ARCHITECTURE.md` (specified per the AD-OI-3 instruction).
- **Approved exclusions:** no `restart()` on the V1 Runtime interface; no `version()` on the lifecycle interface; version metadata belongs to application metadata (AD-OI-8).
- **Reference:** `RuntimeInterface` declares `start()`, `stop()`, `restart()`, `state()`, `version()`, `health()` — `restart()` and `version()` are excluded by AD-OI-8.

## LifecycleManager (ADR-009; Decision §4)

- **Approved:** the seven states `Created`, `Initializing`, `Starting`, `Running`, `Stopping`, `Stopped`, `Failed`; ApplicationContext creates or owns it; Runtime alone drives its transitions; an illegal transition raises `RuntimeLifecycleError` (L-2).

## RuntimeBootstrap (Decision §6; AD-P-4)

- **Approved:** requires the exact shared config manager, log manager, container, lifecycle manager and the member list; explicitly validates missing or mismatched dependencies before startup and fails clearly; constructs Runtime; never loads configuration, initializes logging, registers services, initializes members, shuts down resources, or builds fallbacks.
- **Approved:** any test/tool factory is separate and explicitly scoped.
- **Decided:** Bootstrap validates presence and interface conformance ("mismatched" means non-conforming) and raises `RuntimeDependencyError`; duplicate members are rejected by the Runtime constructor, not by Bootstrap (NA-11, NA-12).

## ApplicationContext and ServiceContainer (ADR-009; AD-P-1–P-3)

- **Approved:** ApplicationContext owns the single container and shared Runtime collaborators; centralized composition; duplicate registrations rejected; no registration without a consumer; keys defined only where the container design requires them; no second container.
- **Metadata:** ApplicationContext applies application metadata once, when StartupManager triggers that step after Runtime reaches `Running` (AC-5, ST-2; B4).
- **Contracts:** AC-1–AC-7, SC-1–SC-6 in `11_COMPOSITION_CONTRACTS.md`.

## ShutdownManager (Decision §7; AD-OI-4)

- **Approved:** one idempotent sequence for every trigger: `Runtime.stop()` at most once if a Runtime was constructed (skipped otherwise); application cleanup, continuing after failures; `LogManager.shutdown()` last, exactly once; LogManager usable throughout; original startup failure preserved.
- **Ownership:** ApplicationContext creates and owns ShutdownManager (G-1); order per ADR-009 Addendum B. Registering cleanup after shutdown has started raises `ShutdownInProgressError` (B1).
- **Contracts:** SM-1–SM-7.

## Errors (E-1)

- `RuntimeFoundationError` (base, `core/runtime/exceptions`) with `RuntimeLifecycleError`, `RuntimeDependencyError` and `RuntimeStopError`.
- Application-level, outside the Runtime package, each defined beside the component that owns its contract (C4): `ApplicationStartupError` in `core/startup/startup_manager.py`; `ServiceNotFoundError` and `DuplicateServiceError` in `core/service_container.py`; `ShutdownInProgressError` (B1) in `core/shutdown/shutdown_manager.py`.
- The owner-thread fault adapter (C-1) is a private collaborator in `core/application_context.py`, not a separate subsystem (C4).
- An empty registration name raises Python's built-in `ValueError` (B3).
- No class shadows Python's built-in `RuntimeError`.

## StartupManager, `main.py`, LogManager

- **Contracts:** ST-1–ST-5, MP-1–MP-4, LM-1–LM-5 in `11_COMPOSITION_CONTRACTS.md`.
