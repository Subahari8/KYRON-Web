# ADR-009

## Title

Runtime/Application Lifecycle Reconciliation

---

## Status

Approved

---

## Date

2026-10-30

---

## Context

KYRON currently contains two independent lifecycle paths.

The active application path is:

```text
main.py
  ↓
QApplication
  ↓
ApplicationContext
  ↓
StartupManager
  ↓
ShutdownManager
```

RT-001 separately provides:

```text
RuntimeBootstrap
  ↓
Runtime
  ↓
LifecycleManager
```

The production application entry point does not construct `RuntimeBootstrap`.
As a result, RT-001 runtime lifecycle state, runtime health reporting, runtime
service registration, and `Runtime.stop()` are disconnected from the active
desktop application lifecycle.

Without reconciliation, the two paths can construct separate dependency
objects, service containers, configuration/logging flows, and shutdown flows.
This conflicts with the V1 need for one clear composition boundary and one
coordinated lifecycle, while the Architecture Bible requires Runtime to remain
independent from desktop and application-specific execution details.

---

## Verified Current Architecture

### Application lifecycle

`main.py` creates `QApplication`, constructs `ApplicationContext`, supplies it
to `StartupManager`, starts application tasks, enters the Qt event loop, and
calls `StartupManager.shutdown()` in `finally`.

`ApplicationContext` owns the currently shared configuration, logging, theme,
and window managers plus a `ServiceContainer`.

`StartupManager` coordinates logging, configuration, application metadata,
theme loading, and main-window creation. It uses `ShutdownManager` for
application cleanup and connects shutdown to `QApplication.aboutToQuit`.

### Runtime lifecycle

`RuntimeBootstrap` can create or receive configuration, logging, service
container, and lifecycle dependencies. It loads configuration, initializes
logging, registers core runtime services, validates dependencies, constructs a
`Runtime`, and starts it.

`Runtime` owns generic runtime state, drives `LifecycleManager` transitions,
reports generic runtime health through `HealthService`, and stops registered
runtime services.

### Current gap

The application and runtime paths currently do not delegate to one another.
They therefore have no single established owner for runtime startup, runtime
shutdown, generic health, or final logger shutdown.

---

## Lifecycle Traces

### Current active trace

```text
main.py
  → QApplication
  → ApplicationContext
  → StartupManager.start()
      → configure logging
      → load configuration
      → apply application metadata
      → load theme
      → create and show window
  → QApplication event loop
  → StartupManager.shutdown()
      → ShutdownManager.shutdown()
      → registered application cleanup callbacks
```

### Current RT-001 trace when invoked directly

```text
RuntimeBootstrap.launch()
  → initialize()
      → load and validate configuration
      → initialize logging
      → register runtime services
  → validate()
      → validate configuration and dependencies
  → build()
      → construct Runtime
  → Runtime.start()
      → Created → Initializing → Starting → Running
```

### Reconciled trace established by this ADR

```text
main.py
  → QApplication
  → ApplicationContext
      → own shared ServiceContainer and Runtime collaborators
  → StartupManager.start()
      → RuntimeBootstrap with injected shared dependencies
      → Runtime.start()
      → application-specific startup
      → create and show desktop window
  → QApplication event loop
  → ShutdownManager.shutdown()
      → Runtime.stop()
      → final LogManager shutdown
      → remaining application cleanup
```

---

## Options Considered

### Option A — RuntimeBootstrap as the canonical application entry point

Make `RuntimeBootstrap` compose `QApplication`, application managers, theme,
window creation, and application shutdown.

**Rejected.** This would pull Qt and desktop responsibilities into RT-001 or
require additional abstraction layers solely to hide those responsibilities.
It conflicts with RT-001's generic runtime boundary and increases V1
regression/scope risk.

### Option B — ApplicationContext and StartupManager as the canonical entry point

Keep the existing application composition and startup path. Reconcile
`RuntimeBootstrap` as a lower-level generic runtime constructor/initializer
that receives shared dependencies through injection.

**Recommended.** This preserves desktop/runtime separation, reuses the active
application lifecycle, and keeps the V1 design lightweight.

---

## Decision

Adopt **Option B**.

1. `ApplicationContext` and `StartupManager` remain the canonical application
   composition and startup entry point.
2. `ApplicationContext` owns the canonical `ServiceContainer` and creates or
   owns the shared configuration, logging, and Runtime collaborators, including
   `LifecycleManager`.
3. `RuntimeBootstrap` is a lower-level generic Runtime
   constructor/initializer. It receives the shared, already initialized
   configuration, logging, service-container, and lifecycle dependencies through
   dependency injection.
