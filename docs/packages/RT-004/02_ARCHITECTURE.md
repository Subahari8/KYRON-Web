# RT-004 (Proposed) - Architecture

**Status:** DRAFT - FOR ARCHITECTURE AUTHORITY SPECIFICATION REVIEW. Not approved. No implementation authorized.
**Version:** 1.0.3 (ODR-alignment draft)
**Date:** 2026-12-10 (revision of the 2026-12-10 1.0.2 draft)

---

## 1. Position in the approved architecture

The package sits on the approved RT-001 foundation and adds no new architectural pattern.

```text
main.py
  -> QApplication
  -> ApplicationContext (composition root; owns container, config, logging, lifecycle, shutdown)
  -> StartupManager
       -> LogManager.configure()
       -> ConfigManager.load()
       -> LogManager.apply_settings()
       -> RuntimeBootstrap(config, log, services, lifecycle, members=())
       -> Runtime.start()  (Created -> Initializing -> Starting -> Running)
       -> ApplicationContext.apply_application_metadata()
       -> ThemeManager.load()
       -> WindowManager.create_main_window()
  -> QApplication.exec()
  -> aboutToQuit / finally
       -> ShutdownManager.shutdown()
            -> Runtime.stop()
            -> application cleanup
            -> LogManager.shutdown() last
```

This is the RT-001 target flow (`docs/packages/RT-001/00_OVERVIEW.md`), the ADR-009 startup sequence (steps 3-7), and the `ST-2` / `MP-1` to `MP-4` contracts. The order is not changed by this package.

The currently missing pieces are the first and last blocks (`main.py` and the startup orchestrator) and the minimal UI block (`ThemeManager`, `WindowManager`, `MainWindow`). The middle blocks already exist and are reused unchanged.

## 2. Components

### 2.1 `main.py`

Responsibilities:

- Create the `QApplication` with the supplied arguments or `sys.argv`.
- Create exactly one `ApplicationContext` from that application.
- Create `StartupManager(context)`.
- Call `startup.start()` inside a `try` that catches `ApplicationStartupError` and returns `1`.
- On success, return `app.exec()`.
- In the outer `finally`, call `context.shutdown_manager.shutdown()` so shutdown runs even if `StartupManager` construction fails or the event loop raises.

It does not configure logging, load configuration, construct Runtime, create a window, or catch arbitrary exceptions. It does not add a global `sys.excepthook` or Qt message handler; RT-001 does not require one, and adding one would be new architecture.

### 2.2 `desktop/system/startup_manager.py`

Responsibilities:

- Expose `ApplicationStartupError` beside the manager (C4).
- Enforce one `start()` call; a second call raises `ApplicationStartupError` (`ST-1`).
- Connect `context.app.aboutToQuit` to `context.shutdown_manager.shutdown` once (`ST-4`).
- Run the sequence in `ST-2`:
  1. record the stage; `LogManager.configure()`;
  2. record the stage; `ConfigManager.load()`;
  3. `LogManager.apply_settings(config.get("logging", {}))`;
  4. record the stage; build `RuntimeBootstrap` with the exact shared collaborators and `context.runtime_members()`;
  5. attach the Runtime to `ShutdownManager` and `ApplicationContext`;
  6. record the stage; `Runtime.start()`;
  7. record the stage; `ApplicationContext.apply_application_metadata()`;
  8. record the stage; `ThemeManager.load(config)`;
  9. record the stage; `WindowManager.create_main_window(config, theme_manager)`.
- On any failure (`ST-3`): record `stage="failed"` and the original error, log the failing stage and error, call `ShutdownManager.shutdown()` once, and raise `ApplicationStartupError` chained from the original.
- On success: record `stage="running"`, `started=True`, and log completion.
- Expose the constructed Runtime through a read-only `runtime` property.

It accepts optional `theme_manager` and `window_manager` collaborators for tests, defaulting to the real implementations. This is construction injection already present in the approved baseline; it is not a new container or service locator.

It does not:
- load configuration or configure logging more than once;
- create its own container, Runtime, or lifecycle manager;
- add Runtime members (the list is `ApplicationContext.runtime_members()`, empty in V1);
- catch `BaseException` or suppress errors;
- retry startup;
- implement splash or EREN.

### 2.3 `desktop/ui/theme_manager.py`

Minimal theme selection adapter:

