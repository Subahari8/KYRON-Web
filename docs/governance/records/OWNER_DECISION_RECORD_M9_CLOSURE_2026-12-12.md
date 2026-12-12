# Project Owner Decision Record — M9 / AI-010 Closure (2026-12-12)

**Recorded by:** Claude, at the Project Owner's instruction. Claude records; it does not decide.

**Source:** the Project Owner's message "KYRON Desktop V1 — M9 AI Platform (AI-010) — Master Finalization, Commit & Closure Authorization" (2026-12-12).

**Project Owner's closure authorization (verbatim):**

> "Once the verified commit exists and all mandatory acceptance conditions pass, I authorize formal M9 closure."
>
> "This authorization does NOT permit merge, push, tag, release, production designation, or commencement of M10."

Both conditions are met (§3, §4). **M9 / AI-010 is closed** by this record.

## 1. What is closed

**M9 AI Platform / package AI-010 "AI Platform"** (V1 area 7, with text chat from area 6; A-4 R6 §3 rows 6–7).
- **Committed** in **`d3b900ed85f9e8065c65ecaf2115046db0c21e03`** (parent `b807ddc40949553d5b39cb77dd2b5da2923400fa`) on `experimental/m1-m6`: 28 files.
- **Closure recording:** the commit that adds this record. `main` (`5b1221b`) is unchanged. Nothing is pushed, merged or tagged.

## 2. Gates and records

| Item | Record |
|---|---|
| Owner decisions | M9-D1 to M9-D6: `KYRON_Review\M9_AI_Platform_2026-12-12\PO_M9_DECISIONS_D1-D6_2026-12-12.md` |
| Package ID, G1 | `docs/governance/records/OWNER_DECISION_RECORD_AI-010_G1_2026-12-12.md` (SHA-256 `7538b1db…`) |
| Specification | AI-010 **v0.1.1**, SHA-256 `e820b75a315b87e2d6319b55e7232b19cf9aa9b7ae2d45a5cfe53e09eccd2c12` (re-verified at closure), approved by the Owner 2026-12-12 |
| Architecture Authority | AA-1 Session Cache in `eren/memory/session.py`, in memory only; AA-2 chat fallback in the facade's direct-request path after `NOT_UNDERSTOOD`; AA-3 `AIService` is the V1 Provider Manager, one provider, no selection, switching or failover; AA-4 `ai.json`, no RT-001 settings change; AA-5 minimal Home transcript, Chat workspace deferred; AA-6 a pending chat is abandoned within the 2 s stop bound, no HTTP cancel. Record: `KYRON_Review\M9_AI_Platform_2026-12-12\AA_DECISIONS_AI-010_SPEC_REVIEW_2026-12-12.md` (the overall review outcome and "no new ADR" there are labelled derived, not Authority statements) |
| Specification approval and G2 | `docs/governance/records/OWNER_DECISION_RECORD_AI-010_SPEC_APPROVAL_AND_G2_2026-12-12.md` (`6cb3096e…`); G2 gate verification all PASS at `b807ddc` |
| Implementation acceptance and manual test | `docs/governance/records/OWNER_DECISION_RECORD_AI-010_IMPLEMENTATION_ACCEPTANCE_2026-12-12.md` (`1097b896…`) |
| Provenance | `docs/provenance/AI-010-AI-PLATFORM.md`; manifest 188 entries |
| Package Index | Revision 4 (`PACKAGE_INDEX_R4.md`, `33050ede…`) committed **as recorded at G1**, unedited (the G2 record cites this hash). See limitation L-5 |

## 3. Verification (executed by Claude, 2026-12-12)

| Check | Result |
|---|---|
| Final audit | Branch `experimental/m1-m6`, HEAD `b807ddc`; all record and specification hashes matched; working tree = 28 M9 files plus the known excluded drafts (`docs/governance/drafts/*`, `docs/KYRON_V1_MASTER_CONTEXT.md`, not committed) |
| Traceability | FR-AI-01 to FR-AI-13 and specification §5 each covered by code and tests. One §5 privacy test was missing (nothing written under `%LOCALAPPDATA%\KYRON` by chat); added during finalization (test only) |
| Full suite, before commit | **1,282 passed** (1,186 at the baseline + 96 new); 0 warnings |
| M9 tests / M1–M8 regression | 80 passed / 1,202 passed |
| Validator | 0 findings |
| Provenance (`--verify-snapshots`) | 0 findings; 188 entries; 1,397 snapshot files |
| Clean export of `b807ddc` + the 28 files | 1,282 passed; validator 0; provenance 0 |
| **Post-commit, clean export of `d3b900e`** | **1,282 passed; validator 0; provenance 0**; commit contents = the verified 28-file list; working tree = HEAD for tracked files |
| Manual test (Owner, live Ollama) | Passed: see the acceptance record. Claude checked the logs for conversation text after the run (none) and transcript line wrapping offscreen (wraps to width) |

## 4. Scope confirmation

**Delivered** (experimental, personal use): local Ollama provider through `AIService` (ADR-003); per-task models chat `llama3.2:3b`, code `qwen2.5-coder:7b`, vision `qwen2.5vl:7b` from `%LOCALAPPDATA%\KYRON\ai.json`; text chat only after `NOT_UNDERSTOOD`, Brain first; in-memory session context (10 exchanges, 12,000 characters); read-only current-session Home transcript (50 entries, plain text); clear refusals when Ollama or a model is unavailable (Ollama is never started by KYRON); model calls on the request worker only; pending chat abandoned within the 2 s stop bound; no conversation text in logs, mission history or files.

**Not delivered, as specified:** persistent memory, cross-session history, screen analysis or image input, voice, streaming, cloud providers, provider switching or failover, automatic Ollama start, a Chat workspace. Only the `code` and `vision` model **settings** exist; no code or vision feature uses them.

## 5. Known limitations

- **L-1 First answer after a model load:** on the Owner's PC the first answer after Ollama loads a model exceeded the 60 s default once (load 18.6 s, then a slow first GPU run); later answers took about 1–2 s. The Owner can raise `timeout_seconds` (5–300) in `ai.json`. Pre-loading the model is not implemented (outside v0.1.1).
- **L-2 Feedback text:** while a request runs the feedback line shows the existing "EREN is working on it…", not "Thinking…" (FR-AI-09); accepted with the implementation report.
- **L-3 Abandoned chat:** a chat pending at shutdown is abandoned (AA-6); Ollama may finish computing it in the background, and the answer is discarded.
- **L-4 Plain text:** answers that contain Markdown are shown literally (FR-AI-09).
- **L-5 Package Index:** Revision 4 still carries its "PROPOSED — NOT EFFECTIVE" banner and its AI-010 row describes the G1 state. It was not edited at closure; updating its status is an open item for an Owner decision.
- **Manual test coverage:** the missing-model message (manual step 5) was not separately observed live; it is covered by automated tests and the Owner's "test passed".

## 6. Status

- **M9 / AI-010 is formally closed.**
- **M10 has not commenced.** No M10 work, specification or decision exists.
- Not authorized: merge to `main`, push, tag, release, production designation.
