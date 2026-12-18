# Project Owner Decision Record — SY-003 Manual Test and Acceptance (2026-12-18)

**Recorded by:** Claude (A-6), at the Project Owner's instruction. Claude records; it does not decide.
**Package:** SY-003 "System Tray and Launch at Login" (M14). Specification v0.1.2 (SHA-256 `351a45e567a7283297217622a0cac815fe3acbdd624dad0046213cafe05f4785`) and MP-1 contract clarification (`00534e407f45157bf593d87ea752681e47844496979110d2608d94fc214b7830`), approved 2026-12-17; G2 granted 2026-12-17.

## 1. Project Owner's decision (verbatim, 2026-12-18)

~~~~text
I formally accept SY-003 based on the completed manual and automated test evidence.
I authorize the two SY-003 commits:

1. Implementation commit.
2. Closure commit.

The intermittent EREN chat timeout observed during manual testing must remain documented in the acceptance record.
~~~~

## 2. Effect

- **SY-003 is accepted** by the Project Owner on 2026-12-18.
- **Two commits are authorized:** the implementation commit and the closure commit. Push, merge, tag and release are **not** authorized.

## 3. Evidence

| Evidence | Result |
|---|---|
| Manual test | Performed by the Project Owner with `MANUAL_TEST_GUIDE_SY-003_2026-12-18.md` (SHA-256 `f7634d2edd1731eec592ef942e9226680cadcd06cb5e5999474cb5ed8dece196`, 11 steps). The Owner reports the manual tests as completed. Earlier the same day, the Owner reported Rest Mode (steps 3 to 5) as passed. **Step-by-step results were not itemized in the Owner's message**; this record does not add any |
| Automated, working tree (2026-12-18, before the commits) | Full suite **1,840 passed**; architecture validator 0 findings; provenance `--verify-snapshots` 0 findings (201 entries, 1,397 snapshot files) |
| Implementation report | `IMPLEMENTATION_REPORT_SY-003_2026-12-18.md` (SHA-256 `a9b70c2eef9507293c9d6f40f1a045ac32d03e65a276467496bb4c474a658f0d`): deliberate-fault checks, idle measurement (134 MB working set, 0.0 s CPU in 30 s while hidden), security self-audit |
| Real starts at sign-in | The KYRON log records 12 starts on 2026-12-18, several with the start-up briefing after Windows sign-in |

## 4. Known issue, documented at the Owner's request: intermittent EREN chat timeout

| Item | Detail |
|---|---|
| Observation | Two chat requests ended with AI-010's timeout on 2026-12-18: **08:32:08** (request sent 08:31:08) and **13:43:12** (request sent 13:42:11). The log holds outcome kinds only, never message text. Other chat outcomes that day: 9 completed, 1 "Ollama unavailable" (09:52:32, before Ollama had started after sign-in) |
| Circumstances of the 13:43 timeout | Ollama had been running since 13:18 (its own Startup shortcut). Premiere had been opened through KYRON at 13:35. The timed-out request waited the full 60 s; the next chat, 33 s later, completed in 0.3 s |
| Likely cause (not proven) | AI-010 sends no keep-alive, so Ollama unloads the model after 5 minutes without requests. The next chat must reload it within AI-010's fixed 60 s limit; a reload slowed by other programs (here possibly Premiere) can exceed it. Ollama then finishes the load, so the following chat is fast. Consistent with the log; **not proven** |
| Scope | This is **AI-010** behaviour (closed package), **not an SY-003 defect**. SY-003 does not touch chat or Ollama |
| Planned remedy | AI-011 (proposed, not yet authorized): the general-conversation model is loaded at start-up and kept loaded (`keep_alive: -1`, D-3), and chat during loading answers "still starting" instead of waiting. Until AI-011 is implemented, the timeout can recur, typically on the first chat after a period without chats |

## 5. Not covered by this record

Push, merge, tag or release. Package Index Revision 8 (not approved, O-6). The VI-001 deferral documents of 2026-12-17 and the AI-011 governance drafts, which stay uncommitted and outside these commits.
