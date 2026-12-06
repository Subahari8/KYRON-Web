# ADR-009 Addendum B — Application Shutdown Order

**Related Decision:** ADR-009 — Runtime/Application Lifecycle Reconciliation
**Version:** 1.0.0
**Status:** Approved by the Project Owner, 2026-12-04 (decision SD-1 in `docs/Implementation_Packages/RT-001_Runtime_Bootstrap/DECISION_RECORD_2026-12-04_PROJECT_OWNER_DECISIONS.md`), on the Architecture Authority-reviewed recommendation. Takes effect when recorded in the Architecture Decision Log and committed.
**Drafted by:** Architecture Authority, with Claude Code assistance. Reviewed by the Architecture Authority and approved by the Project Owner under decision SD-1.
**Scope:** Application-wide shutdown order (Constitution §4: amendment to an approved ADR).

---

## 1. Context

Two approved sources state different shutdown orders:

- ADR-009, reconciled trace (lines 145–148) and Shutdown Sequence steps 5–6 (lines 286–287): final `LogManager.shutdown()` **before** the remaining application cleanup.
- RT-001 Architecture Authority decision of 2026-12-04, §7: remaining application-level cleanup **before** `LogManager.shutdown()`, with LogManager available throughout.

Decision §9 of the RT-001 decision limits Addendum A's precedence to cleanup-order details within RT-001 and requires separate approval for any broader ADR amendment. The production ShutdownManager is the only application shutdown path, so the order must be fixed for the whole application.

## 2. Decision

The application shutdown sequence is:

1. `Runtime.stop()` — at most once, and only if a Runtime was constructed.
2. Remaining application-level cleanup, continuing after individual failures.
3. `LogManager.shutdown()` — last, exactly once.

LogManager remains available while Runtime cleanup and application-level cleanup execute.

## 3. Superseded text

This addendum supersedes, for the whole application:

- ADR-009 reconciled trace, lines 145–148 ("→ Runtime.stop() → final LogManager shutdown → remaining application cleanup").
- ADR-009 Shutdown Sequence steps 5–6 ("5. `ShutdownManager` performs final `LogManager.shutdown()` exactly once. 6. Remaining application cleanup completes.").

All other ADR-009 text, including idempotent shutdown, single `Runtime.stop()` and ShutdownManager ownership of the final LogManager shutdown, is unchanged. ADR-009 itself is not edited (Constitution §7.5).

## 4. Alternatives considered

- **Keep ADR-009's order:** rejected; application cleanup would run without logging, contradicting the RT-001 decision §7 and AD-OI-4 ("keep LogManager operational during cleanup").
- **RT-001-scoped precedence only:** rejected; ShutdownManager is the only production shutdown path, so ADR-009 would remain wrong for the only implementation.

## 5. Consequences

- ShutdownManager contract SM-2 and tests T-022 and T-034 already express this order; no RT-001 test changes.
- Any future application cleanup must complete before the final LogManager shutdown.

## 6. Revision History

| Version | Date | Change |
|---|---|---|
| 1.0.0 | 2026-12-04 | Addendum created; approved by the Project Owner (SD-1). |
