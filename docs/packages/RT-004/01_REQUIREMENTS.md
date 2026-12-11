# RT-004 (Proposed) - Requirements

**Status:** DRAFT - FOR ARCHITECTURE AUTHORITY SPECIFICATION REVIEW. Not approved. No implementation authorized.
**Version:** 1.0.3 (ODR-alignment draft)
**Date:** 2026-12-10 (revision of the 2026-12-10 1.0.2 draft)

This document traces the package to the approved RT-001 requirements and contracts, then states only the additional requirements the minimal desktop shell needs. It does not restate or amend the approved RT-001 text. Where this document and an approved source differ, the approved source governs.

---

## 1. Inherited requirements

`FR-020` and `FR-021` are the deferred RT-001 requirements this package implements. The constraints around them are inherited and must remain satisfied.

| Requirement | Approved source | What Module 1 must preserve | Contract | RT-001 test |
|---|---|---|---|---|
| **FR-020 StartupManager** | RT-001 `01_REQUIREMENTS.md`; `11_COMPOSITION_CONTRACTS.md` §4 | One startup run; exact order; failure recording, logging, shutdown, chained error; `aboutToQuit` connection; the ApplicationContext-composed member list (empty in V1) | `ST-1` to `ST-5` | `T-035` |
| **FR-021 `main.py`** | RT-001 `01_REQUIREMENTS.md`; `11_COMPOSITION_CONTRACTS.md` §5 | Create `QApplication`, `ApplicationContext`, `StartupManager` in that order; run the event loop; return its exit code; return `1` on startup error; always shut down in `finally` | `MP-1` to `MP-4` | `T-036` |
| **FR-001 Composition** | RT-001; ADR-009 | `main.py` is the production entry; `ApplicationContext` and `StartupManager` are the production composition and startup path; `RuntimeBootstrap` is not an alternate entry | - | `T-001`, `T-036` |
| **FR-004 One-time initialization** | RT-001; ADR-009 | `StartupManager` configures logging and loads configuration once per launch; `RuntimeBootstrap` repeats neither | - | `T-005` |
| **FR-006 Lifecycle ownership** | RT-001; ADR-009 | Runtime alone drives `LifecycleManager`; `StartupManager` and `ApplicationContext` own application startup status | - | `T-006` |
| **FR-013 Shutdown orchestration** | RT-001; Decision §7; Addendum B | `ShutdownManager` runs `Runtime.stop()` at most once if a Runtime exists, then cleanup, then `LogManager.shutdown()` last, exactly once | `SM-1` to `SM-7` | `T-011`, `T-013`, `T-022`, `T-034` |
| **FR-014 Production LogManager** | RT-001; NA-7, NA-7a | Two-stage logging; logs to `%LOCALAPPDATA%\KYRON\logs`; no change to the implementation | `LM-1` to `LM-5` | `T-037` |
| **FR-015 Boundaries** | RT-001; ADR-009 | Runtime and RuntimeBootstrap import no Qt, UI, desktop, or EREN code; they never import `ApplicationContext` | - | `T-016` |
| **FR-018 ApplicationContext** | RT-001; ADR-009; G-1 | `ApplicationContext` remains the composition root; it owns the container, shared managers, shutdown manager, metadata, and startup status; it has no lifecycle behaviour of its own | RT-001 `AC-1` to `AC-7` | `T-032` |
| **FR-023 Threading** | RT-001; C-1, C-2 | Startup, Runtime, and shutdown run on the Runtime owner thread; no worker threads are added | - | `T-041` |
| **FR-024 Error model** | RT-001; C4 | `ApplicationStartupError` stays in `desktop/system/startup_manager.py`; no built-in shadowing; no new global exception hierarchy | - | `T-042` |

The inherited acceptance constraints that apply directly are:

- RT-001 `AC-5`: metadata is applied once, after Runtime reaches `Running`.
- RT-001 `AC-6`: application startup status is separate from Runtime health.
- RT-001 `AC-7`: ApplicationContext has no start/stop behaviour.
- `ST-5`: the Runtime member list is the one composed by `ApplicationContext`; V1 is deliberately empty (`NA-5`).

