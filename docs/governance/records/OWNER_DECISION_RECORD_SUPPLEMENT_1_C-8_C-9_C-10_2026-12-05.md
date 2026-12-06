# Owner Decision Record — Supplement 1 (C-8, C-9, C-10; Blender phase order)

**Supplements:** `OWNER_DECISION_RECORD_PHASE0_PREREQUISITES_2026-12-05.md` (SHA-256 `7b05e779d5f581ac68013397b0e5f37c3670c407e50fd581d309fd0a1cd95fb6`), which is preserved unchanged.
**Decided by:** the Project Owner, by explicit instruction in this session on **2026-12-05** ("KYRON Governance — Record Owner Decisions and Resolve ADR-001").
**Recorded by:** Claude, at the Project Owner's instruction. Claude records; it does not decide.
**Subject:** rows C-8, C-9 and C-10 of `A-5_ADOPTION_RECONCILIATION_RECORD_DRAFT_2026-12-05.md` (SHA-256 `fe2f87179e8d82cd7044e37e07b3793e8fb7c5f70824ac157b1d799956c6bf0f`).
**Effect:** these decisions are part of the A-5 governance adoption. A-5 itself remains **conditionally approved**: the Architecture Authority's review of the adopted documents has not taken place. Nothing here authorizes Phase 0, any package (G1 or G2), any implementation, commit, merge or push.

The decision wording below is the Project Owner's, recorded as given and not broadened.

| ID | Decision (verbatim) | Recorded scope and conditions |
|---|---|---|
| **C-8** — RT-001 Relocation / Codex Gate 4 | "Approved conditionally. Preserve applicable technical review criteria. Do not transfer the legacy Gate 4 as a new authorization gate. RT-001 relocation remains subject to its applicable G1/G2 requirements." | The technical review criteria of Codex's Gate 4 Engineering Review of RT-001 that apply to the relocated RT-001 are preserved; which criteria apply is identified in package RT-001's specification and reviewed with it. Gate 4 is **not** an authorization gate in `KYRON_UNIFIED`. Authorization of the relocation is only through package RT-001's G1 and G2 (A-4 R6 §4.5) |
| **C-9** — Codex Prompt Template | "Approved for Codex-specific use only. It must not govern Claude's implementation workflow for KYRON_UNIFIED." | Codex prompt template 1.1.0 (SHA-256 `e40c26760ef2bc8a2ca3ec29678d9ec5f8a64b1af83468ae67f40e467fd5b97b`) is adopted for Codex-specific use only. Claude's implementation workflow is governed by A-4 R6 §4.5–§4.7, not by this template |
| **C-10** — KPS Template | "Approved conditionally as a reusable structural template. The implementation-agent field must be configurable. Do not hardcode Codex as the implementer for new KYRON_UNIFIED specifications." | KPS template 1.0.0 (SHA-256 `8ce9664b00789c7af1e8b630c3092f5749d0a8e970e286821172c4b5f985c799`) is adopted conditionally as a structural template. **Condition open:** its implementation-agent field (currently "Primary Implementation: Codex"; "Completed by Codex after implementation") must be made configurable before it is used for a new `KYRON_UNIFIED` specification. No template revision has been made |

**Also recorded (earlier instruction of 2026-12-05, for completeness):**

| Item | Decision | Effect on the original record |
|---|---|---|
| Blender phase order | "Keep Blender in Phase 7. Do not make further changes to ADR-011, A-4, or the Blueprint solely to move Blender to Phase 6." | Settles the "Blender phase order — approved conditionally, not applied" row of the original record: Blender stays in Phase 7 |

**Still pending (not decided here):**
- the A-5 condition (Architecture Authority review);
- the revision of the KPS template's implementation-agent field (C-10);
- the authoritative-copy confirmation of Review Checklist v1.1.0 and ADR-001, ADR-003 to ADR-006;
- the ADR-001 and ADR-002 addenda (Architecture Authority adoption under Constitution §7.1, then the Project Owner's decision);
- Blueprint Revision 2.2 approval;
- Phase 0 authorization.
