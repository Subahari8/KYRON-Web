# RT-001 — References

## Decisions

- `ARCHITECTURE_AUTHORITY_DECISION_2026-12-04.md` (this folder) — Architecture Authority decision: approved baseline, scope, contracts; implementation not authorized. Governs where other documents differ.
- `docs/Architecture_Bible/ADR/ADR-009-Runtime-Application-Lifecycle-Reconciliation.md` — ADR-009, Approved 2026-10-30. Placed on the integration baseline and committed 2026-12-04 (`cd90bd6`); byte-identical to every other copy found, and kept byte-identical on checkout by a `.gitattributes` rule. Confirmed by the Project Owner on 2026-12-04 as the authoritative copy (OD-4).
- `ADR-009_Addendum_A.md` (this folder) — approved for RT-001 by the 2026-12-04 decision, with §4.4 amended; supplemented by the decision record (v1.2.0).
- `DECISION_RECORD_2026-12-04_OPEN_ITEMS.md` (this folder) — Project Owner decisions OD-1–OD-4 (closing OI-6 and OI-9) and Architecture Authority decisions on OI-1–OI-5, OI-7, OI-8 and P-1–P-4.
- `docs/Constitution/KYRON_CONSTITUTION.md` — roles, decision rights, default approver, dispute resolution and ADR amendment procedure (approved by the Project Owner, 2026-12-04; committed in `cd90bd6`).
- `DECISION_RECORD_2026-12-04_PROJECT_OWNER_DECISIONS.md` (this folder) — Project Owner decisions on NA-1 to NA-12, the Engineering Review gaps (L-1–L-4, E-1, E-3, M-1, C-1, C-2, G-1) and the shutdown order (SD-1), 2026-12-04.
- `ENGINEERING_REVIEW_GATE_4_2026-12-04.md` (this folder) — Gate 4 Engineering Review by Codex (2026-12-04): APPROVED WITH CONDITIONS; findings ER-RT001-G4-001 and ER-RT001-G4-002.
- `GATE_6_OD1_BASELINE_RECORD_2026-12-04.md` (this folder) — Gate 6: OD-1 baseline `27638a7`, branch `rt001/implementation`, worktree `KYRON-rt001-implementation`, verified clean at creation (2026-12-04).
- `docs/Architecture_Bible/ADR/ADR-009_Addendum_B_Shutdown_Order.md` — ADR-009 Addendum B: application-wide shutdown order (SD-1).
- `GOVERNANCE_RESOLUTION_2026-12-04.md` (this folder) — governance questions G-1 to G-7 resolved; corrected gate dependencies; OD-4 confirmation.
- `11_COMPOSITION_CONTRACTS.md` (this folder) — composition-layer contracts required by OD-3; [Spec] clauses await Engineering Review.

## Governing-document inspection (OD-4, read-only, 2026-12-04)

At inspection time no document had been copied or integrated. Findings for the Project Owner before controlled integration (the outcome is under **Status** below):

| Document | Copies found | Approval state in the text | Discrepancies |
|---|---|---|---|
| `docs/Architecture_Bible/ADR/ADR-009-Runtime-Application-Lifecycle-Reconciliation.md` | Original `KYRON` checkout and `KYRON_BACKUP_2026-11-27` — identical (15,242 bytes, LF) | Status Approved; Date 2026-10-30 | Never committed to any branch; no approver named; not listed in `docs/Architecture_Bible/ADR/README.md`, which lists ADR-001–ADR-006 only and uses the status word "Accepted" instead of "Approved" |
| `docs/Engineering/08_ARCHITECTURE_DECISION_LOG.md` | Same two locations — identical (7,358 bytes, CRLF) | Version 1.0.0; Status "Living Document"; ADR-009 entry Approved, 2026-10-30, consistent with the ADR | Never committed; `Last Updated: YYYY-MM-DD` placeholder; Architecture Authority recorded as "ChatGPT"; ADR-007 and ADR-008 entries have no ADR files; no entry for Addendum A or the 2026-12-04 RT-001 decisions |
| `docs/Engineering/07_DEFINITION_OF_DONE.md` | Same two locations — identical (4,392 bytes, CRLF) | Version 1.0.0; Status Approved | Never committed; `Last Updated: YYYY-MM-DD` placeholder; review checklist (§9) lists Architecture, Code, Testing and Documentation reviews but no "Engineering Review" (see NA-8) |

Candidate authoritative copies: the original `KYRON` checkout files (byte-identical to the backup).

**Status (2026-12-04):** the copies were verified, placed on the integration baseline and committed in `cd90bd6`; the Project Owner confirmed them as the authoritative copies on 2026-12-04 (`GOVERNANCE_RESOLUTION_2026-12-04.md` §3). ADR-009 is unchanged. The Architecture Decision Log (1.1.0) and Definition of Done (1.1.0) were corrected: Decision Log entries ADR-001 to ADR-008 were renumbered ED-001 to ED-008 because they collided with ADR files, ADR-007 and ADR-008 remain unassigned, an Addendum A entry was added, and the Project Owner is named as final approver. The Definition of Done's missing Engineering Review remains open as NA-8. Details: `GOVERNANCE_RESOLUTION_2026-12-04.md`.

## Architecture and engineering

- `docs/Engineering/08_ARCHITECTURE_DECISION_LOG.md` — ADR-009 entry (on the integration baseline, committed in `cd90bd6`).
- `docs/02_ENGINEERING_RULES.md` — engineering and scope rules.
- `docs/Engineering/04_KPS_TEMPLATE.md` — specification structure (original `KYRON` checkout only).
- `docs/Engineering/06_REVIEW_CHECKLIST.md` — review gates (original `KYRON` checkout only).
- `docs/Engineering/07_DEFINITION_OF_DONE.md` — completion gates (on the integration baseline, committed in `cd90bd6`).
- `docs/Engineering/09_DEPENDENCY_MATRIX.md` — package dependencies (untracked on the integration baseline).
- `docs/Engineering/11_V1_FREEZE.md` — V1 scope (canonical copy on the integration baseline, version 1.1.0, committed in `cd90bd6`).

## Reference source (decision §8: reference only, not migrated)

Untracked in the original `KYRON` checkout: `core/runtime/` (bootstrap, runtime, lifecycle, health, configuration, logger, interfaces, models, exceptions), `core/application_context.py`, `core/service_container.py`, `core/shutdown/shutdown_manager.py`; uncommitted working-tree versions of `main.py`, `core/startup/startup_manager.py`, `core/managers/log_manager.py`; tests in `tests/runtime/`, `tests/test_application_context.py`, `tests/test_application_bootstrap.py`, `tests/test_service_container.py`.

Inspected read-only for the 2026-12-04 architecture decision review. Findings: Runtime stops every container registration and shuts down the logger; `accepting_work` is set before `Running`; Bootstrap falls back to new managers, repeats initialization, registers aliases and shuts down the logger on failure; HealthService reports container registrations.

## Earlier evidence

- RT-001 unresolved architecture investigation and RT-001 / ADR-009 compliance audit (from the referenced "Desktop App Setup Guide" conversation) — evidence, not architecture authority.
