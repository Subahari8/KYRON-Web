# Provenance Record — M10 User Memory: remember, recall, forget, list (package MM-004)

| Field | Value |
|---|---|
| Package | M10, V1 area 5 "Memory" (A-4 R6 §3 row 5; ADR-011 D14 "User memory"). Package ID **MM-004**, **G1** granted 2026-12-12; specification **MM-004 v0.1.1** (SHA-256 `3ceefaabfdf66cad94975d6db09b4c81949d6bf0d8eca78e9dffb8f09d192faa`) approved by the Project Owner 2026-12-12; **G2** granted 2026-12-12 (`docs/governance/records/OWNER_DECISION_RECORD_MM-004_G2_2026-12-12.md`) |
| Scope | Owner decisions M10-D1 to M10-D5: four explicit commands (remember, recall, forget one fact, list); JSON store `%LOCALAPPDATA%\KYRON\memory\user_memory.json`; no migration of the legacy ErenAI file; facts never sent to chat; answers in the feedback line |
| Architecture | ADR-011 D3, D9, D10, D14, D15, D16; Architecture Authority AA-M1 to AA-M5. EREN facade (request worker): Brain first, then `eren/memory/commands.py` for `NOT_UNDERSTOOD` requests, then the M9 chat; `eren/memory/user_memory.py` store; `MEMORY_RESULT_KIND` in `eren/core/contracts.py` |
| Repository identity | `ErenAI` snapshot **S-ERN-1** (`KYRON_UNIFIED_SOURCES\ErenAI_2026-12-05`, files read directly); `KYRON` commit `7485b607a0c315fc56c07dc70f9ff0b402d45af0` (read with `git show`) |
| Destination baseline | `KYRON_UNIFIED` `experimental/m1-m6` at `2e9e0c2` |
| Implementing agent | Claude (A-6) |

## Sources and destinations

| Source (repository) | Source SHA-256 | Destination | Action |
|---|---|---|---|
| `Services/memory.py` (ErenAI, S-ERN-1) | `ba120a45c79ddb3a21d4f5d038f40d92ffedc3af53771c1cabf0eb1c0ee07eab` | `eren/memory/user_memory.py` | Rewrite |
| `eren.py` (ErenAI, S-ERN-1), memory command handling only | `e84db5b59c77e9fe78e96a0df61b33da399bbd9c43562e69f66adb26f6de5b2f` | `eren/memory/commands.py` | Rewrite |
| `services/application/memory_service.py` (KYRON) | `3225d8e6a111814b38604cc88e1208843958ba08a694dd3b9fa43bab64bf3eae` | — | Exclude (empty placeholder) |
| `services/application/models/memory.py` (KYRON) | `aa31709e786602086a0f57eb0c30560f8a306a950a21a8fa42a3322a45c59e31` | — | Exclude (empty placeholder) |
| `tests/test_memory_service.py` (KYRON) | `d31e56c44a9ce8a8f7c7f2928825a1139d05acd77f5dbb1742c506d182f032e0` | — | Exclude (empty placeholder) |
| `docs/features/AI-007_Memory.md` (KYRON) | `8c1fc38dff939b5865272915a9b0a08dcea4b7c4e7945224e8e54add34d815d9` | — | Exclude (reference only) |

## What changed in the rework

- **Storage:** the fixed path `C:\Eren\Memory\memory.json` and a bare key→value object became the per-user file with a format name, version 1 and a fact list, validated strictly on every read. A file that cannot be read or is invalid is never changed (AA-M4); saves go through a synced temporary file and `os.replace`. The legacy file is never read or written (M10-D1).
- **Commands:** the source treated any request starting with `remember ` as a remember command; now only the full forms are recognized, and a malformed one needs a command's structure with an empty argument (AA-M1). `forget my …` and `what do you remember` are new (M10-D3).
- **Recall:** exact key first; the source's substring match became a word-based match (contiguous words, or two shared words) in saving order, with a defined answer for several matches.
- **Not carried forward:** `should_remember`, `save_conversation_memory`, `get_memory_context` (every fact injected into the chat prompt; M10-D2) and visual memory (register R-12 to R-14; ADR-011 D14).
- **Logging:** keys, values and paths never logged (D16); only command type, outcome code, store state and error type.