- Constants: `OFFICIAL_THEME_NAME = "KYRON Dark"`, `LEGACY_THEME_ALIASES = {"cyberpunk neon": "KYRON Dark"}`, `WINDOW_BACKGROUND = "#000109"`.
- `ThemeValidationError(ValueError)`.
- `ThemeManager(config_manager: ConfigManager | None = None)`.
- `load(config_manager: ConfigManager | None = None) -> None`:
  - read `theme` from the manager, defaulting to `{"name": "KYRON Dark", "mode": "Dark"}` when absent;
  - require the `theme` value to be an object;
  - require non-empty string `name` and `mode`;
  - normalize the name case-insensitively and via the documented alias;
  - reject any name other than `KYRON Dark`;
  - reject any mode other than `Dark` (case-insensitive);
  - set `self.name` to the official name.
- `get(key: str, default: object = None) -> object`: returns the legacy mapping. For `"window"`, returns `{"background": WINDOW_BACKGROUND}`; for `"theme_name"`, returns `self.name`; unknown keys return `default`.
- `name` property/attribute.

The value `#000109` is the **baseline** `surface.background` design-token value, verified in `7485b60:core/constants/design_tokens.py`. It is carried as a single temporary adapter value because the full design-token system and stylesheet system are out of scope. The design-system package will replace this adapter; Module 1 does not establish a second design system. The wording is deliberately "baseline design-token value", not "approved design system": AA-1 is the review item that confirms this use.

The theme manager does not import `core.constants.design_tokens`, a design-token module, the full stylesheet system, icons, animations, or any `eren`/`integrations` code.

### 2.4 `desktop/ui/window_manager.py`

Responsibilities:

- `WindowManager()` holds `self.window: QMainWindow | None = None`.
- `create_main_window(config: ConfigManager, theme: object) -> None`:
  - create a `QMainWindow`;
  - set the title from `config.get("window")["title"]`;
  - resize from `config.get("window")["width"]` and `["height"]`;
  - create `MainWindow()` and set it as the central widget;
  - read the background from `theme.get("window")["background"]`;
  - set a minimal `QMainWindow { background: <value>; }` stylesheet;
  - call `show()`.
- The created window is available through `self.window` for tests and for later packages.

It does not apply `window.maximize`, create a splash, add a sidebar, workspace host, mission panel, chat, notifications, tray, or menu bar.

### 2.5 `desktop/ui/main_window.py`

- `MainWindow(QWidget)` is a minimal placeholder.
- It contains a centered `QLabel` (text `KYRON`) or an equivalent single placeholder widget.
- It exposes no workspace, navigation, mission, chat, search, notification, or status-bar API.
- It is a central widget, not a second `QMainWindow`.

## 3. Ownership and lifecycle

| Concern | Owner | Change in Module 1 |
|---|---|---|
| Composition root | `ApplicationContext` | None; constructed by `main.py` |
| Container | `ApplicationContext` / `ServiceContainer` | None; no registrations |
| Configuration | `ApplicationContext.config_manager` | None; loaded by `StartupManager` |
| Logging | `ApplicationContext.log_manager` | None; configured by `StartupManager` |
| Lifecycle | `Runtime` | None; started by `StartupManager` |
| Shutdown | `ShutdownManager` | None; triggered by `aboutToQuit` and `main.py` `finally` |
| Startup status | `ApplicationContext` | Written by `StartupManager` |
| Theme selection | `ThemeManager` | New minimal adapter |
| Window | `WindowManager` / `MainWindow` | New minimal shell |
| EREN | Future EREN facade package | None; excluded |

No ownership moves. No new singleton, global, service locator, or event bus is introduced.

## 4. Layer and dependency rules

- `main.py` may import `desktop.system.application_context`, `desktop.system.startup_manager`, and PyQt6.
- `desktop/system/startup_manager.py` may import `desktop.system.*`, `desktop.ui.*`, `shared.configuration.config_manager`, and the standard library. It imports no `eren` or `integrations` module.
- `desktop/ui/theme_manager.py` may import `shared.configuration.config_manager` and the standard library. It imports no `eren` or `integrations` module and no `desktop/system/runtime` module.
- `desktop/ui/window_manager.py` and `main_window.py` import PyQt6; they do not import `eren` or `integrations`.
- `desktop/system/runtime/**` and `desktop/system/runtime/bootstrap.py` remain Qt-free and never import `desktop/ui`, `ApplicationContext`, `eren`, or `integrations`.

The architecture validator enforces its V-1 to V-7 rules on the packages and files it scans. It explicitly does **not** scan `main.py` (`tools/architecture_validator.py` docstring: "Not checked: ... main.py"), and `tests/` and `tools/` are exempt from V-2 to V-6. `main.py` is covered by the new AST source scan `M1-T-BND-003` (criteria `C-1` to `C-7` in `06_TEST_PLAN.md` §8.1), not by the validator. The existing `tests/desktop/system/runtime/test_runtime_boundaries.py` enforces the Qt-free Runtime boundary. Module 1 adds the focused boundary tests for the new files but does not duplicate the validator.

