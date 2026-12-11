# RT-004 (Proposed) - Acceptance Criteria

**Status:** DRAFT - FOR ARCHITECTURE AUTHORITY SPECIFICATION REVIEW. Not approved. No implementation authorized.
**Version:** 1.0.3 (ODR-alignment draft)
**Date:** 2026-12-10 (revision of the 2026-12-10 1.0.2 draft)

`AC-1` to `AC-12` preserve the acceptance criteria from the Module 1 inspection report supplied as input to this review; they were re-checked against RT-001 and the approved contracts. The inspection report is an input artifact, not an approved authority document, so these criteria are restated here for specification review rather than cited by reference. `AC-13` to `AC-15` add the Owner-approved splash and minimal-UI constraints. Every criterion is testable and maps to `06_TEST_PLAN.md`.

The mapping states what the test actually proves. Where a reused baseline test asserts less than the criterion, a new test carries the missing clause (`M1-T-015` to `M1-T-018`), or the criterion is narrowed. Version 1.0.0 overstated `AC-3`, `AC-4`, `AC-6`, and `AC-7`. Version 1.0.2 further narrows `M1-T-001` and `M1-T-006`, adds logging settings to `AC-2`, and states `AC-6` and `AC-7` as "the shutdown sequence runs once" rather than "`shutdown()` is called once".

---

## 1. Acceptance criteria

| ID | Criterion | Test |
|---|---|---|
| `AC-1` | `main()` creates `QApplication`, `ApplicationContext`, and `StartupManager` in that order, then runs the event loop. | `M1-T-010` |
| `AC-2` | Startup order is exactly: logging configuration -> configuration load -> logging settings -> `RuntimeBootstrap` -> `Runtime.start()` -> metadata -> theme -> window (`ST-2`). Runtime reaches `Running` before metadata, theme, and window. | `M1-T-001`; corroborated by `M1-T-008`; residual item `AA-5` (`08_RISKS.md`) |
| `AC-3` | After `StartupManager.start()`, `ApplicationContext.startup_status()` is `stage="running"`, `started=True`, `error=None`. | `M1-T-015` |
| `AC-4` | `startup.runtime.state()` is `Running` with `accepting_work=True`; `health().status` is healthy for the empty member list. | `M1-T-016`; corroborated by the existing `test_empty_member_list_is_healthy_while_running` |
| `AC-5` | `RuntimeBootstrap` receives the exact `ApplicationContext` collaborators (`config_manager`, `log_manager`, `services`, `lifecycle_manager`) and `members=()`, with no fallback objects. | `M1-T-008` |
| `AC-6` | On a startup failure, status is `stage="failed"` with the original error, the error is logged with the failing stage, the shutdown sequence runs once (the failure path invokes `ShutdownManager.shutdown()`, and a registered cleanup callback runs exactly once), and `ApplicationStartupError` is raised chaining the cause. | `M1-T-005`, `M1-T-006`, `M1-T-017` |
| `AC-7` | `QApplication.aboutToQuit` is connected to `ShutdownManager.shutdown` exactly once (one slot). Each emission invokes `shutdown()`; the first runs the shutdown sequence and any later invocation is a no-op, so the sequence (cleanup callbacks, Runtime stop, `LogManager.shutdown()`) runs exactly once in total. | `M1-T-007`, `M1-T-018`; corroborated by the existing `test_later_shutdown_calls_do_nothing` |
| `AC-8` | `main()` always calls shutdown in `finally`, including when `StartupManager` construction itself fails. | `M1-T-012` |
| `AC-9` | `main()` returns the event-loop exit code (`0` on a normal close) and `1` on `ApplicationStartupError`. | `M1-T-010`, `M1-T-011` |
| `AC-10` | The window uses `window.title`, `window.width`, and `window.height` from configuration; the theme background is applied; a theme validation or theme-load failure aborts startup instead of leaving a partially started app. | `M1-T-UI-003`, `M1-T-UI-004`, `M1-T-UI-005`, `M1-T-UI-008`, `M1-T-UI-009`, `M1-T-UI-010`, `M1-T-014`, `M1-T-006` |
| `AC-11` | Existing 206 tests still pass; new startup/entry-point/UI/boundary/evidence tests pass; the architecture validator reports 0 findings; the provenance checker reports 0 findings and the expected entry count; dependency declarations are unchanged. | `M1-E-001`, `M1-E-002`, `M1-E-003`, `M1-E-004` |
| `AC-12` | No files are added under `eren/`, `integrations/`, `desktop/workspaces/`, or `desktop/mission_manager/`; no service is registered without a consumer; no Runtime member is added. | `M1-T-BND-002`, `M1-T-BND-003` |
| `AC-13` | `ThemeManager` accepts `KYRON Dark` and the legacy alias `Cyberpunk Neon`, accepts only `Dark` mode, and rejects an unsupported name, a non-Dark mode, a non-object `theme` value, an empty name or mode, and a whitespace-only name with `ThemeValidationError`. | `M1-T-UI-001` to `M1-T-UI-007` |
| `AC-14` | No splash screen is created; `startup.show_splash` remains in the shipped configuration and is validated but not acted on; the settings file is not modified. | `M1-T-UI-013`, `M1-T-BND-005` |
| `AC-15` | `MainWindow` is a minimal placeholder with a single placeholder label and no sidebar, workspaces, chat, mission UI, notifications, or tray. | `M1-T-UI-011`, `M1-T-UI-012` |

