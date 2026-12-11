# RT-004 (Proposed) - File Structure

**Status:** DRAFT - FOR ARCHITECTURE AUTHORITY SPECIFICATION REVIEW. Not approved. No implementation authorized.
**Version:** 1.0.3 (ODR-alignment draft)
**Date:** 2026-12-10 (revision of the 2026-12-10 1.0.2 draft)

---

## 1. Files to create (implementation)

| Path | Workstream | Reason |
|---|---|---|
| `main.py` | Entry point | RT-001 `FR-021`, `MP-1` to `MP-4` |
| `desktop/system/startup_manager.py` | Startup orchestration | RT-001 `FR-020`, `ST-1` to `ST-5`; owns `ApplicationStartupError` (C4) |
| `desktop/ui/theme_manager.py` | Minimal theme adapter | Load/validate the configured theme; Dark-only; legacy alias |
| `desktop/ui/window_manager.py` | Minimal window manager | Create, size, style, and show the main window |
| `desktop/ui/main_window.py` | Minimal placeholder | Central widget with no full-shell closure |
| `tests/desktop/system/startup_support.py` | Test support | Reused from the approved baseline, import paths updated |
| `tests/desktop/system/test_startup_manager.py` | Tests | Reused from the approved baseline, import paths updated |
| `tests/desktop/system/test_application_bootstrap.py` | Tests | Reused from the approved baseline, import paths updated |
| `tests/desktop/system/test_startup_evidence.py` | Tests | New focused evidence tests for startup stage, `accepting_work`/health, failure stage, and double `aboutToQuit` (`M1-T-015` to `M1-T-018`); no baseline source |
| `tests/desktop/test_boot_foundation_boundaries.py` | Tests | New boundary and repository guards: `M1-T-UI-013` (no-splash AST scan), `M1-T-BND-002` (empty excluded folders), `M1-T-BND-003` (AST criteria `C-1` to `C-7`, `06_TEST_PLAN.md` §8.1), `M1-T-BND-005` (shipped-settings guard); no baseline source. Location added in 1.0.2 (MAJ-2) and subject to AA review. `M1-T-BND-001` is the existing runtime boundary test and needs no new file |
| `tests/desktop/ui/__init__.py` | Test package marker | New UI test package |
| `tests/desktop/ui/test_theme_manager.py` | Tests | Rewritten for the minimal theme adapter |
| `tests/desktop/ui/test_window_manager.py` | Tests | New focused window tests |
| `tests/desktop/ui/test_main_window.py` | Tests | Rewritten for the minimal placeholder |
| `docs/provenance/RT-004.md` | Provenance record | Record every source, destination, action, and exclusion |

## 2. Files to modify (implementation)

| Path | Change | Reason |
|---|---|---|
| `docs/provenance/provenance_manifest.json` | Add the entries listed in `PROVENANCE_PLAN.md` | V1 Freeze 1.4.0 rule 11 |
| `tests/tools/test_provenance_check.py` | Update the DV-1 literal from `29` to the resulting entry count | DV-1 §4 maintenance rule; expected `39` under this plan |

No other tracked file is modified. In particular:

- `config/settings/settings.json` is not modified. The `Cyberpunk Neon` alias and `startup.show_splash=true` remain as shipped.
- `shared/configuration/config_manager.py` is not modified.
- `desktop/system/application_context.py`, `service_container.py`, `shutdown_manager.py`, `log_manager.py`, and all `desktop/system/runtime/**` files are not modified.
- `desktop/ui/__init__.py` is not modified; consumers import the submodules directly.
- `pyproject.toml` and the requirement files are not modified.

## 3. Reference sources

The approved source baseline is `7485b607a0c315fc56c07dc70f9ff0b402d45af0`. The original repository's current working tree is not a valid reference; it has diverged. Every source below is read from the baseline commit.

### 3.1 Reused with import-path edits

