# RT-004 (Proposed) - Review Checklists

**Status:** DRAFT - FOR ARCHITECTURE AUTHORITY SPECIFICATION REVIEW. Not approved. No implementation authorized.
**Version:** 1.0.3 (ODR-alignment draft)
**Date:** 2026-12-10 (revision of the 2026-12-10 1.0.2 draft)

This document contains the package-specific Architecture Authority review checklist and the package-preparation/specification-approval checklist. It supplements, and does not replace, `docs/governance/06_REVIEW_CHECKLIST.md` and `docs/governance/07_DEFINITION_OF_DONE.md`. The four-step gate sequence is A-4 R6 §4.5; see `05_IMPLEMENTATION_PLAN.md` §1.

---

## 1. Architecture Authority review checklist

### 1.1 Scope

- [ ] The package covers only the Owner-approved Module 1 scope: boot, entry point, minimal shell.
- [ ] `main.py`, `desktop/system/startup_manager.py`, `desktop/ui/theme_manager.py`, `desktop/ui/window_manager.py`, and `desktop/ui/main_window.py` are the only production files.
- [ ] No EREN, integrations, workspaces, mission UI, notifications, tray, chat, or design-system implementation.
- [ ] No splash implementation.
- [ ] No source file outside the listed files is modified.
- [ ] No commit, merge, push, or release step is included.

### 1.2 Architecture and contracts

- [ ] The boot order matches RT-001 `ST-2` and the ADR-009 startup sequence.
- [ ] `main.py` satisfies `MP-1` to `MP-4`.
- [ ] `StartupManager` satisfies `ST-1` to `ST-5`.
- [ ] `ApplicationStartupError` remains in `startup_manager.py` (C4).
- [ ] `ApplicationContext` remains the composition root; ownership is unchanged.
- [ ] `RuntimeBootstrap` receives the exact collaborators and `members=()`.
- [ ] Runtime reaches `Running` before metadata, theme, and window.
- [ ] `aboutToQuit` and `main.py` `finally` both lead to one idempotent shutdown.
- [ ] No new container, DI framework, service locator, event bus, UCP, plugin system, or global.
- [ ] No Runtime member is added; no service is registered without a consumer.
- [ ] Runtime and Bootstrap remain Qt-free and never import `ApplicationContext`, `desktop/ui`, `eren`, or `integrations`.
- [ ] `desktop/ui` and `main.py` import no `eren` or `integrations` module.
- [ ] No second entry point or startup path is introduced.

### 1.3 Minimal UI

- [ ] `ThemeManager` validates `theme.name` and `theme.mode` and performs no I/O.
- [ ] `ThemeManager` accepts `KYRON Dark` and the legacy `Cyberpunk Neon` alias; rejects unsupported names and non-Dark modes.
- [ ] The single `WINDOW_BACKGROUND` value is the baseline `surface.background` design-token value `#000109`; no second design system is introduced (AA-1).
- [ ] `WindowManager` applies title, width, height, central `MainWindow`, background stylesheet, and `show()`.
- [ ] `WindowManager` does not apply `window.maximize`, create a splash, or add shell widgets.
- [ ] `MainWindow` is a minimal `QWidget` placeholder with no workspace, sidebar, chat, mission, notification, or tray surface.
- [ ] The placeholder is clearly identified as non-final UI in the package and review evidence.

### 1.4 Error handling and shutdown

- [ ] Startup failure records `stage="failed"` and the original error.
- [ ] The failure is logged with the failing stage.
- [ ] Shutdown runs once on failure.
- [ ] `ApplicationStartupError` chains the original exception.
- [ ] No `except Exception: pass`, no bare `except`, no error swallowing.
- [ ] No global `sys.excepthook` or Qt message handler is added.
- [ ] `ShutdownManager` remains the only owner of the shutdown sequence.
- [ ] `LogManager.shutdown()` remains last and exactly once.

### 1.5 Configuration

- [ ] `config/settings/settings.json` is not modified.
- [ ] The `Cyberpunk Neon` alias is handled without editing the file.
- [ ] `startup.show_splash` is validated but inert.
- [ ] `window.maximize` is validated but not applied.
- [ ] No configuration key is added, removed, or renamed.
- [ ] Metadata uses the existing `ConfigManager` merge behaviour; no settings reconciliation is invented.

### 1.6 Tests

