# Provenance Record — M9 AI Platform: local Ollama chat (package AI-010)

| Field | Value |
|---|---|
| Package | M9, V1 area 7 "AI Platform" with text chat from area 6 (A-4 R6 §3 rows 6–7). Package ID **AI-010**, **G1** granted 2026-12-12; specification **AI-010 v0.1.1** (SHA-256 `e820b75a315b87e2d6319b55e7232b19cf9aa9b7ae2d45a5cfe53e09eccd2c12`) approved by the Project Owner; **G2** granted 2026-12-12 (`docs/governance/records/OWNER_DECISION_RECORD_AI-010_SPEC_APPROVAL_AND_G2_2026-12-12.md`) |
| Scope | Owner decisions M9-D1 to M9-D6. The local Ollama provider only, through `AIService` (ADR-003 Provider Manager, AA-3); per-task models (chat `llama3.2:3b`, code `qwen2.5-coder:7b`, vision `qwen2.5vl:7b`), from `%LOCALAPPDATA%\KYRON\ai.json` (AA-4); text chat for requests the Brain does not understand (AA-2); the in-memory Session Cache (AA-1); the Home transcript (AA-5). No streaming, persistent memory, vision input, voice, cloud provider or Ollama launch |
| Architecture | ADR-011 D3, D10, D14, D15, D16; ADR-003. EREN facade (request worker) → `AIService` (`eren/ai/service.py`) → `OllamaProvider` (`eren/ai/ollama_provider.py`, HTTP to `127.0.0.1:11434`) → Ollama. Session Cache: `eren/memory/session.py`. Desktop: `desktop/ui/conversation_view.py` on Home, results through `ErenBridge` |
| Repository identity | `KYRON` commit `7485b607a0c315fc56c07dc70f9ff0b402d45af0` (read with `git show`; no checkout); `ErenAI` snapshot **S-ERN-1** (`KYRON_UNIFIED_SOURCES\ErenAI_2026-12-05`) |
| Destination baseline | `KYRON_UNIFIED` `experimental/m1-m6` at `b807ddc` |
| Implementing agent | Claude (A-6) |

## Sources and destinations

| Source (repository) | Source SHA-256 | Destination | Action |
|---|---|---|---|
| `services/application/providers/base_ai_provider.py` (KYRON) | `51de33d4f74a20cdc9c7c22dfd84dcbf07680b051d08918945aeea1dc2653d7f` | `eren/ai/provider.py` | Combine |
| `services/application/models/ai_request.py` (KYRON) | `d622628064966cf61172956d5ac6d4091aeec2291eab9075a7add2815815fbcc` | `eren/ai/provider.py` | Combine |
| `services/application/models/ai_response.py` (KYRON) | `921a1235f1d8752233c9b78fa626ee96bda474e96f6d318044632309c05f797e` | `eren/ai/provider.py` | Combine |
| `services/application/providers/ollama_provider.py` (KYRON) | `d2314b4e30f06326e63a8ade0f5bea92f091d0ff180e78f6f27f732848f20bd1` | `eren/ai/ollama_provider.py` | Rewrite |
| `services/application/ai_service.py` (KYRON) | `a632324ed2e7a865ee21d7dbc96efc10a28bfc014938a81404f9775552584fc4` | `eren/ai/service.py` | Rewrite |
| `services/application/ai_configuration_service.py` (KYRON) | `0603f751f90717a244734749df3201cbecf1cc3c4a10c1de3e4caa251b49283b` | `eren/ai/config.py` | Combine |
| `services/application/models/ai_configuration.py` (KYRON) | `25f70966a5c5f3a49b86c5d9a5337bdf15c3862e9b7ff6c9dde8ba6144a1b166` | `eren/ai/config.py` | Combine |
| `tests/test_ai_provider.py` (KYRON) | `904158ff9c2979db6c86a6d058551d39e64ef12a5c8ffbabbc998f2011ddf0c4` | `tests/eren/ai/test_ai_platform.py` | Combine |
| `tests/test_ai_service.py` (KYRON) | `1462e3e53234f7fb1621dfd077beaba25ee1589403d1bd883db216ccf739631b` | `tests/eren/ai/test_ai_platform.py` | Combine |
| `tests/test_ai_configuration_service.py` (KYRON) | `c38be8dd8ea30a4c96d302ef934f29876446d1845ba4d9f8786281703cb17666` | `tests/eren/ai/test_ai_platform.py` | Combine |
| `Engines/ai_engine.py` (ErenAI, S-ERN-1) | `cce65ba70629bcb46870c4922523b306f1d87ba3a3fa6c8d51b9bf2e533ca17c` | — | **Exclude.** Read only as a tone reference for the new `chat` skill prompt. No code or prompt text carried; its screen/code functions are register R-03 (not carried forward); the `ollama` package is not used |

**Action vocabulary:** the specification's "rework" maps to this manifest's **Rewrite/Combine**, and "reference only" to **Exclude** (`docs/provenance/MANIFEST_FORMAT.md` defines reuse, rewrite, combine, split and exclude).

## What changed in the rework

- **Interface:** `generate(AIRequest)` → `chat(messages, model, timeout)` returning a typed `ChatReply` (OK, UNAVAILABLE, TIMEOUT, MODEL_MISSING, FAILED); `available_models` raises a typed error instead of returning `[]` silently.
- **Ollama calls:** `/api/generate` with a prompt → **`/api/chat`** with messages; `stream: false` always (M9-D6; streaming code removed); responses are always closed (`with`); missing models are recognized from Ollama's 404 "not found".
- **Errors:** the source put `str(error)` (which can contain server text) into responses. Failures now carry only an error type or the model name, never conversation text (D16, FR-AI-11).
- **Configuration:** a mutable in-process service with one model → the per-user `ai.json` with one model per task, read for each request, validated (local `http` base URL only, per A-4 row 7; models non-empty; timeout 5–300 s); invalid → defaults plus a warning without content.
- **Service:** `set_provider` (switching) removed: one configured provider, no selection or failover (AA-3); user-facing refusal texts added (FR-AI-12).
- **Tests:** `unittest.mock` patches → a fake transport (`tests/eren/ai/fake_ollama.py`); the M9 cases added. In addition, `tests/conftest.py` makes the default Ollama transport refuse in every test, so no automated test reaches a live model.
- **New, no source:** `eren/ai/skills.py` (the `chat` skill), `eren/memory/session.py`, `desktop/ui/conversation_view.py`, the facade's chat path, and the transcript wiring in `desktop/ui/main_window.py` and `desktop/workspaces/home.py`.

## Boundary tests changed (narrowly)

- `tests/eren/test_eren_boundaries.py`: `eren/ai/ollama_provider.py` may import `urllib.request`, `urllib.error` and `socket`, and `eren/ai/config.py` may import `urllib.parse`. **No other EREN module gains network access.** `eren/ai` and `eren/memory` are no longer required empty.
- `tests/desktop/test_boot_foundation_boundaries.py`: `eren.ai` and `eren.memory` added to the modules the facade may load.
