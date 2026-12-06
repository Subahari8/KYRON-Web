# ADR-009 Addendum A — Runtime Service Initialization and Cleanup Ordering

**Related Decision:** ADR-009 — Runtime/Application Lifecycle Reconciliation  
**Related Package:** RT-001 — Runtime Foundation  
**Version:** 1.2.0 (amended and supplemented; original 1.0.0)  
**Status:** Approved for the RT-001 architecture baseline, as amended (Architecture Authority, 2026-12-04) — implementation not authorized  
**Date:** 2026-11-28 (original)  
**Amended:** 2026-12-04 (Architecture Authority decision; see revision history)  
**Decision Type:** Architecture Clarification

---

## 1. Purpose

This addendum clarifies the runtime-service initialization and cleanup ordering established by ADR-009.

ADR-009, Decision item 8, specifies that Runtime stops registered runtime services in reverse registration order.

RT-001 defines a more precise lifecycle rule: Runtime initializes an explicitly selected collection of runtime members and cleans up only members whose initialization completed successfully, in reverse successful-initialization order.

These rules can produce different cleanup sequences.

This addendum establishes the authoritative RT-001 behavior without silently rewriting the original approved ADR.

## 2. Existing Decision

ADR-009 remains Approved and unchanged.

Its original decision establishes:

- ApplicationContext and StartupManager as the canonical application composition path.
- RuntimeBootstrap as a lower-level Runtime constructor and initializer.
- Runtime as the owner of generic runtime lifecycle.
- ShutdownManager as the owner of coordinated application shutdown and final LogManager shutdown.
- Runtime cleanup in reverse registration order.

This addendum does not reverse those architectural ownership decisions.

## 3. Clarification

For RT-001, **runtime-service cleanup order is determined by successful initialization order, not ServiceContainer registration order**.

Runtime must maintain an explicit ordered record of successfully initialized Runtime members.

The ServiceContainer remains the canonical application-wide dependency container. Its registration order does not determine Runtime lifecycle membership or cleanup order.

## 4. Approved Target Rule — Pending Review

### 4.1 Runtime membership

- Runtime receives an explicit ordered collection of Runtime members through dependency injection.
- The collection is separate from the complete ServiceContainer registration collection.
- Only explicitly injected Runtime members participate in the Runtime initialization and cleanup sequence.
- An empty Runtime member collection is valid.

### 4.2 Initialization

Runtime initializes members in their injected order.

A member is considered successfully initialized only when its `initialize() -> None` method returns normally.

Runtime records a member only after successful completion.

If a member's initialization raises an exception:

- That member is not added to the successful-initialization record.
- That member is responsible for cleaning up resources acquired during its own unsuccessful initialization.
- Runtime preserves the original initialization exception.
- Runtime cleans up previously successful members in reverse successful-initialization order.
- Cleanup failures are recorded separately and must not replace the original initialization failure.

### 4.3 Normal shutdown

Runtime shuts down successfully initialized members in reverse successful-initialization order.

For example:

| Operation | Order |
|---|---|
| Initialize A | 1 |
| Initialize B | 2 |
| Initialize C | 3 |
| Shutdown C | 1 |
| Shutdown B | 2 |
| Shutdown A | 3 |

Runtime must:

- Attempt each successfully initialized member's shutdown once.
- Continue cleanup if an individual shutdown operation fails.
- Preserve and report cleanup failures.
- Never shut down members that did not successfully initialize.
- Never perform final LogManager shutdown.

### 4.4 HealthService

HealthService is a Runtime-owned internal member.

It participates in Runtime initialization and cleanup according to its defined position in the Runtime initialization sequence.

It is not automatically treated as an ordinary ServiceContainer registration.

> **Amended 2026-12-04 (Architecture Authority decision §5):** HealthService is Runtime-internal and is **not** a lifecycle member; it does not participate in Runtime initialization or cleanup. It reports the Runtime lifecycle state and member health based on Runtime's explicit member list. The two paragraphs above are superseded where they conflict. See `ARCHITECTURE_AUTHORITY_DECISION_2026-12-04.md`.

### 4.5 Application shutdown ownership

The existing ADR-009 ownership model remains unchanged:

- Runtime performs Runtime-member cleanup.
- ShutdownManager coordinates application shutdown.
- ShutdownManager performs final LogManager shutdown after Runtime cleanup has been attempted.
- Runtime must not independently finalize the shared LogManager.

## 5. Lifecycle Failure Cases

