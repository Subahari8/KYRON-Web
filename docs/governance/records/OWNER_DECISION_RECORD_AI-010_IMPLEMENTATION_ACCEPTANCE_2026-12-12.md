# Project Owner Decision Record — AI-010 Implementation Acceptance and Manual Test (2026-12-12)

**Recorded by:** Claude, at the Project Owner's instruction ("Yes, record it"). Claude records; it does not decide.

## 1. Acceptance of the implementation report (Owner's words, verbatim)

After the Stage E final report for AI-010 (specification v0.1.1, SHA-256 `e820b75a315b87e2d6319b55e7232b19cf9aa9b7ae2d45a5cfe53e09eccd2c12`; G2 per `OWNER_DECISION_RECORD_AI-010_SPEC_APPROVAL_AND_G2_2026-12-12.md`):

> "Accept, manual test next"

The report stated three interpretations for the Owner's review; by accepting it the Owner accepted them as reported:

- `ai.json` accepts only a local `http` base URL (localhost, 127.0.0.1, ::1), from A-4 row 7 "Ollama only";
- the feedback line keeps the existing "EREN is working on it…" while a request runs, instead of "Thinking…" (FR-AI-09), because whether a request becomes a chat is decided on the worker;
- status mapping: Ollama not running and model missing → UNSUPPORTED; timeout and failure → ERROR.

## 2. Manual test (Owner's words, verbatim)

> "test passed"

Test run by the Project Owner on their PC with `main.py`, Ollama 0.40.21, model `llama3.2:3b` (default configuration; no `ai.json`). Observed, from the Owner's screenshots of the Home transcript:

| Check | Result |
|---|---|
| First attempt, model not yet loaded | The specified timeout message after 60 s. Cause, from the Ollama server log: model load 18.6 s, then Ollama's first GPU run did not answer before KYRON's 60 s limit. No code change; behaviour as specified (FR-AI-12) |
| Free question (model loaded) | Answer shown in the transcript |
| Follow-up question | Answer used the previous exchange (session context, FR-AI-07) |
| Ollama stopped | "EREN's AI model isn't available: Ollama is not running. Start Ollama and try again." (FR-AI-12); KYRON did not start Ollama |
| Ollama started again | Chat answered again without restarting KYRON |
| Privacy (checked by Claude after the run) | No conversation text found in `%LOCALAPPDATA%\KYRON\logs`; no `ai.json` created |

The other suggested steps (command unchanged, transcript empty after restart) are covered by the Owner's statement "test passed"; Claude did not observe them separately.

## 3. Not authorized by this record

Commit, merge, push, tag, release, production designation, M9 formal closure and M10 remain **not authorized**. The implementation is uncommitted in the working tree of `experimental/m1-m6` (HEAD `b807ddc`).

## 4. Note for later (no action taken)

On this PC the first answer after Ollama loads a model can approach or exceed the 60 s default. The Owner can raise `timeout_seconds` (5–300) in `%LOCALAPPDATA%\KYRON\ai.json` without a code change. Pre-loading or keeping the model in memory would be new behaviour outside v0.1.1 and is not implemented.