4. `Runtime` exclusively drives `LifecycleManager` transitions, owns generic
   runtime lifecycle state, and owns `HealthService`.
5. `Runtime` and `RuntimeBootstrap` remain independent of Qt, windows, themes,
   widgets, and desktop APIs.
6. `StartupManager` coordinates runtime startup before application-specific
   startup continues. It coordinates one-time configuration and logging
   initialization. `RuntimeBootstrap` must not independently repeat
   configuration loading or logger initialization.
7. `ShutdownManager` coordinates application shutdown and invokes
   `Runtime.stop()` exactly once.
8. `Runtime.stop()` stops registered runtime services in reverse registration
   order but does not independently shut down the shared `LogManager`. Runtime
   may use the injected logger throughout its lifecycle.
9. `ShutdownManager` owns final `LogManager` shutdown after Runtime reaches a
   terminal stopped state or after runtime startup failure cleanup has
   completed.

---

## Component Ownership Matrix

| Component | Owner | Responsibility |
|---|---|---|
| `QApplication` | `main.py` | Construct and execute the Qt event loop. |
| `ApplicationContext` | Application composition layer | Construct or receive shared configuration/logging managers, own canonical `ServiceContainer`, register shared application services, and create or own shared Runtime collaborators. |
| `StartupManager` | Application composition layer | Coordinate ordered startup, including one-time configuration/logging initialization, and translate application-startup failures. |
| `RuntimeBootstrap` | Application composition layer invokes it | Construct a generic Runtime from the exact injected shared dependencies; neither create another container when one is supplied nor repeat configuration/logging initialization. |
| `Runtime` | Runtime layer | Drive generic runtime lifecycle, accepting-work state, runtime-service shutdown, and generic health. |
| `LifecycleManager` | ApplicationContext creates/owns; Runtime exclusively drives | Retain runtime lifecycle state/history. |
| `ServiceContainer` | ApplicationContext | Provide canonical application-wide service registration and resolution; duplicate registrations are rejected. |
| `ShutdownManager` | Application composition layer | Coordinate idempotent application shutdown and invoke `Runtime.stop()` once. |
| `LogManager` | ApplicationContext provides; ShutdownManager finalizes | Provide shared logging; Runtime may use it but final shutdown occurs once after Runtime stop/cleanup. |
| `HealthService` | Runtime | Report generic Runtime and registered-service health only. |
| Application startup report/state | StartupManager / ApplicationContext | Report application startup status; not a replacement for Runtime health. |

---

## Startup Sequence

1. `main.py` creates `QApplication`.
2. `ApplicationContext` constructs or receives shared application dependencies,
   including configuration manager, logging manager, canonical
   `ServiceContainer`, and `LifecycleManager`. It registers the shared
   application services once; duplicate registration is rejected.
3. `StartupManager` coordinates one-time configuration and logging
   initialization.
4. `RuntimeBootstrap` receives and reuses that exact shared container and the
   already initialized shared dependencies to construct a `Runtime`.
5. `Runtime` validates dependencies and starts, reaching `Running` before
   application-specific startup proceeds.
6. Application-specific startup continues: configuration/logging work not
   already performed by the runtime is skipped, application metadata is
   applied, and the theme is loaded.
7. The desktop window is created and displayed.

The final implementation must establish one configuration-load path and one
logging-initialization path. `RuntimeBootstrap` must not repeat either
operation after receiving initialized dependencies from `StartupManager`.

---

## Partial Startup Failure and Cleanup

Failure handling is deterministic even when Runtime never reaches `Running`.

1. If Runtime construction fails, `StartupManager` records the application
   startup failure and delegates to `ShutdownManager`; cleanup still runs for
   dependencies that were initialized before construction failed.
2. If Runtime startup fails before `Running`, Runtime transitions to `Failed`
   when legal, preserves the root cause, and reports the failure to
   `StartupManager`.
3. If a runtime service has initialized before a later runtime-service failure,
   that initialized service receives its appropriate cleanup in reverse
   initialization/registration order. Services that were never initialized are
   not treated as started.
4. `ShutdownManager` performs the remaining application cleanup even when
   `Runtime.stop()` reports a runtime-service shutdown failure.
5. Final `LogManager.shutdown()` occurs exactly once after runtime cleanup has
   been attempted, regardless of whether Runtime reached `Running` or a
   runtime-service shutdown failure occurred.

