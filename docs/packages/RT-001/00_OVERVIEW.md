# RT-001 — Runtime Foundation

**Version:** 1.6.2 (approved architecture baseline)
**Status:** Approved for formal architecture baseline (Architecture Authority, 2026-12-04); open items OI-1–OI-9 and proposals P-1–P-4 decided (2026-12-04) — implementation NOT authorized
**Priority:** Critical (P0)

RT-001 specifies KYRON's generic, non-UI Runtime and the application composition layer it needs, integrated with the desktop lifecycle. Approved ADR-009 Option B keeps ApplicationContext and StartupManager as the production composition and startup path; RuntimeBootstrap is a lower-level constructor that receives shared dependencies.

## Authoritative sources (in this folder)

| Document | Content | Cited as |
|---|---|---|
| `ARCHITECTURE_AUTHORITY_DECISION_2026-12-04.md` | Approved baseline, scope, contracts | Decision §n |
| `DECISION_RECORD_2026-12-04_OPEN_ITEMS.md` | Owner decisions OD-1–OD-4 (closing OI-6 and OI-9); Authority decisions on OI-1–OI-5, OI-7, OI-8 and P-1–P-4 | OD-n, AD-x |
| `ADR-009_Addendum_A.md` | Approved for RT-001 as amended | Addendum A |
| ADR-009 (`docs/Architecture_Bible/ADR/`; authoritative copy confirmed by the Project Owner and committed 2026-12-04 in `cd90bd6`; see `REFERENCES.md`) | Approved composition and lifecycle reconciliation | ADR-009 |
| `GOVERNANCE_RESOLUTION_2026-12-04.md` | Governance questions G-1 to G-7 resolved under the KYRON Constitution; corrected gate dependencies | Governance resolution |
| `DECISION_RECORD_2026-12-04_PROJECT_OWNER_DECISIONS.md` | Project Owner decisions on NA-1 to NA-12, the Engineering Review gaps and the shutdown order (2026-12-04) | Decision IDs (NA-n, L-n, E-n, C-n, G-1, M-1, SD-1, P-n) |
| `docs/Architecture_Bible/ADR/ADR-009_Addendum_B_Shutdown_Order.md` | Application-wide shutdown order | Addendum B |

Where this KPS differs from those sources, the sources govern. Clauses marked **[Spec]** in `11_COMPOSITION_CONTRACTS.md` are written to satisfy OD-3 and are not approved until the Engineering Review (OD-2).

## Package scope (decision §1)

ApplicationContext; ServiceContainer; ShutdownManager; StartupManager integration and restructuring; `main.py` integration; production LogManager; Runtime lifecycle and bootstrap; Runtime health reporting; initialization and shutdown orchestration; automated tests and integration validation. Frozen to V1.

## Approved decisions

| # | Decision | Source |
|---|---|---|
| 1 | Members expose synchronous `initialize() -> None` and shutdown; initialized in injected order; a failing member cleans its own partial initialization; successful members cleaned in reverse initialization order; original exception preserved, cleanup failures recorded separately | Decision §2 |
| 2 | Explicit ordered member list; empty valid; duplicates rejected **by identity (`is`)**; never inferred from container registrations | Decision §3; AD-OI-2 |
| 3 | Seven states; `accepting_work` true only while `Running`; `Stopped` = cleanup succeeded; `Failed` = startup, cleanup or operational failure after cleanup attempts | Decision §4; AD-OI-7 |
| 4 | `stop()`: `Created` no-op; `Initializing`/`Starting` raise `RuntimeLifecycleError`; `Running` begins shutdown; `Stopped`/`Failed` no-op | AD-OI-1; Decision §4 |
| 5 | `Initializing` = dependency validation and startup preparation; `Starting` = member initialization in order; `Running` only after all succeed | AD-OI-5; Decision §2 |
| 6 | Operational fault while `Running`: stop accepting work, clean up initialized members in reverse order, keep the fault primary, record cleanup failures separately, end in `Failed`, no second cleanup by a later `stop()` | AD-OI-7 |
| 7 | HealthService is Runtime-internal, not a member; member statuses `not_started`, `initialized`, `init_failed`, `stopped`, `stop_failed`; healthy only while `Running` with every member `initialized` | Decision §5; AD-OI-3 |
| 8 | Runtime interface excludes `restart()`; the lifecycle interface excludes `version()`; version metadata belongs to application/package metadata | AD-OI-8 |
| 9 | Injection-only RuntimeBootstrap; explicit validation of missing or mismatched dependencies before startup; clear failure; no fallback construction; separate scoped test factory | Decision §6; AD-P-4 |
| 10 | Shutdown: `Runtime.stop()` at most once → application cleanup → `LogManager.shutdown()` last, exactly once; if no Runtime was constructed, `stop()` is skipped and the rest still runs; original startup failure preserved | Decision §7; AD-OI-4; ADR-009 Addendum B |
| 11 | Composition: ApplicationContext and StartupManager are the production path; ApplicationContext owns the single container and shared collaborators; duplicate registrations rejected; one-time config/log initialization | ADR-009 |
| 12 | Centralized composition; lifecycle members never self-register; no registration without a consumer; keys defined only where the container design requires them | AD-P-2, AD-P-3, AD-P-1 |
| 13 | Clean dedicated worktree from a recorded baseline; mandatory recorded Engineering Review; documented composition contracts; controlled governing-document integration after validation | OD-1–OD-4 |
| 14 | Addendum A overrides ADR-009 cleanup-order details only within RT-001 | Decision §9 |

## Baseline and existing source (decision §8; OD-1)

- **Baseline:** integration `main` (`6076d96` when this KPS was written; the OD-1 implementation baseline is `27638a7`, recorded in `GATE_6_OD1_BASELINE_RECORD_2026-12-04.md`, gate 6). On it, `ApplicationContext`, `ServiceContainer`, `ShutdownManager` and `core/runtime/` do not exist, `main.py` and `StartupManager` are the simple pre-ADR-009 versions, and `core/managers/log_manager.py` is empty. Implementation will start from a dedicated clean worktree at a recorded baseline commit (OD-1).
- **Untracked source** in the original checkout is reference material only and is reworked against the approved contracts, never migrated wholesale.

## Target flow

```text
main.py → QApplication → ApplicationContext → StartupManager
        → one-time logging + configuration init → RuntimeBootstrap(injected, validated)
        → Runtime.start(): Initializing → Starting (members) → Running
        → application metadata → theme → main window          (ADR-009 Startup Sequence steps 3–7)
QApplication event loop
ShutdownManager → Runtime.stop() (≤1, if constructed) → application cleanup → LogManager.shutdown() (last, once)
```

## Status

All architecture open items and proposals are decided. Composition contracts are specified (OD-3) and were within the scope of the Gate 4 Engineering Review (`ENGINEERING_REVIEW_GATE_4_2026-12-04.md`, APPROVED WITH CONDITIONS). NA-1 to NA-12 and the Engineering Review gaps are decided or explicitly deferred in `DECISION_RECORD_2026-12-04_PROJECT_OWNER_DECISIONS.md`. Codex's Gate 4 Engineering Review is recorded; its conditions 1–2 are resolved in v1.6.1, and conditions 3–4 are gates 6 and 7. Approval roles follow `docs/Constitution/KYRON_CONSTITUTION.md`; the governance questions raised for this package are resolved, under the Constitution approved by the Project Owner on 2026-12-04, in `GOVERNANCE_RESOLUTION_2026-12-04.md`. **Implementation, integration, commits and remote operations are not authorized** (decision §10).