## 5. Error handling

- `ApplicationStartupError` is the only new exception class; it lives in `startup_manager.py` (C4).
- `ThemeValidationError` is a `ValueError` local to `theme_manager.py`; it propagates to `StartupManager`, which converts it into `ApplicationStartupError` with the failing stage.
- `ConfigManager`, `LogManager`, `RuntimeBootstrap`, `Runtime`, and `ShutdownManager` keep their existing exceptions and behaviour.
- `ShutdownManager` records failures and does not raise over an earlier startup failure.
- No `except Exception: pass`, no bare `except`, and no error swallowing.
- No global exception hook. The Qt event loop's unhandled exceptions are outside this package's scope.

## 6. Startup status values

The stages recorded by `StartupManager` are:

`configuring logging` -> `loading configuration` -> `bootstrapping runtime` -> `starting runtime` -> `applying application metadata` -> `loading theme` -> `creating main window` -> `running`.

On failure, the stage is `failed` and the error is the original exception. This matches the approved baseline and `AC-3`/`AC-6`.

## 7. Shutdown

- `StartupManager` connects `QApplication.aboutToQuit` to `ShutdownManager.shutdown()` once.
- `main.py` calls `ShutdownManager.shutdown()` in `finally`.
- `ShutdownManager` is idempotent, so the two triggers produce one sequence (`SM-1`, `MP-4`). Each trigger invokes `shutdown()`; only the first invocation runs the sequence, and later invocations return immediately. A second `aboutToQuit` emission likewise invokes `shutdown()` again as a no-op. Tests therefore count sequence effects (cleanup callbacks, `LogManager.shutdown()`), not `shutdown()` invocations (`M1-T-018`).
- The sequence is Runtime stop (if attached), application cleanup, then `LogManager.shutdown()` last (`SM-2`).
- If startup fails before Runtime is attached, Runtime stop is skipped and logging shutdown still runs (`SM-3`).

## 8. Splash handling

`startup.show_splash` remains in `config/settings/settings.json` with its current value `true`. `ConfigManager.validate()` continues to require a boolean. Module 1 does not create a splash screen, does not add a splash module, and does not change the setting. The setting is intentionally inert in this package. The splash screen itself is deferred to a later V1 package, not V2 (ODR MB-3); that package has no ID yet.

The approved baseline `7485b60` contains **no splash implementation**: `git grep -i splash 7485b60` finds the token only in `config/settings/settings.json` and `core/managers/config_manager.py` (the validation path). Deferring splash therefore removes no source behaviour and does not trigger a Functionality Register entry under A-4 R6 rule 12. The splash decision is recorded in `08_RISKS.md`; it is not a new open question.

## 9. EREN handling

EREN is absent from Module 1:

- No `eren` module is imported or created.
- `ApplicationContext.runtime_members()` remains empty; EREN is not added as a Runtime member (`NA-5`).
- No EREN facade, worker, thread, or initialization hook is added.
- `ShutdownManager` gains no EREN cleanup registration.

ADR-011 D5 (one facade, composed by `ApplicationContext`), D15 (workers start after startup), and D16 (standard-library named loggers) remain future constraints. They are not implemented here.

## 10. Configuration handling

Module 1 reads the existing configuration through `ConfigManager`; it does not add, remove, or rename keys.

| Key | Use in Module 1 |
|---|---|
| `application_name` | `ApplicationContext.apply_application_metadata()` |
| `organization_name` | Same; merged default `KYRON` when absent from the shipped file |
| `version` | Same; the shipped file supplies `0.0.2` |
| `window.title` | `WindowManager` |
| `window.width` | `WindowManager` |
| `window.height` | `WindowManager` |
| `window.maximize` | Validated; not applied (deferred) |
| `theme.name` | `ThemeManager`; `Cyberpunk Neon` is a legacy alias for `KYRON Dark` |
| `theme.mode` | `ThemeManager`; only `Dark` accepted |
| `startup.show_splash` | Validated; not used (splash deferred) |
| `logging.level` | `LogManager.apply_settings()` |

The shipped file and `DEFAULT_SETTINGS` differ (theme name, version, absence of `organization_name`). Module 1 does not reconcile them by editing either file. `ConfigManager._merge_defaults()` supplies the missing default at load time, and `ThemeManager` preserves the alias. This is existing behaviour, not a new configuration rule.

## 11. Threading

- Startup, Runtime, and shutdown run on the Qt main thread.
- No worker thread is created.
- The existing owner-thread fault adapter in `ApplicationContext` is unchanged and unused by this package.
- No Qt object is created or touched from a non-Qt thread.
- ADR-011 D15 remains a future constraint for EREN.
