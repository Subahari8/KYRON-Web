# RT-001 — Acceptance Criteria

**Version:** 1.6.2 (approved architecture baseline)
**Status:** Implementation authorized (Gate 7 issued 2026-12-05, `GATE_7_IMPLEMENTATION_AUTHORIZATION_2026-12-05.md` (commit `5fba1db`)). The criteria below Gate are verified at the Definition of Done §9 reviews; none is accepted yet

## Gate

- [x] Architecture direction and package scope approved (Architecture Authority, 2026-12-04).
- [x] OI-1 to OI-9 and P-1 to P-4 decided (2026-12-04).
- [x] Composition-layer contracts documented (OD-3; `11_COMPOSITION_CONTRACTS.md`).
- [x] NA-1 to NA-12 resolved or explicitly deferred. Decided or explicitly deferred by the Project Owner in `DECISION_RECORD_2026-12-04_PROJECT_OWNER_DECISIONS.md` (2026-12-04; effective when committed).
- [x] Engineering Review completed and recorded (OD-2). Recorded by Codex in `ENGINEERING_REVIEW_GATE_4_2026-12-04.md` (verdict **APPROVED WITH CONDITIONS**; effective when committed). Review conditions 1–2 (C4 locations; test range) are resolved in KPS v1.6.1; conditions 3–4 are gates 6 and 7.
- [x] Governing documents validated and authoritative copies confirmed (OD-4). Confirmed by the Project Owner on 2026-12-04; verification recorded in `GOVERNANCE_RESOLUTION_2026-12-04.md` §3.
- [x] Dedicated clean worktree from a recorded baseline commit (OD-1). Worktree `KYRON-rt001-implementation` on branch `rt001/implementation` created from baseline `27638a7` and verified clean; recorded in `GATE_6_OD1_BASELINE_RECORD_2026-12-04.md` (effective when committed).
- [x] Separate implementation authorization issued by the Project Owner. Gate 7 issued on 2026-12-05 (Project Owner decision B1); recorded in `GATE_7_IMPLEMENTATION_AUTHORIZATION_2026-12-05.md` (commit `5fba1db`).

## Composition and startup

- [ ] ApplicationContext and StartupManager are the production path; contracts AC-1–AC-7 and ST-1–ST-5 met (T-032, T-035).
- [ ] One container owned by ApplicationContext; duplicate names rejected; centralized registration; members never self-register; no registration without a consumer (T-002, T-033).
- [ ] Logging and configuration initialize once; Runtime reaches `Running` before theme and window (T-005, T-035).
- [ ] `main.py` contract MP-1–MP-4 met (T-036).
- [ ] Production LogManager contract LM-1–LM-5 met, including the two-stage setup (T-005, T-037).

## Runtime

- [ ] Explicit ordered member list; empty valid; identity duplicates rejected by the Runtime constructor (T-007, T-019); unrelated container registrations never shut down (T-043).
- [ ] `Initializing` rechecks preconditions (NA-12); `Starting` initializes members in order; `Running` only after all succeed (T-020, T-030).
- [ ] Initialization failure: member cleans itself; earlier members cleaned in reverse order; original exception primary; cleanup failures recorded; `Failed` (T-008, T-014).
- [ ] `accepting_work` true only while `Running` (T-018).
- [ ] `stop()` behaves per state, including the `Stopping` no-op (T-028); `Stopped`/`Failed` semantics (T-017); a failed member shutdown raises `RuntimeStopError` after cleanup (T-040).
- [ ] Only legal transitions occur; illegal transitions and `start()` outside `Created` raise `RuntimeLifecycleError` (T-038, T-039).
- [ ] Error hierarchy as decided (T-042); worker-thread faults reach Runtime only through the owner-thread adapter (T-041).
- [ ] Operational fault while `Running` handled as decided, with no second cleanup (T-026, T-031).
- [ ] No `restart()`; no `version()` on the lifecycle interface (T-027).
- [ ] Health: Runtime-internal; member statuses and overall rule; no registrations or version (T-015, T-021, T-025, T-029).
- [ ] Runtime never shuts down LogManager (T-010).

## Bootstrap

- [ ] Injection-only; presence and interface-conformance validation raising `RuntimeDependencyError` (NA-12); no fallbacks; no loading, logging setup, registration, member initialization or shutdown (T-003, T-005, T-023).
- [ ] Separate scoped test/tool factory (T-004).

## Shutdown

- [ ] `Runtime.stop()` at most once if a Runtime exists → application cleanup → `LogManager.shutdown()` last, exactly once (T-011, T-013, T-022, T-034).
- [ ] Stop failures do not block later steps; LogManager usable during cleanup (T-012, T-024).

## Validation

- [ ] Runtime and Bootstrap free of Qt/UI imports (T-016).
- [ ] T-001 to T-043 pass; regression, architecture and project-health checks pass.
- [ ] Reference source reworked, not migrated wholesale.
- [ ] Definition of Done §9 reviews of the implementation (Architecture, Code, Testing and Documentation) approved. This is not a separate Engineering Review gate; gate 4 is the Engineering Review by Codex before implementation authorization (D1).