The exception returned to `main.py` must preserve the root cause without
bypassing cleanup. Cleanup/reporting failures must not prevent later required
cleanup callbacks from running.

---

## Shutdown Sequence

1. `ShutdownManager` begins application shutdown once.
2. It invokes `Runtime.stop()` once when the Runtime has started.
3. `Runtime` stops registered runtime services in reverse registration order
   and stops accepting work.
4. `Runtime` reaches `Stopped`; shutdown failures transition it to `Failed`
   and are reported without preventing remaining cleanup. If startup was
   partial, only successfully initialized runtime services are cleaned up in
   reverse order.
5. `ShutdownManager` performs final `LogManager.shutdown()` exactly once.
6. Remaining application cleanup completes.

Shutdown remains idempotent. Repeated signals from `QApplication.aboutToQuit`,
startup-failure cleanup, or `main.py` finalization must not run callbacks,
runtime shutdown, or final logger shutdown more than once. A reported
`Runtime.stop()` failure does not stop `ShutdownManager` from completing later
application cleanup and final logger shutdown.

---

## Consequences

### Positive

- One canonical application composition path.
- One canonical service container.
- One-time configuration and logging initialization.
- Runtime remains independent from desktop/UI concerns.
- Runtime health can be exposed without duplicating application startup state.
- Explicit, deterministic startup and shutdown ordering.
- Lower V1 regression risk than replacing the active desktop lifecycle.

### Negative

- RT-001 KPS and implementation require reconciliation before integration.
- Startup/shutdown tests must cover interactions across the application/runtime
  boundary.
- Existing ownership of logging and cleanup must be adjusted carefully to avoid
  duplicate initialization or shutdown.
- Partial runtime startup requires explicit tracking of successfully initialized
  runtime services for cleanup.

---

## Required Follow-up Work

- Update the RT-001 KPS to make Option B its approved lifecycle model.
- Reconcile RuntimeBootstrap construction with ApplicationContext-owned shared
  dependencies.
- Define the canonical service names and dependency declarations for shared
  runtime/application objects, and register them only through
  ApplicationContext-owned ServiceContainer.
- Remove duplicate configuration and logging initialization from the reconciled
  sequence.
- Ensure only ShutdownManager performs final LogManager shutdown.
- Add the approved runtime startup/shutdown delegation path to the production
  application composition.
- Update targeted tests, then run focused, regression, full-suite,
  compilation, architecture-validator, and project-health validation.
- Complete formal RT-001 review and isolated Git integration.

---

## Test Requirements

- The production application composition creates one Runtime with injected
  shared dependencies.
- ApplicationContext and Runtime use the same ServiceContainer.
- Configuration and logging initialize once per application launch.
- RuntimeBootstrap receives initialized configuration/logging dependencies and
  does not repeat either operation.
- Duplicate application/runtime service registration is rejected.
- Runtime reaches `Running` before desktop window display.
- Runtime health is available without a Qt dependency in Runtime code.
- `ShutdownManager` invokes Runtime shutdown once across `aboutToQuit`, startup
  failure, and `main.py` finalization paths.
- Runtime services stop in reverse registration order.
- Runtime reaches `Stopped` before final logger shutdown on successful exit.
- Failure paths preserve root errors, record failed state, and complete
  remaining cleanup safely.
- Runtime construction failure, pre-Running startup failure, partial runtime
  service initialization, normal shutdown, and runtime-service shutdown failure
  each execute the documented cleanup sequence.
- A Runtime shutdown failure does not prevent remaining application cleanup or
  final logger shutdown.
- Existing RT-001, application bootstrap, and broader regression suites pass.

---

## Explicit Exclusions

This ADR does not authorize:

- Event, Capability, Mission, Memory, Conversation, AI, Provider, Engine, or
  UCP subsystem integration.
- Desktop redesign or new workspace behavior.
- A second service container or dependency-injection framework.
- Runtime imports of Qt, widgets, theme managers, window managers, or
  application APIs.
- Changes to execution, queue, bridge, adapter, or application API boundaries.
- Cloud, distributed, multi-user, enterprise, or plugin lifecycle
  infrastructure.

---

## Related Documents

- `docs/Architecture_Bible/02_ARCHITECTURE.md`
- `docs/Architecture_Bible/03_RUNTIME.md`
- `docs/Engineering/08_ARCHITECTURE_DECISION_LOG.md`
- `docs/Engineering/09_DEPENDENCY_MATRIX.md`
- `docs/Engineering/11_V1_FREEZE.md`
- `docs/Implementation_Packages/RT-001_Runtime_Bootstrap/`
