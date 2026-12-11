# RT-004 (Proposed) - Implementation Plan

**Status:** DRAFT - FOR ARCHITECTURE AUTHORITY SPECIFICATION REVIEW. Not approved. No implementation authorized.
**Version:** 1.0.3 (ODR-alignment draft)
**Date:** 2026-12-10 (revision of the 2026-12-10 1.0.2 draft)

This plan is for a later G2 implementation. Nothing below is authorized by G1 preparation.

---

## 1. Step 0 - Specification preparation and the gate sequence

A-4 R6 §4.5 separates four steps. They are not interchangeable:

1. **G1 - specification authorization.** The Project Owner explicitly authorizes preparation of one package specification and names the package ID. The Owner's 2026-12-09 Module 1 direction can be recorded as this authorization if the Owner so decides; otherwise a separate G1 record is issued. G1 does not approve the specification and does not authorize implementation.
2. **Specification review.** The Architecture Authority (ChatGPT) reviews this set for architecture and documentation, including AA-1 to AA-4.
3. **Specification approval.** The Project Owner explicitly approves the reviewed specification and records its version and SHA-256. This fixes the package scope. The 11-document set is designated the **KPS-equivalent** for this package (see §7); the approved version and SHA-256 are the values recorded here.
4. **G2 - implementation authorization.** After the Architecture Authority's gate verification, the Project Owner separately authorizes implementation of that package by ID and approved specification version.

Exit condition before G2: a recorded G1 preparation authorization (package ID named), a completed AA specification review, and a recorded Owner specification approval with version and SHA-256. No code, test, manifest, or configuration change. G2 is still separate.

## 2. Step 1 - Minimal desktop shell

Implement in this order because the startup manager imports the UI modules.

### 2.1 `desktop/ui/main_window.py`

- Create `MainWindow(QWidget)`.
- Add a single centered placeholder label (`KYRON`).
- No full-shell widgets, workspace services, or mission UI.
- No `eren` or `integrations` import.

### 2.2 `desktop/ui/theme_manager.py`

- Add the official name, legacy alias map, `WINDOW_BACKGROUND = "#000109"`, and `ThemeValidationError`.
- Implement `ThemeManager.__init__`, `load`, `get`, and `name`.
- Validate the `theme` mapping and the `name`/`mode` strings.
- Normalize `Cyberpunk Neon` to `KYRON Dark`; reject all other names; accept only `Dark`.
- Do not import the design-token system, stylesheets, icons, or animations.

### 2.3 `desktop/ui/window_manager.py`

- Implement `WindowManager.__init__`, `create_main_window`, and `window`.
- Create `QMainWindow`, apply title/width/height, set `MainWindow` as the central widget, apply the background stylesheet, and show.
- Do not apply `window.maximize` and do not create a splash.

### 2.4 Tests

- Add `tests/desktop/ui/__init__.py`.
- Add `tests/desktop/ui/test_theme_manager.py`, `test_window_manager.py`, and `test_main_window.py` per `06_TEST_PLAN.md`.
- Use `tests/qt_app.py` for the offscreen application.
- Do not write logs into the repository; use `tmp_path`.

## 3. Step 2 - Startup manager

### 3.1 `desktop/system/startup_manager.py`

Port the approved baseline `core/startup/startup_manager.py` blob at `7485b60` (`7ff511b1...`), changing only import paths:

| Baseline import | Destination import |
|---|---|
| `core.application_context` | `desktop.system.application_context` |
| `core.managers.config_manager` | `shared.configuration.config_manager` |
| `core.managers.theme_manager` | `desktop.ui.theme_manager` |
| `core.managers.window_manager` | `desktop.ui.window_manager` |
| `core.runtime.bootstrap` | `desktop.system.runtime.bootstrap` |
| `core.runtime.runtime` | `desktop.system.runtime.runtime` |

Keep:

- `ApplicationStartupError` in this module (C4).
- The `_Theme` and `_Windows` protocols.
- The constructor injection points and default construction.
- The exact stage strings and order.
- The `aboutToQuit` connection.
- The failure path (record, log, shutdown, chained raise).
- The success status and completion log.

