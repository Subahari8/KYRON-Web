# RT-004 (Proposed) - Test Plan

**Status:** DRAFT - FOR ARCHITECTURE AUTHORITY SPECIFICATION REVIEW. Not approved. No implementation authorized.
**Version:** 1.0.3 (ODR-alignment draft)
**Date:** 2026-12-10 (revision of the 2026-12-10 1.0.2 draft)

Tests assert identities, order, states, error chaining, and boundary conditions. The existing RT-001 tests are reused where the approved baseline provides them; the new tests cover the minimal shell, the boundary guards, and the focused startup-evidence gaps that the reused tests leave.

---

## 1. Current baseline

| Check | Command | Expected |
|---|---|---|
| Full suite | `& .\.venv\Scripts\python.exe -m pytest -q` | 206 passed |
| Architecture validator | `& .\.venv\Scripts\python.exe tools\architecture_validator.py` | 0 findings |
| Provenance | `& .\.venv\Scripts\python.exe tools\provenance_check.py --verify-snapshots` | 0 findings; 29 entries; 1,397 snapshot files verified |

The implementation must not reduce the 206 passing tests. The only permitted change to an existing tracked test is the DV-1 provenance literal (`tests/tools/test_provenance_check.py` line 175). The reused tests are new to this repository; relative to their sources, the non-import edits are the two `E-2 required` literal edits of the approved RT-001 edit inventory (rows 98 and 100) in `tests/desktop/system/test_startup_manager.py` (source `7485b60:tests/test_startup_manager.py`; see §3 and `03_FILE_STRUCTURE.md` §3.1). The plan defines **36 test IDs** (14 reused + 13 UI + 5 boundary/repository + 4 new startup-evidence). Expected post-implementation total: at least **240 pytest tests** (206 + 34 new pytest functions; `M1-T-BND-001` is an existing baseline test and `M1-T-BND-004` is the provenance command). The exact count is recorded at G2 because parameterization may raise it.

## 2. Test environment

- Offscreen Qt: `tests/qt_app.py` sets `QT_QPA_PLATFORM=offscreen` and provides `APPLICATION`.
- Configuration and logs use `tmp_path`; no test writes to `%LOCALAPPDATA%` or the repository.
- `LogManager` tests use a `StringIO` stream and a temporary log directory.
- No wall-clock sleeps. Startup is synchronous; the event loop is not run except where the entry-point test doubles it.
- No real EREN, integration, workspace, mission, network, or external application.

## 3. Reused startup and entry-point tests

These are the 14 deferred RT-001 tests, carried from `7485b60` with import-path edits and the two E-2 literal edits: row 100 in `M1-T-009`, and row 98, the `caplog` capture scope in `M1-T-005`, which changes no assertion.

