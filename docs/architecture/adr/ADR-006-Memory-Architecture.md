# ADR-006

## Title

Persistent Memory Architecture

---

## Status

Accepted

---

## Context

KYRON requires persistent knowledge across sessions while maintaining clear separation between temporary context and long-term memory.

---

## Decision

Separate memory into dedicated domains:

- User Memory
- Project Memory
- Knowledge Base
- Session Cache

The Runtime retrieves relevant memories before planning and response generation.

---

## Consequences

Advantages

- Better personalization.
- Improved context awareness.
- Scalable memory organization.

Trade-offs

- Increased storage complexity.
- Requires indexing and maintenance.

---

## Related Documents

- 03_RUNTIME.md
- 09_MEMORY_SYSTEM.md