- [ ] The existing 206 tests remain passing.
- [ ] The 14 deferred RT-001 tests are carried with import-path edits plus the two E-2 literal edits of the approved RT-001 edit inventory (rows 98 and 100).
- [ ] The new UI tests cover the official theme, legacy alias, invalid name, non-Dark mode, malformed theme, defaults, background value, window title/size, central widget, visibility, stylesheet, and minimal placeholder.
- [ ] Failure injection covers configuration failure and post-Runtime-start failure.
- [ ] The new startup-evidence tests cover `stage="running"`, `accepting_work`/health, `stage="failed"` with the failing stage logged, and a double `aboutToQuit` emission (`M1-T-015` to `M1-T-018`). `M1-T-018` asserts one shutdown **sequence** (cleanup and `LogManager.shutdown()` once each), not one `shutdown()` invocation.
- [ ] `M1-T-UI-013`, `M1-T-BND-002`, `M1-T-BND-003`, and `M1-T-BND-005` live in `tests/desktop/test_boot_foundation_boundaries.py`; `M1-T-BND-001` is the existing runtime boundary test (AA-6).
- [ ] `M1-T-BND-003` implements criteria `C-1` to `C-7` (`06_TEST_PLAN.md` §8.1).
- [ ] The `aboutToQuit` and `finally` shutdown paths are covered, with the idempotency test mapped as corroboration.
- [ ] No reused test is claimed to assert more than it does; both E-2 literal edits (rows 98 and 100) are declared.
- [ ] Boundary tests cover the empty EREN/integration/workspace/mission folders and the new imports.
- [ ] The provenance checker covers the new entries.
- [ ] The tests use offscreen Qt and `tmp_path`; no repository or user-profile writes.
- [ ] The manual Windows check is defined.

### 1.7 Provenance

- [ ] The five deferred RT-001 sources are recorded with the correct `7485b60` hashes.
- [ ] The five rewritten UI sources are recorded with the correct hashes and explicit exclusions.
- [ ] The full design-token system, full shell, workspaces, sidebar, mission panel, chat, notifications, tray, and splash are recorded as excluded.
- [ ] The manifest plan adds 10 entries, for 39 total. The new `test_startup_evidence.py` and `tests/desktop/test_boot_foundation_boundaries.py` have no source entry; like `test_window_manager.py`, they are original test code.
- [ ] The DV-1 literal update is included, with the explicit warning that **line 175 only** changes and **line 71** (`== 0`) is a temporary fixture that must not change.
- [ ] Both E-2 literal edits (inventory rows 98 and 100) are listed in the reuse import/edit inventory.
- [ ] Every supporting artifact in `03_FILE_STRUCTURE.md` §7 is strictly necessary and adds no functionality, public interface, dependency or behaviour (ODR §1B, §1C).
- [ ] No existing provenance entry is altered.
- [ ] The provenance record is created at implementation, not during specification preparation.

### 1.8 Documentation and authority

- [ ] The package documents are internally consistent and use the repository's package structure.
- [ ] No duplicate governance framework or new policy is created.
- [ ] No approval is claimed; G1 and G2 remain separate.
- [ ] Package Index R2 and the Functionality Register are described as in effect, with their approval records cited.
- [ ] The package-structure conflict (`OD-3`) and the gate-wording conflict (`OD-4`) are recorded, not resolved.
- [ ] A-4 R6, Freeze 1.4.0, ADR-011, and RT-001 are treated as controlling.
- [ ] The A-4/ADR-011 banner discrepancy is recorded as a documentation-status note, not used to bypass review.
- [ ] The Coding Standard finalization item is recorded for Owner decision before G2.
- [ ] The untracked Master Context and governance drafts are not cited as authority.

### 1.9 Result

| Decision | Selection |
|---|---|
| Approved | [ ] |
| Approved with minor fixes | [ ] |
| Needs rework | [ ] |
| Rejected | [ ] |

Findings:

```text
Critical:
Major:
Minor:
Suggestions:
```

Reviewer: ____________________  Date: __________

---

## 2. Package-preparation and specification-approval checklist

### 2.1 Package identity

- [ ] The proposed ID `RT-004` is labelled as a proposal only.
- [ ] The Package Index working-label basis is cited.
- [ ] The Owner names the final ID in the G1 preparation authorization.
- [ ] The ID is listed in the in-effect Package Index before G1 (A-4 R6 §4.5 readiness for G1); the `RT-004` / `UIK-<NNN>` / split question is decided (`OD-3`).
- [ ] The package name and scope are consistent across all documents.

### 2.2 Specification completeness

- [ ] Purpose, objectives, and scope are stated.
- [ ] Explicit inclusions and exclusions are stated.
- [ ] Dependencies are listed.
- [ ] Architecture references are listed.
- [ ] Files to create, modify, and protect are listed.
- [ ] Public interfaces are defined.
- [ ] Error handling is defined.
- [ ] Configuration keys are defined.
- [ ] Threading and boundary rules are defined.
- [ ] The 11-document set is designated the KPS-equivalent; the specification-approval record will carry its version and SHA-256.
- [ ] The gate sequence is stated as G1 preparation authorization -> AA specification review -> Owner specification approval (version + SHA-256) -> G2, not collapsed into one "G1 approval".

### 2.3 Requirements and traceability

- [ ] `FR-020` and `FR-021` are traced.
- [ ] `ST-1` to `ST-5` and `MP-1` to `MP-4` are traced.
- [ ] `SM-1` to `SM-7` and `LM-1` to `LM-5` are traced where applicable.
- [ ] `AC-1` to `AC-7` of RT-001 are traced.
- [ ] `FR-001`, `FR-004`, `FR-006`, `FR-013`, `FR-014`, `FR-015`, `FR-018`, `FR-023`, and `FR-024` are traced.
- [ ] Owner decisions (one package, minimal UI, EREN excluded, splash deferred) are reflected.
- [ ] No new requirement is invented.