| ID | Test (destination) | Scenario | Req / contract |
|---|---|---|---|
| `M1-T-001` | `tests/desktop/system/test_startup_manager.py::test_startup_order` | Asserts the journal `log.configure` -> `config.load` -> `log.apply_settings` -> `metadata.apply` -> `theme.load` -> `window.create`; lifecycle `RUNNING` when metadata is applied and when the theme loads; the theme receives the context `ConfigManager`; the metadata values. It does **not** journal `RuntimeBootstrap` construction or `Runtime.start()`; `RUNNING` at metadata shows the Runtime started before metadata, and `M1-T-008` shows the bootstrap call and its collaborators. | `ST-2`, `FR-020` |
| `M1-T-002` | `...::test_successful_start_records_status_and_runtime` | Asserts `started=True`, `error is None`, and `runtime.state().state == "Running"`; after shutdown, lifecycle is `Stopped`. It does **not** assert `stage`, `accepting_work`, or `health()`. | `ST-2`, `FR-020` |
| `M1-T-003` | `...::test_second_start_raises` | A second `start()` raises `ApplicationStartupError` | `ST-1` |
| `M1-T-004` | `...::test_start_after_failure_also_raises` | A failed start still prevents a retry | `ST-1` |
| `M1-T-005` | `...::test_configuration_failure_is_recorded_logged_shut_down_and_chained` | Asserts the original error is the cause and is retained in `startup_status().error`, `started=False`, `theme.load`/`log.apply_settings` did not run, cleanup saw active handlers, and the log contains "startup failed". It does **not** assert `stage` or the failing-stage text; `M1-T-017` supplies those. | `ST-3`, `SM-1`, `SM-3` |
| `M1-T-006` | `...::test_failure_after_runtime_start_stops_runtime` | A theme failure after Runtime start raises `ApplicationStartupError` chaining the `ValueError`; lifecycle ends `Stopped`; logger handlers are removed. It does **not** count shutdown invocations or cleanup runs; `M1-T-017` supplies the run-once evidence for this failure path. | `ST-3`, `SM-2` |
| `M1-T-007` | `...::test_about_to_quit_runs_shutdown_once` | Asserts `aboutToQuit.slots == [shutdown]` and that one emission shuts down. It does **not** emit a second time; `M1-T-018` supplies the double-emission no-op evidence. | `ST-4`, `SM-1` |
| `M1-T-008` | `...::test_context_member_list_is_passed_to_bootstrap` | Bootstrap receives the exact ApplicationContext collaborators and `members=()` | `ST-5`, `AC-5` |
| `M1-T-009` | `...::test_error_is_defined_beside_the_startup_manager` | `ApplicationStartupError.__module__` is `desktop.system.startup_manager`; `__name__` is not `RuntimeError`. This is the one reused test that needs a non-import string edit (baseline asserts `core.startup.startup_manager`). | `FR-024`, C4 |
| `M1-T-010` | `tests/desktop/system/test_application_bootstrap.py::test_main_creation_order_event_loop_and_shutdown` | `main()` creates `QApplication`, `ApplicationContext`, `StartupManager` in order; runs `exec()`; returns its code; shuts down | `MP-1`, `MP-2`, `MP-4` |
| `M1-T-011` | `...::test_main_returns_one_on_startup_error_and_still_shuts_down` | Startup error returns `1`; `exec()` is not called; shutdown runs | `MP-3`, `MP-4` |
| `M1-T-012` | `...::test_main_shuts_down_when_startup_manager_construction_fails` | Construction failure still runs shutdown in `finally` | `MP-4` |
| `M1-T-013` | `...::test_main_shuts_down_when_the_event_loop_raises` | An exception from `exec()` still runs shutdown | `MP-4` |
| `M1-T-014` | `...::test_production_composition_runs_and_shuts_down_once` | Real `ThemeManager` and `WindowManager`; Runtime reaches `Running`; lifecycle is `Running`; window is visible; after close/quit/shutdown lifecycle is `Stopped` and handlers are empty. It does **not** assert `health()` or `accepting_work`; `M1-T-016` supplies those. | `FR-001`, `FR-020`, `MP-1` to `MP-4` |

### 3.1 New startup-evidence tests (no baseline source)

File: `tests/desktop/system/test_startup_evidence.py`. These tests close the gaps that the reused tests leave; they do not change the reused files.

| ID | Scenario | Expected | Req / AC |
|---|---|---|---|
| `M1-T-015` | Successful `StartupManager.start()` | `startup_status().stage == "running"`, `started is True`, `error is None` | `AC-3`, `ST-2` |
| `M1-T-016` | Successful start with the empty V1 member list | `runtime.state().state == "Running"`; `runtime.state().accepting_work is True`; `runtime.health().status is OverallStatus.HEALTHY`; `health().members == ()` | `AC-4`, `ST-2`, `ST-5` |
| `M1-T-017` | Fail after Runtime start by injecting a raising theme; a counting cleanup callback is registered before `start()` | `startup_status().stage == "failed"`, `started is False`, the original error is retained, the log contains the failing stage (`"loading theme"`), and the cleanup count is 1 | `AC-6`, `ST-3`, `SM-1` |
| `M1-T-018` | After a successful `start()`, register a counting cleanup callback and wrap `context.log_manager.shutdown` with a counter; emit `aboutToQuit` twice | The shutdown **sequence** runs once: cleanup count 1, `LogManager.shutdown()` count 1, lifecycle `Stopped`, no exception from the second emission. `ShutdownManager.shutdown()` is invoked once per emission (twice) because the bound method is the connected slot; the test must **not** assert a single invocation. | `AC-7`, `ST-4`, `SM-1` |

Corroborating existing foundation tests (already in the 206-test baseline, not new):

- `tests/desktop/system/runtime/test_runtime_health.py::test_empty_member_list_is_healthy_while_running` — an empty-member Runtime is `HEALTHY` while running.
- `tests/desktop/system/test_shutdown_manager.py::test_later_shutdown_calls_do_nothing` — repeated `shutdown()` calls produce one sequence.

