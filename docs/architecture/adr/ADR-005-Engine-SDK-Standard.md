# ADR-005

## Title

Standard Engine SDK

---

## Status

Accepted

---

## Context

Multiple execution engines must integrate consistently with the Runtime and UCP.

Without a shared standard, each engine could expose different interfaces and behaviors.

---

## Decision

All official KYRON engines must implement the Engine SDK.

The SDK defines:

- Lifecycle
- Metadata
- Capabilities
- Status reporting
- Execution interface

---

## Consequences

Advantages

- Consistent engine behavior.
- Easier testing.
- Simplified engine development.

Trade-offs

- SDK changes require engine updates.

---

## Related Documents

- 05_ENGINE_SDK.md
- 07_ENGINE_ARCHITECTURE.md