# RT-001 — Checklist

**Version:** 1.6.2 (approved architecture baseline)
**Status:** Approved for formal architecture baseline; open items decided (2026-12-04) — implementation authorized (Gate 7, 2026-12-05)

## Architecture

- [x] ADR-009 (Approved) and Addendum A reviewed; KPS v1.3.1 reconciled.
- [x] Read-only architecture decision review of the seven decisions (2026-12-04).
- [x] Architecture Authority decision recorded verbatim (`ARCHITECTURE_AUTHORITY_DECISION_2026-12-04.md`).
- [x] KPS v1.4.0: aligned to the approved baseline; Addendum A status and §4.4 amendment recorded.
- [x] KPS v1.4.1: corrections C2–C4 (labelling, traceability, OI-7–OI-9, tests T-023–T-027).
- [x] KPS v1.5.0: Owner decisions OD-1–OD-4 (closing OI-6 and OI-9) and Authority decisions on OI-1–OI-5, OI-7, OI-8 and P-1–P-4 recorded (`DECISION_RECORD_2026-12-04_OPEN_ITEMS.md`).
- [x] Composition-layer contracts documented (OD-3).
- [x] Governing documents inspected read-only; findings in `REFERENCES.md` (OD-4 first step).
- [x] NA-1 to NA-12 resolved or explicitly deferred. Decided or explicitly deferred by the Project Owner in `DECISION_RECORD_2026-12-04_PROJECT_OWNER_DECISIONS.md` (2026-12-04; effective when committed).
- [x] Authoritative governing-document copies confirmed (OD-4). Confirmed by the Project Owner on 2026-12-04; verification recorded in `GOVERNANCE_RESOLUTION_2026-12-04.md` §3.
- [x] Integrated governing-document copies committed (OD-4; Project Owner authorization; commit `cd90bd6`, 2026-12-04).
- [x] Engineering Review recorded (OD-2). Recorded by Codex in `ENGINEERING_REVIEW_GATE_4_2026-12-04.md` (verdict **APPROVED WITH CONDITIONS**; effective when committed). Review conditions 1–2 (C4 locations; test range) are resolved in KPS v1.6.1; conditions 3–4 are gates 6 and 7.
- [x] Implementation authorization issued by the Project Owner (Decision §10; KYRON Constitution §4). Gate 7 issued on 2026-12-05 (decision B1); recorded in `GATE_7_IMPLEMENTATION_AUTHORIZATION_2026-12-05.md` (commit `5fba1db`).

## Before implementation

- [x] Dedicated clean worktree created from a recorded baseline commit (OD-1). Worktree `KYRON-rt001-implementation` on branch `rt001/implementation` created from baseline `27638a7` and verified clean; recorded in `GATE_6_OD1_BASELINE_RECORD_2026-12-04.md` (effective when committed).
- [x] Final file list confirmed (`03_FILE_STRUCTURE.md`). Confirmed by the Project Owner on 2026-12-05 (decision A5); recorded in the Gate 7 record §5.
- [ ] Reference source treated as reference only.

## Implementation review (future)

- [ ] LogManager (LM), ServiceContainer (SC), ApplicationContext (AC).
- [ ] Runtime: members, phases, `stop()` table, faults, states, `accepting_work`, health, transition graph, errors, threading.
- [ ] Injection-only Bootstrap with explicit validation; separate scoped test factory.
- [ ] ShutdownManager (SM), StartupManager (ST), `main.py` (MP).
- [ ] T-001 to T-043, regression, architecture and project-health checks pass.
- [ ] Exact paths reported; staged by exact path; no unrelated changes.

Stop if implementation would need a second container, Qt in Runtime, a fault-monitoring subsystem, `restart()`/`version()` on Runtime, wholesale migration of reference source, or changes to protected packages.