Do not add retries, splash, EREN, workspace, or service-container behaviour.

### 3.2 Tests

Port the approved baseline sources `7485b60:tests/startup_support.py` (`d35c618f...`), `7485b60:tests/test_startup_manager.py` (`a5f08e7e...`), and `7485b60:tests/test_application_bootstrap.py` (`1813a80d...`), changing only import paths, plus the two `E-2 required` literal edits of the approved RT-001 edit inventory (rows 98 and 100; `03_FILE_STRUCTURE.md` §3.1): line 162, `caplog` logger `"core.startup"` → `"desktop.system.startup_manager"`; and line 250, module-name string `"core.startup.startup_manager"` → `"desktop.system.startup_manager"` in `test_error_is_defined_beside_the_startup_manager`. Both must be listed in the provenance import/edit inventory; they are not a hidden rewrite.

| Baseline import | Destination import |
|---|---|
| `core.application_context` | `desktop.system.application_context` |
| `core.managers.config_manager` | `shared.configuration.config_manager` |
| `core.managers.log_manager` | `desktop.system.log_manager` |
| `core.managers.theme_manager` | `desktop.ui.theme_manager` |
| `core.managers.window_manager` | `desktop.ui.window_manager` |
| `core.runtime.lifecycle` | `desktop.system.runtime.lifecycle` |
| `core.startup.startup_manager` | `desktop.system.startup_manager` |
| `tests.startup_support` | `tests.desktop.system.startup_support` |

Destination paths:

- `tests/desktop/system/startup_support.py`
- `tests/desktop/system/test_startup_manager.py`
- `tests/desktop/system/test_application_bootstrap.py`

Add one new test file, `tests/desktop/system/test_startup_evidence.py`, for the four focused evidence tests that the reused tests do not provide:

- `M1-T-015`: after a successful `start()`, `startup_status().stage == "running"`, `started is True`, `error is None`.
- `M1-T-016`: after a successful `start()`, `runtime.state().accepting_work is True`; `runtime.health().status` is `OverallStatus.HEALTHY` with `members == ()`.
- `M1-T-017`: inject a failing theme; `startup_status().stage == "failed"`, `started is False`, the original error is retained, the log contains the failing stage (`"loading theme"`), and a cleanup callback registered with `ShutdownManager.register_cleanup` before `start()` runs exactly once.
- `M1-T-018`: after a successful `start()`, register a counting cleanup callback and wrap `context.log_manager.shutdown` with a counter, then emit `aboutToQuit` twice. The shutdown sequence runs once: the cleanup count is 1, the `LogManager.shutdown()` count is 1, the lifecycle is `Stopped`, and the second emission raises nothing. `ShutdownManager.shutdown()` itself is invoked once per emission (twice); the test must not assert a single invocation.

The file has no baseline source and therefore no provenance manifest entry, like `test_window_manager.py`. It uses the existing `startup_support.py` helpers.

## 4. Step 3 - Entry point

Port the approved baseline `main.py` blob at `7485b60` (`74af544b...`), changing only import paths:

| Baseline import | Destination import |
|---|---|
| `core.application_context` | `desktop.system.application_context` |
| `core.startup.startup_manager` | `desktop.system.startup_manager` |

Keep the outer `try/finally`, the inner `ApplicationStartupError` catch, the `return 1`, the `app.exec()` return, and the `sys.exit(main())` guard.

Do not add argument parsing, logging setup, exception hooks, or a second entry point.

### 4.1 Boundary and repository tests

After `main.py`, `desktop/system/startup_manager.py`, and `desktop/ui/*` exist, add `tests/desktop/test_boot_foundation_boundaries.py` with `M1-T-UI-013`, `M1-T-BND-002`, `M1-T-BND-003` (criteria `C-1` to `C-7`), and `M1-T-BND-005`, per `06_TEST_PLAN.md` §7, §8, and §8.1. The file reads sources with `ast` and `json`; it imports no production module under test and writes nothing.