## 4. Theme tests

File: `tests/desktop/ui/test_theme_manager.py`.

| ID | Scenario | Expected | Req |
|---|---|---|---|
| `M1-T-UI-001` | Config `{"name": "KYRON Dark", "mode": "Dark"}` | `name == "KYRON Dark"` | `M1-FR-001` |
| `M1-T-UI-002` | Config `{"name": "Cyberpunk Neon", "mode": "Dark"}` | Normalized to `KYRON Dark` | `M1-FR-001` |
| `M1-T-UI-003` | Config `{"name": "Unknown", "mode": "Dark"}` | `ThemeValidationError` | `M1-FR-001` |
| `M1-T-UI-004` | Config `{"name": "KYRON Dark", "mode": "Light"}` | `ThemeValidationError` | `M1-FR-001` |
| `M1-T-UI-005` | `theme` not an object; empty name; empty mode; whitespace-only name | `ThemeValidationError` in each case | `M1-FR-001` |
| `M1-T-UI-006` | No config manager, or no `theme` mapping | Official name; `Dark` default | `M1-FR-001` |
| `M1-T-UI-007` | `get("window")`, `get("theme_name")`, unknown key | Background `#000109`; official name; default returned | `M1-FR-001` |

## 5. Window tests

File: `tests/desktop/ui/test_window_manager.py`.

| ID | Scenario | Expected | Req |
|---|---|---|---|
| `M1-T-UI-008` | Config title `KYRON Test`, width `1024`, height `768` | `window.windowTitle() == "KYRON Test"`; `width() == 1024`; `height() == 768` | `M1-FR-002` |
| `M1-T-UI-009` | Create window with a valid theme | `window` is not `None`; central widget is `MainWindow`; `window.isVisible()` is true | `M1-FR-002` |
| `M1-T-UI-010` | Theme background `#000109`; `window.maximize=True` | Stylesheet contains `#000109`; `window.isMaximized()` is false | `M1-FR-002`, `RQ-1` |

## 6. Main-window tests

File: `tests/desktop/ui/test_main_window.py`.

| ID | Scenario | Expected | Req |
|---|---|---|---|
| `M1-T-UI-011` | `MainWindow()` | Is a `QWidget`; contains a placeholder label with text `KYRON` | `M1-FR-003` |
| `M1-T-UI-012` | Inspect `MainWindow` attributes | No `sidebar`, `workspace_host`, `workspace_manager`, `navigation_manager`, `workspace_service`, `mission_panel`, `unified_input`, or `status_bar` | `M1-FR-003` |

## 7. Splash test

File: `tests/desktop/test_boot_foundation_boundaries.py` (location added in 1.0.2, MAJ-2; subject to AA review).

| ID | Scenario | Expected | Req |
|---|---|---|---|
| `M1-T-UI-013` | Automated AST/source scan of `main.py`, `desktop/system/startup_manager.py`, and `desktop/ui/**` | No `QSplashScreen` import or call, no splash module, and no splash symbol in the startup path; `M1-T-BND-005` separately asserts the shipped `startup.show_splash` remains `True` | `M1-FR-004` |

`M1-T-UI-013` is an automated source test, not a prose review: it parses the listed files with `ast` and fails on any `QSplashScreen` reference or splash construction. The absence of a splash is also confirmed by the manual Windows check.

## 8. Boundary and repository tests

File for the new tests (`M1-T-BND-002`, `M1-T-BND-003`, `M1-T-BND-005`): `tests/desktop/test_boot_foundation_boundaries.py`. `M1-T-BND-001` is an existing test and `M1-T-BND-004` is a command; neither adds a file.

