# Architecture Authority Ruling Record — SY-004 Technical Specification v0.1.0 (2026-12-18)

**Recorded by:** Claude (A-6), at the Project Owner's instruction. Claude records; it does not rule.
**Ruling date:** 2026-12-18.
**Document ruled on:** `SY-004_TECHNICAL_SPECIFICATION_v0.1.0_2026-12-18.md`, SHA-256 `bad888ff9c67c145ceeafdec297cc53b8a21c6a10dbfbf4a45f42950e7ef6adb` (identical to the version submitted with `AA_REVIEW_REQUEST_SY-004_SPECIFICATION_v0.1.0_2026-12-18.md`; integrity output in `g1_evidence\SY-004_G2_INTEGRITY_OUTPUT_2026-12-18.txt`).

> **Source and its limit.** This record is made from the Project Owner's relay of the ruling (instruction "SY-004 — Project Owner Approval Recording and G2 Readiness Preparation", 2026-12-18, §3). **The Authority's own verbatim text was not supplied to A-6.** The relay is reproduced below word for word. A-6 knows of no Authority constraint beyond those relayed, and adds none. If the verbatim ruling contains more, it should be supplied and recorded as an addendum.

## 1. Ruling (relayed verbatim)

~~~~text
Ruling status
APPROVED WITH REQUIRED OWNER CONFIRMATIONS

Architecture approach approved, subject to Project Owner confirmation of S-1 through S-4.

- Q-1: Internal read-only forwarding through the facade; no public facade method.
- Q-2: Conversation may import approved types and HISTORY_LIMIT from `eren/execution`; no direct Mission Manager or history-store calls.
- Q-3: `StoredMissions.status` defaults to LOADED for compatibility; `load()` explicitly sets the status for each path.
- Q-4: DS-9 coverage rule is acceptable; uncertain truncated history must not be reported as empty.
- Q-5: Naive stored timestamps are interpreted as UTC; naive injected `now` is interpreted as local wall-clock time.
- Q-6: Without a Mission Manager, retain the existing SY-003 briefing frame without a summary. On-demand request returns: "Today's mission summary is unavailable."

Required constraints — Preserve:
- Existing architecture boundaries.
- Single Mission Manager ownership.
- Read-only `MissionManager.view(history=50)`.
- No direct `missions.json` access from conversation.
- History status fixed for the lifetime of a Mission Manager session.
- Existing recovery behaviour unchanged.
- No threads, timers, polling, network access or AI-generated summaries.
- No additional Mission Manager changes under DS-17.
- SY-003 and AI-011 protected.

The ruling also requires first-instance KYRON startup to invoke the briefing request on every start, not only Windows login starts.
~~~~

## 2. Effect on the specification

| Item | Specification v0.1.0 | Agreement |
|---|---|---|
| Q-1 to Q-6 | §21.1: each proposed answer | Each ruling matches the proposed answer; nothing to change |
| Required constraints | §4 N-1 to N-7, §5, §8, §9, §19 | Already stated |
| Every-start briefing request | §5 (`main.py` row), §6, DS-1 | Already stated |
| Findings requiring correction | — | **None relayed.** There is no finding-resolution step, and v0.1.0 remains the version for Owner approval, unchanged |

The approval is conditional on S-1 to S-4. The Project Owner confirmed them on 2026-12-18 (`OWNER_DECISION_RECORD_SY-004_S-1_TO_S-4_2026-12-18.md`).