The architecture decisions that constrain this package (ADR-011, treated as controlling per the Owner's authority hierarchy) are:

- `D4` layer boundaries: the validator's import rules still apply; this package adds no cross-layer edge.
- `D5` one EREN facade composed by `ApplicationContext`, not a Runtime member: EREN is excluded here, and the empty member list is preserved.
- `D7` no UCP, event bus, registry framework, or plugin system in V1: none is added.
- `D9` runtime data lives outside the repository: logging stays in `%LOCALAPPDATA%\KYRON`; tests write only to `tmp_path`.
- `D15` threading: startup, Runtime, and shutdown stay on the Qt main thread; no worker is added.
- `D16` logging: `eren`, `integrations`, and `shared` log through standard-library named loggers only; this package adds no handler configuration outside `LogManager`.
- A-4 R6 (V1 Freeze 1.4.0) governs scope and the provenance rule; RT-001 remains the approved foundation.

## 2. Package-specific requirements

These are the only new requirements. They are limited to the minimal shell the startup path needs.

| ID | Requirement | Acceptance |
|---|---|---|
| **M1-FR-001 ThemeManager** | `ThemeManager` loads and validates `theme.name` and `theme.mode` from the loaded configuration. It accepts the official name `KYRON Dark` and the documented legacy alias `Cyberpunk Neon` (case-insensitive, trimmed). It rejects an unsupported name, a non-`Dark` mode, a non-object `theme` value, or an empty name/mode with `ThemeValidationError`. It exposes the active theme name and a minimal window-background value. | `AC-10`, `AC-13` |
| **M1-FR-002 WindowManager** | `WindowManager.create_main_window(config, theme)` creates a `QMainWindow`, applies `window.title`, `window.width`, and `window.height` from configuration, sets a `MainWindow` instance as the central widget, applies the theme background as a stylesheet, and shows the window. It exposes the created window for tests. | `AC-10` |
| **M1-FR-003 MainWindow placeholder** | `MainWindow` is a minimal `QWidget` placeholder. It contains no sidebar, workspace host, workspace manager, navigation manager, mission panel, unified input, status bar, chat, or notification surface. | `AC-15` |
| **M1-FR-004 Splash deferred** | No splash screen is created; the splash screen is deferred to a later V1 package, not V2 (ODR MB-3). `startup.show_splash` remains in the configuration and is read and validated by `ConfigManager`, but Module 1 does not act on it. The settings file is not modified. | `AC-14` |
| **M1-FR-005 No expansion** | No file is added under `eren/`, `integrations/`, `desktop/workspaces/`, or `desktop/mission_manager/`. No service is registered without a consumer. No Runtime member is added. No second container, event bus, UCP, plugin system, or DI framework is introduced. | `AC-12` |
| **M1-FR-006 Provenance** | The provenance record and manifest gain the entries listed in `PROVENANCE_PLAN.md`. The DV-1 maintenance literal in `tests/tools/test_provenance_check.py` is updated to the resulting entry count in the same change. | `AC-11` |
| **M1-FR-007 No new dependencies** | The package uses only Python 3.12.10, PyQt6, and pytest, all already declared. No new runtime or development dependency is added. | `AC-11` |

## 3. Non-functional requirements

- Python 3.12.10 compatible.
- Typed public interfaces with complete type hints (Definition of Done §3, binding per Coding Standard v0.3.5 §4). No `Any` in new public signatures; where a value is heterogeneous or opaque, `object` is used (`ThemeManager.get`, the `theme` parameter of `WindowManager.create_main_window` and of the `_Windows` protocol). The existing `ConfigManager.get(key, default: Any) -> Any` in a protected file is unchanged and is not a new signature.
- Deterministic startup and shutdown; tests must not depend on wall-clock timing.
- No Qt import in `desktop/system/runtime/**` or `desktop/system/runtime/bootstrap.py`.
- No logger handler configuration outside `LogManager`.
- No use of the repository for logs, memory, indexes, or queues (ADR-011 D9).
- No `TODO`, `FIXME`, or placeholder implementation markers in production files.
- No change to the existing 206 tests except the DV-1 provenance literal update (`tests/tools/test_provenance_check.py` line 175). The reused tests are new to this repository; relative to their sources, the non-import edits are the two `E-2 required` literal edits of the approved RT-001 edit inventory (`RT-001_EDIT_INVENTORY_r2.tsv` rows 98 and 100), both in `tests/desktop/system/test_startup_manager.py` (source `7485b60:tests/test_startup_manager.py`): line 162, the `caplog` logger name, and line 250, the `__module__` assertion in `test_error_is_defined_beside_the_startup_manager` (`M1-T-009`).

## 4. Traceability table

| Package requirement | Approved source | Contract | Test IDs / evidence |
|---|---|---|---|
| `FR-020` / `ST-1` to `ST-5` | RT-001 | Startup contracts | `M1-T-001` to `M1-T-009`, `M1-T-015` to `M1-T-018` |
| `FR-021` / `MP-1` to `MP-4` | RT-001 | Entry-point contracts | `M1-T-010` to `M1-T-014` |
| `FR-013` / `SM-1` to `SM-7` | RT-001 | Shutdown contracts | `M1-T-007`, `M1-T-011`, `M1-T-012`, `M1-T-014`, `M1-T-018` |
| `FR-014` / `LM-1` to `LM-5` | RT-001 | Logging contracts | `M1-T-001`, `M1-T-005`, `M1-T-014`, `M1-T-017` |
| `FR-018` / RT-001 `AC-1` to `AC-7` | RT-001 | Composition contracts | `M1-T-002`, `M1-T-008`, `M1-T-014`, `M1-T-016` |
| `FR-015` | RT-001 | Runtime boundary | `M1-T-BND-001` (existing test; `06_TEST_PLAN.md` §8) |
| `M1-FR-001` | Owner direction 2026-12-09; RT-001 relocation mapping; baseline theme behavior | Theme selection | `M1-T-UI-001` to `M1-T-UI-007` |
| `M1-FR-002` | Owner direction 2026-12-09; inspection findings | Window creation | `M1-T-UI-008` to `M1-T-UI-010` |
| `M1-FR-003` | Owner direction 2026-12-09; inspection findings | Minimal placeholder | `M1-T-UI-011`, `M1-T-UI-012` |
| `M1-FR-004` | Owner direction 2026-12-09 | Splash deferral | `M1-T-UI-013`, `M1-T-BND-005` |
| `M1-FR-005` | A-4 R6; ADR-011 D5, D7, D15; RT-001 NA-5 | No expansion | `M1-T-BND-002`, `M1-T-BND-003`, `M1-E-002` |
| `M1-FR-006` | V1 Freeze 1.4.0 rule 11; DV-1 §4 | Provenance | `M1-T-BND-004`, `M1-E-003` |
| `M1-FR-007` | V1 Freeze 1.4.0 §4.2; Coding Standard v0.3.5 | Dependencies | `M1-E-004` (review evidence) |

`M1-E-001` to `M1-E-004` are evidence designations, not test functions; `06_TEST_PLAN.md` §12 defines them. `M1-FR-007` is deliberately review-only: the package forbids changing `pyproject.toml` or the requirement files, so a test that hard-codes their current hashes would duplicate the review and become brittle. The evidence is a recorded diff showing no dependency declaration changed.

`M1-T-001`, `M1-T-002`, `M1-T-005`, `M1-T-006`, `M1-T-007`, and `M1-T-014` are reused tests whose assertions are narrower than the acceptance criteria they support. The additional evidence for `AC-3`, `AC-4`, `AC-6`, and `AC-7` is carried by `M1-T-015` to `M1-T-018`; `AC-2` is supported by `M1-T-001` with `M1-T-008` as corroboration and one residual item (`08_RISKS.md` `AA-5`). The mapping is stated in `06_TEST_PLAN.md` §9 and `07_ACCEPTANCE_CRITERIA.md`.

**Source of the package-specific requirements (1.0.3).** The rows above cite "Owner direction 2026-12-09". The Project Owner confirmed on 2026-12-10 that this is the same direction relayed that day, and confirmed its scope (FR-020/FR-021, `startup_manager.py`, `main.py`, the 14 deferred tests, minimal `ThemeManager`, `WindowManager`, `MainWindow`) and the splash target (a later V1 package). It is captured in the draft Owner Decision Record — Module 1 Package Boundary (`docs/governance/drafts/OWNER_DECISION_RECORD_MODULE_1_PACKAGE_BOUNDARY_2026-12-10_DRAFT.md`), pending Architecture Authority review and Owner approval (OD-D). *(Corrected in 1.0.3: version 1.0.2 said the direction appears in `docs/KYRON_V1_MASTER_CONTEXT.md`; it does not.)* Until OD-D, the traceability to it remains provisional, and its "one package" element still conflicts with in-effect records (`08_RISKS.md` `OD-3`).

## 5. Requirements not carried forward

The full desktop shell, workspaces, design system, EREN, integrations, missions, notifications, tray, and splash are not requirements of this package. They remain in their own approved or future V1 packages; they are not V1 removals. Their exclusion is recorded in `PROVENANCE_PLAN.md`; nothing is removed silently.

Rule 12 of A-4 R6 requires a Functionality Register entry for every source behaviour not carried over into **V1**, with Owner approval. This package does not remove a V1 capability: the UI exclusions are later V1 packages, and `7485b60` contains no splash implementation (only the `startup.show_splash` configuration key). No rule-12 entry is therefore triggered. If any excluded behaviour is later moved to **V2**, a `docs/governance/FUNCTIONALITY_REGISTER.md` entry with Owner approval is required, and the `docs/governance/**` protection in `03_FILE_STRUCTURE.md` §4 would need an explicit carve-out for that register update.

## 6. Open requirement questions

| ID | Question | Disposition |
|---|---|---|
| `RQ-1` | Should `window.maximize` be applied in Module 1? | No. RT-001 and the inspection report require title, width, and height only. The setting remains validated and unused; the desktop shell package may use it. |
| `RQ-2` | Should `startup.show_splash` be removed or set to `false`? | No. The Owner deferred splash; Module 1 does not change configuration. The setting is validated and ignored. |
| `RQ-3` | Which window background value does the minimal theme use? | The baseline `surface.background` design-token value `#000109`, as a single temporary adapter value. The full design system remains out of scope. This is an Architecture Authority review item (AA-1); the wording is "baseline design-token value", not "approved design system". |
