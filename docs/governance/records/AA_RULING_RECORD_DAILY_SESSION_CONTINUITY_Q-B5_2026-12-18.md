# Architecture Authority Ruling Record — Daily Session Continuity, Q-B5 (2026-12-18)

**Status:** draft record in the review folder. Placing it in `docs/governance/records/` and committing it need separate authorization (as for the Q-B1 to Q-B4 record, decision D-7).
**Recorded by:** Claude (A-6), at the Project Owner's instruction. Claude records; it does not rule.
**Source:** the Architecture Authority's ruling, relayed by the Project Owner on 2026-12-18 as the complete text. Reproduced below **verbatim**.
**Reviewed request:** `AA_REVIEW_REQUEST_DAILY_SESSION_CONTINUITY_Q-B5.md` (SHA-256 `bc83de557318e45330b2665f3bedd405ca113b7714691c8fb1425a2316047fcc`), package `KYRON_AA_REVIEW_DAILY_SESSION_CONTINUITY_Q-B5_2026-12-18.zip` (SHA-256 `ec0b870dff60830979dbc719b267448f6b35617083275e1f49d6dd77cb751d66`).

## 1. Ruling (verbatim)

~~~~text
# KYRON V1 — Architecture Authority Ruling
## Q-B5: Mission History Load Status

**Package:** Daily Session Continuity (Package B)
**Area:** 16
**Prefix:** SY
**Question:** Q-B5
**Ruling:** OPTION A APPROVED WITH REQUIRED CLARIFICATIONS
**Date:** 2026-12-18

---

### 1. Authority decision

Option A is approved.

The architecture may introduce a minimal, read-only history-load status interface that distinguishes:

- `LOADED`
- `MISSING`
- `UNREADABLE`

The purpose is to allow Daily Session Continuity to distinguish genuinely empty or missing mission history from history that could not be read.

This distinction is necessary to prevent KYRON from reporting that no missions were recorded when the actual history is unavailable because of corruption.

Options B and C are rejected.

### 2. Approved architecture

The history-loading component remains responsible for determining the initial load result.

The Mission Manager remains responsible for retaining and exposing that result.

The approved ownership boundaries are:

**`eren/execution/history.py`**
- Determine whether the history file was successfully loaded, was missing, or was unreadable.
- Preserve the existing recovery mechanism.
- Expose the load result to the Mission Manager without exposing technical exceptions to conversation logic.

**`eren/execution/mission_manager.py`**
- Retain the initial history-load status.
- Expose the status through a read-only interface.
- Make the status available to the existing mission-history consumer.

**`eren/core/facade.py`**
- A narrowly scoped read-only forwarding method is permitted if required to preserve the existing facade boundary.
- It must not independently inspect files or parse mission history.

**`eren/conversation`**
- May consume the read-only status through the established architecture.
- Must not directly access `missions.json`.
- Must not duplicate mission-history parsing or recovery.

No new architectural layer is approved.

### 3. Status semantics

The three statuses have the following meanings.

**LOADED**

The existing history file was successfully read and parsed.

A valid empty history file is still `LOADED`. It must not be confused with a missing file.

**MISSING**

No mission-history file existed when the current Mission Manager session performed its initial load.

**UNREADABLE**

A mission-history file existed, but the current initial load could not successfully read or parse it.

The status describes the result of the initial load for the current Mission Manager session.

### 4. Status lifetime

The following behaviour is mandatory.

1. The status is established during the initial history load.
2. It remains unchanged for the lifetime of that Mission Manager session.
3. Creating or completing missions must not change the initial load status.
4. A successful subsequent save must not change `UNREADABLE` to `LOADED` during the same session.
5. A new KYRON session performs a new initial load and establishes a new status.
6. No background polling, repeated file inspection or timer is permitted.

The status is historical information about the initial load, not a continuously updated health indicator.

### 5. Recovery behaviour

The existing corruption recovery behaviour must remain unchanged in its externally observable behaviour.

The implementation must preserve:

1. Detection of unreadable history.
2. The existing corruption-file recovery mechanism.
3. Continuation with empty in-memory history following failed loading.
4. Existing error logging behaviour.
5. Existing retention and recovery rules.

