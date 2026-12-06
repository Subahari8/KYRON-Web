# RT-001 — File Structure

**Version:** 1.6.2 (approved architecture baseline)
**Status:** Approved for formal architecture baseline (2026-12-04) — implementation NOT authorized; the file list is confirmed at implementation authorization

## Baseline (integration `main`)

| Path | State on `main` |
|---|---|
| `main.py` | Simple 30-line entry point (QApplication → StartupManager) |
| `core/startup/startup_manager.py` | Simple 49-line version |
| `core/managers/log_manager.py` | Empty file |
| `core/managers/config_manager.py` | Settings-file ConfigManager (committed with UIK-02a) |
| `core/managers/theme_manager.py`, `window_manager.py` | Committed |
| `core/shutdown/__init__.py` | Committed; no `shutdown_manager.py` |
| `core/application_context.py`, `core/service_container.py`, `core/runtime/` | Absent |

## Proposed paths (decision §1 scope)

Paths follow the reference layout; the final list is confirmed when implementation is authorized. Work happens in a dedicated clean worktree created from a recorded baseline commit (OD-1).

| Path | Workstream | Baseline action |
|---|---|---|
| `core/application_context.py` | ApplicationContext, including its private owner-thread fault adapter (C-1; C4) | New |
| `core/service_container.py` | ServiceContainer; defines `ServiceNotFoundError` and `DuplicateServiceError` (C4) | New |
| `core/shutdown/shutdown_manager.py` | ShutdownManager; defines `ShutdownInProgressError` (C4) | New |
| `core/startup/startup_manager.py` | StartupManager restructuring; defines `ApplicationStartupError` (C4) | Modify |
| `main.py` | `main.py` integration | Modify |
| `core/managers/log_manager.py` | Production LogManager | Modify (currently empty) |
| `core/runtime/runtime.py`, `lifecycle.py`, `bootstrap.py`, `health.py` | Runtime, lifecycle, bootstrap, health | New |
| `core/runtime/interfaces/`, `core/runtime/models/`, `core/runtime/exceptions/` | Member interface, state snapshot, errors | New |
| `tests/runtime/`, `tests/test_application_context.py`, `tests/test_service_container.py`, `tests/test_shutdown_manager.py`, `tests/test_startup_manager.py`, `tests/test_log_manager.py`, `tests/test_application_bootstrap.py` | Automated tests (T-001–T-043) | New |

## Reference source (decision §8)

The untracked files in the original checkout (`KYRON/core/runtime/`, `core/application_context.py`, `core/service_container.py`, `core/shutdown/shutdown_manager.py`, the uncommitted `StartupManager`, `main.py`, `LogManager`, and `tests/runtime/` and related tests) are reference material only. They are reworked against the approved contracts, not copied wholesale.

## Boundaries

- Runtime and RuntimeBootstrap import no Qt, UI, theme, window or desktop code, and never import ApplicationContext.
- Runtime has no `restart()`; the lifecycle interface has no `version()` (AD-OI-8).
- ApplicationContext keeps the single canonical container.
- Protected: UIK-02a, UIK-02b, Blender integration and every other package; unrelated uncommitted work in any checkout.