## 2. Approval sequence before implementation

These are not implementation acceptance criteria. A-4 R6 §4.5 separates the steps; none of the earlier steps substitutes for a later one.

- [ ] **G1 preparation authorization.** The Project Owner explicitly authorizes preparation of this package specification and names the package ID. The 2026-12-09 Module 1 direction may be recorded as this authorization if the Owner so decides; otherwise a separate G1 record is issued. A-4 R6 §4.5 readiness for G1 requires the ID to be assigned under §4.2 and **listed in the in-effect Package Index**.
- [ ] **Package structure and ID decision (`OD-3`).** The Owner, after Architecture Authority review, records whether the combined Boot & Foundation + minimal-shell package replaces the separate `desktop/ui` and startup packages recorded in Package Index R2 §3, RT-001 G1 record D-2, and Decision Log 1.7.0 ED-018; which ID applies (`RT-004`, a `UIK-<NNN>` ID under AA-09, or a split); and the matching Package Index revision. Not decided by this specification.
- [ ] **Gate-model wording (`OD-4`).** The Owner reconciles the planning documents that describe G1 as implementation authorization with A-4 R6 §4.5, or amends A-4 R6 through the Constitution's procedure. Until then A-4 R6 §4.5 governs.
- [ ] **Specification review.** The Architecture Authority reviews this set (architecture and documentation), including AA-1 to AA-4.
- [ ] **Specification approval.** The Project Owner approves the reviewed set and records its version and SHA-256. The 11-document set is the KPS-equivalent for this package (see `05_IMPLEMENTATION_PLAN.md` §7); the recorded version and SHA-256 are the approved KPS.
- [ ] The package Definition of Ready is satisfied:
  - [ ] approved KPS-equivalent exists with recorded version and SHA-256;
  - [ ] implementation explicitly authorized by the Project Owner;
  - [ ] dependencies satisfied;
  - [ ] files to modify identified;
  - [ ] acceptance criteria defined;
  - [ ] architecture references listed;
  - [ ] reviewer assigned.
- [ ] The V1 Freeze 1.4.0 / A-4 R6 "coding standards finalized" requirement is resolved for this second V1 package. See `08_RISKS.md` `R-6` and `OD-2`. This is an Owner decision, not an assumption for the implementer.
- [ ] **G2 implementation authorization.** Issued separately after the Architecture Authority's gate verification, naming the package ID and approved specification version. Specification review or approval does not authorize implementation.

## 3. Definition of Done

At implementation close-out, the package is not done until:

- every `AC-1` to `AC-15` passes;
- the full suite, validator, provenance checker, and dependency review (`M1-E-001` to `M1-E-004`) pass;
- the provenance record and manifest are complete;
- the `config/settings/settings.json` file is unchanged;
- the EREN, integration, workspace, and mission-manager folders remain empty;
- the Architecture, Code, Testing, and Documentation reviews are complete;
- the Project Owner's merge authorization is given.

## 4. Verification commands

```powershell
& .\.venv\Scripts\python.exe -m pytest -q
& .\.venv\Scripts\python.exe tools\architecture_validator.py
& .\.venv\Scripts\python.exe tools\provenance_check.py --verify-snapshots
```

Expected baseline before implementation: 206 passed; 0 validator findings; 0 provenance findings; 29 entries.

Expected after implementation: all existing tests plus the new tests pass; at least 240 pytest tests (exact count recorded); 0 validator findings; 0 provenance findings; 39 entries (or the approved count). `main.py` is outside the validator and is covered by `M1-T-BND-003`.

## 5. Manual verification

Run `& .\.venv\Scripts\python.exe main.py`. The window must appear with the configured title and size, no splash, and close cleanly with exit code `0` on a normal close. The log must be written under `%LOCALAPPDATA%\KYRON\logs`, not in the repository.
