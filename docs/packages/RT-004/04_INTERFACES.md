# RT-004 (Proposed) - Interfaces

**Status:** DRAFT - FOR ARCHITECTURE AUTHORITY SPECIFICATION REVIEW. Not approved. No implementation authorized.
**Version:** 1.0.3 (ODR-alignment draft)
**Date:** 2026-12-10 (revision of the 2026-12-10 1.0.2 draft)

The signatures below define the public surface this package adds. They follow the approved RT-001 baseline and the existing foundation's naming and typing conventions. Implementations are not authorized by this document.

---

## 1. Entry point - `main.py`

```python
def main(argv: list[str] | None = None) -> int: ...
```

Contract (`MP-1` to `MP-4`):

| ID | Behaviour |
|---|---|
| `MP-1` | Creates `QApplication` first, then `ApplicationContext(app)`, then `StartupManager(context)`, in that order. |
| `MP-2` | On successful startup, calls `app.exec()` and returns its exit code. |
| `MP-3` | On `ApplicationStartupError`, returns `1`. |
| `MP-4` | Calls `context.shutdown_manager.shutdown()` in `finally`; idempotency keeps it to one run. |

The outer `try/finally` encloses `StartupManager` construction, so a construction failure still shuts down. The function does not catch other exceptions.

## 2. Startup orchestration - `desktop/system/startup_manager.py`

```python
class ApplicationStartupError(RuntimeError):
    """KYRON failed to start, or start() was called a second time (ST-1, ST-3)."""


class _Theme(Protocol):
    def load(self, config_manager: ConfigManager | None = None) -> None: ...


class _Windows(Protocol):
    def create_main_window(self, config: ConfigManager, theme: object) -> None: ...


class StartupManager:
    def __init__(
        self,
        context: ApplicationContext,
        *,
        theme_manager: _Theme | None = None,
        window_manager: _Windows | None = None,
    ) -> None: ...

    @property
    def runtime(self) -> Runtime | None: ...

    def start(self) -> None: ...
```

Contract (`ST-1` to `ST-5`):

| ID | Behaviour |
|---|---|
| `ST-1` | `start()` runs once; a second call raises `ApplicationStartupError`. The flag is set before the first step, so a failed start also prevents a retry. |
| `ST-2` | Order: logging configuration -> configuration load -> logging settings -> `RuntimeBootstrap` -> `Runtime.start()` -> metadata -> theme -> main window. Runtime reaches `Running` before metadata, theme, and window. |
| `ST-3` | On any failure: `record_startup_status(stage="failed", error=error)`, log the failing stage and error, call `ShutdownManager.shutdown()`, raise `ApplicationStartupError(...) from error`. |
| `ST-4` | Connect `context.app.aboutToQuit` to `context.shutdown_manager.shutdown` exactly once. |
| `ST-5` | Pass `context.runtime_members()` to `RuntimeBootstrap`; the V1 tuple is empty. |

Construction behaviour:

- The default `ThemeManager` is constructed with `context.config_manager`.
- The default `WindowManager` is constructed with no arguments.
- Injection is for tests only; production uses the defaults.

`start()` writes startup status only through `ApplicationContext.record_startup_status`. It does not write Runtime health, which remains Runtime-owned.

## 3. Theme adapter - `desktop/ui/theme_manager.py`

```python
OFFICIAL_THEME_NAME = "KYRON Dark"
LEGACY_THEME_ALIASES = {"cyberpunk neon": OFFICIAL_THEME_NAME}
WINDOW_BACKGROUND = "#000109"


class ThemeValidationError(ValueError):
    """Raised when configured theme values are unsupported or malformed."""


class ThemeManager:
    def __init__(self, config_manager: ConfigManager | None = None) -> None: ...

    def load(self, config_manager: ConfigManager | None = None) -> None: ...

    def get(self, key: str, default: object = None) -> object: ...

    name: str
```

Contract:

| ID | Behaviour |
|---|---|
| `M1-TH-1` | `__init__` sets `name = OFFICIAL_THEME_NAME` and stores the optional configuration manager. It performs no I/O. |
| `M1-TH-2` | `load(None)` uses the manager supplied at construction; `load(manager)` replaces it. |
| `M1-TH-3` | With no configuration manager, or with no `theme` mapping, the official name and `Dark` mode are used. |
| `M1-TH-4` | A non-object `theme` value raises `ThemeValidationError`. |
| `M1-TH-5` | `theme.name` and `theme.mode` must be non-empty strings; otherwise `ThemeValidationError`. |
| `M1-TH-6` | The name is trimmed and matched case-insensitively. `KYRON Dark` is official. `Cyberpunk Neon` is accepted and normalized to `KYRON Dark`. Any other name raises `ThemeValidationError`. |
| `M1-TH-7` | The mode is trimmed and matched case-insensitively. Only `Dark` is accepted; anything else raises `ThemeValidationError`. |
| `M1-TH-8` | `get("window")` returns `{"background": WINDOW_BACKGROUND}`. `get("theme_name")` returns `name`. Unknown keys return `default`. |
| `M1-TH-9` | The module imports no design-token, stylesheet, icon, animation, `eren`, or `integrations` module. |

`WINDOW_BACKGROUND` is the **baseline** `surface.background` design-token value (verified at `7485b60:core/constants/design_tokens.py`). It is the single temporary adapter value for Module 1; the full design system is out of scope. AA-1 confirms this use; the wording is not "approved design system".