| Source path | Bytes | SHA-256 | Destination | Action |
|---|---:|---|---|---|
| `core/startup/startup_manager.py` | 4,868 | `7ff511b19f7b12507083e15da86626800ac7ad56547ceb608f85690b5153a4ea` | `desktop/system/startup_manager.py` | Reuse; import paths only |
| `main.py` | 1,188 | `74af544bf2eceb506d7b48b1fcf3e932ba3073bff2af2105e8b899982d153424` | `main.py` | Reuse; import paths only |
| `tests/startup_support.py` | 2,946 | `d35c618f08ee05d08e15b52ec8401ceefbd525a121bff9ad5e3be5e2eba78504` | `tests/desktop/system/startup_support.py` | Reuse; import paths only |
| `tests/test_startup_manager.py` | 8,131 | `a5f08e7e517f0cdb583d60f3bffe9e614d226834fa3d54d547d31ce8fa39a4e7` | `tests/desktop/system/test_startup_manager.py` | Reuse; import paths plus the two E-2 literal edits (inventory rows 98, 100) |
| `tests/test_application_bootstrap.py` | 5,257 | `1813a80d79ffa9b058cd889e36c695ac4a88b37315218e17441e90b0e2a9d2ec` | `tests/desktop/system/test_application_bootstrap.py` | Reuse; import paths only |

These five entries are the deferred RT-001 entries in `RT-001_RELOCATION_MAPPING_r2.tsv` rows 30-34. The 14 deferred RT-001 tests are carried in the two test files (9 + 5).

**Declared non-import edits — restated from the approved RT-001 edit inventory (1.0.3).** The approved annex `docs/packages/RT-001/G1_2026-12-06/RT-001_EDIT_INVENTORY_r2.tsv` (part of RT-001 specification v1.7.0, GR-1 §2; SHA-256 `518ec00b…`) lists 26 rows for this package (rows 83–108): 18 `E-1` import edits; 4 `E-1 (target set at RT-004 G1)` rows (85, 86, 103, 104), whose targets this specification fixes as `desktop.ui.theme_manager` and `desktop.ui.window_manager`; 2 `No change` rows (101, 107); and 2 `E-2 required` literal edits, both in `7485b60:tests/test_startup_manager.py`:

- row 98, line 162: `with caplog.at_level(logging.ERROR, logger="core.startup"):` → `with caplog.at_level(logging.ERROR, logger="desktop.system.startup_manager"):` (capture scope only; no assertion changes);
- row 100, line 250: `assert ApplicationStartupError.__module__ == "core.startup.startup_manager"` → `assert ApplicationStartupError.__module__ == "desktop.system.startup_manager"` (`M1-T-009`).

The RT-001 specification states that "RT-004's own specification restates and approves these." This specification restates them; no other source line changes. Both literal edits must be listed in the provenance record's import/edit inventory. *(Corrected in 1.0.3: versions 1.0.1 and 1.0.2 left line 162 unchanged and called it harmless, contrary to row 98 of the approved inventory.)* If the Architecture Authority defines `reuse` as byte-identical apart from imports, this file is reclassified `rewrite`; the total stays 39.

### 3.2 Rewritten for the minimal shell

| Source path | Bytes | SHA-256 | Destination | Action |
|---|---:|---|---|---|
| `core/managers/theme_manager.py` | 8,064 | `d924c55388a9aad849f67f918a781d40c08f045edd9d4d8765b17f119689fb6f` | `desktop/ui/theme_manager.py` | Rewrite; validation/alias only |
| `core/managers/window_manager.py` | 1,025 | `64c3c29f52f69ebd82762dcd75fc4652804c348dad9eff7a125e8ce07208f214` | `desktop/ui/window_manager.py` | Rewrite; minimal window creation |
| `ui/windows/main_window.py` | 3,051 | `a4c25e3ecbff180ff78f018b22901e47323e3c099c2edd2af16d28c5bca5aa5d` | `desktop/ui/main_window.py` | Rewrite; placeholder only |
| `tests/test_theme_manager.py` | 3,571 | `b1c7a91a7dbb498d29030e56fc80c4c38e2aece83a9864216643144390b93c46` | `tests/desktop/ui/test_theme_manager.py` | Rewrite; minimal theme tests |
| `tests/test_main_window.py` | 1,330 | `607db8ce312eee3a91f419481c3ad3101b941498a6527955fa796752fd8827a2` | `tests/desktop/ui/test_main_window.py` | Rewrite; placeholder tests |

