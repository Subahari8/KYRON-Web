# RT-004 (Proposed) - KYRON Boot & Foundation

**Proposed package ID:** `RT-004`
**Status of the ID:** PROPOSED - NOT ASSIGNED. Package Index Revision 2 (`docs/governance/PACKAGE_INDEX_R2.md`, SHA-256 `d849c54d...`) is **in effect** since 2026-12-06 under `docs/governance/records/OWNER_APPROVAL_RECORD_RT-001_GOVERNANCE_RECORDS_2026-12-06.md` §3 item 2; the file keeps its "DRAFT - NOT EFFECTIVE" banner by design and the approval record governs over it. It records `RT-004` only as a working label for the startup and entry-point package and states that the ID is assigned at the package's own G1. A-4 R6 §4.5 readiness for G1 requires the ID to be assigned under §4.2 **and listed in the Package Index**; neither has happened (`08_RISKS.md` `OD-1`, `OD-3`). This folder is prepared for that G1 preparation authorization and the subsequent Architecture Authority specification review. If the Project Owner assigns a different ID, the folder and this document are renamed in the same change.
**Document status:** DRAFT - FOR ARCHITECTURE AUTHORITY SPECIFICATION REVIEW AND PROJECT OWNER SPECIFICATION APPROVAL. The gates are separate (A-4 R6 §4.5): G1 authorizes specification preparation, naming the package ID; the Architecture Authority reviews the specification; the Project Owner approves it with a recorded version and SHA-256; G2 separately authorizes implementation. None of these is granted by this document. No implementation is authorized.
**Version:** 1.0.3 (ODR-alignment draft)
**Date:** 2026-12-10 (revision of the 2026-12-10 1.0.2 draft)
**Phase:** 2 - Desktop shell (per Package Index Revision 2, which follows Blueprint Revision 2.3 §7)
**Owner:** Project Owner
**Architecture Authority:** ChatGPT
**Primary implementation:** Not assigned. Implementation requires a separate G2 authorization.

---

## 1. Purpose

KYRON's RT-001 foundation is implemented and tested, but the application cannot start. There is no `main.py`, no `StartupManager`, and no production caller of `ApplicationContext`. The desktop UI package is empty. The tested foundation - configuration, logging, lifecycle, Runtime, bootstrap, health, shutdown, and the composition root - exists but is not wired together.

This package closes that gap by delivering:

1. the deferred RT-001 startup and entry-point scope (`FR-020`, `FR-021`; working label `RT-004` in the approved relocation records);
2. the minimal desktop shell that the startup sequence requires (`ThemeManager`, `WindowManager`, `MainWindow`);
3. focused tests for the boot path and the minimal shell.

It makes KYRON start into a minimal, testable window. It does not add EREN, workspaces, missions, AI, integrations, notifications, tray, or the full desktop design system.

The Owner-approved Module 1 direction (2026-12-09; confirmed by the Project Owner on 2026-12-10 as the same direction relayed that day, with its scope and splash target confirmed — Owner Decision Record — Module 1 Package Boundary, `docs/governance/drafts/OWNER_DECISION_RECORD_MODULE_1_PACKAGE_BOUNDARY_2026-12-10_DRAFT.md`, a draft pending Architecture Authority review and Owner approval, OD-D) is:

- one package covering Boot & Foundation and the minimal desktop shell;
- a minimal placeholder window using `ThemeManager`, `WindowManager`, and `MainWindow`, with no sidebar, workspaces, chat, mission UI, notifications, or tray;
- EREN AI functionality excluded from this package (ODR MB-2);
- splash screen deferred to a later V1 package, not V2 (ODR MB-3).

This document set is the package specification prepared from that direction. The decisions above are the Owner's; this package does not re-open them.

**Confirmed scope (ODR MB-1; OD-B, Owner-confirmed 2026-12-10).** FR-020 and FR-021; `startup_manager.py`; `main.py`; their 14 deferred tests; a minimal `ThemeManager`; a minimal `WindowManager`; a minimal `MainWindow`. No other functionality. Supporting artifacts are limited to the strictly necessary collateral listed, with a justification for each, in `03_FILE_STRUCTURE.md` §7 (ODR §1B, §1C); none may add functionality, a public interface, a dependency or behaviour.

## 2. Objectives

