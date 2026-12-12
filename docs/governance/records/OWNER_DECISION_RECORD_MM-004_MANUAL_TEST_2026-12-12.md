# Project Owner Decision Record — MM-004 Manual Test (2026-12-12)

**Recorded by:** Claude, at the Project Owner's instruction. Claude records; it does not decide.

## 1. Owner's words (verbatim)

> "i tested check the log to confirm it"

Question then put to the Project Owner: "Record the MM-004 manual test as passed?" Answer:

> "Yes, record it"

**Recorded result: the MM-004 manual test (specification v0.1.1 §5, items 1–8) PASSED**, on the Owner's PC with `main.py` at the G2 implementation (working tree on `experimental/m1-m6`, baseline `2e9e0c2`, uncommitted), Ollama 0.40.21 running.

## 2. Evidence

From the KYRON log (`%LOCALAPPDATA%\KYRON\logs\kyron.log`) and the Owner's terminal, checked by Claude:

| Item (§5) | Evidence | Result |
|---|---|---|
| 1 Remember, then recall | 14:27:46 "memory: remember, saved"; 14:27:59 "memory: recall, recalled" | Passed |
| 2 Update a fact | 14:28:09 "memory: remember, updated"; 14:28:17 a second fact saved | Passed |
| 3 List | 14:28:26 "memory: list, listed" | Passed |
| 4 Forget, then recall | 14:28:35 "memory: forget, forgotten"; 14:28:42 "memory: recall, not_found" | Passed |
| 5 Restart keeps facts | KYRON restarted 14:29:11; 14:29:21 "memory: recall, recalled" | Passed |
| 6 Chat does not use stored facts | 14:29:33 "chat: ok". The answer text is not logged (D16); the result rests on the Owner's statement | Passed (Owner) |
| 7 A command still runs | 14:29:47 request created a mission (OBS stop recording; OBS refused because nothing was recording) | Passed |
| 8 Legacy file unchanged | `C:\Eren\Memory\memory.json` SHA-256 `4FA37A5F35975353BF62DF5A08C2627D7AFED2D4A0585A01EDF8F7CCEC98523A` before (Owner's terminal) and after (Claude) | Passed |
| Privacy | No test value found in the KYRON logs (Owner's `Select-String` and Claude's search); memory log lines carry only command type and outcome code | Passed |
| Store | `%LOCALAPPDATA%\KYRON\memory\user_memory.json`: format `kyron-user-memory`, version 1, exactly `key`/`value` facts, LF, no temporary file left (structure checked by Claude; values not displayed) | Passed |

**Not run manually** (covered by automated tests T-04 and T-07): the help answer for `remember my`, and `remember to call mum` reaching chat.

## 3. Not decided by this record

Implementation acceptance beyond the manual test result, commit, merge, push, tag, release, package closure and M11 remain **not authorized**. The implementation stays uncommitted.
