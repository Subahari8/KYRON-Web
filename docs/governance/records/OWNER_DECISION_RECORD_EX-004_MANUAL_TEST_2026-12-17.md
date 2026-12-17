# Project Owner Decision Record — EX-004 Manual Test and Implementation Acceptance (2026-12-17)

**Recorded by:** Claude, at the Project Owner's instruction. Claude records; it does not decide.

## 1. Owner's words (verbatim)

> "Something failed" (first run)

> "Both worked" (after the retry of steps 7 and 8)

**Question then put to the Project Owner:** "Record the test as passed, accept EX-004, and authorize commit and closure?" **Answer:** "Yes, all of it"

**Statement put to the Project Owner, which that answer adopts:**

> "I confirm the EX-004 manual test passed, including that the pages in steps 1–4 and 7 appeared in my browser. I accept the EX-004 implementation and authorize its commit and package closure on experimental/m1-m6. I do not authorize merge, push, tag, release, production designation or M13."

**Recorded result: the EX-004 manual test (specification v0.1.1 §5) PASSED**, on the Owner's PC with `main.py` at the G2 implementation (working tree on `experimental/m1-m6`, baseline `27a8c84`, uncommitted). **Implementation ACCEPTED.**

## 2. Evidence

From `%LOCALAPPDATA%\KYRON\logs\kyron.log`, the missions file and `web.json`, checked by Claude. The log does not contain request texts (D16), so requests are matched to the guide's steps by order, type and outcome. The log shows hand-over to the browser only; that pages appeared is the Owner's confirmation.

| Step (`EX-004_MANUAL_TEST_GUIDE_2026-12-17.md`) | Evidence (2026-12-17) | Result |
|---|---|---|
| 1 `open youtube` | 21:17:39 site list created on first use; "web: open, opened" | Passed |
| 2 `open gmail` | 21:17:53 "web: open, opened" | Passed |
| 3, 4 Google and YouTube searches | 21:18:10 and 21:18:32 "web: search, searched"; no mission created | Passed |
| 5 `open https://example.com` | 21:18:57 "unsupported (web: open, typed_address)" | Passed |
| 6 `don't open youtube` | 21:19:06 "unsupported (negated)" | Passed |
| 7 Own site, `open github` | 21:19:15 and 21:23:09 "unsupported (incomplete)"; `web.json` was unedited when checked at about 21:22. After GitHub was added: 21:23:30 "web: open, opened" | Passed on retry |
| 8 Godot command | 21:23:53 mission created; 21:23:55 "Godot run: running", completed | Passed |
| 9 Chat question | 21:21:28 "chat: timeout": Ollama was still loading its model at the 60 s limit. Next request, 21:22:05, "chat: ok" | Passed on retry |
| Privacy | No site name, search text or address of the test in the log (0 matches) | Passed |

Neither first-run problem was an EX-004 defect, and no code was changed. The chat timeout is existing M9 behaviour.

## 3. Not authorized

Merge, push, tag, release, production designation, M13.