The rewrites intentionally exclude the full design-token system and the full desktop shell. The excluded behaviours are listed in `PROVENANCE_PLAN.md` §4 and must be repeated in the provenance record's explanation.

### 3.3 Not used

- `core/constants/design_tokens.py`: the full design-token module is not carried. The minimal theme adapter uses only the baseline `surface.background` design-token value `#000109`, recorded in the theme-manager rewrite explanation.
- `ui/themes/*`, `ui/icons/*`, `ui/animations/*`, `ui/widgets/*`, `ui/containers/*`, `ui/windows/main_window.py`'s workspace/service closure: not carried.
- `core/managers/navigation_manager.py`, `workspace_manager.py`: not carried.
- `services/application/workspace_service.py`, `workspace/**`: not carried.
- `tests/ui/test_theme_render_check_qt.py`: not carried; it tests the full design system.

## 4. Protected files

These files must not be modified by this package:

```text
desktop/system/application_context.py
desktop/system/service_container.py
desktop/system/shutdown_manager.py
desktop/system/log_manager.py
desktop/system/runtime/**
shared/configuration/config_manager.py
config/settings/settings.json
pyproject.toml
requirements.txt
requirements-dev.txt
desktop/ui/__init__.py
eren/**
integrations/**
desktop/workspaces/**
desktop/mission_manager/**
shared/contracts/**
shared/storage/**
docs/governance/**
docs/architecture/**
docs/packages/RT-001/**
docs/KYRON_V1_MASTER_CONTEXT.md
```

The two permitted modifications outside the new files are the provenance manifest and the DV-1 literal in `tests/tools/test_provenance_check.py`. If any other file must change, implementation stops and returns the finding.

`docs/governance/**` is protected. If a later scope decision moves an excluded behaviour to V2, the required rule-12 Functionality Register update is a governance change: it needs explicit Owner approval and a documented carve-out from this protection. It is not authorized by this package.

## 5. Provenance count and DV-1

The existing manifest has 29 entries. This plan adds 10:

- 5 reuse entries (the deferred RT-001 files);
- 5 rewrite entries (the minimal theme, window, main-window, and their two test files).

Expected total: **39 entries**. The implementation updates `tests/tools/test_provenance_check.py` line 175 from `== 29` to `== 39` in the same change. DV-1 §4 item 4 is the maintenance rule that authorizes this update: any later package that changes the entry count updates the literal in the same change and lists the test under "Files to Modify". The DV-1 approval record's narrow "single change / not authorized any other change" wording refers to the 0 -> 29 change itself; the G1 record should expressly cite DV-1 §4 item 4 so the 29 -> 39 update cannot be read as an unauthorized change.

**Literal-update trap.** Only line 175 (`assert stats["entries"] == 29`) changes. Line 71 (`assert findings == [] and stats["entries"] == 0`) belongs to a temporary-fixture test and must remain `0`; a global replace of `29` would break it.

If the Architecture Authority approves a different classification (for example, treating the UI files or the non-import-edited test as new/rewritten), the plan, the manifest, and the literal are updated together before implementation; the count must not be left stale. The count stays 39 under every classification discussed here.

## 6. Repository state at specification preparation

The specification set is added under `docs/packages/RT-004/`. No source file, configuration file, test, manifest, or governance record is created or modified by specification preparation. The working tree shows this new untracked package folder alongside the pre-existing untracked `docs/KYRON_V1_MASTER_CONTEXT.md` and `docs/governance/drafts/`. Nothing is staged, committed, or pushed.