### 2.4 Acceptance and tests

- [ ] `AC-1` to `AC-15` are testable.
- [ ] Every acceptance criterion maps to at least one test.
- [ ] The test plan covers success, failure, idempotency, boundaries, provenance, and the manual check.
- [ ] The existing baseline is recorded (206 passed; 0 validator; 0 provenance; 29 entries).
- [ ] The plan defines 36 test IDs (14 reused + 13 UI + 5 boundary/repository + 4 startup-evidence) and an expected pytest floor of at least 240 (34 new pytest functions; `M1-T-BND-001` existing, `M1-T-BND-004` a command); the exact count is left for G2.
- [ ] The expected post-implementation state is recorded, including 39 provenance entries.

### 2.5 Provenance

- [ ] The source baseline `7485b60` is recorded.
- [ ] The source hashes are recorded.
- [ ] The destinations and actions are recorded.
- [ ] The exclusions are recorded.
- [ ] The DV-1 maintenance update is included, citing DV-1 §4 item 4; line 175 only, line 71 unchanged.
- [ ] The provenance plan is separated from the provenance record.
- [ ] The provenance record names the exact `KYRON_UNIFIED` destination commit at implementation, not "the G1-approved commit".
- [ ] The record states that `7485b60` has no splash implementation and that no rule-12 entry is triggered by this package.

### 2.6 Risks and decisions

- [ ] Risks have mitigations.
- [ ] Dependencies are satisfied.
- [ ] Unresolved items are listed with the correct decision owner.
- [ ] No unresolved item is silently resolved.
- [ ] The coding-standard finalization item is recorded for G2 readiness.

### 2.7 Gate and repository state

- [ ] G1 preparation authorization is recorded and the package ID is named.
- [ ] The package-structure decision and the matching Package Index revision are recorded (`OD-3`).
- [ ] Architecture Authority specification review is requested and recorded.
- [ ] Project Owner specification approval is recorded with the version and SHA-256 of the KPS-equivalent set.
- [ ] G2 is not granted by G1 or by specification approval.
- [ ] No source file, test, manifest, or configuration file is changed by specification preparation.
- [ ] Nothing is staged, committed, or pushed.
- [ ] The pre-existing untracked Master Context and governance drafts are untouched.

### 2.8 Definition of Ready (for the later G2)

- [ ] Approved KPS-equivalent exists, with recorded version and SHA-256.
- [ ] Implementation explicitly authorized by the Project Owner (G2, separate).
- [ ] Dependencies are satisfied.
- [ ] Files to modify are identified.
- [ ] Acceptance criteria are defined.
- [ ] Architecture references are listed.
- [ ] Reviewer is assigned.
- [ ] OD-2 / Coding Standard finalization is resolved for this second V1 package; the Owner has chosen Option A or B and recorded it.
- [ ] `OD-1`, `OD-3`, and `OD-4` are resolved and recorded.

### 2.9 Stop rule

Stop and return findings if:

- any required document is missing or internally inconsistent;
- a source hash does not match;
- a contract conflicts with an approved authority;
- a file outside the approved set must change;
- the package ID or gate status is unclear;
- an approval is implied but not recorded.

---

## 3. Specification preparation evidence

Recorded on 2026-12-09; re-verified on 2026-12-10 for the 1.0.1 correction draft and again on 2026-12-10 for the 1.0.2 correction draft and the 1.0.3 ODR-alignment draft:

| Check | Result |
|---|---|
| Git HEAD | `5b1221bab81bc7dac1c6b821626825add25a3ebc` (`main`) - the current G1 baseline |
| Foundation implementation commit | `839095ae6968edb98b9924abf56b2712593d6e5c` - the RT-001 foundation implementation commit, distinct from the G1 baseline |
| Working tree | Only the pre-existing untracked `docs/KYRON_V1_MASTER_CONTEXT.md` and `docs/governance/drafts/`, plus the untracked `docs/packages/RT-004/`; no tracked change |
| Full suite | 206 passed |
| Architecture validator | 0 findings; `main.py` is not scanned |
| Provenance checker | 0 findings; 29 entries; 1,397 snapshot files verified |
| Reference baseline | `7485b607a0c315fc56c07dc70f9ff0b402d45af0` |
| Python / PyQt6 / pytest | 3.12.10 / 6.12.1 / 8.4.2 |
| Test plan | 36 test IDs; 34 new pytest functions; expected pytest floor 240; exact count at G2 |

Specification preparation adds only this document set under `docs/packages/RT-004/`. It changes no source, test, manifest, configuration, or governance record.

---

## 4. Review decision

| Reviewer | Decision | Date |
|---|---|---|
| Architecture Authority | Specification review pending | |
| Project Owner | G1 preparation authorization and specification approval pending; G2 separate | |