The approved status interface must not introduce a new recovery mechanism, delete additional files, or change mission-history retention.

The implementation must not expose raw exceptions, file paths or technical corruption details to the user.

### 6. Rejected alternatives

**Option B — Inferring corruption from a leftover `.corrupt` file: REJECTED.**

A leftover corruption file may remain after recovery and may still exist during later successful sessions.

Its existence therefore cannot establish that the current session encountered unreadable history.

Using it would produce false unavailable-history messages.

**Option C — Direct history-file access from `eren/conversation`: REJECTED.**

This would bypass the Mission Manager's ownership of mission history, duplicate parsing responsibilities and conflict with Q-B2.

### 7. Required requirements and acceptance-criteria corrections

DS-10 and AC-16 must be corrected to use the approved status interface.

The acceptance criteria must explicitly verify:

| Scenario | Expected status |
|---|---|
| Valid populated history | LOADED |
| Valid empty history | LOADED |
| Missing history file | MISSING |
| Existing corrupted history | UNREADABLE |

Additional deterministic acceptance coverage is required for:

- Status remains unchanged after successful mission creation and saving.
- Status remains unchanged after a successful save following an initially unreadable load.
- A fresh Mission Manager session establishes a new status.
- Existing corruption recovery behaviour remains unchanged.
- Conversation logic receives status only through the approved architecture boundary.
- No direct file access or duplicate parsing is introduced.

All new and modified acceptance criteria must retain complete two-way traceability to the requirements.

### 8. Scope restrictions

This ruling does not authorize:

- Changes to mission execution or mission lifecycle.
- Changes to the 50-mission retention limit.
- Changes to mission timestamps or day attribution.
- Conversation restoration.
- AI-generated summaries.
- Background polling or monitoring.
- New dependencies or architectural layers.
- Changes to AI-011 or SY-003.
- Any work belonging to Package A.

### 9. Unresolved matters

The following remain Project Owner decisions or subsequent governance gates:

1. Whether the Project Owner accepts the narrowly scoped Mission Manager/history-store change.
2. Whether the Project Owner approves the corrected Package B governance documents.
3. Whether G1 should be requested and granted.
4. Subsequent specification approval, Authority review and G2.
5. Implementation and verification authorization.

No package ID is assigned by this ruling.

### 10. Conditions for proceeding

The implementation assistant must first:

1. Record this ruling without changing its meaning.
2. Update DS-10 and AC-16.
3. Update requirements-to-acceptance traceability.
4. Update architecture alignment and risk documentation.
5. Update the G1 readiness report.
6. Preserve previous document revisions.
7. Rebuild and verify the SHA-256 manifest.
8. Present the corrected documents to the Project Owner.

The Project Owner must separately approve the limited Mission Manager change.

**This ruling approves the architecture only. It does not grant G1, approve a specification, grant G2 or authorize implementation.**
~~~~

## 2. How the conditions (§10) are met in Revision 4 of the Package B documents

| # | Condition | Where |
|---|---|---|
| 1 | Ruling recorded without change | This record |
| 2 | DS-10 and AC-16 updated | `DSC_REQUIREMENTS_AND_ACCEPTANCE_CRITERIA_DRAFT_2026-12-18.md` (Rev 4): DS-10, AC-16; new DS-14 to DS-16, AC-26 to AC-32 |
| 3 | Traceability updated | Same document §3; `DSC_ARCHITECTURE_ALIGNMENT_AND_TRACEABILITY_2026-12-18.md` (Rev 4) |
| 4 | Architecture alignment and risk documentation | `DSC_ARCHITECTURE_ALIGNMENT_AND_TRACEABILITY_2026-12-18.md`, `DSC_RISK_AND_DEPENDENCY_ASSESSMENT_2026-12-18.md` (Rev 4) |
| 5 | G1 readiness report | `DSC_INITIATION_READINESS_REPORT_2026-12-18.md` (Rev 4) |
| 6 | Previous revisions preserved | `superseded_r1\`, `superseded_r2\`, `superseded_r3\` |
| 7 | Manifest rebuilt and verified | `MANIFEST_SHA256.txt` |
| 8 | Presented to the Project Owner | The Owner decision record §4 presents decision D-8 (the limited Mission Manager change) |