| ID | Scenario | Expected | Req |
|---|---|---|---|
| `M1-T-BND-001` | Existing `tests/desktop/system/runtime/test_runtime_boundaries.py::test_runtime_imports_only_the_standard_library_and_itself`, parametrized over every `.py` file under `desktop/system/runtime/` (including `bootstrap.py`); **no new test function** | Each file imports only the standard library and `desktop.system.runtime`; no `PyQt6`; no `desktop.system.application_context`; the existing test passes unchanged | `FR-015` |
| `M1-T-BND-002` | Walk `eren/`, `integrations/`, `desktop/workspaces/`, `desktop/mission_manager/` | Only empty `__init__.py` files; no implementation added | `M1-FR-005` |
| `M1-T-BND-003` | AST scan of `main.py`, `desktop/system/startup_manager.py`, `desktop/ui/**` | Criteria `C-1` to `C-7` in §8.1: no `eren`/`integrations` imports; no relative or dynamic imports; no service registration; no cleanup registration; no second container or direct Runtime construction; the only Runtime member list is `context.runtime_members()` | `M1-FR-005` |
| `M1-T-BND-004` | `tools/provenance_check.py --verify-snapshots` | 0 findings; 39 entries; snapshots verified | `M1-FR-006` |
| `M1-T-BND-005` | Read `config/settings/settings.json` | `theme.name == "Cyberpunk Neon"`; `startup.show_splash is True`; `version == "0.0.2"`; no unrelated change | `M1-FR-004` |

`M1-T-BND-005` is an intentional guard against silent configuration changes. If a later package changes these values, it updates this test in its own specification.

### 8.1 `M1-T-BND-003` AST criteria (1.0.2, MIN-6)

Scanned files: `main.py`, `desktop/system/startup_manager.py`, and every `*.py` file under `desktop/ui/` (recursive). Each file is parsed with `ast.parse` and never imported. The test fails, naming the file and line, if any criterion is violated.

| ID | Criterion | AST check |
|---|---|---|
| `C-1` | No `eren` or `integrations` import | No `ast.Import` alias and no `ast.ImportFrom` module whose first dotted component is `eren` or `integrations` |
| `C-2` | No relative import | No `ast.ImportFrom` with `level > 0` |
| `C-3` | No dynamic import | No `ast.Import`/`ast.ImportFrom` of `importlib`; no `ast.Call` whose function is the name `__import__` |
| `C-4` | No service registration | No `ast.Call` whose function is an `ast.Attribute` named `register` |
| `C-5` | No cleanup registration | No `ast.Call` whose function is an `ast.Attribute` named `register_cleanup` (Module 1 registers no application cleanup; `02_ARCHITECTURE.md` §9) |
| `C-6` | No second container and no direct Runtime construction | No `ast.Call` whose function is the name (or attribute) `ServiceContainer` or `Runtime` |
| `C-7` | No Runtime member added | No assignment to a target named or attributed `runtime_members` or `_runtime_members`. `RuntimeBootstrap(...)` is called exactly once across the scanned files, in `desktop/system/startup_manager.py`, and its `members=` keyword value is a call to the attribute `runtime_members` with no arguments (`context.runtime_members()`) |

These criteria are verified against the reused `7485b60:core/startup/startup_manager.py` and `7485b60:main.py` text: both satisfy `C-1` to `C-7` after the import-path edits (one `RuntimeBootstrap(...)` call with `members=context.runtime_members()`; no `register`, `register_cleanup`, `ServiceContainer`, or `Runtime` call). The criteria are a specification proposal for AA review; the test is not yet implemented or run.

## 9. Test-to-acceptance mapping

