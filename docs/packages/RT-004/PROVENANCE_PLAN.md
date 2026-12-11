# RT-004 (Proposed) - Provenance Plan

**Status:** DRAFT - FOR ARCHITECTURE AUTHORITY SPECIFICATION REVIEW. Not approved. No implementation authorized.
**Version:** 1.0.3 (ODR-alignment draft)
**Date:** 2026-12-10 (revision of the 2026-12-10 1.0.2 draft)

This is a plan, not a provenance record. The record `docs/provenance/RT-004.md` and the manifest entries are created only at implementation. Adding manifest entries now would fail the checker's P-4 rule because the destinations do not exist.

---

## 1. Record header (to be used at implementation)

| Field | Planned value |
|---|---|
| Package | `RT-004` (proposed; G1/G2 references recorded when assigned) |
| Repository identity | `KYRON`; the checker resolves commits through `docs/provenance/sources.json` `commit_repositories.KYRON.git_worktree` = `C:/Users/Admin/Documents/Desktop  KYRON/KYRON-main-integration-20261204` (read-only). The same commit and blob hashes were independently verified in the adjacent read-only worktree `C:\Users\Admin\Documents\Desktop  KYRON\KYRON`. |
| Original commit | `7485b607a0c315fc56c07dc70f9ff0b402d45af0` (code) |
| Implementing agent | Assigned at G2 |
| Baseline destination | The exact `KYRON_UNIFIED` commit on which implementation starts, recorded by full SHA at G2. Do not write "the G1-approved commit": the G1 baseline (`5b1221b`) and the implementation baseline may differ, and the record must name the commit actually used. |
| Record path | `docs/provenance/RT-004.md` |

The original repository's current working tree is not used. Its `startup_manager.py` and `main.py` differ from the approved baseline. Only the `7485b60` blobs are sources.

The checker resolves blobs through `docs/provenance/sources.json`. If the external read-only worktree is unavailable at G2, use `tools/provenance_check.py --sources <path>` with the approved source and record the substitution in the evidence. The hash verification, not the worktree location, is the provenance guarantee.

## 2. Planned manifest entries

All entries use `record: "docs/provenance/RT-004.md"`, `repository: "KYRON"`, `source_kind: "commit"`, and `commit: "7485b607a0c315fc56c07dc70f9ff0b402d45af0"`.

### 2.1 Reuse entries (5)

| # | Source path | Bytes | Source SHA-256 | Destination | Action |
|---|---|---:|---|---|---|
| 1 | `core/startup/startup_manager.py` | 4,868 | `7ff511b19f7b12507083e15da86626800ac7ad56547ceb608f85690b5153a4ea` | `desktop/system/startup_manager.py` | `reuse` |
| 2 | `main.py` | 1,188 | `74af544bf2eceb506d7b48b1fcf3e932ba3073bff2af2105e8b899982d153424` | `main.py` | `reuse` |
| 3 | `tests/startup_support.py` | 2,946 | `d35c618f08ee05d08e15b52ec8401ceefbd525a121bff9ad5e3be5e2eba78504` | `tests/desktop/system/startup_support.py` | `reuse` |
| 4 | `tests/test_startup_manager.py` | 8,131 | `a5f08e7e517f0cdb583d60f3bffe9e614d226834fa3d54d547d31ce8fa39a4e7` | `tests/desktop/system/test_startup_manager.py` | `reuse` |
| 5 | `tests/test_application_bootstrap.py` | 5,257 | `1813a80d79ffa9b058cd889e36c695ac4a88b37315218e17441e90b0e2a9d2ec` | `tests/desktop/system/test_application_bootstrap.py` | `reuse` |

These are the deferred entries already identified in `RT-001_RELOCATION_MAPPING_r2.tsv` rows 30-34, with their line edits in `RT-001_EDIT_INVENTORY_r2.tsv` rows 83-108 (approved annexes). The reuse covers the import-path edits plus the two `E-2 required` literal edits in `test_startup_manager.py`: line 162, `caplog` logger `"core.startup"` → `"desktop.system.startup_manager"` (row 98), and line 250, `"core.startup.startup_manager"` → `"desktop.system.startup_manager"` (row 100). The edit inventory must list every changed import line and both literal edits. No other source line changes.

AA-2 is asked to confirm that this stays `reuse`. If `reuse` is defined as byte-identical apart from imports, reclassify the entry for source `7485b60:tests/test_startup_manager.py` (destination `tests/desktop/system/test_startup_manager.py`) as `rewrite`; the total remains 39. The record must not describe the file as byte-identical.

### 2.2 Rewrite entries (5)

| # | Source path | Bytes | Source SHA-256 | Destination | Action |
|---|---|---:|---|---|---|
| 6 | `core/managers/theme_manager.py` | 8,064 | `d924c55388a9aad849f67f918a781d40c08f045edd9d4d8765b17f119689fb6f` | `desktop/ui/theme_manager.py` | `rewrite` |
| 7 | `core/managers/window_manager.py` | 1,025 | `64c3c29f52f69ebd82762dcd75fc4652804c348dad9eff7a125e8ce07208f214` | `desktop/ui/window_manager.py` | `rewrite` |
| 8 | `ui/windows/main_window.py` | 3,051 | `a4c25e3ecbff180ff78f018b22901e47323e3c099c2edd2af16d28c5bca5aa5d` | `desktop/ui/main_window.py` | `rewrite` |
| 9 | `tests/test_theme_manager.py` | 3,571 | `b1c7a91a7dbb498d29030e56fc80c4c38e2aece83a9864216643144390b93c46` | `tests/desktop/ui/test_theme_manager.py` | `rewrite` |
| 10 | `tests/test_main_window.py` | 1,330 | `607db8ce312eee3a91f419481c3ad3101b941498a6527955fa796752fd8827a2` | `tests/desktop/ui/test_main_window.py` | `rewrite` |

