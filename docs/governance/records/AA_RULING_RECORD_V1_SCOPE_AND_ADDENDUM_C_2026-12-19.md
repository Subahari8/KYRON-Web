# Architecture Authority Ruling Record — V1 Scope Completion and ADR-011 Addendum C (2026-12-19)

> **Draft record for placement by the Project Owner's decision. Not placed in the repository.**

**Recorded by:** Claude (A-6). The ruling was relayed by the Project Owner on 2026-12-19. Claude records it and does not interpret it in §1.
**Submission ruled on:** `KYRON_AA_SUBMISSION_V1_SCOPE_2026-12-19.zip`, SHA-256 `0f94f8b8c1b626a2fc42c91df290d71ee2803507820d398c495f3d8eb543af5a` (kept in `submitted_r2\`).
**SHA-256 of the ruling text in §1** (UTF-8, LF, without the fence lines): `4209ad28c3f71350c000ee674f7915c71843898293467cf8456c4b347eaf8e46`

## 1. Ruling as relayed (verbatim)

~~~~text
# KYRON DESKTOP V1
## ARCHITECTURE AUTHORITY — CONSOLIDATED RULING

**Date:** 19 December 2026  
**Subject:** V1 Scope Completion and ADR-011 Addendum C  
**Repository baseline supplied:** `experimental/m1-m6`  
**Reference HEAD:** `e5845a634093a2a1917305a750cb10b324d0639d`  
**Submission:** `KYRON_AA_SUBMISSION_V1_SCOPE_2026-12-19.zip`

**Overall disposition: APPROVED WITH REQUIRED CORRECTIONS**

This ruling is based on the 17 submitted files and their documented evidence. It is an architectural review, not an independent repository execution audit.

---

# PART I — ADDENDUM C REVIEW

### Q1. Compatibility and instrument

**RULING: APPROVED WITH CORRECTIONS**

ADR-011 Addendum C is an appropriate instrument for consolidating these scope and architectural changes.

It must be read together with:
- ADR-011 Revision 2.4.
- ADR-011 Addendum A.
- ADR-011 Addendum B.
- A-4 V1 Freeze Revision 6.

Existing approved documents must not be silently rewritten.

Corrections:
1. Clearly identify every superseded clause.
2. Preserve unaffected decisions.
3. Distinguish Owner scope decisions from Authority architecture rulings.
4. Add an explicit effective-date and approval condition.
5. Do not describe this ruling itself as Project Owner approval.

### Q2. Natural-language understanding inside the Brain

**RULING: APPROVED**

Natural-language understanding may be extended inside the existing Brain.

No separate Semantic Engine is authorized or required.

The existing architecture remains:

`Facade → Brain → Plan → Mission Manager → Executor Registry → Executor → Application Adapter`

The existing Blender queue/bridge architecture remains separate.

The implementation must:
- Preserve deterministic routing.
- Avoid using the AI model to select or authorize actions.
- Avoid adding unnecessary dependencies.
- Preserve the separation between understanding an instruction and executing it.

### Q3. Spelling tolerance and safe intent resolution

**RULING: APPROVED WITH CONDITIONS**

**(a) Three outcomes**

Approved:
- CERTAIN
- UNCERTAIN
- NO MATCH

**(b) Automatic handling of certain corrections**

Approved with restrictions.

A uniquely identified, low-risk supported request may proceed after correction, with EREN explicitly stating what it understood.

However:
- Stop, close, shutdown, sleep and other consequential operations must require explicit confirmation.
- Destructive operations must never rely on automatic typo correction.
- An uncertain interpretation must never execute.
- Negation must take precedence over spelling correction.
- Multiple plausible interpretations require clarification.

**(c) Closed packages**

Approved with conditions.

The Q-B3 precedent may be used.

A new language-understanding package must explicitly identify every closed-package behaviour it intends to extend.

For each extension, document:
- Original package.
- Original requirement.
- Existing behaviour.
- Proposed changed behaviour.
- Regression tests.
- Approval and acceptance evidence.

Closed package records and closure status remain unchanged.

No unlisted behaviour may be modified.

**(d) Technical route**

Approve route (i), with strict scope control:

A deterministic correction step may precede existing matchers, but only for explicitly authorized command vocabulary and package behaviours.

Every existing phrase list must have regression coverage.

Search text, names, remembered facts, arbitrary user content and ordinary conversational text must not be automatically rewritten.

The correction step must not turn ordinary questions into commands.

---

# PART II — VOICE ARCHITECTURE

### Q4. Voice placement

**RULING: APPROVED WITH CORRECTIONS — OPTION V-1**

Approve the following responsibility split:

**Desktop layer**
- Microphone capture.
- Push-to-talk user interface.
- Audio playback.
- Speech output through the approved desktop facilities.

**EREN layer**
- Speech recognition.
- Recognized-text processing.
- Existing Brain routing.
- Voice worker lifecycle.

This is an approved architectural direction, not implementation authorization.

ADR-011 D4 must be clarified so that Qt remains confined to the desktop layer.

EREN must not import Qt.

The speech-recognition worker must not block the Qt main thread.

### Push-to-talk interaction

The implementation specification must use:

**Hold-to-talk.**

- Press and hold the visible microphone control.
- Release to stop recording.
- Display a clear active-recording indicator.
- Provide a Cancel control.
- Do not listen when the control is inactive.
- Do not listen at startup.
- Do not introduce background listening.

Wake-word detection and continuous listening remain V2 exclusions.

### Q5. Dependencies and privacy

**RULING: APPROVED WITH CONDITIONS**

**(a) Privacy**

Approve the proposed privacy boundaries:

- Local processing only.
- No network transmission.
- Audio retained in memory only.
- Audio discarded after recognition.
- Audio discarded on cancellation and failure.
- No audio content in logs.
- No persistent audio recordings.

**(b) Testing**

Candidate engines may be tested only after separate explicit Project Owner authorization.

Testing authorization does not approve the engine for production.

**(c) Model distribution**

Approve documented manual installation with:
- Fixed model version.
- Source and licensing information.
- SHA-256 verification.
- No runtime model downloads.
- No automatic cloud access.

No particular speech engine is approved by this ruling.

CPU processing is preferred.

Performance impact on games, OBS recording and local AI must be measured before production approval.

---

# PART III — NOTIFICATIONS AND POWER COMMANDS

### Q6. Desktop notifications

**RULING: APPROVED WITH CORRECTIONS**

Approve the minimum notification architecture.

Owner: `desktop/system`.

Notification events:
1. Mission failure or interruption.
2. Mission completion while the KYRON window is hidden or inactive.

Use the existing tray notification mechanism.

No new polling, repeating timer, sound system, notification history or settings interface is authorized by this ruling.

Notification content must not disclose:
- Conversation text.
- Memory contents.
- Sensitive file paths.

Mission outcome and title are sufficient.

### Q7. Shutdown and sleep

**RULING: APPROVED**

Confirm the responsibility split:

- `desktop/system`: user interface, confirmation, countdown, cancellation and lifecycle coordination.
- `eren/engines/system.py`: execution of the approved operating-system command after confirmation.

V1 power-command scope:

| Operation | Ruling |
|---|---|
| Shutdown | V1 |
| Sleep | V1 |
| Restart | V2 |
| Lock | V2 |
| Hibernate | Outside V1 |
| Sign out | Outside V1 |

Existing safeguards remain mandatory:
- Yes/No confirmation.
- Visible five-second countdown.
- Cancel option.
- Refusal while a mission is active or queued.
- Recheck immediately before execution.
- No forced closing of other applications.
- Refuse sleep while EREN's AI is preparing.
- No modification to closed AI-011.

### Q-A1. Confirmation and countdown placement

**RULING: APPROVED**

The confirmation dialog and countdown belong in `desktop/system`.

The mission is created only after confirmation and countdown completion.

Cancellation must prevent mission creation.

### Q-A2. Operating-system mechanism

**RULING: APPROVED WITH CONDITIONS**

Approve shell-free Windows API calls through `ctypes` in:

`eren/engines/system.py`

Use the approved non-forced shutdown and explicit sleep mechanisms.

No shell execution, forced shutdown flags, `os.system`, `os._exit` or subprocess-based power execution.

Any privilege requirement must be documented and tested.

### Q-A3. Refusal rules

**RULING: APPROVED**

Refusal checks must occur:
1. When the request is received.
2. At the end of the countdown.
3. Inside the executor immediately before the operating-system call.

Enforce one outstanding power request at a time.

### Q-A4. Five-second countdown

**RULING: APPROVED**

A single bounded countdown is compatible with the SY-003 restriction on repeating timers.

It must:
- Exist only during the user-confirmation period.
- Stop immediately on cancellation or completion.
- Introduce no recurring polling or background activity.

SY-003 remains closed and unchanged.

### Q-A5. Windows shutdown cancellation

**RULING: CONDITIONALLY APPROVED — OPTION 2**

Approve the proposed architecture in principle:

Request a non-forced Windows shutdown while KYRON remains operational.

KYRON participates in Windows session-end handling.

If Windows actually proceeds with shutdown, KYRON performs its orderly shutdown sequence.

If another application cancels shutdown, KYRON remains running.

**Mandatory condition:** Probe P-E must be completed and its evidence reviewed before this design is included in an approved implementation specification.

Until then, Q-A5 remains conditionally approved, not implementation-ready.

Do not substitute the original prepare-first design without another Authority review.

### Q-A6. AI preparation status

**RULING: APPROVED WITH DOCUMENTED LIMITATION**

The existing facade `ai_status()` may be read to refuse sleep while the AI is preparing.

AI-011 must remain unchanged.

The automatic-sleep interaction must be documented as a known limitation.

### Q-A7. Power-command routing

**RULING: APPROVED**

Power commands must have a dedicated Brain target.

They must not collide with the existing Windows application `SYSTEM` target.

The commands must not be reachable through an unconfirmed spelling correction.

The specification must define exact supported phrases and negative cases.

### Q-A8. Functionality Register and Coding Standard

**RULING: APPROVED WITH CORRECTIONS**

The submitted Functionality Register remains a draft and is not adopted as a controlling record.

Its status must not be upgraded without the required formal review and Owner approval.

Coding Standard v0.3.5 is acknowledged as Owner-approved according to the referenced approval record. The exact approval record must be verified and retained in the repository evidence before it is cited as a controlling baseline.

---

# PART IV — GOVERNANCE

### Q9. Consolidated M1–M7 retrospective review

**RULING: APPROVED IN PRINCIPLE — OWNER AMENDMENT REQUIRED**

A single consolidated retrospective governance review may replace seven separate review cycles, provided that every module retains its own evidence and individual disposition.

The consolidated record must include, for each module:
- Package identity.
- As-built specification.
- SHA-256.
- Provenance.
- Automated test evidence.
- Manual acceptance evidence.
- Limitations and exceptions.
- Authority review result.
- Explicit Owner approval.

No module is approved by implication.

No approval may be backdated.

GD-001 must retain its actual governance status until its individual evidence is reviewed.

The proposed amendment to A-4 §4.5 requires a separate formal Owner decision and approval.

This ruling does not itself amend A-4.

### Q10. Conflicts K-1 to K-6

**RULING: APPROVED WITH CORRECTIONS**

- K-1: Natural-language understanding may be explicitly retained in V1.
- K-2: Desktop-only Qt responsibility is approved as described in Q4.
- K-3: Power execution follows the D3/D11 responsibility split.
- K-4: Closed-package extensions require explicit package-level governance.
- K-5: Home panel file search only. Typed and spoken natural-language file discovery remains outside V1.
- K-6: No Semantic Engine is introduced.

---

# PART V — REQUIRED ADDENDUM C CORRECTIONS

Before Owner approval, Claude must revise the draft to incorporate:

1. V-1 voice placement.
2. Hold-to-talk interaction.
3. Explicit desktop/EREN responsibility boundaries.
4. Three deterministic language-resolution outcomes.
5. Closed-package extension restrictions.
6. Confirmation rules for consequential actions.
7. Notification event definitions.
8. Q-A1 to Q-A8 power-command rulings and conditions.
9. Explicit P-E dependency for Q-A5.
10. M1–M7 retrospective governance amendment as a separate Owner decision.
11. Functionality Register draft status.
12. Clear distinction between approved architecture and implementation authorization.

No unrelated architecture redesign is authorized.

---

# PART VI — IMPLEMENTATION READINESS

The following work may be prepared for future package initiation after the required Owner decisions and document updates:

| Workstream | Status |
|---|---|
| Natural-language understanding | Architecture approved; package gates required |
| Notifications | Architecture approved; package gates required |
| Shutdown and sleep | Architecture approved; P-E condition remains |
| Basic voice | Architecture approved; engine selection and testing outstanding |
| M1–M7 retrospective governance | Owner amendment required |
| Blender transformations | V2 |
| Additional animations and icons | V2 |
| Restart | V2 |

Voice implementation must follow successful language-understanding integration.

No implementation may begin without G1, approved specification, G2 and explicit Project Owner implementation authorization.

---

# PART VII — FINAL AUTHORITY DISPOSITION

The proposed ADR-011 Addendum C is:

**APPROVED WITH REQUIRED CORRECTIONS.**

The architecture direction is approved subject to the conditions above.

The Project Owner must receive the corrected final draft and explicitly approve its exact version.

This ruling:
- Does not make Addendum C effective.
- Does not amend A-4 or ADR-011 automatically.
- Does not grant G1 or G2.
- Does not authorize implementation.
- Does not authorize PC probes.
- Does not approve speech engines or dependencies.
- Does not reopen closed packages.
- Does not authorize commits, merges, pushes or tags.

**The next action belongs to Claude:** prepare the corrected drafts and a separate proposed A-4 amendment for M1–M7.

Then STOP and return the documents to the Project Owner for review.
~~~~

## 2. Where each required correction is applied

| Part V | Applied in |
|---|---|
| 1 to 3 Voice placement, hold-to-talk, desktop and EREN boundaries | Addendum C §4 |
| 4 to 6 Three outcomes, closed packages, confirmation rules | Addendum C §3 |
| 7 Notification events | Addendum C §5 |
| 8, 9 Q-A1 to Q-A8, and probe P-E for Q-A5 | Addendum C §6 |
| 10 M1 to M7 amendment as a separate Owner decision | `A-4_AMENDMENT_M1-M7_RETROSPECTIVE_REVIEW_DRAFT.md`; Addendum C §8 |
| 11 Functionality Register status | Addendum C §8; clarification request |
| 12 Approved architecture, not implementation authorization | Addendum C, banner, §0 and §10 |
| Q1 corrections 1 to 5 | Addendum C §0 and §2 |

## 3. Checks on facts stated in the ruling

| Statement | Result |
|---|---|
| Q-A8: Coding Standard 0.3.5, "exact approval record must be verified and retained in the repository evidence" | **Verified.** `docs/04_CODING_STANDARD.md` has SHA-256 `224919995fbabbd8aa5a5bce17abfcf7ab95a304dc61a474cf8f0a4b129cc73a`, the hash approved in `docs/governance/records/OWNER_APPROVAL_RECORD_CODING_STANDARD_0.3.5_2026-12-08.md`, which is committed |
| Q-A8: the Functionality Register "remains a draft and is not adopted as a controlling record" | **Differs from the approval records.** See `AA_CLARIFICATION_REQUEST_Q-A8_AND_READINGS_2026-12-19.md` |

## 4. Effect

As the ruling states: it does not make Addendum C effective, amend A-4 or ADR-011, grant G1 or G2, or authorize implementation, PC probes, speech engines, dependencies, commits, merges, pushes or tags.

---

## 5. Clarification ruling (2026-12-19), appended

**This section is a separate, later ruling.** §1 to §4 above are unchanged.

**Form of the relay.** The Project Owner relayed the clarification in summary, on 2026-12-19. **The Authority's full text was not supplied, so it is not quoted here.** The text below is the Project Owner's message, word for word. If the full text is supplied, it can be appended.

~~~~text
The Architecture Authority has issued the clarification rulings for Q-A8, Q3(b), Q-A3 and Addendum C §3.6.
Update the following drafts:

1. ADR-011 Addendum C.
2. Owner Decision Record.
3. Supporting Change Register.
4. Architecture Authority ruling record.

Preserve the original Authority ruling and append the clarification as a separate dated ruling. Do not overwrite or reinterpret previous decisions.
Specific corrections:

* Functionality Register: record its approved/adopted status using the Owner approval evidence.
* Stop/close: preserve existing exact-command behaviour. Corrected consequential commands require confirmation.
* Power executor: refuse only when another mission is active or queued.
* Context: retain short-term context throughout an active interaction, with safe expiry and ambiguity handling.

Keep Q-A5 conditionally approved. P-E remains outstanding and requires separate Owner authorization.
Do not modify controlling documents yet.
Do not implement anything.
Do not create package IDs or grant G1/G2.
Do not commit, merge or push.
Prepare the corrected Addendum C and supporting records. Calculate and report the final SHA-256.
STOP and return the exact documents for Project Owner review.
~~~~

| Subject | Clarification as relayed | Applied in |
|---|---|---|
| Q-A8 | The Functionality Register's approved and adopted status is recorded, using the Owner's approval evidence | Addendum C §6.3 and §8; evidence in `AA_CLARIFICATION_REQUEST_Q-A8_AND_READINGS_2026-12-19.md` §1 |
| Q3 (b) | Exact "stop" and "close" commands keep their existing behaviour. Corrected consequential commands require confirmation | Addendum C §3.3 |
| Q-A3 | The power executor refuses only when **another** mission is active or queued | Addendum C §6.2 and §6.3 |
| Addendum C §3.6 | Short-term context is kept throughout an active interaction, with safe expiry and ambiguity handling | Addendum C §3.6 |

**Relation to the first ruling.** For the register's status, this clarification is the later statement and answers the difference noted in §3. The first ruling's text on Q-A8 stays in §1 as it was given. **Q-A5 stays conditionally approved; probe P-E is outstanding and needs separate Owner authorization.**
