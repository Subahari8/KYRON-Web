# RT-001 — Risks

**Version:** 1.6.2 (approved architecture baseline)
**Status:** Open until implementation authorization and review

| Risk | Impact | Mitigation |
|---|---|---|
| Scope includes the whole composition layer (Decision §1) | Large change set touching startup, shutdown and logging | Contracts in `11_COMPOSITION_CONTRACTS.md`; staged sequence; tests per step |
| Empty committed LogManager | Startup and shutdown depend on a component absent from `main` | Implement LogManager first (LM-1–LM-5) |
| Reference source copied wholesale | Known violations return (fallbacks, logger shutdown, container-wide stop, `restart()`/`version()`) | Decision §8: rework against approved contracts |
| [Spec] clauses treated as approved | Implementation built on unreviewed details | Marked [Spec]; mandatory Engineering Review (OD-2) before authorization |
| Deferred V1 items reintroduced without a decision | Unapproved scope: Runtime members (NA-5), dependency declarations (NA-6), late-fault handling (C-2), reaction to `Failed` (NA-3) | Deferrals recorded in `DECISION_RECORD_2026-12-04_PROJECT_OWNER_DECISIONS.md`; each needs a new approved decision |
| Operational fault leaves members uncleaned | Resource leaks after a mid-run fault | AD-OI-7 cleanup before `Failed`; T-026, T-031 |
| Fault-monitoring scope creep | An unapproved monitoring subsystem | AD-OI-7: explicit report call only |
| Registration mistaken for membership | Application managers stopped by Runtime | Explicit member list; T-007 |
| Runtime shuts the shared logger | Lost logs, double shutdown | Runtime never finalizes; T-010, T-022 |
| Implicit shutdown order | Log shutdown not last | Explicit order in ShutdownManager; T-022, T-034 |
| Cleanup masks the root failure | Misleading diagnosis | Original exception primary; T-014, T-026 |
| UI dependency leaks into Runtime | Foundation coupling | Import-boundary checks; T-016 |
| Governing documents integrated without validation | Unverified approvals enter `main` | OD-4: inspect, report discrepancies, confirm authoritative copies first |
| Dirty or shared checkouts | Overwriting unrelated work | OD-1 clean dedicated worktree; stage by exact path |
| ADR-009 / Addendum precedence misread | Cleanup-order wording applied outside RT-001 | Decision §9 |
| Scope creep to adjacent packages | Unapproved regressions | Protect UIK-02a, UIK-02b, Blender and others; V1 freeze |