| Scenario | Required behavior |
|---|---|
| Runtime has not started | No Runtime members are shut down. |
| Initialization succeeds for all members | All successful members shut down in reverse initialization order. |
| A member fails during initialization | Failed member handles its own partial cleanup; earlier successful members are cleaned up in reverse order. |
| A member fails during shutdown | Record the failure and continue shutting down remaining members. |
| Multiple shutdown requests occur | Runtime shutdown remains idempotent; members are not shut down repeatedly. |
| Runtime cleanup fails | Runtime reports failure; ShutdownManager continues remaining application cleanup and final logger shutdown. |

> **Supplemented 2026-12-04 (`DECISION_RECORD_2026-12-04_OPEN_ITEMS.md`):** within RT-001, the Architecture Authority added: `stop()` behaviour by state (AD-OI-1: `Created` no-op; `Initializing`/`Starting` raise `RuntimeLifecycleError`; `Running` begins shutdown; `Stopped`/`Failed` no-op); identity-based duplicate rejection (AD-OI-2); member health statuses (AD-OI-3); skipping `Runtime.stop()` when no Runtime was constructed (AD-OI-4); `Initializing` for validation and `Starting` for member initialization (AD-OI-5); and operational-fault handling while `Running` (AD-OI-7: stop work, reverse cleanup, fault primary, cleanup failures recorded, end `Failed`, no second cleanup). The table above is unchanged; these decisions supplement it.

## 6. Consequences

### Positive

- Cleanup applies only to members that actually initialized.
- Initialization and cleanup ordering are deterministic.
- ServiceContainer ownership remains separate from Runtime lifecycle membership.
- Partial initialization failures have explicit cleanup behavior.
- Shared logging ownership remains with ShutdownManager.

### Trade-offs

- Runtime must maintain an explicit successful-initialization record.
- Runtime lifecycle tests must verify partial initialization and cleanup ordering.
- Existing tests based on indiscriminate ServiceContainer shutdown must be reconciled.

## 7. Scope and Compatibility

This addendum:

- Clarifies RT-001 Runtime-member lifecycle behavior.
- Does not change ApplicationContext ownership.
- Does not introduce another ServiceContainer.
- Does not change RuntimeBootstrap's architectural role.
- Does not transfer final LogManager shutdown to Runtime.
- Does not authorize unrelated subsystem integration.
- Does not authorize implementation by itself.

The original ADR-009 remains preserved as the historical approved decision. This addendum becomes authoritative for RT-001 only after formal architecture approval.

> **2026-12-04:** The Architecture Authority approved this addendum, as amended in §4.4, for the RT-001 architecture baseline. Within RT-001 it takes precedence over conflicting ADR-009 cleanup-order details; broader ADR-009 amendments require separate approval (decision §9). Implementation remains unauthorized (decision §10).

## 8. Required Verification

The following tests must be included in RT-001 validation:

1. Members initialize in injected order.
2. Only successfully initialized members enter the cleanup record.
3. Cleanup occurs in reverse successful-initialization order.
4. A member that fails initialization is not shut down by Runtime.
5. Earlier successful members are cleaned up after a later initialization failure.
6. A cleanup failure does not prevent remaining members from being shut down.
7. Runtime does not shut down unrelated ServiceContainer registrations.
8. Runtime does not perform final LogManager shutdown.
9. Repeated shutdown requests do not repeat member cleanup.
10. ShutdownManager continues application cleanup and final logger shutdown after Runtime cleanup failure.

## 9. Approval

| Role | Name | Status | Date |
|---|---|---|---|
| Architecture Review | Architecture Authority | Approved for RT-001 baseline, as amended (§4.4) | 2026-12-04 |
| Engineering Review | Pending | Not recorded; mandatory before implementation authorization (Project Owner decision OD-2, 2026-12-04) | — |
| Final Decision | Architecture Authority | Approved for formal architecture baseline; implementation not authorized | 2026-12-04 |

**Decision status:** Approved for the RT-001 architecture baseline, as amended. No implementation, integration, commit or remote operation is authorized by this document (decision §10).

## 10. Revision History

| Version | Date | Change |
|---|---|---|
| 1.0.0 | 2026-11-28 | Original addendum; status Proposed — Pending Architecture Review. Sections 1–8 are preserved as originally written. |
| 1.1.0 | 2026-12-04 | Architecture Authority decision of 2026-12-04 recorded: status set to approved for the RT-001 baseline as amended; amendment note added to §4.4 (HealthService is not a lifecycle member); precedence note added to §7; approval table updated. Engineering Review remains not recorded (open item OI-9). |
| 1.2.0 | 2026-12-04 | Supplement note added after §5 recording the Architecture Authority decisions AD-OI-1, AD-OI-2, AD-OI-3, AD-OI-4, AD-OI-5 and AD-OI-7; Engineering Review row notes it is mandatory (OD-2) and still not recorded. Original §1–§8 text and earlier approval records unchanged. |
