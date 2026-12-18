# ADR-011 Addendum A — On-request Screen Analysis Deferred to V2

> **PENDING PROJECT OWNER APPROVAL — NOT EFFECTIVE.** After approval this text stays as it is; the Project Owner's approval record, not this banner, establishes that it is in effect.

**Related Decision:** ADR-011 — Unified KYRON Platform, Revision 2.4 (`ADR-011-Unified-KYRON-Platform.md`, SHA-256 `8452bb6760fa5ad3ff9459d5bf0cb256e1a7dbf9a59f252ddee84e63282b8d97`). **The original text of ADR-011 remains unchanged.**
**Revision:** 1.0
**Drafted by:** Claude, for the Project Owner. Architecture Authority impact review: **APPROVED WITH REQUIRED CORRECTIONS** (as relayed, 2026-12-17; `AA_RULING_RECORD_VI-001_V2_DEFERRAL_2026-12-17.md`). The corrections are applied.
**Scope:** amendment to an approved ADR and change to V1 scope (Constitution §4).
**Effective:** only on the Project Owner's explicit approval of this exact file, recorded with Architecture Decision Log entry ED-024.

---

## 1. Decision

On-request screen analysis, and image input for it, are **Deferred to V2**. They are no longer part of KYRON Desktop V1.

This follows the Project Owner's decision of 2026-12-17 (`docs/governance/records/OWNER_DECISION_RECORD_VI-001_V2_DEFERRAL_2026-12-17.md`, SHA-256 `b20240f95b5dbc94ae6e32d2eadd0ce07312e869d7ea4e3d58844c8fc7d02cda`).

## 2. What stays in V1 and what does not

| Capability | V1 status |
|---|---|
| Text chat and follow-up questions (A-4 R6 §3 row 6) | **Stays in V1**, unchanged |
| Local Ollama provider, per-task model selection, prompts as skills (A-4 R6 §3 row 7) | **Stays in V1**, unchanged |
| Web commands (A-4 R6 §3 row 8) | **Stays in V1**, unchanged |
| On-request screen analysis (row 6) | **Deferred to V2** |
| Image input for the local vision model (row 7) | **Deferred to V2** |

## 3. Provisions superseded after approval

Only these passages, and only as far as they place screen analysis or its image input in V1. All other text stays in force.

**ADR-011:**

| Passage | After approval |
|---|---|
| D10, "Missions versus direct requests": "on-request screen analysis" in the list of direct requests | Has no V1 effect |
| D11, placement rule: "capturing the screen for on-request screen analysis — `eren/vision/`" | Not a permitted V1 operating-system facility |
| D13, first scope bullet: "**on-request screen analysis and web commands** are explicitly added to V1" | Applies to web commands only |
| D13, "Implementation order, not scope": "on-request screen analysis and web commands (Q-A4-5)" | Applies to web commands only. The order of the other items is unchanged |
| D13, Q-A4-5 bullet: the passage "**Screen analysis** …" up to "no background capture" | Deferred to V2; see §5 |
| "Relationship to existing decisions", row ED-003: "on-request screen analysis and web commands added (Q-A4-5)" | Applies to web commands only |
| "Resolution of Q-1 to Q-8", row Q-5: "`eren/vision` has V1 content since Q-A4-5" | `eren/vision` has no V1 content. The empty folder stays |

**A-4 Revision 6** (`A-4_V1_FREEZE_1.4.0_AMENDMENT_R6.md`, SHA-256 `39ab284a25a6a0bee82e43609d505cc78e10255d542ba1b7c266725f830c1111`), which is not edited and is read with this addendum:

| Passage | After approval |
|---|---|
| §2, Scope Freeze row: "two capabilities are added … (on-request screen analysis; web commands …)" | Web commands only |
| §3, rule above the table: "two capabilities added to areas 6 and 8" | Web commands (area 8) only |
| §3 row 4: "screen analysis" in the list of direct requests | Has no V1 effect |
| §3 row 6: the Q-A4-5 passage on screen analysis | Deferred to V2 |
| §3 row 7: "and image input for the local vision model" | Deferred to V2 |
| §3, "Existing source capabilities": "screen analysis **included** (area 6, on request only)" | Deferred to V2 |
| §3, "Excluded (V2 Backlog)" list | Also covers on-request screen analysis and its image input |

Statements of history, such as Q-A4-5 itself and the change logs, stay as the record of what was decided on 2026-12-05.

## 4. No V1 requirement remains

The `vision` model name that the AI configuration can hold (package AI-010) is an unused setting. It is **not an active V1 requirement**, and nothing in V1 has to use, test or install a vision model for it. No code changes.

## 5. Future consideration only

The privacy rules of Q-A4-5 (explicit request only, no background capture, local processing, no stored images) are kept **for consideration** in any future V2 proposal. They are not V2 requirements, and this addendum **approves no V2 scope and no V2 implementation**. Any V2 work needs its own Owner decision and gates. Cloud vision needs a separate Owner decision and a security review.

`KYRON_UNIFIED` has no V2 Backlog document (ED-023, G-2). This addendum does not create one.

## 6. Reason

In the investigation of 2026-12-17 the local vision model `qwen2.5vl:7b` needed up to 4,852 MiB of the Project Owner's 6 GB graphics card, and a simulated game froze for 1.1 to 2.4 seconds whenever less memory was free. Real games, OBS and editing programs were not tested. The evidence is preserved in `KYRON_Review\V2_Handoff_VI-001_Screen_Analysis_2026-12-17\`.

## 7. Package status

Proposed identifier VI-001 — never formally assigned. Retained as a historical reference to the Screen Analysis investigation and its V2 handoff. No G1 was granted and no package was opened.

## 8. Not authorized by this addendum

G1, G2, any implementation, any V2 commitment, commit, merge, push, tag or release.
