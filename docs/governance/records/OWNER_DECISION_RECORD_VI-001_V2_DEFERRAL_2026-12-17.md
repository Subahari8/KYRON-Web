# Project Owner Decision Record — VI-001 Screen Analysis Deferred to V2 (2026-12-17)

**Recorded by:** Claude, at the Project Owner's instruction. Claude records; it does not decide.

## 1. Owner's decision (exact excerpt)

Complete text of section "1. OWNER DECISION" of the Project Owner's message "KYRON UNIFIED — VI-001 SCREEN ANALYSIS / Project Owner Decision: Defer to V2", received in the working session on 2026-12-17 at 22:43 (UTC+05:30). The four sentences were compared with the session log and match it word for word. The rest of that message is summarized below, not quoted, unless it is in quotation marks.

> I have decided to postpone VI-001 Screen Analysis from KYRON Desktop V1 to V2.
>
> This decision follows the hardware feasibility investigation conducted on 17 December 2026.
>
> Reason: The current implementation using Qwen2.5-VL 7B places excessive pressure on the RTX 3050 6GB GPU and cannot reliably coexist with gaming, OBS recording and video editing.
>
> KYRON V1 must prioritize stability, responsiveness and reliable everyday operation over additional features.

*Recorder's note, not the Owner's words:* no implementation in KYRON exists. "The current implementation" refers to the design and the probes of the investigation.

## 2. Status of VI-001

| Item | Status |
|---|---|
| Package ID | VI-001 was **proposed**. It was never formally assigned, because an ID is assigned with G1 (A-4 R6 §4.5; Package Index R7 §3) |
| G1 | **Not granted** |
| Specification v0.1.0, v0.1.1, v0.1.2 | **Drafts only; not approved** |
| Architecture Authority review | Not requested |
| G2 | **Not granted** |
| Implementation | **Not authorized; none exists** |
| Package closure | None, because no package was opened |

## 3. Effect

**Now:** the same message instructs: "Do not implement screen analysis." No work on VI-001 continues. It also instructs: "Remove VI-001 from the active V1 implementation queue only through the appropriate governance process." **So VI-001 is on hold, and its formal removal from V1 follows the steps below.**

**Not yet effective:** the formal change of V1 scope. A-4 R6 §3 rows 6 and 7 and ADR-011 D13 (Q-A4-5) still include on-request screen analysis in V1. Constitution §4 requires, for a "Change to V1 scope", an Architecture Authority impact review and the Project Owner's approval **through an ADR**, recorded in the ADR and the Architecture Decision Log. The request and the proposed texts are in `KYRON_Review\V2_Handoff_VI-001_Screen_Analysis_2026-12-17\`. **Until that is completed, this record is the Owner's decision and not an effective scope change.**

## 4. V2 candidates (summary of the Owner's list; not commitments)

Local screen analysis; smaller local vision models; improved GPU resource management; optional CPU inference; image-file analysis; OCR; Copilot-style screen sharing; advanced visual understanding; improved conversational follow-ups. Each needs its own future decision. **Cloud vision remains deferred** and requires a separate Owner decision and security review.

## 5. Evidence preserved

Every file of `KYRON_Review\M13_Screen_Analysis_2026-12-17\` is unchanged, and is also archived in `KYRON_Review\V2_Handoff_VI-001_Screen_Analysis_2026-12-17\VI-001_EVIDENCE_ARCHIVE_2026-12-17.zip` (SHA-256 `09402b4a937f0c5eccf7596b53e339bd1a612a829e4fd61725f8f09e3d6564a6`).

| File | SHA-256 |
|---|---|
| `VI-001_SPECIFICATION_DRAFT_v0.1.0.md` | `9bb820c888ee9669111c18aea1ae8aef8f580ba916eb811b064518b1f86e1f49` |
| `VI-001_SPECIFICATION_DRAFT_v0.1.1.md` | `2f7d270f7d0f9f369d03170b3233cf921a95dede2aeaa43ddff007ef1833c228` |
| `VI-001_SPECIFICATION_DRAFT_v0.1.2.md` | `c8db23ef4741ad8b9cb27121f594c96ade937c7c7acbf3b8aadc4e19c46aa154` |
| `M13_REVIEW_PACKAGE_VI-001_2026-12-17.md` | `33d1384ba3284ba8298da6efebaa2802ae11b5fa5f8b42fcb5cf1bef36e90b43` |
| `M13_REVIEW_PACKAGE_VI-001_r2_2026-12-17.md` | `9f2325f10c59692c40e3fa51a477af903e9a3e6983a900edf0f7b32442f90627` |
| `M13_REVIEW_PACKAGE_VI-001_r3_2026-12-17.md` | `c6bbb5fc48164a310d2441f26d7b693edcbe4691ce82b7ea1414758b17f14d94` |
| `PACKAGE_INDEX_PROPOSED_REVISION_8_VI-001.md` | `cbbe66c039c3322375407fff7cbd58ba202d250c1b4735d9a5b59c40a9015701` |
| `PACKAGE_INDEX_PROPOSED_REVISION_8_VI-001_r2.md` | `6d083014b71d0f2e9577f4dc8d47bd687ed74a94072293ef88414f34ca78a7a2` |
| `PACKAGE_INDEX_PROPOSED_REVISION_8_VI-001_r3.md` | `82aa4491b8098ed3bed73f8cff5acdc8396fe139ba5e3ab2e809fe61a3beaa8f` |
| `evidence/D9_MEASUREMENTS_2026-12-17.md` | `daef0719ad5eb615415c6935cbb33b8748eeeb6b45d2e0d80d6e94d1ca268b89` |

## 6. Not authorized

G1, specification approval, G2, implementation, changes to ADRs or the living Decision Log, commits, merges, pushes, and starting another package.

## 7. Correction history

**2026-12-17, at the Project Owner's instruction (documentation correction; the decision is unchanged).** The first version (SHA-256 `65ded2454e663d123d1de05cdc0103524b49041581ccd7dfaaf833f47d69e6bd`, preserved in the review folder) was headed "Owner's decision (verbatim, as given)". The quotation was checked and is exact, but its source, time and extent were not stated; they are now. One sentence of the recorder, "M13 ends at the investigation stage", went beyond the Owner's words and was replaced by the Owner's own instruction.