The gates remain separate (A-4 R6 §4.5): G1 authorizes preparation and names the package ID; the Architecture Authority reviews the specification; the Project Owner approves it with a recorded version and SHA-256; G2 separately authorizes implementation. Preparing or reviewing this set does not grant any of them.

## 7. Supporting collateral inventory (AA-G; ODR §1B, §1C)

The Owner-confirmed scope (ODR MB-1) is: FR-020 and FR-021; `startup_manager.py`; `main.py`; their 14 deferred tests; a minimal `ThemeManager`, `WindowManager` and `MainWindow`. Every other file this package creates or modifies is listed below as collateral. Each is included only because it is strictly necessary to implement or validate those items, and each must introduce no new functionality, public interface, dependency or behaviour and no capability outside that scope. The list is subject to Architecture Authority specification review and Owner specification approval.

| # | Artifact | Kind | Serves (confirmed item) | Why strictly necessary | Adds functionality / interface / dependency / behaviour? |
|---|---|---|---|---|---|
| C-1 | `tests/desktop/system/startup_support.py` | Reused test helper (`7485b60`) | The 14 deferred tests | Both reused test files import it; without it they cannot run | No: test-only stand-ins (`FakeSignal`, `FakeApp`, `RecordingTheme`, `RecordingWindows`, `write_settings`, `make_context`); not imported by production code |
| C-2 | `tests/desktop/system/test_startup_evidence.py` | New tests `M1-T-015`–`M1-T-018` | FR-020 (`ST-2`, `ST-3`, `ST-4`) | Acceptance evidence for `AC-3`, `AC-4`, `AC-6`, `AC-7`, which the reused tests do not assert (`06_TEST_PLAN.md` §3.1) | No |
| C-3 | `tests/desktop/ui/__init__.py` | Empty test-package marker | UI tests | Matches the existing `tests/desktop/**/__init__.py` markers (RT-001 D-9) | No |
| C-4 | `tests/desktop/ui/test_theme_manager.py`, `test_window_manager.py`, `test_main_window.py` | Unit tests `M1-T-UI-001`–`M1-T-UI-012` | Minimal `ThemeManager`, `WindowManager`, `MainWindow` | Definition of Done §4: unit tests are required | No |
| C-5 | `tests/desktop/test_boot_foundation_boundaries.py` | Guard tests `M1-T-UI-013`, `M1-T-BND-002`, `M1-T-BND-003`, `M1-T-BND-005` | MB-2 (EREN AI excluded), MB-3 (no splash), MB-1 (no expansion); shipped settings unchanged | Automated enforcement of the confirmed exclusions; necessity is an AA confirmation item (`08_RISKS.md` AA-6) | No: reads sources with `ast`/`json` only |
| C-6 | `docs/provenance/<ID>.md` (planned `RT-004.md`; path follows OD-A) | Provenance record | Every reused or rewritten file | A-4 R6 §4.8 rule 11 | No (documentation) |
| C-7 | `docs/provenance/provenance_manifest.json` (+10 entries) | Manifest | Same | Rule 11; checked by `tools/provenance_check.py` | No (data) |
| C-8 | `tests/tools/test_provenance_check.py` line 175 (`== 29` → `== 39`) | DV-1 literal | Manifest count | DV-1 maintenance rule (ED-018) | No |

**Not collateral (they are the confirmed items):** `main.py`, `desktop/system/startup_manager.py`, `desktop/ui/theme_manager.py`, `desktop/ui/window_manager.py`, `desktop/ui/main_window.py`, and the two reused test files `tests/desktop/system/test_startup_manager.py` and `tests/desktop/system/test_application_bootstrap.py` (the 14 deferred tests). `M1-T-BND-001` is an existing test and adds no file. No dependency declaration changes (`M1-E-004`).
