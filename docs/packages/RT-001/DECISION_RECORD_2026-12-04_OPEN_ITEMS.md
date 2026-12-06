# RT-001 — Decision Record: Open Items and Proposals

**Recorded:** 2026-12-04. Closes OI-1 to OI-9 and P-1 to P-4 of KPS v1.4.1.
**Corrected:** 2026-12-04 (bounded correction pass, KPS v1.5.1): governing-document instructions restored to the Architecture Authority block; OD-4 limited to the Project Owner's sentence.
**Implementation Status:** Not authorized.

The decision wording below is as issued. For citation, the text has been arranged into an Owner section and an Authority section, and the identifiers "OD-n" (Owner decisions) and "AD-x" (Architecture Authority decisions) and bold headings were added; the Owner decisions were issued under the labels OI-6, OI-9, H3 and C1, shown in brackets.

---

## Project Owner decisions

- **OD-1 (OI-6):** Implementation shall use a dedicated clean worktree from a recorded baseline commit.
- **OD-2 (OI-9):** Engineering Review is mandatory and must be recorded before implementation authorization.
- **OD-3 (H3):** Concise, testable composition-layer contracts must be documented before implementation.
- **OD-4 (C1):** Controlled integration of ADR-009, Architecture Decision Log, and Definition of Done is approved, subject to inspecting and validating their actual contents and approval status.

## Architecture Authority technical decisions

**AD-OI-1 — stop() before Running**

* Created: no-op.
* Initializing: raise RuntimeLifecycleError.
* Starting: raise RuntimeLifecycleError.
* Stopped: no-op.
* Failed: no-op.
* Running: begin shutdown.

**AD-OI-2 — Duplicate members**
Use object identity (`is`) to reject duplicate lifecycle members. Distinct instances are allowed even if equality compares them as equal.

**AD-OI-3 — Member health**
Use fixed member status values:

* not_started
* initialized
* init_failed
* stopped
* stop_failed

Overall health is healthy only while Runtime is Running and every member is initialized. Define deterministic handling of members not yet attempted and cleanup failures consistently.

**AD-OI-4 — Startup failure before Runtime exists**
Skip Runtime.stop() when Runtime was never constructed. Continue application cleanup, keep LogManager operational during cleanup, then shut down LogManager last exactly once. Preserve the original startup failure.

**AD-OI-5 — Member initialization state**

* Initializing: dependency validation and startup preparation.
* Starting: initialize members in injected order.
* Running: entered only after all members initialize successfully.

**AD-OI-7 — Operational fault while Running**
On a detected Runtime operational fault:

* Stop accepting work immediately.
* Initiate cleanup of successfully initialized members in reverse order.
* Preserve the original operational fault as primary.
* Record cleanup failures separately.
* End in Failed.
* Ensure cleanup is not performed a second time by a subsequent stop().

Document the operational-fault detection/reporting contract explicitly. Do not invent a broad fault-monitoring subsystem.

**AD-OI-8 — restart() and version()**

* Exclude restart() from the V1 Runtime interface.
* Exclude version() from the Runtime lifecycle interface.
* Version metadata belongs to application/package metadata.

**AD-P-1 — Canonical service keys**
Do not blindly approve inherited string keys from KPS v1.3.1. Define keys only where the ServiceContainer design requires them. Keep explicit injection boundaries clear.

**AD-P-2 — No self-registration**
Approve centralized composition. Lifecycle members shall not self-register into the ServiceContainer.

**AD-P-3 — No registration without a consumer**
Approve. Unused services shall not be registered.

**AD-P-4 — Bootstrap dependency validation**
Approve explicit validation of missing or mismatched dependencies before startup. Fail clearly. No silent fallback construction.

**Composition-layer specification requirement**
Document concise and testable contracts for: ApplicationContext, ServiceContainer, ShutdownManager, StartupManager, main.py, LogManager. Do not expand beyond RT-001's frozen V1 scope.

**Governing document integration**
C1 is approved for controlled integration only after content and approval-state validation.

Do not copy the governing documents blindly. Inspect the original ADR-009, Architecture Decision Log, and Definition of Done. Report discrepancies and confirm authoritative copies before any integration. No commit is authorized.
