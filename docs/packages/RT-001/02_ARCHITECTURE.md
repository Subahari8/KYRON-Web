# RT-001 — Architecture

**Version:** 1.6.2 (approved architecture baseline)
**Status:** Approved for formal architecture baseline; open items decided (2026-12-04) — implementation NOT authorized

## Ownership: baseline and target

"Baseline" is integration `main`; "reference" is the untracked source in the original checkout (Decision §8: reference only).

| Component | Target | Baseline (`main`) | Reference (untracked) |
|---|---|---|---|
| ApplicationContext | Owns shared managers, the single container and Runtime collaborators (ADR-009); centralized registration (AD-P-2); contract AC-1–AC-7 | Absent | Owns config/log/theme/window and container; no Runtime collaborators |
| ServiceContainer | Resolves services; never drives lifecycle (Decision §3); contract SC-1–SC-6 | Absent | Registration, duplicate rejection, dependency validation |
| StartupManager | One-time init; Bootstrap and `Runtime.start()` before theme/window (ADR-009); contract ST-1–ST-5 | Simple 49-line version | Task-based version, no Runtime |
| `main.py` | Contract MP-1–MP-4 | Simple 30-line version | Context-based version |
| LogManager | Contract LM-1–LM-5 | Empty file | Implemented, uncommitted |
| RuntimeBootstrap | Injection-only; explicit validation; clear failure (Decision §6; AD-P-4) | Absent | Fallbacks, re-initialization, alias registration, logger shutdown on failure |
| Runtime | Members, states, `accepting_work`, cleanup, fault handling, health; no `restart()`/`version()` (AD-OI-8) | Absent | Walks every container registration on stop; shuts the logger; has `restart()`/`version()` |
| LifecycleManager | Seven states; Runtime alone drives it (ADR-009) | Absent | Seven states |
| HealthService | Runtime-internal; member-based statuses (Decision §5; AD-OI-3) | Absent | Reports container registrations and version |
| ShutdownManager | Explicit order (Decision §7); no-Runtime case (AD-OI-4); contract SM-1–SM-7 | Absent | Generic reverse callbacks |

## Runtime lifecycle (approved: Decision §2–§4; AD-OI-1, AD-OI-5, AD-OI-7)

1. **Construction:** RuntimeBootstrap explicitly validates the injected dependencies before startup (AD-P-4) and constructs Runtime in `Created`. The Runtime constructor rejects duplicate members by identity (AD-OI-2; NA-11). V1 has no members (NA-5).
2. **`start()`:** `Created → Initializing` (rechecks the preconditions that can change after construction, and prepares; Bootstrap has already validated presence and interface conformance, NA-12) `→ Starting` (each member's `initialize()` in injected order; each normal return recorded) `→ Running`. `accepting_work` becomes true only on entering `Running`.
3. **Initialization failure:** the failing member cleans up its own partial work; Runtime shuts down recorded members in reverse order, records cleanup failures separately, enters `Failed`, and re-raises the original exception with the cleanup failures attached as `cleanup_errors` (NA-4).
4. **`stop()` by state:**

| State | `stop()` |
|---|---|
| `Created` | No-op |
| `Initializing`, `Starting` | Raises `RuntimeLifecycleError` |
| `Running` | `→ Stopping`; `accepting_work` false; shut down recorded members once each in reverse order, continuing after failures; `→ Stopped` if all succeeded; otherwise `→ Failed`, then raise `RuntimeStopError` carrying the failures (E-3) |
| `Stopping` | No-op (NA-1) |
| `Stopped`, `Failed` | No-op |

5. **Operational fault while `Running`:** reported through `report_fault(error)` (name **[Spec]**), Runtime stops accepting work immediately, shuts down recorded members once each in reverse order, keeps the reported fault as the primary error, records cleanup failures separately, and ends in `Failed`. `report_fault()` does not raise because of cleanup failures: they are kept in `cleanup_errors` on the reported error, and Runtime logs the fault and its cleanup failures (B2). A member that calls `report_fault()` may have its own `shutdown()` called synchronously during that call (E3). Because `stop()` is a no-op in `Failed`, a later `stop()` never cleans up again. Runtime does **not** monitor for faults; there is no fault-monitoring subsystem. Outside `Running`, `report_fault()` raises `RuntimeLifecycleError` in `Created`, `Initializing` and `Starting`, and records a secondary error without new cleanup in `Stopping`, `Stopped` and `Failed` (NA-2). The application's reaction to `Failed` is a V1 deferral (NA-3).
6. Runtime never shuts down LogManager.
7. **Transitions (L-1–L-3):** legal: `Created → Initializing → Starting → Running → Stopping → Stopped` or `Failed`, `Initializing → Failed` and `Starting → Failed`; an operational fault goes `Running → Stopping → Failed`. Any other transition raises `RuntimeLifecycleError`, as does `start()` outside `Created`.

## Threading (C-1, C-2)

Runtime, ShutdownManager and StartupManager methods run on the Runtime owner thread. Runtime takes no locks and imports no Qt. A fault detected on another thread reaches Runtime only through the ApplicationContext-owned adapter, which uses queued delivery to call `report_fault()` on the owner thread; "immediately" (AD-OI-7) is measured from Runtime's receipt. Handling faults that arrive after the event loop exits is a V1 deferral (C-2).

## Health status transitions

Approved (AD-OI-3): the five member statuses, and "healthy only while `Running` and every member is `initialized`". The transitions below are **specified per the AD-OI-3 instruction** ("define deterministic handling") and are confirmed at Engineering Review:

| Event | Member status |
|---|---|
| Runtime constructed | every member `not_started` |
| `initialize()` returns normally | `initialized` |
| `initialize()` raises | `init_failed`; this member is never shut down by Runtime and keeps `init_failed` |
| Earlier member failed, so this member was never attempted | stays `not_started` |
| Shutdown of an `initialized` member succeeds (normal stop, startup-failure cleanup or fault cleanup) | `stopped` |
| Shutdown of an `initialized` member raises | `stop_failed` |

Overall status: `healthy` only while the lifecycle state is `Running` and every member is `initialized`; otherwise `unhealthy`. An empty member list is healthy while `Running`. The health report contains the lifecycle state, the overall status and the member statuses; it contains no container registrations and no version (AD-OI-8).

## Shutdown orchestration (Decision §7; AD-OI-4; ADR-009 Addendum B)

ShutdownManager runs one idempotent sequence for every trigger (normal exit, startup failure, `aboutToQuit`, `main.py` `finally`):

1. `Runtime.stop()` at most once, **only if a Runtime was constructed** (AD-OI-4).
2. Remaining application cleanup, continuing after individual failures.
3. `LogManager.shutdown()` last, exactly once. LogManager stays usable through steps 1 and 2.

The original startup failure is preserved throughout. The order is explicit in ShutdownManager, which ApplicationContext creates and owns (G-1).

## Registration and injection (AD-P-1–P-4)

Composition is centralized in ApplicationContext; lifecycle members never self-register; services are registered only for an actual consumer; keys are defined only where the container design requires them (no inherited v1.3.1 keys); Runtime and Bootstrap receive collaborators by explicit injection, not container lookup.

## Scope precedence (Decision §9)

Within RT-001, Addendum A (as amended) overrides ADR-009's "reverse registration order" cleanup wording. Broader ADR-009 amendments need separate approval.
