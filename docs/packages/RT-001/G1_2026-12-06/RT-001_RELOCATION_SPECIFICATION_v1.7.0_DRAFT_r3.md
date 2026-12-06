# KYRON_UNIFIED
## Package Specification (KPS template 1.1.0) — RT-001 Relocation

**Draft revision r3 (2026-12-06):** addresses only the Architecture Authority's r2 findings AA-R2-01 (sequence of the governance records) and AA-R2-02 (GR-1's authority over Blueprint R2.2). r2 (`…_DRAFT_r2.md`, SHA-256 `0fd5ab14e5034415abd20688af857f9b164f29037be01101c38f44ebf63213cc`) is kept unchanged. The changes are listed in `RT-001_G1_CORRECTION_REPORT_r3_2026-12-06.md`. Everything else is as in r2.

**Status: DRAFT r3 for Architecture Authority review, then Project Owner G1 approval. Not approved. Implementation is not authorized (G2 not issued).**

**Draft revision r2 (2026-12-06):** applies the Architecture Authority's preliminary-review corrections 1–5. r1 (`RT-001_RELOCATION_SPECIFICATION_v1.7.0_DRAFT.md`, SHA-256 `7e191e6548e00a0470210eb3247f034e63011b4b766f42d30478b242e5314505`) is kept unchanged. Every change is listed in `RT-001_G1_CORRECTION_REPORT_r2_2026-12-06.md`. The target package version stays **1.7.0**; "r2" numbers the draft, not the package version.

---

# Document Information

| Field | Value |
|------|------|
| Package ID | RT-001 (carried over; ID and records kept, A-4 §4.2 Package System) |
| Package Name | **Runtime Foundation** (name unchanged from KPS v1.6.2 `00_OVERVIEW.md`; original folder `RT-001_Runtime_Bootstrap`). Scope of this version: relocation to `KYRON_UNIFIED`, without StartupManager and `main.py` (D-2). See §Package naming. r1 wrongly gave the name as "Runtime Bootstrap" |
| Version | 1.7.0 (DRAFT) — v1.6.2 plus the relocation defined here; see §Version rule |
| Status | Draft |
| Milestone | Phase 1 — Platform core (Blueprint R2.2 §7.2) |
| Priority | First package of Phase 1 |
| Complexity | LOW for the relocation itself; the dependency finding (§Decisions D-2) raises the planning complexity |
| Estimated Sessions | 1 implementation session after G2 |
| Owner | Project Owner |
| Architecture Review | ChatGPT (Architecture Authority) |
| Approval | Project Owner, after Architecture Authority review |
| Primary Implementation | Claude (A-6, ED-015) |
| Source | KYRON `rt001/implementation` at `7485b607a0c315fc56c07dc70f9ff0b402d45af0` (code and tests); KPS v1.6.2 records at `f875bed` (historical copies in `docs/packages/RT-001/`) |
| G1 basis | Project Owner instruction "KYRON_UNIFIED — Phase 1 RT-001: Two-Stage Authorization Workflow", 2026-12-06 (`RT-001_G1_AUTHORIZATION_RECORD_2026-12-06.md`) |

## Version rule

- The 21 historical RT-001 records (KPS v1.6.2 and its decision, review and gate records) stay byte-identical; all 21 are listed in `docs/governance/adoption/GOVERNANCE_BASELINE_MANIFEST.sha256`. They are not edited. The basis is the baseline manifest and the recorded practice for approved files (step 0.4 approval record §3: "The files are **not edited**: the approval binds to the hashes above"). Constitution §7.5 itself covers ADR text only (r3 correction of the r1/r2 citation).
- **KPS v1.7.0 = KPS v1.6.2, read with the path substitutions in this document's mapping table (§Files), plus the scope split in decision D-2 if it is approved.**
- Blueprint §4A.2 describes v1.7.0 as "paths only, no specification change". That holds for the code if D-2 is approved as recommended. The scope split is **not** a path change: it moves FR-020 and FR-021 (StartupManager, `main.py`) to a separate package. This is surfaced as decision D-2 and is not resolved here. The governance records the split requires are listed in §Governance effect of the deferral.

---

# Purpose

RT-001 is KYRON's application lifecycle: Runtime, lifecycle state machine, health, injection-only bootstrap, ApplicationContext (composition root), ServiceContainer, ShutdownManager, LogManager, StartupManager and the `main.py` entry point. It was implemented and tested in the original KYRON repository (`7485b60`; DoD §9 reviews still pending, Blueprint §4A.3).

ADR-011 R2.4 places it in `desktop/system/` of `KYRON_UNIFIED`. This package relocates it by **reuse** (Blueprint §4A.2; A-8): the same code at new paths, with only import paths and module-path references changed, and its tests carried over to prove that behaviour is unchanged. Every later package composes through RT-001's ApplicationContext (ADR-011 D5), so it comes first.

# Objectives

- Place the RT-001 code at the ADR-011 D3 locations, with byte-level traceability to `7485b60`.
- Prove behaviour preservation: every carried test passes, and a mechanical diff shows no change other than the enumerated edit classes (§Edit classes).
- Record provenance for every file (Blueprint §0.2; Engineering Rule 11).
- Keep the ADR-011 D4 boundaries, as checked by the validator (V-2, V-5) and by RT-001's own boundary tests.

---

# Scope

**If D-2 is approved as recommended (R-A), this package SHALL implement:**

- 12 RT-001 source files relocated to `desktop/system/` (mapping rows 1–12).
- `ConfigManager` relocated unchanged to `shared/configuration/config_manager.py` as a **dependency** of RT-001 (D-3), with its own 5 tests.
- `config/settings/settings.json` carried unchanged (D-7).
- Test helpers `tests/qt_app.py` and `tests/__init__.py` (D-8, D-9).
- 179 RT-001 tests and 5 ConfigManager tests, at the paths in the mapping table.
- New empty package markers `tests/desktop/__init__.py`, `tests/desktop/system/__init__.py`, `tests/shared/__init__.py`, `tests/shared/configuration/__init__.py` (D-5, D-9).
- The provenance record `docs/provenance/RT-001.md`, entries in `docs/provenance/provenance_manifest.json`, and the relocation record (§Deliverables).

**This package SHALL NOT implement:**

- Any behaviour change, refactoring, renaming of classes or functions, reformatting, or docstring change.
- `core/startup/startup_manager.py`, `main.py` and their 14 tests: deferred to the proposed package RT-004 (D-2), because they need `ThemeManager`, `WindowManager` and `MainWindow` from `desktop/ui`.
- The `shared/configuration` combine work (EREN settings, secrets from the environment): a separate Phase 1 package (SY area, A-4 §4.2).
- Any EREN code, UI code, or Runtime member (NA-5).
- Any change to the historical RT-001 records, the governance baseline, `tools/` or `tests/tools/`.

