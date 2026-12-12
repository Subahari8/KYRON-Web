# Project Owner Decision Record — PR-003 Manual Test (2026-12-12)

**Recorded by:** Claude, at the Project Owner's instruction. Claude records; it does not decide.

## 1. Owner's words (verbatim)

> "i ran the tests when i give open Premiere this window comes and open my project command also and check the log for verification"

> "it works" (step 2, after the project path was set)

Question then put to the Project Owner: "Record the PR-003 manual test as passed?" Answer:

> "Yes, record it"

**Recorded result: the PR-003 manual test (specification v0.1.1 §5) PASSED**, on the Owner's PC with `main.py` at the G2 implementation (working tree on `experimental/m1-m6`, baseline `336801e`, uncommitted), Adobe Premiere Pro 2026.

## 2. Evidence

From the KYRON log (`%LOCALAPPDATA%\KYRON\logs\kyron.log`), the Owner's terminal and the settings file, checked by Claude:

| Item (§5) | Evidence | Result |
|---|---|---|
| 1 "open premiere" with no project | 19:26:22 "Premiere settings file created on first use"; 19:26:24 "Premiere open: running"; mission completed. `premiere.json` created with the Premiere Pro 2026 program and an empty project. The Owner's screenshot shows Premiere's Welcome screen (Premiere alone, as specified) | Passed |
| 2 Project set → "open premiere" opens it | `premiere.json` project set to an existing `.prproj` (the Owner's test copy); 19:34:25 mission created; 19:34:27 "Premiere open: running"; mission completed. The Owner: "it works" (Premiere opened the project). KYRON's answer does not claim it (AA-P3) | Passed (Owner observation) |
| 3 Again while Premiere was open | 19:28:18 "Premiere open: exited_ok (exit code 0)" — the second start handed over to the running Premiere; mission completed; no claim that the project opened | Passed (as AA-P3 expects) |
| 4 "close premiere" | 19:28:51 mission failed with no launch (the refused action; same record as Godot's close) | Passed |
| 5 A Godot and an OBS command | 19:29:14 "Godot open: running", completed; 19:29:30 "OBS SCENE: refused" (OBS not running), as before | Passed |
| 6 No paths in the log | The Owner's `Select-String` for "Premiere Pro 2026", ".prproj" and "V1 Test" printed nothing; Claude's search found 0 matches | Passed |

The first run of step 2 (19:27:41) started Premiere alone because the project path had not yet been set; this was correct behaviour, and step 2 was then repeated with the path set. **Not run manually:** the optional bad-path check (covered by automated test T-06).

## 3. Not decided by this record

Implementation acceptance, commit, merge, push, tag, release, package closure and M12 remain **not authorized**. The implementation stays uncommitted.
