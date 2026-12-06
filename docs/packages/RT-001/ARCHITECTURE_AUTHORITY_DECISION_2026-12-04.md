# RT-001 — Runtime Foundation: Architecture Authority Decision

**Recorded:** 2026-12-04, verbatim as issued by the Architecture Authority.
**Decision Status:** Approved for formal architecture baseline
**Implementation Status:** Not yet authorized

The text below is reproduced without change. The RT-001 KPS v1.4.0 documents in this folder are aligned with it.

---

RT-001 — Runtime Foundation
Architecture Authority Decision
Decision Status: Approved for formal architecture baseline
Implementation Status: Not yet authorized
Package Scope: Runtime Foundation, including its required composition-layer work

1. Scope
RT-001 includes the following workstreams:

* ApplicationContext
* ServiceContainer
* ShutdownManager
* StartupManager integration and restructuring
* `main.py` integration
* Production LogManager implementation
* Runtime lifecycle and bootstrap
* Runtime health reporting
* Initialization and shutdown orchestration
* Automated tests and integration validation

2. Runtime Member Lifecycle

* Runtime members shall expose explicit synchronous `initialize() -> None` and shutdown behavior.
* Runtime shall initialize members in the injected order.
* Runtime shall enter `Running` only after all members initialize successfully.
* If a member's initialization fails, that member is responsible for cleaning up its own partial initialization.
* Runtime shall clean up successfully initialized members in reverse initialization order.
* The original startup exception shall be preserved. Cleanup failures shall be recorded separately.

3. Runtime Member Registration

* Runtime shall receive an explicit ordered list of lifecycle members.
* An empty list shall be valid.
* Duplicate members shall be rejected.
* Runtime lifecycle members shall not be inferred from ServiceContainer registrations.

4. Lifecycle State Semantics

* Preserve the approved seven-state lifecycle.
* `accepting_work` shall be true only while Runtime is `Running`.
* It shall be false while `Starting`, `Stopping`, `Stopped`, or `Failed`.
* `Stopped` shall mean cleanup completed successfully.
* `Failed` shall represent startup or cleanup failure after cleanup attempts.
* Calling `stop()` while already `Stopped` or `Failed` shall be a no-op.
* Runtime shall not shut down LogManager directly.

5. HealthService

* HealthService shall be Runtime-internal.
* It shall not be treated as a lifecycle member.
* It shall report Runtime lifecycle state and member health based on Runtime's explicit member list.
* This decision amends Addendum A §4.4 where necessary.

6. RuntimeBootstrap

* Production RuntimeBootstrap shall use injection-only construction.
* It shall validate and construct Runtime from supplied dependencies and member lists.
* It shall not load configuration, initialize logging, register services, initialize members, or shut down resources.
* Any test/tool convenience factory shall be separate and explicitly scoped.

7. Shutdown Ordering
The shutdown sequence shall be:

1. Runtime.stop() — at most once.
2. Remaining application-level cleanup.
3. LogManager.shutdown() — final cleanup, exactly once.

LogManager shall remain available while Runtime and application-level cleanup execute.

8. Existing Untracked Source
Untracked source files from the original checkout may be used as reference material only.
They shall not be migrated wholesale. Implementation shall be reworked against the formally approved contracts and the integration-main baseline.

9. Architecture Conflicts
The approved RT-001 Addendum shall take precedence over conflicting ADR-009 cleanup-order details only within the explicitly identified RT-001 scope. Any broader ADR amendment shall require separate approval.

10. Authorization Boundary
This decision establishes the architecture direction and package scope.
It does not authorize implementation, integration, commits, or remote operations. Implementation authorization shall be issued separately after formal review readiness and evidence validation.