Anything outside this scope must be rejected.

---

# Dependencies

## Required Packages

- None among the reconstruction packages. Phase 0 skeleton and tooling, commit `cf657e7`.
- Inside this package: `ConfigManager` (D-3). The RT-001 code at `7485b60` imports it from `core.managers.config_manager`. `application_context.py` constructs a default instance, and four test files use it.

## Dependent Packages

- The deferred startup and entry-point package (working ID **RT-004**), if D-2 is approved (R-A). Under Package Index §3 ("New IDs are assigned when each package receives G1"), the ID is assigned formally at that package's own G1. Until then, "RT-004" in this package is a working label.
- The `shared/configuration` package (SY area). It extends the relocated ConfigManager, and RT-001's tests are its regression guard.
- Every later package that composes through ApplicationContext (ADR-011 D5, D15 item 8, D16).

## Dependency finding (verified 2026-12-06, git blobs at `7485b60`, AST import closure)

| Root | Modules in the transitive import closure | Contents |
|---|---|---|
| The 14 RT-001 files named in Blueprint §4A.2 (including `main.py`) | **93** | RT-001 (14) and empty markers; `config_manager`; `theme_manager`, `design_tokens`, `workspace_names`; `window_manager` → `ui/windows/main_window.py` → all UI widgets and containers, `workspace/*`, `navigation_manager`, `workspace_manager`, and through them `services/application/*` (AI, Ollama provider, missions, notifications, search, workspace), `services/execution/*`, `services/file_intelligence/*`, `storage/database/*` |
| `window_manager` alone | 74 | as above |
| RT-001 **without** `startup_manager.py` and `main.py` | **16** | 12 RT-001 files, `config_manager`, 3 empty markers — self-contained |
| `test_startup_manager.py` and `test_application_bootstrap.py` | 98 | the full closure plus test helpers |

The cause is in `core/startup/startup_manager.py` lines 23–25: module-level imports of `ConfigManager`, `ThemeManager` and `WindowManager`, with default construction at lines 54–57. `main.py` imports `StartupManager`. **Blueprint §4A.2 assumes the 14 files can be relocated alone; this is not the case.** See D-2.

---

# Architecture References