`M1-T-BND-001` needs no new code: it is the existing `tests/desktop/system/runtime/test_runtime_boundaries.py::test_runtime_imports_only_the_standard_library_and_itself`, which must still pass unchanged.

## 5. Step 4 - Provenance

1. Create `docs/provenance/RT-004.md` from the template. Record the source commit `7485b60`, every source path, SHA-256, destination, action, the import/edit inventory (including the two E-2 literal edits, inventory rows 98 and 100), and every excluded behaviour. Record the **exact** `KYRON_UNIFIED` commit on which implementation starts as the destination baseline; do not write "the G1-approved commit".
2. Add the 10 planned entries to `docs/provenance/provenance_manifest.json`, using `record: "docs/provenance/RT-004.md"`.
3. Update `tests/tools/test_provenance_check.py` **line 175 only** from `== 29` to the actual count (expected `== 39`). Do **not** touch line 71: it is the temporary-fixture assertion `stats["entries"] == 0`, and a global replace would break it.
4. Run `tools/provenance_check.py --verify-snapshots`; it must report zero findings and the new entry count. If the read-only worktree in `sources.json` is unavailable, use the checker's `--sources` fallback and record that in the evidence.
5. Do not alter the 29 existing entries. Cite DV-1 §4 item 4 as the maintenance authority for the literal update.

The exact entries and exclusions are in `PROVENANCE_PLAN.md`.

## 6. Step 5 - Verification

Run, from the repository root:

```powershell
& .\.venv\Scripts\python.exe -m pytest -q
& .\.venv\Scripts\python.exe tools\architecture_validator.py
& .\.venv\Scripts\python.exe tools\provenance_check.py --verify-snapshots
```

Expected:

- the existing 206 tests still pass;
- the new startup, entry-point, UI, boundary, and startup-evidence tests pass;
- the architecture validator reports zero findings (it does not scan `main.py`; `M1-T-BND-003` covers that file);
- the provenance checker reports zero findings and 39 entries;
- the full suite count increases to at least 240 pytest tests (206 + 34 new pytest functions; the plan defines 36 test IDs, of which `M1-T-BND-001` is an existing test and `M1-T-BND-004` is the provenance command). Record the exact count; parameterization may make it higher.

Manual Windows check:

```powershell
& .\.venv\Scripts\python.exe main.py
```

Expected: the window appears with the configured title and size, no splash, and closes cleanly. The log file is written under `%LOCALAPPDATA%\KYRON\logs`. The process returns `0` after a normal close.

## 7. Step 6 - G2 evidence and review

Prepare:

- the implementation diff;
- the full-suite log and test count;
- the validator and provenance outputs;
- the provenance record and manifest diff;
- the boundary evidence (no Qt in Runtime; no `eren`/`integrations` files);
- the manual Windows check note;
- a statement that no configuration file was changed.

Then obtain the Definition of Done §9 reviews and the separate G2 authorization. No commit, merge, or push without explicit Owner authorization.

**KPS-equivalent.** The Definition of Ready requires an "approved KPS". RT-001 established a multi-document package structure rather than the single `docs/governance/templates/04_KPS_TEMPLATE.md`, and this package follows that precedent. The 11-document set is therefore designated the KPS-equivalent; the Project Owner's specification approval records the version and SHA-256 of that set as the approved KPS. The Architecture Authority should confirm that the multi-document form is acceptable for this purpose. The designation does not itself satisfy the Definition of Ready; the Owner's explicit approval and the remaining DoR items still apply.

## 8. Stop conditions

Implementation stops and returns a finding if:

- the baseline blob hash does not match `03_FILE_STRUCTURE.md`;
- an approved source differs from the contracts used here;
- a required import path is not present in the current repository;
- the minimal shell needs a workspace, design-system, or EREN module;
- the provenance count or action classification cannot be reconciled;
- a test requires changing a protected foundation file;
- the coding-standard G2 readiness item is still unresolved when G2 is requested.

## 9. What this plan does not do

- It does not authorize implementation.
- It does not assign the package ID; `RT-004` is a proposal.
- It does not add splash, EREN, workspaces, missions, integrations, or design-system work.
- It does not commit, stage, merge, or push.