- Provide a runnable entry point that creates the Qt application, composition root, and startup orchestrator in the approved order.
- Run the approved startup sequence once, in order, and end in `Running` before metadata, theme, and window are applied.
- Reuse the RT-001 foundation as-is. Do not fork, duplicate, or re-implement it.
- Add only the minimal UI surface the startup path needs, with no full-shell closure.
- Keep EREN, integrations, workspaces, and mission UI absent, preserving the approved layer boundaries.
- Provide automated tests, validator evidence, and a provenance plan suitable for specification review and later G2 close-out.
- Define a test set of 36 test IDs: 14 reused RT-001 tests, 13 minimal-UI tests, 5 boundary/repository guards, and 4 new startup-evidence tests. The expected post-implementation pytest total is at least 240 (206 + 34 new pytest test functions; `M1-T-BND-001` is carried by an existing baseline test and `M1-T-BND-004` is the provenance command); the exact count is recorded at G2 because some IDs may be parameterized or command-based. See `06_TEST_PLAN.md` §1 and §12.

## 3. Scope

### 3.1 In scope

- `main.py` implementing RT-001 `MP-1` to `MP-4`.
- `desktop/system/startup_manager.py` implementing `ST-1` to `ST-5`.
- `desktop/ui/theme_manager.py`: load, validate, and normalize the configured theme; Dark-only; preserve the documented `Cyberpunk Neon` legacy alias.
- `desktop/ui/window_manager.py`: create the main window, apply the configured title, width, and height, apply the theme background, and show the window.
- `desktop/ui/main_window.py`: a minimal placeholder central widget.
- Focused tests, test support, and the provenance record/manifest updates.
- The DV-1 maintenance update to `tests/tools/test_provenance_check.py` when the provenance entry count changes.

### 3.2 Out of scope

- EREN facade, Brain, conversation, AI providers, memory, planning, execution, voice, vision, file intelligence, or any `eren/` implementation.
- Integrations (`blender`, `obs`, `godot`, `video_editing`).
- The full desktop design system, design-token system, stylesheet system, icons, animations, or font stack.
- Workspaces, sidebar, chat, mission panel, search bar, notifications, tray, launch-at-login, or power commands.
- Splash screen implementation (deferred to a later V1 package; not V2; ODR MB-3).
- New Runtime members, service registrations without a consumer, a second container, a DI framework, an event bus, UCP, or a plugin system.
- Any change to the approved architecture, layer rules, or repository layout.
- Packaging, installer, release, commit, merge, or push.

## 4. Dependencies

| Dependency | Status | Note |
|---|---|---|
| RT-001 foundation (`desktop/system`, `shared/configuration`) | Implemented at `839095ae6968edb98b9924abf56b2712593d6e5c` (foundation implementation commit); verified on the G1 baseline `5b1221bab81bc7dac1c6b821626825add25a3ebc`; 206 tests pass | Reuse as-is. The two commits are distinct: `839095a` is the foundation implementation commit, `5b1221b` is the current `KYRON_UNIFIED` G1 baseline. |
| `ApplicationContext`, `ServiceContainer`, `ShutdownManager`, `LogManager`, `ConfigManager`, `Runtime`, `RuntimeBootstrap`, `LifecycleManager`, `HealthService` | Implemented and tested | Do not modify |
| Python 3.12.10 | Installed | Approved runtime |
| PyQt6 6.12.1 | Installed | Approved GUI toolkit |
| pytest 8.4.2 | Installed | Approved test framework |
| `desktop/ui` | Empty package marker | This package adds the minimal surface |
| EREN / integrations / workspaces / mission manager | Empty package markers | Must remain empty |

## 5. Architecture references

Read before review or implementation:

- `docs/governance/amendments/A-4_V1_FREEZE_1.4.0_AMENDMENT_R6.md` (V1 Freeze 1.4.0; approved and in effect as ED-013).
- `docs/governance/11_V1_FREEZE.md` (V1 Freeze 1.3.0 baseline; amended by A-4 R6).
- `docs/architecture/adr/ADR-011-Unified-KYRON-Platform.md` (treated as controlling per the Owner's authority hierarchy; see §8 for the file-banner note).
- `docs/architecture/adr/ADR-009-Runtime-Application-Lifecycle-Reconciliation.md` and Addendum B.
- `docs/packages/RT-001/00_OVERVIEW.md`, `01_REQUIREMENTS.md`, `04_INTERFACES.md`, `06_TEST_PLAN.md`, `07_ACCEPTANCE_CRITERIA.md`, and `11_COMPOSITION_CONTRACTS.md`.
- `docs/packages/RT-001/RT-001_RELOCATION_RECORD_2026-12-06.md` and `docs/packages/RT-001/G1_2026-12-06/RT-001_RELOCATION_MAPPING_r2.tsv` rows 30-34.
- `docs/governance/PACKAGE_INDEX_R2.md` §3 (working label `RT-004`; no ID assigned; in effect per `docs/governance/records/OWNER_APPROVAL_RECORD_RT-001_GOVERNANCE_RECORDS_2026-12-06.md`).
- `docs/governance/records/OWNER_DECISION_RECORD_RT-001_G1_2026-12-06.md` D-2 and `docs/governance/08_ARCHITECTURE_DECISION_LOG_1.7.0.md` ED-018 (the startup package follows a `desktop/ui` package).
- `docs/governance/records/OWNER_DECISION_RECORD_PHASE0_PREREQUISITES_2026-12-05.md` item 1 (AA-09: area-2 Desktop Foundation packages use the `UIK-<NNN>` prefix).
- `docs/governance/07_DEFINITION_OF_DONE.md`, `docs/governance/06_REVIEW_CHECKLIST.md`.
- `docs/04_CODING_STANDARD.md` v0.3.5 and `docs/governance/records/OWNER_APPROVAL_RECORD_CODING_STANDARD_0.3.5_2026-12-08.md`.
- `docs/provenance/PROVENANCE_RECORD_TEMPLATE.md`, `docs/provenance/MANIFEST_FORMAT.md`.
- `docs/governance/FUNCTIONALITY_REGISTER.md` (in effect per the Phase 0 step 0.4 approval record §2 item 4, SHA-256 `7cdfb8d7...`; the file keeps its draft banner and the record governs) and `docs/governance/amendments/A-4_V1_FREEZE_1.4.0_AMENDMENT_R6.md` rule 12, for the exclusion analysis in `PROVENANCE_PLAN.md` §4.5.

The reference source for the deferred startup files is the approved source baseline `7485b607a0c315fc56c07dc70f9ff0b402d45af0`, not the original repository's current working tree. Section 3 of `03_FILE_STRUCTURE.md` records the exact blobs and SHA-256 values.

## 6. Package documents

| Document | Content |
|---|---|
| `00_OVERVIEW.md` | This overview: identity proposal, purpose, scope, dependencies, authority |
| `01_REQUIREMENTS.md` | Inherited and package-specific requirements; traceability |
| `02_ARCHITECTURE.md` | Boot sequence, component design, boundaries, error handling |
| `03_FILE_STRUCTURE.md` | Exact files, reference sources, protected files |
| `04_INTERFACES.md` | Public contracts and configuration keys |
| `05_IMPLEMENTATION_PLAN.md` | Ordered implementation steps |
| `06_TEST_PLAN.md` | Test matrix, evidence, manual checks |
| `07_ACCEPTANCE_CRITERIA.md` | Testable acceptance criteria |
| `08_RISKS.md` | Risks, dependencies, unresolved items |
| `09_CHECKLIST.md` | Architecture Authority review checklist and package-preparation checklist |
| `PROVENANCE_PLAN.md` | Planned provenance entries and exclusions |

This 11-document set is the **KPS-equivalent** for the package. RT-001 established the multi-document form; the Project Owner's specification approval records this set's version and SHA-256 as the approved KPS. The Architecture Authority is asked to confirm the multi-document form is acceptable for that purpose.

## 7. Stop rule

Stop and return findings if any of the following occurs:

- a missing or conflicting approved requirement;
- an architecture or boundary conflict;
- an undefined file or interface;
- a provenance source mismatch;
- an ambiguity that would require a guess.

Do not implement around a conflict. Record it for the Owner.

## 8. Authority and status notes

- **A-4 R6 and ADR-011 file banners.** The A-4 R6 file and the ADR-011 file retain pre-approval banners ("PROPOSED - NOT IN EFFECT"). Their operative status is recorded elsewhere: A-4 R6 is recorded as ED-013 (Phase 0.4 approval record), and ADR-011 is recorded as approved and in effect (Owner decision A-3, 2026-12-05; Decision Log 1.7.0; Phase 0.4 approval record). The Coding Standard v0.3.5 §13.1 records both. This package cites them as controlling per the Owner's direction and does not treat the banners as a reason to bypass review. The discrepancy is listed in `08_RISKS.md`.
- **Coding Standard v0.3.5 (OD-2).** The Project Owner approved v0.3.5 by record on 2026-12-08, binding to the file's SHA-256 (`224919995fbabbd8aa5a5bce17abfcf7ab95a304dc61a474cf8f0a4b129cc73a`, 88,605 bytes). The approval record states that it does not, by itself, close any CS item or apply the §12.1 finalization policy. A-4 R6 §4.2 requires coding standards to be finalized before Phase 2, and A-4 R6 §4.5 requires a "finalized standard from Phase 2 onward"; the standard itself records that "finalized" is not defined. This is a G2 readiness item, recorded for Owner decision in `08_RISKS.md` `OD-2` and `09_CHECKLIST.md`. It does not block preparation or review of this specification set.
- **Master Context.** `docs/KYRON_V1_MASTER_CONTEXT.md` is an untracked draft. It is not cited as authority here. The Owner's 2026-12-09 scope decisions are restated from the Owner's direction for this task; the formal G1 preparation authorization, specification review, specification approval, and decision records are separate.
- **Package-structure conflict with in-effect governance (corrected in 1.0.2).** Package Index Revision 2 is in effect (see the status block), and so are the RT-001 G1 decision record (`OWNER_DECISION_RECORD_RT-001_G1_2026-12-06.md` D-2) and Decision Log 1.7.0 ED-017 (summarized in ED-018). All three place the startup and entry-point package in Phase 2 **after** a `desktop/ui` package that provides `ThemeManager`, `WindowManager`, and `MainWindow`. The Owner's 2026-12-09 Module 1 direction combines the two into one package. No effective governance record records that direction. *(Corrected in 1.0.3: version 1.0.2 said the direction is written down in `docs/KYRON_V1_MASTER_CONTEXT.md`; it is not — that file contains no Module 1 content.)* The direction, confirmed on 2026-12-10, is now captured in the draft Owner Decision Record — Module 1 Package Boundary (pending AA review and OD-D), with draft reconciliations prepared for OD-E: `docs/governance/drafts/PACKAGE_INDEX_R3_DRAFT.md`, `docs/governance/drafts/ED_DRAFT_MODULE_1_PACKAGE_BOUNDARY_2026-12-10.md` and Blueprint Revision 2.4 (draft, `C:\Users\Admin\Documents\KYRON_Review\Module1_Governance_2026-12-10\`). Separately, the Owner approved AA-09 (`OWNER_DECISION_RECORD_PHASE0_PREREQUISITES_2026-12-05.md` item 1): area-2 Desktop Foundation packages (design system, themes) take the `UIK-<NNN>` prefix. This specification does not resolve the conflict, does not choose the ID, and does not edit the Package Index; the item is `08_RISKS.md` `OD-3`. Versions 1.0.0 and 1.0.1 described Package Index Revision 2 as a non-effective draft; that was incorrect.
- **Gate model (BLK-1).** This specification uses A-4 R6 §4.5 as the controlling gate model: G1 = specification authorization naming the package ID; Architecture Authority specification review; Project Owner specification approval (version + SHA-256); G2 = implementation authorization. Two planning documents supplied outside the repository for the 2026-12-10 review ("KYRON V1 - Claude Development Handoff" and "KYRON & EREN - V1 Detailed Blueprint") describe G1 as implementation authorization and G2 as a post-implementation review. That wording conflicts with A-4 R6 §4.5 and is not adopted here. Reconciling it is an Owner decision (`08_RISKS.md` `OD-4`); this specification does not amend A-4 R6.
- **No approval implied.** This document set does not grant G1, G2, implementation, commit, merge, or push authorization.

## 9. Change log

| Version | Date | Description |
|---|---|---|
| 1.0.0 | 2026-12-09 | Initial G1 draft. Proposed package identity `RT-004`; Owner-approved Module 1 scope applied; no implementation. |
| 1.0.1 | 2026-12-10 | Pre-review correction draft. Corrected the M-1 test/acceptance traceability, the M-2 dependency-evidence mapping, the gate terminology, the KPS-equivalent designation, and the Minor findings; added four startup-evidence test IDs and explicit evidence IDs; no implementation. |
| 1.0.2 | 2026-12-10 | Review-finding correction draft (pre-implementation review of 2026-12-10). Corrected MAJ-1 (shutdown-sequence semantics of `M1-T-018`/`AC-7`), MAJ-2 (destination file for five test IDs), MAJ-3 (in-effect status of Package Index R2 and the Functionality Register; package-structure conflict recorded as `OD-3`), and MIN-1 to MIN-6. Recorded the gate-wording conflict as `OD-4`. No test ID added or removed; no implementation; no governance file changed. |
| 1.0.3 | 2026-12-10 | ODR-alignment draft. Aligned with the draft Owner Decision Record — Module 1 Package Boundary (OD-B scope, OD-B residual, OD-C later-V1 splash, AA-G collateral); corrected the Master Context misattribution; restated the two `E-2 required` literal edits of the approved RT-001 edit inventory (rows 98 and 100); added the supporting-collateral inventory (`03` §7); corrected an ED-018/ED-017 citation. No test ID, count or requirement added; package ID still `[OD-A]` (working label RT-004); no implementation. |

## 10. Pre-review correction record (2026-12-10)

This table records the disposition of every finding in the technical pre-review report. It is a documentation disposition, not an approval. "Corrected" means the specification text was amended; "Owner" and "AA" mean the item remains a separate decision or review, as stated.

| Finding | Disposition | Where reflected |
|---|---|---|
| **M-1** — test descriptions stronger than the tests; AC-3/4/6/7 partially unverified | **Corrected.** `M1-T-002/005/007/014` descriptions narrowed to the actual assertions; four startup-evidence IDs added (`M1-T-015` to `M1-T-018`); health and shutdown-idempotency remapped to the existing foundation tests as corroboration; AC-3/4/6/7 and §9 mapping rewritten. | `06_TEST_PLAN.md` §3, §3.1, §9; `07_ACCEPTANCE_CRITERIA.md`; `01_REQUIREMENTS.md` §4; this document §2 |
| **M-2** — `M1-FR-007` mislabelled as `M1-T-BND-005` | **Corrected.** `M1-T-BND-005` is now `M1-FR-004`/AC-14; `M1-FR-007` is review evidence `M1-E-004`; AC-11 maps to explicit evidence IDs `M1-E-001` to `M1-E-004`. | `06_TEST_PLAN.md` §8, §9, §12; `01_REQUIREMENTS.md` §4; `07_ACCEPTANCE_CRITERIA.md` AC-11 |
| Minor 1 — gate terminology vs A-4 R6 §4.5 | **Corrected.** The four steps are stated separately: G1 preparation authorization (Owner names the ID), specification review (AA), specification approval (Owner records version + SHA-256), and G2. | `05_IMPLEMENTATION_PLAN.md` §1; `07_ACCEPTANCE_CRITERIA.md` §2; `09_CHECKLIST.md` §2.7-2.8; this document status block |
| Minor 2 — KPS/DoR designation | **Corrected.** The 11-document set is designated the KPS-equivalent; the version and SHA-256 are recorded at specification approval. The AA is asked to confirm the multi-document form. | `05_IMPLEMENTATION_PLAN.md` §1, §7; `07_ACCEPTANCE_CRITERIA.md` §2; `09_CHECKLIST.md` §2.2, §2.8 |
| Minor 3 — AC-9 "returns 0" | **Corrected.** AC-9 now requires the event-loop exit code; `M1-T-010` proves pass-through with `7`; the manual check expects `0`. | `07_ACCEPTANCE_CRITERIA.md` AC-9; `06_TEST_PLAN.md` M1-T-010, §10 |
| Minor 4 — AC-13 malformed theme | **Corrected.** AC-13 now covers non-object `theme`, empty name/mode, and whitespace-only name via `M1-T-UI-005`. | `07_ACCEPTANCE_CRITERIA.md` AC-13; `06_TEST_PLAN.md` §4 |
| Minor 5 — AC-10 invalid-theme end-to-end | **Corrected.** AC-10 now maps the real `ThemeManager` rejection (`UI-003/004/005`) and the `StartupManager` abort on a theme-load failure (`M1-T-006`). | `07_ACCEPTANCE_CRITERIA.md` AC-10; `06_TEST_PLAN.md` §9 |
| Minor 6 — expected post-implementation count | **Corrected.** 36 test IDs; expected pytest total at least 241; exact count at G2. *Superseded in 1.0.2 (MIN-1): the floor is 240; see §11.* | this document §2; `06_TEST_PLAN.md` §1, §12; `05_IMPLEMENTATION_PLAN.md` §6; `07_ACCEPTANCE_CRITERIA.md` §4 |
| Minor 7 — validator coverage of `main.py` | **Corrected.** The validator explicitly does not scan `main.py`; `M1-T-BND-003` covers it by AST scan. | `02_ARCHITECTURE.md` §4; `04_INTERFACES.md` §9; `06_TEST_PLAN.md` §8 |
| Minor 8 — DV-1 authorization wording | **Corrected.** The package cites DV-1 §4 item 4 as the maintenance rule and asks the G1 record to confirm it expressly. | `03_FILE_STRUCTURE.md` §5; `05_IMPLEMENTATION_PLAN.md` §4; `PROVENANCE_PLAN.md` §3; `09_CHECKLIST.md` §2.5 |
| Minor 9 — provenance literal line 175 vs line 71 | **Corrected.** Only line 175 changes; line 71 is a temporary-fixture assertion and must remain `0`. | `03_FILE_STRUCTURE.md` §5; `05_IMPLEMENTATION_PLAN.md` §4; `PROVENANCE_PLAN.md` §3; `08_RISKS.md` R-9 |
| Minor 10 — external worktree dependency | **Corrected.** The read-only worktree path is recorded; the `--sources` fallback and the G2 failure mode are recorded. | `PROVENANCE_PLAN.md` §1; `08_RISKS.md` R-12 |
| Splash / Functionality Register | **Corrected.** `7485b60` has no splash implementation (only the config key); deferral removes no behaviour. UI exclusions are later V1 packages, not V1 removals. If any moves to V2, a rule-12 entry with Owner approval and a `docs/governance/**` carve-out is required. | `02_ARCHITECTURE.md` §8; `08_RISKS.md` R-5, §4.2; `PROVENANCE_PLAN.md` §4.5 |
| `839095a` vs `5b1221b` | **Corrected.** Labelled as foundation implementation commit vs current G1 baseline. | this document §4; `08_RISKS.md` §2; `09_CHECKLIST.md` §3 |
| "93-module closure" | **Corrected.** Replaced with the verified 16 direct project imports (plus PyQt6); the transitive closure is not quantified here. | `08_RISKS.md` R-2 |
| Exact destination commit SHA | **Corrected.** The provenance record must name the exact `KYRON_UNIFIED` commit on which implementation starts; "the G1-approved commit" is not sufficient. | `PROVENANCE_PLAN.md` §1 |
| New: `M1-T-009` module-string assertion | **Corrected by documentation.** The reused test needs one non-import edit: `core.startup.startup_manager` -> `desktop.system.startup_manager`. It is declared in the reuse inventory; if the AA treats any non-import edit as a rewrite, reclassify the file (count stays 39). | `05_IMPLEMENTATION_PLAN.md` §3.2; `03_FILE_STRUCTURE.md` §3.1; `PROVENANCE_PLAN.md` §2.1 |
| **AA-1** theme background wording | **Recommendation recorded.** "Baseline `surface.background` design-token value", not "approved design system/token"; remains an AA item. | `02_ARCHITECTURE.md` §2.3; `04_INTERFACES.md` §3; `08_RISKS.md` AA-1 |
| **AA-2** provenance classification/count | **Recommendation recorded.** 5 reuse + 5 rewrite = 39, with the import-line and module-string inventory; remains an AA item. | `PROVENANCE_PLAN.md` §2; `08_RISKS.md` AA-2 |
| **AA-3** `window.maximize` deferral | **Recommendation recorded.** Baseline does not apply it; deferral confirmed; remains an AA item. | `02_ARCHITECTURE.md` §2.4; `06_TEST_PLAN.md` M1-T-UI-010; `08_RISKS.md` AA-3 |
| **AA-4** splash guard | **Recommendation recorded.** `M1-T-UI-013` must be an automated source/AST scan; remains an AA item. | `06_TEST_PLAN.md` §7; `08_RISKS.md` AA-4 |
| **OD-2** coding-standard finalization | **Requires Owner decision.** Option A (recorded v0.3.5 approval constitutes "finalized") or Option B (finish/defer the remaining CS or §12.1 items). No assumption is made. | `08_RISKS.md` R-6, OD-2; `07_ACCEPTANCE_CRITERIA.md` §2; `09_CHECKLIST.md` §2.8 |

## 11. Review-finding correction record (1.0.2, 2026-12-10)

This table records the disposition of the findings in the read-only Pre-Implementation Review Report of 2026-12-10. It is a documentation disposition, not an approval. "Verified" names a fact checked against the repository or the `7485b60` sources during that review; "Proposed" names a specification correction that still needs Architecture Authority review and Project Owner approval.

| Finding | Disposition | Where reflected |
|---|---|---|
| **MAJ-1** - `M1-T-018` asserted one `shutdown()` call; `AC-7` said `aboutToQuit` triggers `shutdown()` exactly once | **Corrected (proposed).** Verified: the reused `StartupManager` connects the bound `ShutdownManager.shutdown` to `aboutToQuit`, so each emission invokes it; `ShutdownManager.shutdown()` returns immediately once `_started` is set. `M1-T-018` now asserts that the shutdown *sequence* runs once (one cleanup-callback run, one `LogManager.shutdown()`, lifecycle `Stopped`, no error from the second emission) and states that `shutdown()` itself is invoked once per emission. `AC-7` is reworded to the same semantics. | `06_TEST_PLAN.md` §3.1, §9; `07_ACCEPTANCE_CRITERIA.md` AC-7; `05_IMPLEMENTATION_PLAN.md` §3.2; `02_ARCHITECTURE.md` §7; `09_CHECKLIST.md` §1.6 |
| **MAJ-2** - no destination file for `M1-T-UI-013`, `M1-T-BND-001`, `M1-T-BND-002`, `M1-T-BND-003`, `M1-T-BND-005` | **Corrected (proposed; location is an AA review item).** New file `tests/desktop/test_boot_foundation_boundaries.py` holds `M1-T-UI-013`, `M1-T-BND-002`, `M1-T-BND-003`, and `M1-T-BND-005`. `M1-T-BND-001` is the existing `tests/desktop/system/runtime/test_runtime_boundaries.py::test_runtime_imports_only_the_standard_library_and_itself` (no new file, see MIN-1). The new file is original test code with no provenance manifest entry. | `03_FILE_STRUCTURE.md` §1; `06_TEST_PLAN.md` §7, §8; `05_IMPLEMENTATION_PLAN.md` §4.1; `PROVENANCE_PLAN.md` §5; `09_CHECKLIST.md` §1.6, §1.7 |
| **MAJ-3** - Package Index R2 and Functionality Register described as non-effective drafts | **Corrected.** Verified: both are in effect by approval record, and the file hashes match the records (`d849c54d...`, `7cdfb8d7...`). The package-structure divergence is reclassified as a conflict with in-effect governance (Package Index R2 §3, RT-001 G1 record D-2, Decision Log 1.7.0 ED-018, AA-09 prefix) and recorded as `OD-3`; G1 readiness ("listed in the Package Index") is stated. No governance file is edited. | status block, §5, §8; `08_RISKS.md` R-7, §3, §4.1, §4.2, §5; `07_ACCEPTANCE_CRITERIA.md` §2; `09_CHECKLIST.md` §1.8, §2.1, §2.7, §2.8; `PROVENANCE_PLAN.md` §4.5; `01_REQUIREMENTS.md` §4 |
| **MIN-1** - pytest floor depended on whether `M1-T-BND-001` adds a function | **Corrected (proposed).** Verified: the existing parametrized `tests/desktop/system/runtime/test_runtime_boundaries.py::test_runtime_imports_only_the_standard_library_and_itself` already AST-scans every file under `desktop/system/runtime/` (including `bootstrap.py`) and allows only the standard library and `desktop.system.runtime`, with explicit `PyQt6` and `ApplicationContext` checks. `M1-T-BND-001` is that test; no new function. New pytest functions: 34; floor at least 240. | §2; `06_TEST_PLAN.md` §1, §8, §12; `05_IMPLEMENTATION_PLAN.md` §6; `07_ACCEPTANCE_CRITERIA.md` §4; `08_RISKS.md` R-17; `09_CHECKLIST.md` §2.4, §3 |
| **MIN-2** - `M1-T-006` claimed "shuts down once" | **Corrected (proposed).** Verified: the reused test asserts the chained `ValueError`, lifecycle `Stopped`, and removed handlers; it does not count shutdowns. Description narrowed. `M1-T-017` (new, same post-Runtime-start failure path) now also asserts that a cleanup callback runs exactly once. `AC-6` maps "the shutdown sequence runs once" to `M1-T-005` (`cleanup_states == [True]`) and `M1-T-017`. | `06_TEST_PLAN.md` §3, §3.1, §9; `07_ACCEPTANCE_CRITERIA.md` AC-6; `05_IMPLEMENTATION_PLAN.md` §3.2 |
| **MIN-3** - `M1-T-001` claimed to journal bootstrap and Runtime start; `AC-2` omitted logging settings | **Corrected (proposed).** Verified: the journal records six steps (`log.configure`, `config.load`, `log.apply_settings`, `metadata.apply`, `theme.load`, `window.create`) plus `RUNNING` state at metadata and theme. Description narrowed; `AC-2` now lists logging settings. The position of `RuntimeBootstrap` construction relative to `log.apply_settings` remains unjournaled; whether a further test is wanted is AA item `AA-5` (no test added silently). | `06_TEST_PLAN.md` §3, §9; `07_ACCEPTANCE_CRITERIA.md` AC-2; `08_RISKS.md` AA-5 |
| **MIN-4** - `ThemeManager.get` used `Any` in a new public signature | **Corrected (proposed).** Signature is now `get(key: str, default: object = None) -> object`. Basis: Coding Standard v0.3.5 §4 - "Type hints are complete" is binding (Definition of Done §3); "`Any` is used only with a stated reason" is marked Proposed. The NFR no longer permits `Any` in new public signatures. The existing `ConfigManager.get` (protected file) is unchanged. | `01_REQUIREMENTS.md` §3; `02_ARCHITECTURE.md` §2.3; `04_INTERFACES.md` §3 |
| **MIN-5** - source and destination test paths confused | **Corrected.** Source files are written `7485b60:tests/...`; destination files use their full `tests/desktop/...` path. The "no change to the existing 206 tests" rule is separated from the declared module-string edit, which applies to a reused file that is new to this repository. | `01_REQUIREMENTS.md` §3; `03_FILE_STRUCTURE.md` §3.1; `05_IMPLEMENTATION_PLAN.md` §3.2; `06_TEST_PLAN.md` §1; `08_RISKS.md` R-18; `PROVENANCE_PLAN.md` §2.1 |
| **MIN-6** - `M1-T-BND-003` AST criteria undefined | **Corrected (proposed).** Criteria `C-1` to `C-7` defined. | `06_TEST_PLAN.md` §8.1; `02_ARCHITECTURE.md` §4; `04_INTERFACES.md` §9 |
| **BLK-1** gate-model wording | **Not resolved.** A-4 R6 §4.5 applied as controlling; conflict recorded as `OD-4`. | §8; `08_RISKS.md` OD-4, R-19 |
| **BLK-2** G1, package ID, package structure | **Not resolved.** No ID assigned; RT-004 vs `UIK-<NNN>` vs split not decided; Package Index not edited. Recorded as `OD-1` and `OD-3`. | status block, §8; `08_RISKS.md` OD-1, OD-3 |
| **BLK-3** Coding Standard finalization (`OD-2`) | **Not resolved.** Options A and B preserved unchanged for the Owner. | `08_RISKS.md` R-6, OD-2 |

## 12. ODR-alignment record (1.0.3, 2026-12-10)

Documentation disposition only, not an approval. Source: the draft Owner Decision Record — Module 1 Package Boundary (`docs/governance/drafts/OWNER_DECISION_RECORD_MODULE_1_PACKAGE_BOUNDARY_2026-12-10_DRAFT.md`) and the 2026-12-10 governance source audit.

| Item | Disposition | Where reflected |
|---|---|---|
| Direction source (Master Context misattribution in 1.0.2) | **Corrected.** The 2026-12-09 direction is in no repository record; the Owner confirmed on 2026-12-10 that it is the same direction now captured in the draft ODR (OD-B residual resolved, ODR §1C). | §1, §8; `01_REQUIREMENTS.md` §4; `08_RISKS.md` OD-1, OD-3, §4.1 |
| OD-B confirmed scope; MB-2 EREN AI exclusion | **Reflected.** Confirmed scope list stated; no functionality added. | §1; `09_CHECKLIST.md` §1.1 |
| OD-C splash to a later V1 package (not V2) | **Reflected.** No Functionality Register entry required (A-4 R6 §4.8 rule 12). | §1, §3.2; `01_REQUIREMENTS.md` M1-FR-004; `02_ARCHITECTURE.md` §8 |
| Approved RT-001 edit inventory rows 83–108 (row 98 omitted in 1.0.1–1.0.2) | **Restated.** Two `E-2 required` literal edits (rows 98, 100); the four "target set at RT-004 G1" rows fixed to `desktop.ui.theme_manager` / `desktop.ui.window_manager`. | `03_FILE_STRUCTURE.md` §3.1; `05_IMPLEMENTATION_PLAN.md` §3.2, §5; `06_TEST_PLAN.md` §1, §3; `08_RISKS.md` R-18, AA-2; `09_CHECKLIST.md`; `PROVENANCE_PLAN.md` §2.1; `01_REQUIREMENTS.md` §3 |
| AA-G supporting collateral | **Inventory added** with a justification per artifact, for AA specification review. | `03_FILE_STRUCTURE.md` §7; `09_CHECKLIST.md` §1.7 |
| ED-018 cited for the split | **Corrected** to ED-017 (summarized in ED-018). | §8; `08_RISKS.md` OD-3, §4.1 |
| Not changed | Package ID (`[OD-A]`; folder and labels keep the working label RT-004); the 36 test IDs; the pytest floor (240); 39 provenance entries; OD-2; OD-4. | — |
