# Project Owner Decision Record — Daily Session Continuity, Decisions D-1 to D-8 (2026-12-18)

**Status:** draft record in the review folder. Placing it in `docs/governance/records/` and committing it need separate authorization.
**Recorded by:** Claude (A-6), at the Project Owner's instruction. Claude records; it does not decide.
**Source:** the Project Owner's instruction "KYRON V1 — Daily Session Continuity (Package B): Project Owner Decision Recording and G1 Preparation", 2026-12-18, §2 and §3. The decisions below are taken from it **verbatim**.
**Package:** Daily Session Continuity. Area 16, prefix `SY` (Authority ruling Q-B4). **No package ID** (assigned at G1).
**Related:** Authority ruling record `AA_RULING_RECORD_DAILY_SESSION_CONTINUITY_Q-B1_TO_Q-B4_2026-12-18.md` (review folder, kept there by decision D-7).

## 1. Decisions (verbatim)

~~~~text
D-1 — Approved capabilities
Approve all three:

1. First-of-day briefing.
2. Previous-calendar-day mission summary included in that briefing.
3. Today's mission summary on request.

D-2 — Briefing trigger
Every KYRON start.
EREN determines whether today's briefing has already been delivered.
A subsequent start on the same local calendar day must not repeat the briefing.

D-3 — Previous day
Use the previous local calendar day.
Do not search backwards for the last day that contained missions.

D-4 — Summary detail
Include:

* Counts of completed missions.
* Counts of failed missions.
* Counts of interrupted missions.
* Counts of cancelled missions.
* Up to three titles of failed or interrupted missions.

Keep the briefing concise.

D-5 — Mission date attribution
Use:

* `started_at` when available.
* Otherwise `created_at`.

Convert timestamps into the current Windows local timezone before determining the mission's calendar day.
This ensures crash-interrupted missions are attributed to the day they actually ran.

D-6 — Natural-language commands
Support the following phrases:

* "Eren, summarize my day."
* "Summarize my day."
* "Eren, summarise my day."
* "Summarise my day."
* "Eren, what did I do today?"
* "What did I do today?"

All phrases must invoke the same deterministic summary behaviour.

D-7 — Authority ruling record
Keep the Q-B1 to Q-B4 ruling record in the review folder for now.
Do not place it in the repository or commit it.
It can be considered for repository inclusion as part of a separately authorized governance-record commit.
~~~~

## 2. Required correction: empty versus corrupted history (verbatim, §3)

~~~~text
The system must distinguish:
A. Missing or genuinely empty history
Response:
"No missions recorded."
B. Corrupted or unreadable history
Response:
"Today's mission summary is unavailable."
For the previous-day briefing, use equivalent wording referring to yesterday.
Additional requirements:

* Do not fabricate mission counts.
* Do not silently represent corrupted history as an empty history.
* Do not expose technical exception details to the user.
* Record only safe diagnostic information in logs.
* Preserve the existing history recovery behaviour.
* Do not modify the 50-mission retention limit.
~~~~

## 3. Effect

- **Scope:** decisions D-1 to D-7 and the DS-10 correction are applied to the Package B documents (Revision 3).
- **Conflict raised and ruled on.** Applying correction §2 needs a way to know that the history was unreadable. That information isn't kept today (`eren/execution/history.py` `MissionStore.load`). This was raised as Authority question Q-B5. The Authority approved **Option A with required clarifications** on 2026-12-18 (`AA_RULING_RECORD_DAILY_SESSION_CONTINUITY_Q-B5_2026-12-18.md`). The ruling leaves acceptance of the limited Mission Manager change to the Project Owner (§4 below).
- **Not authorized by these decisions (D-1 to D-8):** G1, a package ID, a specification, G2, implementation, repository placement of records, commits, merges, pushes.

## 4. Decision D-8: limited Mission Manager and history-store change (decided 2026-12-18)

**D-8: acceptance of the narrowly scoped Mission Manager and history-store change (Authority ruling Q-B5, §9 item 1 and §10).**

The instruction of 2026-12-18 (§6) said the Mission Manager "remains unchanged". The Q-B5 ruling approves, as architecture only, this exception:

| File | Permitted change (ruling §2) |
|---|---|
| `eren/execution/history.py` | Determine LOADED / MISSING / UNREADABLE at load. Preserve the existing recovery. Hand the result to the Mission Manager without exposing exceptions to conversation logic |
| `eren/execution/mission_manager.py` | Retain the initial status and expose it read-only to the existing mission-history consumer |
| `eren/core/facade.py` | Optionally, one read-only forwarding method; no file access or parsing |
| `eren/conversation` | Consume the status only through that path; never read `missions.json`, parse history or recover |

**Unchanged:**

- mission execution and lifecycle, the 50 retention, timestamps and day attribution;
- recovery as externally observed: the `.corrupt` move, continuing empty, the existing log line;
- no new layers, dependencies, threads, timers or polling (ruling §5, §8).

**Options:**

1. **Accept** the change as ruled; recommended, because it is the only approved way to meet DS-10.
2. **Decline it.** DS-10's distinction between empty and unreadable history can't then be met, and the Owner correction §2 would need to be withdrawn or changed.

**The Project Owner's decision (verbatim, 2026-12-18):**

~~~~text
I accept D-8.

I approve the narrowly scoped Mission Manager and history-store change described in the Q-B5 Architecture Authority ruling.

The approval is limited to DS-14, DS-15 and DS-16, including the permitted read-only forwarding method in the facade if required.

All existing mission execution, lifecycle, recovery, retention, timestamp and day-attribution behaviour must remain unchanged.

This decision does not authorize G1, specification approval, G2, implementation, commits, merges or pushes. Those remain separate governance gates.
~~~~

**Effect:** DS-14, DS-15 and DS-16 are accepted by the Project Owner, within the limits stated, including the read-only facade forwarding method if required. All other mission execution, lifecycle, recovery, retention, timestamp and day-attribution behaviour stays unchanged. **G1, specification approval, G2, implementation, commits, merges and pushes remain unauthorized.**