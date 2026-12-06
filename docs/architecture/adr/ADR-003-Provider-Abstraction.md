# ADR-003

## Title

Provider Abstraction Layer

---

## Status

Accepted

---

## Context

AI providers evolve rapidly.

The Runtime should not depend on any single provider or API.

---

## Decision

Introduce a Provider Manager with provider adapters.

Runtime communicates only with the Provider Manager.

Supported providers include:

- Ollama
- NVIDIA
- OpenAI
- Gemini

---

## Consequences

Advantages

- Easy provider switching.
- Local and cloud support.
- Future-proof architecture.

Trade-offs

- Additional abstraction layer.
- Adapter maintenance.

---

## Related Documents

- 03_RUNTIME.md
- 08_PROVIDER_SYSTEM.md