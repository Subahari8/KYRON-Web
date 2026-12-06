# ADR-001

## Title

Queue-Based Bridge Communication

---

## Status

Accepted

---

## Context

Applications such as Blender and Godot expose APIs that should not be accessed directly from the Runtime.

Direct integration creates tight coupling, makes testing difficult, and reduces portability.

---

## Decision

The Runtime communicates only with UCP.

Execution Engines communicate with applications through a Queue and Bridge architecture.

```
Runtime

↓

UCP

↓

Engine

↓

Queue

↓

Bridge

↓

Application
```

---

## Consequences

Advantages

- Runtime remains application independent.
- Easier testing.
- Better fault isolation.
- Cleaner architecture.

Trade-offs

- Slightly higher implementation complexity.
- Additional communication layer.

---

## Alternatives Considered

### Direct Runtime → Blender API

Rejected because it tightly couples Runtime to Blender.

### Runtime → Engine → Blender

Rejected because Queue isolation provides greater flexibility.

---

## Related Documents

- 02_ARCHITECTURE.md
- 04_UCP.md
- 05_ENGINE_SDK.md
- 06_EXECUTION_FLOW.md