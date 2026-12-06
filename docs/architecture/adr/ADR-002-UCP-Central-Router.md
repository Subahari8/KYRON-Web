# ADR-002

## Title

Universal Control Protocol as the Central Execution Router

---

## Status

Accepted

---

## Context

The Runtime requires a consistent way to communicate with multiple execution engines.

Without a central routing layer, every Runtime module would need application-specific knowledge.

---

## Decision

Introduce the Universal Control Protocol (UCP) as the single routing layer.

Responsibilities include:

- Engine discovery
- Capability routing
- Engine lifecycle
- Request dispatching
- Response aggregation

---

## Consequences

Advantages

- Runtime remains engine independent.
- New engines require no Runtime modifications.
- Centralized routing.
- Improved scalability.

Trade-offs

- UCP becomes critical infrastructure.
- Requires robust testing.

---

## Related Documents

- 02_ARCHITECTURE.md
- 04_UCP.md