Each rewrite must explain exactly what was retained and what was not. The minimum explanations are in §4.

## 3. Manifest and checker effect

| Item | Before | After |
|---|---:|---:|
| Manifest entries | 29 | 39 (expected) |
| DV-1 literal in `tests/tools/test_provenance_check.py` | `== 29` | `== 39` |
| Record files | `docs/provenance/RT-001.md` | plus `docs/provenance/RT-004.md` |
| Existing entries changed | - | 0 |

The DV-1 §4 **item 4** maintenance rule requires the literal update in the same change that adds the entries. If the Architecture Authority approves a different action classification, the manifest and the literal are recalculated together. The literal must never be left stale.

**Only line 175 changes.** `tests/tools/test_provenance_check.py` line 175 is `assert stats["entries"] == 29`. Line 71 is a temporary-fixture assertion and must remain `0`. A global replace would break the fixture test. The G1 record should cite DV-1 §4 item 4 expressly, because the DV-1 approval record's narrow "single change" wording refers to the original 0 -> 29 update.

`tools/provenance_check.py --verify-snapshots` must report zero findings after implementation. P-4 requires every destination and the record file to exist, so the manifest change is made only when the files exist.

## 4. Exclusions to record in the explanations

The provenance record must state that the following are intentionally not carried over. This is the "every behaviour intentionally not carried over" requirement in `PROVENANCE_TEMPLATE.md`.

### 4.1 Theme manager rewrite

Retained:

- theme-name and mode validation;
- the official name `KYRON Dark`;
- the `Cyberpunk Neon` legacy alias;
- the Dark-only rule;
- the legacy `get("window")["background"]` shape.

Not carried:

- the `core.constants.design_tokens` import and the full `ColorTokens`, `TypographyTokens`, `SpacingTokens`, `RadiusTokens`, `LayoutTokens`, and `ComponentSizeTokens` groups;
- the full stylesheet, font-stack, geometry, icon, and animation systems;
- any token not needed by the minimal window.

The single `WINDOW_BACKGROUND = "#000109"` value is the **baseline** `surface.background` design-token value. It is a temporary Module 1 adapter value, not a second design system. AA-1 confirms the wording and use.

### 4.2 Window manager rewrite

Retained:

- the `QMainWindow` wrapper;
- title, width, and height from configuration;
- the `MainWindow` central widget;
- the theme background stylesheet;
- `show()`.

Not carried:

- `window.maximize` handling (not present in the baseline; remains deferred);
- any sidebar, workspace host, mission panel, chat, notification, tray, menu bar, or status bar;
- any full-shell construction.

### 4.3 Main window rewrite

Retained:

- the file's responsibility as the main-window central widget.

Not carried:

- `WorkspaceNames`, `NavigationManager`, `WorkspaceManager`, `WorkspaceService`;
- `WorkspaceHost`, `HeaderWidget`, `KyronMissionPanel`, `KyronSidebar`, `KyronStatusBar`, `KyronUnifiedInput`;
- the six workspace classes;
- the navigation/workspace initialization and home-switch behaviour.

The destination is a placeholder only. The full shell is deferred to the desktop-shell package.

### 4.4 UI tests rewrite

Retained:

- the test intent for theme selection and main-window construction.

Not carried:

- assertions on the full design-token values;
- assertions on workspaces, the sidebar, navigation, and the home workspace;
- any dependency on the full UI closure.

### 4.5 Functionality Register and splash

`7485b60` contains no splash implementation. `git grep -i splash 7485b60` finds the token only in `config/settings/settings.json` and `core/managers/config_manager.py` (validation). The splash is therefore a deferred, unimplemented setting, not a removed behaviour.

The full shell, workspaces, sidebar, chat, mission UI, notifications, tray, and design system are later **V1** packages, not V1 removals. A-4 R6 rule 12 therefore does not require an entry in `docs/governance/FUNCTIONALITY_REGISTER.md` (in effect since the Phase 0 step 0.4 approval record) for this package. If the Owner later moves any of these to **V2**, the deciding package/record must add a register entry with Owner approval, and `docs/governance/**` protection needs an explicit carve-out.

## 5. Tests to record

The record must list the destination tests and their status:

- `tests/desktop/system/test_startup_manager.py` (9 tests, reused);
- `tests/desktop/system/test_application_bootstrap.py` (5 tests, reused);
- `tests/desktop/system/startup_support.py` (helper);
- `tests/desktop/system/test_startup_evidence.py` (4 new evidence tests; no source entry);
- `tests/desktop/ui/test_theme_manager.py` (rewritten);
- `tests/desktop/ui/test_window_manager.py` (new);
- `tests/desktop/ui/test_main_window.py` (rewritten);
- `tests/desktop/test_boot_foundation_boundaries.py` (4 new tests: `M1-T-UI-013`, `M1-T-BND-002`, `M1-T-BND-003`, `M1-T-BND-005`; no source entry);
- the existing `tests/desktop/system/runtime/test_runtime_boundaries.py::test_runtime_imports_only_the_standard_library_and_itself` (`M1-T-BND-001`, unchanged) and the provenance command (`M1-T-BND-004`).

## 6. Stop conditions

Stop and return a finding if:

- a source blob hash does not match this plan;
- a destination cannot be created without a file outside the approved set;
- the record cannot explain an exclusion;
- the manifest count and the DV-1 literal cannot be reconciled;
- the provenance checker reports a finding that requires changing a protected file.