`get` is typed with `object`, not `Any` (1.0.2, MIN-4; `01_REQUIREMENTS.md` §3). Callers index the returned `window` mapping as the baseline does; no type checker is configured in the repository.

## 4. Window manager - `desktop/ui/window_manager.py`

```python
class WindowManager:
    def __init__(self) -> None: ...

    def create_main_window(
        self,
        config: ConfigManager,
        theme: object,
    ) -> None: ...

    window: QMainWindow | None
```

Contract:

| ID | Behaviour |
|---|---|
| `M1-WM-1` | `__init__` sets `window = None`. |
| `M1-WM-2` | `create_main_window` creates a `QMainWindow` and assigns it to `self.window`. |
| `M1-WM-3` | Title comes from `config.get("window")["title"]`. |
| `M1-WM-4` | Size comes from `config.get("window")["width"]` and `["height"]` via `resize(width, height)`. |
| `M1-WM-5` | The central widget is a new `MainWindow()` instance. |
| `M1-WM-6` | The stylesheet is `QMainWindow { background: <theme.get("window")["background"]>; }`. |
| `M1-WM-7` | `show()` is called. |
| `M1-WM-8` | `window.maximize` is not applied. No splash, sidebar, workspace host, mission panel, chat, notification, tray, menu bar, or status bar is created. |
| `M1-WM-9` | A second call replaces the previous window; production calls it once. |

`WindowManager` depends on the theme object only through `get("window")["background"]`, matching the approved baseline. It does not type-check the theme class.

## 5. Main window - `desktop/ui/main_window.py`

```python
class MainWindow(QWidget):
    def __init__(self) -> None: ...
```

Contract:

| ID | Behaviour |
|---|---|
| `M1-MW-1` | `MainWindow` is a `QWidget`. |
| `M1-MW-2` | It contains a single centered placeholder label with the text `KYRON` (or an equivalent single placeholder widget). |
| `M1-MW-3` | It exposes no sidebar, workspace host, workspace manager, navigation manager, workspace service, mission panel, unified input, status bar, chat, search, notification, or tray API. |
| `M1-MW-4` | It does not import `eren`, `integrations`, or any workspace/service module. |

## 6. Configuration keys

These keys are read by the package. No key is added, removed, or renamed.

| Key | Type | Use | Behaviour when missing |
|---|---|---|---|
| `application_name` | str | Metadata | Default `KYRON` via `ConfigManager` |
| `organization_name` | str | Metadata | Default `KYRON` via `ConfigManager` |
| `version` | str | Metadata | Default `0.0.0` via `ConfigManager` |
| `window.title` | str | Window title | Defaults merge |
| `window.width` | positive int | Window width | Defaults merge |
| `window.height` | positive int | Window height | Defaults merge |
| `window.maximize` | bool | Validated only | Defaults merge; not applied |
| `theme.name` | non-empty str | Theme selection | Defaults merge; official name |
| `theme.mode` | non-empty str | Theme mode | Defaults merge; `Dark` |
| `startup.show_splash` | bool | Validated only | Defaults merge; not used |
| `logging.level` | str | Logging level | Defaults merge; `INFO` |

`ConfigManager.validate()` enforces the types before `StartupManager` reads them. The shipped file's `theme.name` is `Cyberpunk Neon`; the theme adapter normalizes it.

## 7. Errors

| Error | Module | Raised when |
|---|---|---|
| `ApplicationStartupError` | `desktop/system/startup_manager.py` | Second `start()`; any startup failure (chained from the original) |
| `ThemeValidationError` | `desktop/ui/theme_manager.py` | Invalid theme object, name, or mode |
| Existing `ConfigurationError` subclasses | `shared/configuration/config_manager.py` | Load or validation failure |
| Existing `RuntimeDependencyError`, `RuntimeLifecycleError`, `RuntimeStopError` | `desktop/system/runtime/exceptions` | Runtime bootstrap, start, or stop failure |
| Existing `ShutdownInProgressError` | `desktop/system/shutdown_manager.py` | Cleanup registration after shutdown starts |

No new exception base class, no shadowing of a Python built-in, and no conversion of `ApplicationStartupError` into a different type.

## 8. Public events

None. The package uses the existing Qt `aboutToQuit` signal and no new signal, event bus, or observer interface.

## 9. Imports and boundaries

Allowed:

```text
main.py
  -> PyQt6.QtWidgets
  -> desktop.system.application_context
  -> desktop.system.startup_manager

desktop/system/startup_manager.py
  -> desktop.system.application_context
  -> desktop.system.runtime.bootstrap
  -> desktop.system.runtime.runtime
  -> desktop.ui.theme_manager
  -> desktop.ui.window_manager
  -> shared.configuration.config_manager

desktop/ui/*
  -> PyQt6
  -> shared.configuration.config_manager
```

Not allowed:

```text
desktop/system/runtime/** -> PyQt6, desktop.ui, desktop.system.application_context, eren, integrations
desktop/ui/**             -> eren, integrations
main.py                   -> eren, integrations
desktop/system/**         -> eren, integrations
```

The architecture validator enforces its V-1 to V-7 rules only for the packages and files it scans; it explicitly does not check `main.py` (`tools/architecture_validator.py` docstring). The new AST scan `M1-T-BND-003` covers `main.py`, `desktop/system/startup_manager.py`, and `desktop/ui/**`; its exact criteria are `C-1` to `C-7` in `06_TEST_PLAN.md` §8.1. The existing `tests/desktop/system/runtime/test_runtime_boundaries.py` covers the Qt-free Runtime boundary.
