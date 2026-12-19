# Project Owner Decision Record — V1 Scope Decisions (2026-12-19) — DRAFT

> **DRAFT FOR THE PROJECT OWNER'S REVIEW. NOT PLACED IN THE REPOSITORY.** The decisions in §1 and §1A are the Owner's. **They change no V1 scope yet:** that needs the Owner's explicit approval of the corrected ADR-011 Addendum C, recorded in the Decision Log (Constitution §4, "Change to V1 scope or frozen structure").

**Recorded by:** Claude (A-6), at the Project Owner's instruction. Claude records; it does not decide.
**Source:** the Project Owner's instruction "KYRON DESKTOP V1 — Final Scope Decisions and Governance Draft Preparation", §2 and §3, and the Project Owner's follow-up instruction on file search and spelling tolerance (§1A), both received 2026-12-19. No other date or signature is recorded, because none was given.
**Draft revision:** 4. Earlier revisions are kept: 1 in `superseded_r1\`, 2 in `submitted_r2\`, 3 in `reviewed_r3\`.
**Repository state:** `experimental/m1-m6` at `e5845a634093a2a1917305a750cb10b324d0639d`.

## 1. Confirmed Owner decisions (verbatim)

~~~~text
A. Voice Capabilities
KEEP IN V1:
1. Basic speech-to-text input.
2. Basic text-to-speech output.
3. Push-to-talk interaction.
MOVE TO V2:
1. Wake-word detection.
2. Continuous background listening.
3. Advanced voice conversations.
4. Advanced voice-assistant capabilities.
5. Voice-based volume control.
Requirements:
* Voice processing must remain local to the Owner's computer.
* No online speech services are approved.
* Investigate offline speech recognition and speech synthesis.
* Prefer CPU-based processing where practical to preserve GPU resources.
* Do not approve a speech engine or dependency before technical and Authority review.
* Do not conduct tests on the Owner's PC without separate authorization.

B. Natural-Language Understanding
KEEP AS AN ESSENTIAL V1 CAPABILITY.
EREN must support:
1. Natural-language command understanding.
2. Common spelling-error tolerance.
3. Informal wording.
4. Intent recognition.
5. Context-aware follow-up instructions.
6. Understanding user intention without requiring memorization of exact commands.
7. Clarification when an instruction is ambiguous.
8. Safe handling of uncertain interpretations.
Examples:
* "Open premire" → Understand as opening Adobe Premiere Pro.
* "Start recoding" → Understand as starting OBS recording.
* "Open my blnder project" → Understand as opening a Blender project.
These examples demonstrate expected language tolerance. They do not authorize new application capabilities.
Important architectural requirement:
* Extend the existing Brain and command-processing architecture.
* Do not introduce a duplicate Semantic Engine.
* Do not let an AI model independently authorize or execute actions.
* Preserve the approved execution boundaries.
* Uncertain interpretation must trigger clarification rather than execution.

C. Desktop Experience
KEEP IN V1:
* Desktop notifications.
MOVE TO V2:
* Additional animations.
* Expanded icon set beyond the existing approved design.
Do not redesign the desktop interface or reopen completed visual-design decisions.

D. Blender Integration
KEEP EXISTING V1 FUNCTIONALITY UNCHANGED.
MOVE TO V2:
* Move existing objects.
* Rotate existing objects.
* Scale existing objects.
* Edit materials of existing objects.
Existing object creation and its current material/colour capabilities remain unchanged.
Do not reopen closed Blender-related work or modify existing implementations.

E. System Power Commands
KEEP IN V1:
1. Shutdown.
2. Sleep.
MOVE TO V2:
1. Restart.
The existing Authority decisions and unresolved power-command questions must be reviewed before preparing the final governance request.
Do not assume that this Owner scope decision replaces the required Architecture Authority ruling.

F. Other Examples — No Additional Scope Commitment
The following phrases were discussed as examples of natural-language understanding:
* "Find my latest exported video."
* "Show me yesterday's work."
They are illustrative examples only.
Do not introduce separate V1 feature requirements for:
* General latest-export discovery.
* On-demand historical session reporting.
Preserve existing file-search and Daily Session Continuity functionality as already approved.
~~~~

## 1A. File search decision and confirmed interpretation (verbatim)

~~~~text
My decision regarding file search:
Keep V1 file search limited to the existing Home panel functionality.
Do not introduce typed or spoken natural-language file discovery as an additional V1 capability. Advanced file intelligence will be discussed after V1 completion.
I also confirm the following interpretation:

1. Spelling tolerance must operate within the existing approved architecture.
2. It must not silently change the behaviour of formally closed packages.
3. Any required changes affecting closed packages must follow the appropriate governance process.
4. EREN must distinguish between understanding an instruction and having the capability to execute it.
5. Unsupported operations must receive a clear explanation rather than being executed.
~~~~

## 2. Existing approved decisions that stay in force

| Decision | Source |
|---|---|
| Voice is a V1 area; Edge online text-to-speech and Google speech recognition are not approved | Q-A4-8; A-4 R6 §3 row 14 |
| The Brain is asked first; chat only after `NOT_UNDERSTOOD` | AA-2 (AI-010); AA-M1 (MM-004); AA-W1 (EX-004) |
| Power commands, after confirmation, are missions | AA-04, ED-016 |
| Restart, lock, hibernate and sign-out are outside V1 (the Authority's table lists restart and lock as V2, hibernate and sign-out as outside V1); safeguards for shut down and sleep (Yes/No, visible 5 s countdown, refusal during missions, no forced closing) | Owner's scope revision of 2026-12-18, `AREA16_POWER_COMMANDS_INITIATION_ASSESSMENT_2026-12-18.md` §1 |
| Blender: CREATE only; KYRON does not start or close Blender | OD-3, OD-4 (M6) |
| File discovery is read-only: no file opening, no application launching, no file changes | F-4, F-8 (M5) |
| The Functionality Register is approved and adopted: R-01 to R-17, R-27 to R-33, R-34 and R-35 | Owner records of 2026-12-06, 2026-12-12 and 2026-12-17 (listed in Addendum C §8) |
| The visual design direction is post-V1 | ED-023; Owner decision of 2026-12-12 |
| The approved rules of the closed packages OBS-001, AI-010, MM-004, PR-003, EX-004, SY-003, AI-011 and SY-004 | Unchanged. Closed packages stay closed |

## 3. Existing V2 deferrals that stay deferred

From the Owner's instruction, §3: "Do not accidentally bring previously deferred functionality back into V1. Preserve:" screen analysis; learning functionality; advanced voice capabilities; wake-word detection; continuous listening; additional desktop animations and icons; Blender transformations and existing-object material editing. "Do not introduce cloud-based features into V1."

Already deferred by earlier decisions: screen analysis and image input (ED-024); adaptive learning (Q-A4-4); cloud AI providers (Q-A4-2); OCR; Godot and Premiere automation (Q-A4-3).

## 4. Architecture Authority ruling received

The Authority ruled on 2026-12-19: **approved with required corrections** (`AA_RULING_RECORD_V1_SCOPE_AND_ADDENDUM_C_2026-12-19.md`). The ruling is not an Owner approval and changes no decision in §1 or §1A.

**Clarifications**, relayed by the Owner in summary on 2026-12-19 (same record, §5): the register's adopted status; exact stop and close commands unchanged; refusal only for another active or queued mission; context kept throughout an active interaction. **Q-A5 stays conditionally approved, and probe P-E is outstanding.**

**Still needed from the Owner, as separate decisions:**

1. approval of the exact corrected Addendum C (revision 0.4), recorded in the Decision Log;
2. the A-4 amendment for M1 to M7;
3. authorization of probe P-E, before shutdown can be specified;
4. each Functionality Register row for the deferred capabilities.

## 5. A-6's notes for the Owner's check

These are A-6's readings, not Owner decisions.

1. **"Open my blnder project"**: KYRON would understand it as "open Blender" and explain that it cannot do that, because OD-4 excludes starting Blender. This applies §1A points 4 and 5.
2. **"Now make it blue"** for an object that already exists would be editing, which §1 D moves to V2. Follow-up instructions can still create a new object, for example "now a blue one".
3. **"Open premire" and "Start recoding"** are requests to closed packages (PR-003 and OBS-001). Under §1A points 2 and 3, they can work only after the language package names these changes and passes its own gates.
4. **Opening a found file** stays outside V1: the Home panel does not do it today (F-8).
5. **"Advanced file intelligence"** is recorded as a subject for discussion after V1. It is not recorded as approved V2 scope.
6. **Voice-based volume control** is read as the "volume" item of A-4 R6 §3 row 14.

## 6. Not decided or authorized

Any speech engine or dependency; tests on the Owner's PC; a package ID; G1; a specification; G2; implementation; changes to controlling documents; commit, merge, push or tag.