| Acceptance criterion | Test IDs / evidence | What actually proves it |
|---|---|---|
| `AC-1` | `M1-T-010` | Creation order and event-loop call |
| `AC-2` | `M1-T-001`; corroborated by `M1-T-008` | Journal order `log.configure` -> `config.load` -> `log.apply_settings` -> `metadata.apply` -> `theme.load` -> `window.create`; lifecycle `RUNNING` at metadata and theme (Runtime started before metadata); `M1-T-008` shows `RuntimeBootstrap` called with the exact collaborators. The position of `RuntimeBootstrap` construction relative to `log.apply_settings` is not journaled (`08_RISKS.md` `AA-5`) |
| `AC-3` | `M1-T-015` | `stage="running"`, `started=True`, `error=None` after a successful start |
| `AC-4` | `M1-T-016`; corroborated by `test_empty_member_list_is_healthy_while_running` | `state="Running"`, `accepting_work=True`, `health()==HEALTHY`, empty members |
| `AC-5` | `M1-T-008` | Exact collaborators and `members=()` |
| `AC-6` | `M1-T-005`, `M1-T-006`, `M1-T-017` | `M1-T-005` (failure before Runtime): cause chained and retained, `started=False`, one cleanup run while logging was still open (`cleanup_states == [True]`), "startup failed" logged. `M1-T-006` (failure after Runtime start): cause chained, lifecycle `Stopped`, handlers removed. `M1-T-017` (failure after Runtime start): `stage="failed"`, failing stage logged, cleanup count 1 |
| `AC-7` | `M1-T-007`, `M1-T-018`; corroborated by `test_later_shutdown_calls_do_nothing` | One `aboutToQuit` slot (the bound `ShutdownManager.shutdown`); two emissions invoke it twice and the shutdown sequence (cleanup, `LogManager.shutdown()`) runs once |
| `AC-8` | `M1-T-012` | Shutdown in `finally` on construction failure |
| `AC-9` | `M1-T-010`, `M1-T-011` | Returns the event-loop exit code (`7` pass-through proven); `1` on startup error |
| `AC-10` | `M1-T-UI-003`, `M1-T-UI-004`, `M1-T-UI-005`, `M1-T-UI-008`, `M1-T-UI-009`, `M1-T-UI-010`, `M1-T-014`, `M1-T-006` | Real `ThemeManager` rejects invalid theme; window title/size/background/central widget; a theme-load failure aborts startup |
| `AC-11` | `M1-E-001`, `M1-E-002`, `M1-E-003`, `M1-E-004` | Full suite, validator, provenance, dependency review (see §12) |
| `AC-12` | `M1-T-BND-002`, `M1-T-BND-003` | Empty excluded folders; no forbidden import/service/member |
| `AC-13` | `M1-T-UI-001` to `M1-T-UI-007` | Official name, alias, unsupported name, non-Dark mode, malformed theme, defaults, background |
| `AC-14` | `M1-T-UI-013`, `M1-T-BND-005` | Automated no-splash scan; shipped settings unchanged |
| `AC-15` | `M1-T-UI-011`, `M1-T-UI-012` | Placeholder label; no shell API |

## 10. Manual verification

On Windows, from the repository root:

```powershell
& .\.venv\Scripts\python.exe main.py
```

Expected:

1. The main window appears with title `KYRON` and size 1400 x 850 (from the shipped settings).
2. No splash screen appears.
3. The window closes cleanly.
4. The process exit code is `0` on a normal close. `M1-T-010` separately proves that `main()` returns the event-loop code by passing through `7`; `0` is not hard-coded.
5. A log file exists under `%LOCALAPPDATA%\KYRON\logs` and contains the startup completion line.
6. Running again writes to the same log location and does not create files in the repository.

A failure to start should return exit code `1`; the shipped configuration must not be edited to force this. The automated failure tests cover the exit path.

## 11. Evidence

At G2 close-out, record:

- the full pytest summary line and count;
- the architecture validator output;
- the provenance checker output and entry count;
- the list of new tests and their pass status;
- the manual check result;
- confirmation that `config/settings/settings.json` is unchanged;
- confirmation that `eren/`, `integrations/`, `desktop/workspaces/`, and `desktop/mission_manager/` are still empty;
- the exact pytest count and the evidence identifiers below.

## 12. Evidence designations

These identifiers separate automated checks from review evidence. They are referenced by `AC-11`, `M1-FR-005`, `M1-FR-006`, and `M1-FR-007`.

| ID | Evidence | Kind | Pass condition |
|---|---|---|---|
| `M1-E-001` | Full pytest suite (`python -m pytest -q`) | Automated command | Existing 206 pass; new tests pass; exact total recorded (expected at least 240) |
| `M1-E-002` | `python tools/architecture_validator.py` | Automated command | 0 findings; note that `main.py` is outside the validator and is covered by `M1-T-BND-003` |
| `M1-E-003` | `python tools/provenance_check.py --verify-snapshots` (the check defined as `M1-T-BND-004`) | Automated command | 0 findings; 39 entries; 1,397 snapshot files verified (count may grow only if a snapshot is intentionally added, which this package does not do) |
| `M1-E-004` | Dependency compliance review: diff `pyproject.toml`, `requirements.txt`, `requirements-dev.txt`; inspect new imports | Review evidence (manual diff + review) | No dependency declaration changed; new imports use only the standard library, PyQt6, or existing project modules |

`M1-E-004` is intentionally review-only. The package forbids changing the dependency files, so a hash-pinning test would be brittle and would duplicate the review; the recorded diff is the evidence. This is consistent with `M1-FR-007` being a review-only requirement.
