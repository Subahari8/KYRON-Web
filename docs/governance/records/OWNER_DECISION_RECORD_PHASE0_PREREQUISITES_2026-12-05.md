# Owner Decision Record — Phase 0 Prerequisite Decisions (KYRON_UNIFIED)

**Record type:** Project Owner decisions, recorded in the scratchpad as Blueprint §7.1 step 0.1 provides ("in the scratchpad until the repository exists, then in `docs/governance/`").
**Decided by:** the Project Owner, by explicit instruction in this session on **2026-12-05** ("KYRON — OWNER DECISIONS EXECUTION & BLUEPRINT ALIGNMENT": "The Project Owner has explicitly approved the consolidated decision set presented on 2026-12-05").
**Recorded by:** Claude, at the Project Owner's instruction. Claude records; it does not decide.
**Decision set referred to:** `PHASE0_READINESS_PACKAGE_2026-12-05.md` §1 (SHA-256 `19eaa811d77e93b252678a1a56904e43f39abf3857a04905df117a38749cb5e3`).

**Effect:**
- ADR approvals take effect only when recorded in the Architecture Decision Log (Constitution §7.4).
- V1 Freeze 1.4.0 takes effect only when recorded in `KYRON_UNIFIED/docs/governance/` (A-4 status line).
- Both are recorded during Phase 0.
- **This record does not authorize Phase 0**, any snapshot, any package (G1 or G2), any implementation, commit, merge or push.

**Approved documents are not edited.** Approval binds to the exact file identified by its SHA-256 below. Marks inside those files that read "proposed Owner decision" or "for the Project Owner's confirmation" (AA-04, AA-09, AA-14) are resolved by this record, without rewriting the approved text (Constitution §7.5, applied by analogy to approved documents).

---

## Decisions, in the governing order

Order source: A-4 Revision 6 §1 — "(1) A-3 (ADR-011); (2) A-5 and A-6; (3) A-4". AA-04, AA-09 and AA-14 are decided first because they resolve marks inside ADR-011 and A-4 (readiness package §1). A-7 and A-8 are not ordered relative to A-4 by any source (Blueprint §8 A lists them as required before Phase 0), so the order given by the Project Owner (after A-4) involves no discrepancy.

| Step | ID | Decision recorded | Exact subject | Status |
|---|---|---|---|---|
| 1 | **AA-04** | **Approved** — power commands (shutdown, restart, sleep), after the user's confirmation, are handled as **missions** | ADR-011 R2.4 D10 row "Missions versus direct requests"; A-4 R6 §3 area 4 | Decided. Resolves the "proposed Owner decision (AA-04), not decided" mark in A-4 R6 and the **[P]** on that classification in ADR-011 R2.4 D10 |
| 1 | **AA-09** | **Approved** — prefix `UIK` designated for area 2 (Desktop Foundation); new packages `UIK-<NNN>` from UIK-001; UIK-02a and UIK-02b keep their IDs; FI/SY/UI boundary as stated | A-4 R6 §4.2 Package System; §6 Q-A4-7 note | Decided |
| 1 | **AA-14** | **Approved** — screen capture deleted after the answer and on every failure path; a capture left by a crash is deleted at the next start, before EREN accepts requests; memory-only capture if the package specification shows it works reliably | A-4 R6 §3 area 6, §6 Q-A4-5 note; ADR-011 R2.4 D13 | Decided |
| 2 | **A-3** | **Approved** — ADR-011 **Revision 2.4** | `ADR-011_DRAFT_UNIFIED_KYRON_ARCHITECTURE_2026-12-05_R2.4.md`, 45,196 bytes, SHA-256 `8452bb6760fa5ad3ff9459d5bf0cb256e1a7dbf9a59f252ddee84e63282b8d97` | **Approved; not in effect** until recorded in the `KYRON_UNIFIED` Architecture Decision Log (Constitution §7.4). Does not amend ADR-002 (ADR-011 Q-2) |
| 3 | **A-5** | **Conditionally approved** — governance adoption by the Blueprint §4A.1 mechanism (approvals do not transfer automatically; the Project Owner adopts the baseline by explicit record; documents copied byte-identical with hashes in Phase 0 step 0.4) | Blueprint §4A.1, §4A.3, §8 A-5; readiness package §1 item 5 | **Condition open:** the Architecture Authority's review of the documents being adopted has **not** taken place. The approval is not unconditional until that review is recorded |
| 3 | **A-6** | **Approved** — Claude designated primary implementing agent for `KYRON_UNIFIED` under A-4 R6 §4.7 (specification only after G1; implementation only after G2 and within the approved specification; no commit, merge, push, remote creation or release without explicit approval; destructive-operation list); Codex as final independent auditor only | Constitution §3 (Implementation Engineer: "another implementing agent designated by the Project Owner"); A-4 R6 §4.1, §4.7, §4.7A | Decided; operative for `KYRON_UNIFIED` work under A-4 once A-4 takes effect |
| 4 | **A-4** | **Approved, last** — V1 Freeze 1.4.0 amendment, **Revision 6** | `A-4_V1_FREEZE_1.4.0_AMENDMENT_PROPOSAL_2026-12-05_R6.md`, 49,151 bytes, SHA-256 `39ab284a25a6a0bee82e43609d505cc78e10255d542ba1b7c266725f830c1111` | **Approved; not in effect.** It takes effect when recorded in `KYRON_UNIFIED/docs/governance/` (Phase 0). **Dependency:** A-4 §1 says that if A-5 is not approved, A-4 has no effect. A-5 is approved **conditionally**, so A-4 cannot take effect until A-5's condition is satisfied and recorded |
| 5 | **A-7** | **Approved** — skeleton conventions as presented: lowercase package names; the ADR-011 D3 layout including the added folders `eren/ai`, `eren/conversation`, `eren/vision`, `eren/files`, `shared/storage` (ADR-011 Q-5); Python 3.12.10, PyQt6, pytest; screen grab in `eren/vision/` (Q-A4-5, ADR-011 D11) | Blueprint §8 A-7, §7.1 steps 0.5–0.6; readiness package §1 item 7 | Decided. Settles ADR-011 Q-5 ("Separate approval under A-7") and the Q-A4-5 placement item |
| 5 | **A-8** | **Approved in principle** — RT-001 relocated **by reuse** (Blueprint §4A.2), with the pending reviews on the relocated code (§4A.3) | Blueprint §4A.2, §4A.3, §8 A-8 | Decided in principle. The relocation itself runs as package RT-001 through **G1 and G2** (A-4 R6 §4.5); B-0 corresponds to its G2 |
| — | **Blender phase order** | **Approved conditionally** — move Blender from Phase 7 to Phase 6, directly after Missions, "provided the existing dependencies and B-1 prerequisite support this ordering" | Readiness package §2, BA-15 | **Not applied — source contradiction (see below).** The approval stands as given; Blueprint Revision 2.2 keeps Blender at Phase 7 until the contradiction is resolved |