- ADR-011 R2.4: D3 (layout: `desktop/system/` holds the RT-001 lifecycle), D4 (boundaries), D5 (composition by ApplicationContext; EREN is not a Runtime member, NA-5), D9 (runtime data in `%LOCALAPPDATA%\KYRON\…`), D15 (threading; RT-001's startup and shutdown run on the Qt main thread), D16 (logging; LogManager configures handlers centrally); "RT-001 drift" risk row.
- ADR-009 with Addenda A and B; RT-001 KPS v1.6.2 (`docs/packages/RT-001/00`–`11`); C4 locations (`03_FILE_STRUCTURE.md`; Gate 4 ER-RT001-G4-001).
- V1 Freeze 1.4.0 (= 1.3.0 + A-4 R6): §3 area 1 "RT-001 application lifecycle, relocated unchanged (`desktop/system/`)"; §4.2 Package System; §4.5 G1/G2; §4.7 merge policy; Engineering Rules 11–13.
- Blueprint R2.2: §0.2 traceability, §4A.2 relocation, §4A.3 pending reviews, §5 quality requirements, §7.2 Phase 1.
- Decision Log 1.5.0: ED-013 to ED-016 (C-8: "Preserve applicable technical review criteria. Do not transfer the legacy Gate 4 as a new authorization gate.").

---

# Files

The full mapping, with the SHA-256 and byte size of every source blob, is in **`RT-001_RELOCATION_MAPPING_r2.tsv`** (34 rows).
- Every source hash is the SHA-256 of `git show 7485b60:<path>`.
- r2 adds three columns: row number, phase, and collected tests per test file. The r2 generator recomputed every hash from the blobs and asserted that it equals the r1 value: all 34 match. The r1 TSV is kept unchanged.

## Files to Create (by reuse — content from `7485b60`, edits limited to §Edit classes)

| # | Source (`7485b60`) | Destination | SHA-256 (source, first 16) | Note |
|---|---|---|---|---|
| 1 | `core/runtime/__init__.py` | `desktop/system/runtime/__init__.py` | `86666cc31b5a0661` | |
| 2 | `core/runtime/bootstrap.py` | `desktop/system/runtime/bootstrap.py` | `077a46629d6e2fd0` | |
| 3 | `core/runtime/exceptions/__init__.py` | `desktop/system/runtime/exceptions/__init__.py` | `6cb5a4cc0b840539` | |
| 4 | `core/runtime/health.py` | `desktop/system/runtime/health.py` | `f244df0d0eaec1e9` | |
| 5 | `core/runtime/interfaces/__init__.py` | `desktop/system/runtime/interfaces/__init__.py` | `375c72a54bb167b3` | |
| 6 | `core/runtime/lifecycle.py` | `desktop/system/runtime/lifecycle.py` | `716fdbb0db857915` | |
| 7 | `core/runtime/models/__init__.py` | `desktop/system/runtime/models/__init__.py` | `2bd1cca4f6eb87a4` | |
| 8 | `core/runtime/runtime.py` | `desktop/system/runtime/runtime.py` | `1330f172254d4e5e` | |
| 9 | `core/application_context.py` | `desktop/system/application_context.py` | `7479ec0251c42a72` | fault adapter (C4) |
| 10 | `core/service_container.py` | `desktop/system/service_container.py` | `3cde7e2a932febd0` | `ServiceNotFoundError`, `DuplicateServiceError` (C4) |
| 11 | `core/shutdown/shutdown_manager.py` | `desktop/system/shutdown_manager.py` | `cde7a0b703cd7123` | `ShutdownInProgressError` (C4) |
| 12 | `core/managers/log_manager.py` | `desktop/system/log_manager.py` | `d24138eeb19c37bc` | |
| 13 | `core/managers/config_manager.py` | `shared/configuration/config_manager.py` | `38a357d17a5d5af1` | dependency (D-3) |
| 14 | `config/settings/settings.json` | `config/settings/settings.json` | `4c5785b730c7c2d4` | D-7 |
| 15–29 | tests and helpers (rows 15–29 of the TSV) | `tests/…` | see TSV | D-5, D-8, D-9 |

New files that are not reuse: the 4 empty test package markers (§Scope), `docs/provenance/RT-001.md`, and the relocation record.

**Deferred to proposed RT-004 (D-2):** `core/startup/startup_manager.py` → `desktop/system/startup_manager.py` (`ApplicationStartupError`, C4); `main.py` → `main.py`; `tests/startup_support.py`, `tests/test_startup_manager.py`, `tests/test_application_bootstrap.py` → `tests/desktop/system/`. These are rows 30–34 of the TSV, given now so that the mapping is complete.

**C4 error locations (Blueprint §4A.2):** they move with their modules, as rows 9–11 and RT-004 show. No error class is moved between modules.

## Files to Modify

- `docs/provenance/provenance_manifest.json`: one entry per reused file (format: `docs/provenance/MANIFEST_FORMAT.md`). `provenance_check.py` P-1 to P-6 must pass.

## Files Protected

- Every file committed in `cf657e7`: the governance baseline (46 files, manifest-verified), the 21 historical RT-001 records, `tools/*`, `tests/tools/*`, `pyproject.toml`, the requirements files, and every existing `__init__.py`.
- The original KYRON and ErenAI repositories, the snapshots and manifests, the backup and the bundle. They are read only.

## Destination naming (D-4) and test layout (D-5)

- Recommended **N-2:** keep the source basenames in a flat `desktop/system/` (`application_context.py`, `service_container.py`, `shutdown_manager.py`, `log_manager.py`; later `startup_manager.py`). The Blueprint §2.1 tree shows `startup.py`, `shutdown.py`, `logging.py` (marked [P]); §4A.2 says only "→ `desktop/system/*`". N-2 avoids a module named `logging` (it shadows the standard library when a script in that folder is run directly) and keeps file and class names aligned.
- Recommended **T-1:** tests mirror the package layout (Blueprint §2.1 "tests/ mirrors the package layout"): `tests/desktop/system/…`, `tests/shared/configuration/…`.

---

# Public API

Unchanged from KPS v1.6.2 (`04_INTERFACES.md`, `11_COMPOSITION_CONTRACTS.md`). Only the module paths change:

| v1.6.2 module | v1.7.0 module |
|---|---|
| `core.runtime[.bootstrap/.exceptions/.health/.interfaces/.lifecycle/.models/.runtime]` | `desktop.system.runtime[…]` |
| `core.application_context` | `desktop.system.application_context` |
| `core.service_container` | `desktop.system.service_container` |
| `core.shutdown.shutdown_manager` | `desktop.system.shutdown_manager` |
| `core.managers.log_manager` | `desktop.system.log_manager` |
| `core.managers.config_manager` (dependency) | `shared.configuration.config_manager` |
| `core.startup.startup_manager`, `main` | `desktop.system.startup_manager`, `main` (RT-004) |

**Observable consequences (intended, disclosed):**

- Exception `__module__` values change (for example `desktop.system.shutdown_manager.ShutdownInProgressError`).
- Logger names change, because modules log through `logging.getLogger(__name__)` (for example `desktop.system.runtime.runtime`). The LogManager format writes these names into the log file.
- The log location (`%LOCALAPPDATA%\KYRON\logs`), file name, rotation and levels are unchanged.

---

# Functional Requirements

FR-001 to FR-024 of KPS v1.6.2 (`01_REQUIREMENTS.md`) apply **unchanged**, except that FR-020 (StartupManager) and FR-021 (`main.py` integration) move to RT-004 if D-2 is approved (R-A). No requirement is added or removed.

Relocation requirements:

- **RL-1:** every destination file equals its source blob, apart from the edits allowed in §Edit classes.
- **RL-2:** every destination file has a provenance entry carrying the source commit, the path and the SHA-256 from the mapping table.
- **RL-3:** the relocated code imports nothing from a `core.*` module. Nothing in `KYRON_UNIFIED` defines a `core` package.

# Non-Functional Requirements

Unchanged from v1.6.2. Environment: Python 3.12.10, PyQt6 6.12.1, pytest 8.4.2 (the Phase 0 `.venv`); no new dependency.

# Architecture Constraints

- **ADR-011 D4:** `desktop/system/*` may import `shared.configuration` (allowed) and PyQt6. `desktop/system/runtime/*` imports only the standard library and itself, with no Qt and no ApplicationContext; this is RT-001's own boundary test, and it must keep passing. `shared/configuration/config_manager.py` imports only the standard library (validator V-5; verified at the source: `copy`, `json`, `logging`, `pathlib`, `tempfile`, `typing`).
- **ADR-011 D16:** LogManager stays the only component that configures handlers; ConfigManager adds no handler (verified).
- **ADR-011 D15:** unchanged; RT-001's startup and shutdown run on the Qt main thread.
- **Path depth:** `ConfigManager` resolves its default settings file as `Path(__file__).resolve().parents[2] / "config" / "settings" / "settings.json"`. At `shared/configuration/` the depth is the same as at `core/managers/`, so the default path still resolves to `<repository>/config/settings/settings.json` with **no edit** (D-7 supplies that file).
- **Validator** (`tools/architecture_validator.py`): 0 findings, including the secret scan. A keyword scan of the relocated files, `settings.json` and `test_config_manager.py` found no password, secret, token, API key or credential term.

# Error Handling

Unchanged (v1.6.2 FR-023, FR-024, E-1 to E-3). The C4 locations follow their modules (§Files).

---

# Edit classes (the only permitted differences from the source blobs)

| Class | Definition | Count (RT-001 / RT-004) |
|---|---|---|
| **E-1** Import path | An `import` or `from … import` statement whose module path names a relocated module (`core.…` → new path; `tests.runtime.…` → `tests.desktop.system.runtime.…`). Imported names, aliases and statement order stay unchanged | RT-001: **62** · RT-004: 18, plus 4 whose target is fixed at RT-004's G1 |
| **E-2** Module-path literal | A string or path literal that **names a relocated module or package** and must match the new location for the test to keep its meaning. Every E-2 edit is enumerated below | RT-001: **14** required · RT-004: 2 |
| E-2 candidate, retained | Matches the E-2 search pattern but is **not changed** (reason given per line) | RT-001: 5 |
| No change | Import of a module that keeps its path (`tests.qt_app`, `main`) | RT-001: 1 · RT-004: 2 |
| — | Any other difference | **Not permitted.** STOP and report. No refactoring, formatting or behaviour change |

**Complete inventory: `RT-001_EDIT_INVENTORY_r2.tsv`** (108 lines). For every line it gives the source path, destination, line number at `7485b60`, class, text at `7485b60`, **exact text after the edit**, and the reason.
- The generator derives each E-1 text by the module-prefix table below and asserts that every listed E-2 line exists. It stops on any unclassified line.
- **RT-001 changes exactly 76 lines (62 E-1 + 14 E-2) in 16 files.**
- **Correction from r1:** r1 counted 63 RT-001 import lines (and 24 for RT-004) because it included imports of `tests.qt_app` and `main`, which keep their paths and are not edits.

| Module prefix at `7485b60` | Becomes |
|---|---|
| `core.runtime` | `desktop.system.runtime` |
| `core.application_context` | `desktop.system.application_context` |
| `core.service_container` | `desktop.system.service_container` |
| `core.shutdown.shutdown_manager` | `desktop.system.shutdown_manager` |
| `core.managers.log_manager` | `desktop.system.log_manager` |
| `core.managers.config_manager` | `shared.configuration.config_manager` |
| `tests.runtime` | `tests.desktop.system.runtime` |
| `core.startup.startup_manager`, `tests.startup_support` (RT-004) | `desktop.system.startup_manager`, `tests.desktop.system.startup_support` |
| `core.managers.theme_manager`, `core.managers.window_manager` (RT-004) | Not set here: they belong to a Phase 2 `desktop/ui` package |

**E-2: required edits (RT-001)**

| File (source) | Line | Literal at `7485b60` | Becomes |
|---|---|---|---|
| `tests/runtime/test_runtime.py` | 312, 377 | `logger="core.runtime"` | `logger="desktop.system.runtime"` |
| `tests/runtime/test_runtime_bootstrap.py` | 191 | `"tests.runtime.factory"` | `"tests.desktop.system.runtime.factory"` |
| `tests/runtime/test_runtime_boundaries.py` | 21 | `parents[2] / "core" / "runtime"` | `parents[4] / "desktop" / "system" / "runtime"` |
| same | 37 | `"core/runtime has no source files"` | `"desktop/system/runtime has no source files"` (assertion message only; changed for accuracy) |
| same | 45 | `module.startswith("core.runtime")` | `module.startswith("desktop.system.runtime")` |
| same | 48 | `module != "core.application_context"` | `module != "desktop.system.application_context"` |
| same | 54 | `"core.runtime.exceptions"` | `"desktop.system.runtime.exceptions"` |
| `tests/test_application_context.py` | 241, 253 | `logger="core.application_context"` | `logger="desktop.system.application_context"` |
| `tests/test_service_container.py` | 123, 124 | `"core.service_container"` | `"desktop.system.service_container"` |
| `tests/test_shutdown_manager.py` | 122 | `logger="core.shutdown"` | `logger="desktop.system.shutdown_manager"` (the module's own logger; under N-2 there is no `shutdown` subpackage) |
| same | 238 | `"core.shutdown.shutdown_manager"` | `"desktop.system.shutdown_manager"` |

**E-2: candidates retained unchanged (5 lines)**

- `core/managers/config_manager.py:57` `parents[2]`: depth preserved (§Architecture Constraints).
- `tests/runtime/test_runtime.py:411, 415` (`"core.runtime.test_t010"`…) and `tests/test_shutdown_manager.py:248, 252` (`"core.shutdown.test_t024"`…): free-form logger names that exist only inside the test. The tests do not depend on their position in the logger hierarchy. **Kept unchanged, per the Architecture Authority's preliminary-review correction 4.** (r1 had left this open as AA-Q4; that question is withdrawn.)

**RT-004 (deferred; recorded for completeness, not authorized by this package):**
- `tests/test_startup_manager.py:162`: `logger="core.startup"` → `"desktop.system.startup_manager"`.
- `tests/test_startup_manager.py:250`: `"core.startup.startup_manager"` → `"desktop.system.startup_manager"`.
- `tests/test_startup_manager.py:223` is an E-1 import.

RT-004's own specification restates and approves these.

**Assertions:** apart from the E-2 literals listed above, no assertion, fixture, test body or test name changes. Blueprint §4A.2 says "only import-path edits; … unchanged in assertions". E-2 edits change the **expected module path** inside 14 assertion, `caplog` or path lines, never the behaviour checked. This interpretation needs the Architecture Authority's confirmation (AA-Q3).

---

# Testing Requirements

## Test count (D-1, factual discrepancy)

- ADR-011 R2.4 ("192 tests carried") and Blueprint R2.2 ("All 192 RT-001 tests"; "120 runtime tests", "other 72") count the tests at `d14c3e0`.
- At `7485b60`, commit `7485b60` added the review-finding-F2 regression test `test_main_shuts_down_when_startup_manager_construction_fails` to `tests/test_application_bootstrap.py`.
- **Verified 2026-12-06 at `7485b60`:** 193 collected, **193 passed** (Python 3.12.10, PyQt6 6.12.1, pytest 8.4.2; offscreen).

| File | Collected | Package |
|---|---|---|
| `tests/runtime/test_lifecycle_manager.py` | 53 | RT-001 |
| `tests/runtime/test_runtime.py` | 28 | RT-001 |
| `tests/runtime/test_runtime_bootstrap.py` | 19 | RT-001 |
| `tests/runtime/test_runtime_boundaries.py` | 12 | RT-001 |
| `tests/runtime/test_runtime_health.py` | 8 | RT-001 |
| `tests/test_application_context.py` | 16 | RT-001 |
| `tests/test_log_manager.py` | 18 | RT-001 |
| `tests/test_service_container.py` | 10 | RT-001 |
| `tests/test_shutdown_manager.py` | 15 | RT-001 |
| **RT-001 subtotal** | **179** | |
| `tests/test_startup_manager.py` | 9 | RT-004 |
| `tests/test_application_bootstrap.py` | 5 | RT-004 |
| **Total RT-001 tests at `7485b60`** | **193** | |
| `tests/test_config_manager.py` (not an RT-001 test; D-3) | 5 | RT-001 (dependency) |

## Test traceability (correction 2)

**`RT-001_TEST_TRACEABILITY_r2.tsv`** lists all **198** test IDs collected at `7485b60` (`pytest --collect-only`, run read-only in the source worktree; the source worktree was clean afterwards). Each row gives the package, the category, the source test ID and the **destination test ID**. The destination ID is the same test name and parameter ID under the destination path, so the mapping is one-to-one.

| Category | Tests | Where | Expected at RT-001 G2 |
|---|---|---|---|
| RT-001 tests **carried** into RT-001 | **179** | `tests/desktop/system/…` (9 files) | collected and passed |
| RT-001 tests **deferred** to RT-004 | **14** | `test_startup_manager.py` (9), `test_application_bootstrap.py` (5); destination rows given but **not created** in RT-001 | **not present** in `KYRON_UNIFIED` after RT-001; carried by RT-004 |
| ConfigManager tests (dependency, not RT-001) | 5 | `tests/shared/configuration/test_config_manager.py` | collected and passed |
| Phase 0 tool tests (already in the repository) | 22 | `tests/tools/` | collected and passed, unchanged |

179 + 14 = 193, so no RT-001 test is lost: each of the 193 belongs to exactly one of the two packages. The parametrized boundary-test IDs come from file names, which do not change, so those IDs carry over as well.

## Approved expected test count for G2 (on G1 approval with D-2 = R-A)

> **RT-001 package tests: 184 = 179 RT-001 + 5 ConfigManager. Full `pytest` run in `KYRON_UNIFIED` after RT-001 G2: 206 passed (184 + 22 tool tests), 0 failed, 0 skipped, 0 errors.**

When the G1 approval records this specification's SHA-256, these numbers become the approved expectation. Any other count at G2 is a STOP. If D-2 is decided otherwise, the count is restated in a new draft before G1 approval, not at G2.

## Unit and integration tests (G2 acceptance)

1. `pytest` in `KYRON_UNIFIED`: **206 passed**, as stated above.
2. The collected test IDs equal the "destination_test_id" column of `RT-001_TEST_TRACEABILITY_r2.tsv` for the 184 non-deferred rows, plus the 22 existing tool tests. None is lost or added.
3. **Mechanical diff:** for each reused file, `diff` the source blob against the destination. Every differing line must appear in `RT-001_EDIT_INVENTORY_r2.tsv` as **E-1 or E-2 required**, and its new text must equal the inventory's "text_after". Recorded in full in the implementation report.
4. `tools/architecture_validator.py`: 0 findings. `tools/provenance_check.py`: 0 findings (P-1 to P-6, with `--verify-snapshots`).
5. Byte check: a reused file with no E-1/E-2 lines is byte-identical to its source (SHA-256 equal). Derived from the inventory, these **13** files must be byte-identical: `core/runtime/__init__.py`, `core/runtime/exceptions/__init__.py`, `core/runtime/interfaces/__init__.py`, `core/runtime/models/__init__.py`, `core/service_container.py`, `core/shutdown/shutdown_manager.py`, `core/managers/log_manager.py`, `core/managers/config_manager.py`, `config/settings/settings.json`, `tests/__init__.py`, `tests/qt_app.py`, `tests/runtime/__init__.py`, `tests/runtime/support.py` (source paths). The other 16 RT-001 files carry only E-1 and listed E-2 lines.
6. Line endings and encoding preserved (`.gitattributes` `* -text`).

## Manual Testing

None in RT-001: there is no runnable entry point until RT-004 (`main.py`). If D-2 is resolved otherwise, a manual launch check is added.

---

# Acceptance Criteria

## G1 acceptance criteria (for this specification)

- G1-1: snapshot integrity verified at the start of Phase 1 (done 2026-12-06: 1,397 of 1,397 files; 0 findings).
- G1-2: every source file named, with its SHA-256 from git blobs at `7485b60` (TSV, 34 rows).
- G1-3: every destination path is inside the ADR-011 D3 layout and is checked against the D4 boundaries.
- G1-4: the dependency closure is stated, and its conflict with Blueprint §4A.2 is surfaced (D-2), not resolved silently.
- G1-5: edit classes defined; every edit inventoried with line numbers.
- G1-6: test baseline verified by running it (193 passed), and the discrepancy with "192" surfaced (D-1).
- G1-7: provenance requirements stated (§Provenance).
- G1-8: the applicable C-8 Gate 4 technical criteria identified (§C-8).
- G1-9: open decisions D-1 to D-12 listed with options and recommendations; none applied.
- G1-11 (r2): the governance effect of the RT-004 deferral and the exact records it needs are identified (§Governance effect of the deferral); no approved document is modified.
- G1-12 (r2): one-to-one test-ID traceability for all 193 RT-001 tests plus the 5 ConfigManager tests, and the approved expected G2 count, are stated.
- G1-10: Architecture Authority review recorded, then the Project Owner's G1 approval recorded with this file's version and SHA-256.

## G2 acceptance criteria (implementation, after G2 only)

Testing items 1–6 pass; the provenance record and manifest are complete; the originals and snapshots are verified unchanged; no file outside §Files is created or changed; nothing is committed without the Project Owner's authorization.

---

# Provenance requirements (Blueprint §0.2; Engineering Rule 11)

- `docs/provenance/RT-001.md` (template: `PROVENANCE_RECORD_TEMPLATE.md`) with one row per reused file. Each row records: repository `KYRON` (`C:\Users\Admin\Documents\Desktop  KYRON\KYRON`); commit `7485b607a0c315fc56c07dc70f9ff0b402d45af0`; source path; SHA-256; destination; action **Reuse**; the edit lines (E-1/E-2) or "byte-identical"; tests and commands with results.
- `provenance_manifest.json`: entries with `allowed commit` `7485b60…` (already listed in `docs/provenance/sources.json`). P-1 to P-6 pass.
- The ConfigManager, `settings.json` and `tests/qt_app.py` rows say plainly that they are **not RT-001 code** and why they are carried (D-3, D-7, D-8).

# C-8: applicable Gate 4 technical criteria (preserved as criteria; Gate 4 is not an authorization gate)

From `ENGINEERING_REVIEW_GATE_4_2026-12-04.md` §2–§5, applied to the relocation:

| Gate 4 item | Applies as |
|---|---|
| Lifecycle ownership, cleanup order, logging ownership (ADR-009 Addendum B, SM-2, LM-3–LM-4) | Preserved unchanged; evidence: the carried tests and the mechanical diff |
| Owner-thread, no-Qt Runtime boundary (FR-016, FR-023) | `desktop/system/runtime/*` imports only the standard library and itself: RT-001's boundary tests (with E-2 edits) and validator V-2 |
| ER-RT001-G4-001: C4 locations | Kept beside their owning modules (§Files, C4) |
| ER-RT001-G4-002: test range T-001–T-043 | No test is removed; T-allocation unchanged; the 193-test inventory is split RT-001/RT-004 with no loss |
| V1 exclusions (no Event, Capability, Mission, Memory, AI or UI subsystem) | Kept: §Scope "SHALL NOT"; RL-3 |
| Conditions 3–4 (clean worktree, Gate 7) | **Not transferred** as gates (C-8). Replaced by this package's G1 and G2 (A-4 §4.5) |

---

# Decisions required (none is applied by this specification)

| ID | Question | Options | Recommendation |
|---|---|---|---|
| **D-1** | "192 tests" (ADR-011, Blueprint) or the 193 verified at `7485b60`? | (a) all tests at `7485b60` (193), recording that 192 was counted at `d14c3e0`; (b) 192, which would drop the F2 regression test | **(a)**, recorded in the relocation decision record; approved texts are not edited (Constitution §7.5) |
| **D-2** | RT-001 is not self-contained (93-module closure through `WindowManager` → `MainWindow`) | **R-A:** relocate everything except `startup_manager.py` and `main.py` now (16-module closure, 179 tests); move those 2 files and their 14 tests to a new package **RT-004** (next unused RT number: RT-002 and RT-003 already appear in the untracked `09_DEPENDENCY_MATRIX.md`), in Phase 2 after `desktop/ui` provides `ThemeManager`/`WindowManager`. **R-B:** relocate the full 93-module closure now (rejected: it would bring UI, AI, missions, file intelligence and storage into Phase 1 by reuse, ahead of their Rewrite/Combine decisions, and would place modules outside the D3 layout). **R-C:** a behaviour-preserving change to `startup_manager.py` (lazy or injection-only defaults). This is a specification change beyond paths, and `main.py` would still need the UI. **R-D:** postpone all of RT-001 until after `desktop/ui` (Phase 2) | **R-A.** A-4 §4.2 makes a package one cycle with its own G1/G2, so RT-001 cannot have two G2s. The required records are listed in §Governance effect of the deferral (GR-1 to GR-3); the RT-004 ID is assigned at its own G1 |
| **D-3** | Where does `ConfigManager` (needed by RT-001) go? | **C-A:** reuse it unchanged at `shared/configuration/config_manager.py` within RT-001, with its 5 tests; the later configuration package (SY) extends it. **C-B:** do the configuration package first (RT-001's tests would then run against changed code). **C-C:** a temporary location in `desktop/system` (contradicts D3/D7) | **C-A** |
| **D-4** | Destination file names | **N-2:** source basenames, flat in `desktop/system/`. **N-1:** Blueprint §2.1 names (`startup.py`, `shutdown.py`, `logging.py`) | **N-2** |
| **D-5** | Test layout | **T-1:** mirror the package layout (`tests/desktop/system/…`). **T-2:** keep the original `tests/runtime/` and a flat `tests/` | **T-1** (adds the `parents[4]` E-2 edit) |
| **D-6** | Are the edit classes E-1 and E-2 the complete set of permitted differences: the 76 RT-001 lines with their exact new text in `RT-001_EDIT_INVENTORY_r2.tsv`, and the 5 retained candidates unchanged (correction 4)? | accept; accept with changes; reject | **Accept** |
| **D-7** | Carry `config/settings/settings.json` (311 bytes; application name "KYRON", version "0.0.2", window, theme; no secrets)? | carry unchanged; omit (ConfigManager then falls back to built-in defaults, which changes the default metadata) | **Carry unchanged.** The version string is updated by a later package, not here |
| **D-8** | Carry `tests/qt_app.py` (not RT-001 code; offscreen QApplication helper used by `test_application_context.py`)? | carry unchanged; rewrite | **Carry unchanged** |
| **D-9** | Test packaging: the RT-001 tests import `tests.…` modules. `KYRON_UNIFIED/tests/` has no `__init__.py` | add `tests/__init__.py` (reused, empty) and markers for the mirrored folders; or rely on namespace packages | **Add the markers.** `tests/tools/` stays unchanged; G2 verifies that the 22 tool tests are still collected |
| **D-10** | Where are v1.7.0 and the relocation decision recorded? | a new record `docs/packages/RT-001/RT-001_RELOCATION_RECORD_<date>.md` and a Decision Log entry; or edit the historical `10_CHANGELOG.md` (rejected: baseline manifest; step 0.4 practice of not editing approved files) | **New record and Decision Log entry**, at G2 completion, with commit authorization |
| **D-11** | Package name, given the deferral (correction 3) | **K-1:** keep ID RT-001 and name "Runtime Foundation"; state the reduced scope in the version 1.7.0 description. **K-2:** formally rename RT-001 (for example "Runtime Foundation — core") | **K-1** (§Package naming) |
| **D-12** (revised in r3) | How the deferral is recorded against the approved Blueprint R2.2 | **B-1:** GR-1 governs the affected passages and the Blueprint is **never** revised. **B-2:** Blueprint Revision 2.3 before GR-1 takes effect. **B-3:** GR-1 takes effect on the PO's approval (it supersedes A-8 within its scope; §2 item 2, §4). The Blueprint conflict is reported for correction (§2), and the correction is a Blueprint Revision 2.3 made as a documentation step (AA review, PO approval) | **B-3.** **B-1's authority is UNRESOLVED.** r2's recommendation of B-1 and its Blender precedent are withdrawn; see §GR-1 authority over Blueprint R2.2 |

# Governance effect of the deferral (correction 1)

Nothing below has been created or changed. Each item is **proposed**, and is created only in the sequence given in §Sequence of the governance records. Approved files are not edited: a change means a new record or a new file version. The basis is the step 0.4 practice; Constitution §7.5 itself covers ADR text only.

## Effect on approved documents

| Approved document (hash on record) | Passage | Effect of R-A | Treatment proposed |
|---|---|---|---|
| **Package Index** (`PACKAGE_INDEX.md`, `da0532e5…`, step 0.4 approval) | §3 row RT-001: "Relocation by reuse (A-8), through G1 and G2 in Phase 1" | Still true for the reduced RT-001; it does not mention the deferred part | **New version** (GR-3): RT-001 row notes that startup and entry point are deferred to a separate Phase 2 package; adds a "Planned (ID assigned at G1)" note for that package |
| Package Index | §3 "No other package exists yet. New IDs are assigned when each package receives G1." | RT-004 does not exist until its G1 | Respected: RT-004 is a working label; it is **not entered as an assigned ID** before its G1 |
| Package Index | §4 Phase 1 "RT-001 relocation; `shared/configuration`" (areas 1, 16); Phase 2 "`desktop/ui`, workspaces, notifications, tray, mission UI shell" (areas 2, 13, 16) | Phase 1: content stays accurate. Phase 2: area 1 (startup, entry point) is added | GR-3 adds "RT-004 (startup and entry point, relocated by reuse)" and area 1 to the Phase 2 row |
| **Blueprint R2.2** (planning document, `a277b8f7…`, ED-016) | §4A.2 ("the 14 RT-001 source files"; "All 192 RT-001 tests"); §3.1 rows 1–2 ("120 runtime tests", "other 72"); §7.2 Phase 1 row ("192 RT-001 tests pass at new paths"; exit "RT-001 behaviour identical") and Phase 2 row; §8 B-0 ("RT-001 relocation authorization … Phase 1") | Phase 1 relocates 12 of the 14 files (179 of 193 tests); 2 files and 14 tests move to Phase 2; the count is 193, not 192 | Per D-12 (r3): GR-1 cites each passage. Its authority and its limits are in §GR-1 authority over Blueprint R2.2. B-0 stays RT-001's G2; RT-004 gets its own G2 |
| **ADR-011 R2.4** (`8452bb67…`) | D3 (`desktop/system/` holds the RT-001 lifecycle); Consequences row "relocated by reuse to `desktop/system/`"; risk row "192 tests carried" | Layout and method unchanged (RT-004 also relocates by reuse into `desktop/system/`); only the test count differs (D-1) | **No amendment proposed.** D-1 is recorded in GR-1/GR-2 as a count clarification. The Architecture Authority to confirm (AA-Q7) |
| **V1 Freeze 1.4.0** (A-4 R6) | §3 area 1 "RT-001 application lifecycle, relocated unchanged (`desktop/system/`)"; §4.2 "RT-001 (relocated under Blueprint §4A.2, ID and records kept)" | The whole lifecycle is still relocated unchanged, but across two packages; the reference to §4A.2 now has the split applied | **No amendment proposed**: the passages name the area's content and the reuse method, both kept. If the Architecture Authority finds an amendment necessary (AA-Q7), the AA drafts it (§7.1) and the PO decides |
| **Functionality register** (`7cdfb8d7…`) | Rule 12: no silent removal | Nothing leaves V1; StartupManager and `main.py` are deferred **within** V1 (Phase 2). The register's dispositions cover removal or deferral beyond V1 | **No entry proposed**; GR-1 states the deferral explicitly. AA to confirm (AA-Q7) |
| **RT-001 KPS v1.6.2** (21 historical records, baseline manifest) | FR-020, FR-021; `03_FILE_STRUCTURE.md` | FR-020 and FR-021 are delivered by RT-004 | Records unchanged. v1.7.0 (this specification) states the move; RT-004's specification takes FR-020 and FR-021 over verbatim |

## Records required (exact)

| ID | Record | Content | Created when | Approval |
|---|---|---|---|---|
| **GR-1** | `docs/governance/records/OWNER_DECISION_RECORD_RT-001_G1_<date>.md` | Records the PO's **actual** G1 decision, quoting it verbatim: specification version and SHA-256; D-1 to D-12 as decided; the affected Blueprint passages; the working label RT-004 | **After** the PO's G1 decision (sequence step 3) | **No separate approval.** It records a decision already made. Claude records and does not decide, as in the earlier Owner decision records. The PO may correct its wording if it misstates the decision |
| **GR-2** | `docs/governance/08_ARCHITECTURE_DECISION_LOG_1.6.0.md` (new file; 1.5.0 unchanged) with entry **ED-017** "RT-001 relocation scope; startup and entry point deferred to a separate Phase 2 package; RT-001 test count 193" | Logs the decision recorded in GR-1. It is **not** what makes the decision take effect (see sequence, rule note 2) | After GR-1 (step 4) | AA review, then PO approval |
| **GR-3** | Package Index, new version (new file; `PACKAGE_INDEX.md` unchanged) | The §3 and §4 changes in the table above | After GR-1 (step 4) | AA review, then PO approval |
| — | `RT-001_RELOCATION_RECORD_<date>.md` (D-10) | v1.7.0 implemented; diff and test results | At RT-001 G2 completion | With commit authorization |
| — | RT-004 specification (its own G1) | Takes FR-020, FR-021, the 2 files, the 14 tests and the 2 RT-004 E-2 edits; formally assigns the ID | Phase 2, after the `desktop/ui` package specifies `ThemeManager`, `WindowManager` and `MainWindow` | Its own G1/G2 |

## Sequence of the governance records (AA-R2-01, r3)

1. The Architecture Authority completes its review of this G1 specification.
2. The Project Owner decides D-1 to D-12 and approves G1 (KPS approval, Constitution §4).
3. **GR-1** is created to record that actual decision. It records the decision and does not seek a separate approval.
4. **GR-2** (Decision Log 1.6.0, ED-017) and **GR-3** (new Package Index version) are prepared by Claude, reviewed by the Architecture Authority and approved by the Project Owner. This is the process used for Decision Log 1.5.0 and the Package Index in Phase 0 step 0.4 (step 0.4 approval record: AA review with corrections, then "Approve all three"). Under D-12 B-3, the Blueprint correction (Revision 2.3) is prepared and approved in this step too.
5. **RT-001's G2 is requested only after GR-1, GR-2 and GR-3 (and, under B-3, the Blueprint correction) are in place.** Committing any of them needs the PO's commit authorization for that action (§4); a commit is not a precondition for G2.

**Rule notes: where the governance text differs from r2's wording**

1. **Constitution §4, "KPS approval" row:** the PO approves after AA review, and the approval is "Recorded in: Package changelog". RT-001's historical `10_CHANGELOG.md` is a baseline copy and is not edited (D-10). GR-1 is therefore the record of the G1 approval until the D-10 relocation record exists. It cross-references that record, and the relocation record carries the version 1.7.0 changelog entry. This is a recording location, not a change to the sequence. The AA is asked to confirm it.
2. **Constitution §7.4** ("takes effect only once recorded" in the Decision Log) applies to "An approved ADR or addendum". **Correction of r2:** r2 cited §7.4 for GR-2, but GR-1 records a KPS approval and a "material decision" (§4: it "requires the Project Owner's explicit approval before it takes effect"; recorded in a "Decision record for the affected scope"). The decision therefore takes effect on the PO's explicit approval, recorded in GR-1. GR-2 is a log entry, following the precedent of ED-013 to ED-016, which log decisions the PO had already made. It is still required before G2 (step 5), as directed.
3. No rule found in the approved documents requires a different order of steps 1–5.

## GR-1 authority over Blueprint R2.2 (AA-R2-02, r3)

**Affected Blueprint R2.2 passages** (SHA-256 `a277b8f7…`):
- §4A.2: Method ("the 14 RT-001 source files"), Behaviour preservation ("All 192 RT-001 tests"), Decision record ("KPS v1.6.2 → v1.7.0 (paths only, no specification change)");
- §3.1 rows 1–2 ("RT-001's 120 runtime tests", "RT-001's other 72 tests"; `main.py` among the Phase 1 targets);
- §7.2 Phase 1 row ("RT-001 relocation (§4A.2)"; "192 RT-001 tests pass at new paths"; exit "RT-001 behaviour identical");
- §7.2 Phase 2 row (no RT-004);
- §8 B-0 ("RT-001 relocation authorization … Phase 1").

| Question | Finding | Basis |
|---|---|---|
| Can the PO decide the RT-001/RT-004 split? | **Yes, established.** Scope and package decisions are the PO's, after AA review | Constitution §3 (PO: "scope and priorities; final approval of … KPS"); §4 rows "KPS approval" and "Any material decision" |
| Can GR-1 supersede the earlier decision that adopted Blueprint §4A.2 for RT-001? | **Yes, established, within GR-1's stated scope.** That earlier decision is **A-8** in the Owner decision record of 2026-12-05 ("Approved in principle — RT-001 relocated **by reuse** (Blueprint §4A.2)"). An approved decision record ranks under Constitution §2 item 2, and "A later approved decision on the same matter supersedes an earlier one within the later decision's stated scope." The relocation stays by reuse; only its scope and count change | Constitution §2 item 2; `OWNER_DECISION_RECORD_PHASE0_PREREQUISITES_2026-12-05.md` (`7b05e779…`), row A-8 |
| Can Blueprint R2.2 stay unchanged while it conflicts (B-1)? | **UNRESOLVED; not established.** The Blueprint is approved as a "planning document" (Decision Log 1.5.0, ED-016 table). It is not among the document classes ranked in Constitution §2. §2 says that where documents conflict, "the higher-ranked one governs and the conflict is **reported for correction**", which points towards correcting the Blueprint, not leaving it. No approved text found authorizes leaving a conflicting Blueprint passage permanently uncorrected | Constitution §2 (last paragraph), §6.1 and §6.3; Decision Log 1.5.0, ED-016 |
| Does the Blender-phase precedent apply? | **No. r2 cited it wrongly.** The Owner decision record of 2026-12-05 approved the Blender move conditionally, but "**Not applied — source contradiction** … Blueprint Revision 2.2 keeps Blender at Phase 7 until the contradiction is resolved". Its resolution option (a) required documentation corrections "followed by Blueprint Revision 2.3 with the move". Supplement 1 then decided: "Keep Blender in Phase 7. Do not make further changes to ADR-011, A-4, or the Blueprint solely to move Blender to Phase 6." The Blueprint stayed unchanged **because the final decision agreed with it**; no conflict remained. RT-001/RT-004 is the opposite case: the decision departs from the Blueprint text. Where a change to the Blueprint's phase content was contemplated, the precedent expected a Blueprint revision | Owner decision record 2026-12-05, Blender row and "Contradiction found — Blender phase order"; Supplement 1 (`30b50bde…`), Blender row |
| Why would Blueprint R2.2 stay unchanged? | **Only until it is corrected.** Under B-3, R2.2 is not edited in place: approved files are not edited, per the step 0.4 practice. It is corrected by a new **Revision 2.3** that replaces the passages above, in step 4. Until then, GR-1 governs RT-001's scope as the later approved decision (§2 item 2), and the conflict is reported for correction | As above |

**Result:** the scope split itself is authorized through the PO's decision. The idea that the Blueprint may stay uncorrected (B-1) is marked **unresolved** and is no longer recommended. The recommended treatment is D-12 **B-3**. The AA is asked to confirm, or to name a different basis.

# Package naming (correction 3)

- **Name of record:** KPS v1.6.2 calls the package **"RT-001 — Runtime Foundation"** (`00_OVERVIEW.md`). The original folder was `RT-001_Runtime_Bootstrap`.
- **Why the name still fits:** RT-001 keeps the whole runtime foundation:
  - Runtime, lifecycle, health and bootstrap;
  - ApplicationContext, the composition root and owner of the fault adapter;
  - ServiceContainer, ShutdownManager and LogManager.

  Only the startup orchestration and the process entry point are deferred, and they consume the foundation rather than form part of it. The name describes the foundation, not the entry point.
- **Why not rename:** A-4 §4.2 says RT-001 is carried over with "ID and records kept". The 21 historical records, Gate 4, the decision records and the Package Index all cite RT-001 under this name. A rename would break that traceability and need its own governance record, for no technical gain.
- **Recommendation (D-11 K-1):** keep the ID and the name, with no formal name amendment. Show the reduced scope in the version description: "1.7.0 — relocation to `KYRON_UNIFIED` (Runtime Foundation without StartupManager and `main.py`, which move to RT-004)".
- **Proposed RT-004 name** (assigned at its G1): "Runtime Startup and Entry Point — relocation".

# Prerequisites and carried-forward items

| Item | Effect on RT-001 |
|---|---|
| Snapshot integrity at Phase 1 start | Done 2026-12-06 (G1-1) |
| ADR-002 addendum r3, ADR-001 addendum r1 (proposed) | **Not required.** RT-001 implements no request routing |
| ADR-005 review | **Not required.** RT-001 defines no executor contract |
| C-8 | Applied in §C-8 |
| B-0 (Gate 7-equivalent) | Is this package's G2 (A-8); not requested now |
| DoD §9 reviews (Blueprint §4A.3) | Performed on the relocated code after G2, with the diff against `7485b60` attached |
| Step 0.10 and Phase 0 completion records | Still outside the repository; they need a commit authorization (independent of RT-001) |
| B-9 Coding Standard | Before Phase 2; does not block a reuse relocation (no new code) |

# Out of Scope

As in §Scope "SHALL NOT"; also the Codex audit (A-4 §4.7A), any commit, merge or push, and Phase 1's `shared/configuration` combine package.

# Risks

| Risk | Mitigation |
|---|---|
| Hidden behaviour change through an edit | Edit classes; line inventory; mechanical diff; byte check |
| The test count is misread as a loss | D-1 and the per-file table; one-to-one test-ID mapping |
| The split leaves Phase 1 without a runnable application | Accepted under R-A; RT-004 restores it in Phase 2 |
| The later configuration package changes ConfigManager behaviour | RT-001's tests are its regression guard (D-3) |
| Adding test package markers affects the tool tests' collection | G2 check: 22 tool tests still collected and passing |

# Review Checklist

Review Checklist v1.1.0 (adopted) applies at G2 completion. For the Architecture Authority at G1: the questions in `RT-001_G1_AA_REVIEW_REQUEST_r2_2026-12-06.md`.

# Definition of Done

DoD 1.1.0 as adopted, with the Gate 4 conditions read under C-8. Done after G2 only when: the acceptance criteria pass, the provenance is complete, the reviews are recorded, the originals are verified unchanged, and the Project Owner has authorized the commit.

# Stop Rule

Unchanged from the template. In addition: STOP if any source blob hash differs from the TSV; if any differing line is not E-1 or a listed E-2; if any test fails, is skipped or is missing; or if the validator or the provenance checker reports a finding.

# Implementation Report

Completed by Claude after G2 only.