---

## Contradiction found — Blender phase order (action stopped, as instructed)

- **Dependencies:** the Blender package needs the executor registry (Phase 5) and B-1; it does not depend on Voice & vision (Phase 6). The technical dependencies support the move.
- **Approved text, however, fixes phase numbers:**
  1. **ADR-011 Revision 2.4, D6:** "Path A vs Path B decided before **Phase 7** (B-1)". If Blender became Phase 6, this text would let B-1 be decided *after* the Blender phase. That contradicts the condition "B-1 prerequisite support this ordering" and the rule that B-1 precedes the Blender package's G1.
  2. **A-4 Revision 6:** "B-11 is decided before **Phase 6**" (§3 area 14, the excluded-list clarification, C-8, Q-A4-8). If Blender became Phase 6, this would require the voice decision before the Blender phase, which no decision intended.
- **Why not applied:** both texts were approved in this decision set (A-3, A-4). Renumbering the phases in the Blueprint alone would make the approved documents inaccurate, and re-reading them would be guessing.
- **Resolution options (Project Owner decision):**
  - (a) A documentation correction to ADR-011 and A-4 that replaces the phase numbers with phase names ("before the Blender phase", "before the Voice & vision phase"), approved by the Project Owner (Constitution §4, documentation corrections recording approved decisions), followed by Blueprint Revision 2.3 with the move; or
  - (b) keep the Phase 7 order.

---

## Items still open after this record

| Item | Owner of the next step |
|---|---|
| A-5 condition: Architecture Authority review of the documents being adopted | Architecture Authority, then Project Owner |
| Blender phase order: contradiction above | Project Owner |
| Blueprint Revision 2.2 approval | Project Owner (Constitution §5; with Architecture Authority review first if the Project Owner treats it as architectural) |
| ADR-002 addendum (draft r2): adoption under Constitution §7.1, then Project Owner decision | Architecture Authority, then Project Owner — gate: before G2 of the first routing package, not Phase 0 |
| Confirmation of the authoritative copies of untracked documents (Review Checklist v1.1.0, ADR-001–006 texts, ADR-002) | Project Owner (as part of A-5; ADR-002 before the addendum is recorded) |
| Phase 0 authorization | Project Owner — **not given** |
