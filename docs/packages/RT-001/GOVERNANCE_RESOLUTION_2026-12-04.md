# RT-001 — Governance Resolution

**Recorded:** 2026-12-04, under explicit Project Owner authorization ("KYRON RT-001 — Authorized Governance and Document Integrity Correction").
**Governing rule:** `docs/Constitution/KYRON_CONSTITUTION.md` v1.0.0; Architecture Decision Log entry ED-010. **Both were approved by the Project Owner on 2026-12-04; the resolutions below are in effect.**
**Implementation Status:** Not authorized.

This record resolves the governance questions raised while preparing RT-001 decisions (identifiers G-1 to G-7 from the 2026-12-04 decision docket) and corrects the dependencies between them and the RT-001 gates. It decides no RT-001 architecture item.

## 1. Governance questions and their resolution

| ID | Question | Resolution | Rule |
|---|---|---|---|
| G-1 | Who authorizes documentation passes on this package? | The Project Owner. The Architecture Authority may correct documentation only to record accurately decisions the Project Owner has already approved; it may not authorize or introduce a new decision through a documentation edit. | Constitution §4 |
| G-2 | Who gives the "separate approval" that Decision §9 requires for any broader ADR amendment? | The Architecture Authority drafts and reviews the amendment; the Project Owner approves it; it takes effect once recorded in the Architecture Decision Log. | Constitution §4, §7 |
| G-3 | Who approves changes to the Definition of Done? | The Project Owner, after Architecture Authority review. | Constitution §4 |
| G-4a | Who issues implementation authorization (Decision §10 names no issuer)? | The Project Owner, explicitly, for this package. | Constitution §4 |
| G-4b | Who records completion of the Engineering Review (OD-2)? | The Engineering Reviewer records findings and verdict in this package; that record completes gate 4. Its relation to the Definition of Done is decided by NA-8 (separate gate). | Constitution §3 |
| G-5 | Must the governing-document integration be committed before implementation authorization? | No new rule is needed: `05_IMPLEMENTATION_PLAN.md` gate 5 requires validation and confirmation of authoritative copies *before* controlled integration. Committing the integrated copies needs separate Project Owner authorization. | `05` gate 5; Constitution §4 |
| G-6 | Who confirms the authoritative V1 Engineering Freeze copy? | The Project Owner (default approver). The canonical copy was designated on content evidence (§3) and confirmed by the Project Owner on 2026-12-04. | Constitution §5 |
| G-7 | Who settles whether G-2 belongs to the Architecture Authority alone or is joint? | The Project Owner resolves disputes about decision ownership; G-2 is resolved above. G-7 is closed (Constitution approved 2026-12-04). | Constitution §6 |

## 2. Corrected dependencies

| Item | Corrected dependency |
|---|---|
| ADR-009 shutdown-order conflict | ADR-009's Shutdown Sequence (steps 5–6) and reconciled trace shut down LogManager *before* the remaining application cleanup; Decision §7 shuts it down *last*. Resolved by ADR-009 Addendum B (`docs/Architecture_Bible/ADR/ADR-009_Addendum_B_Shutdown_Order.md`; decision SD-1, Project Owner, 2026-12-04), which adopts Decision §7's order application-wide. |
| Gate 5 (OD-4) | Depends only on validation and confirmation of the authoritative copies (§3); verification done; copies confirmed by the Project Owner on 2026-12-04. It does **not** depend on the shutdown-order conflict or on Decision §9. |
| Gate 7 (implementation authorization) | Issued by the Project Owner once gates 3, 4 and 6 are met. Gate 4 is met by Codex's recorded review (`ENGINEERING_REVIEW_GATE_4_2026-12-04.md`, APPROVED WITH CONDITIONS); its conditions 3–4 are gates 6 and 7. |
| Governance questions | None remains unassigned. |

## 3. Governing-document copies (OD-4): verification and confirmation

**Confirmed by the Project Owner on 2026-12-04.** After reviewing the verification evidence below, the Project Owner confirmed the three copies on the integration baseline as the authoritative copies. They were committed on `main` in `cd90bd6` (2026-12-04) with Project Owner authorization. The committed ADR-009 content has the verified SHA-256 prefix `9488240d46f11dd7`; a `.gitattributes` rule (`-text`) keeps a fresh checkout byte-identical to it.

Every copy found under `Desktop  KYRON` (SHA-256 prefix; at verification time none of these files had been committed on any branch of any checkout):

| Document | Pre-edit content | Locations of that content | Copy on the integration baseline |
|---|---|---|---|
| ADR-009 | `9488240d46f11dd7`, 15,242 bytes | original `KYRON` checkout; `KYRON_BACKUP_2026-11-27`; `preservation/UIK-02b-before-rebase-20261204-142917` | `docs/Architecture_Bible/ADR/ADR-009-Runtime-Application-Lifecycle-Reconciliation.md` — byte-identical to all of them |
| Architecture Decision Log | `fc63e1ab4fd0c3c6`, 7,358 bytes | `KYRON_BACKUP_2026-11-27`; `preservation/UIK-02b-before-rebase-20261204-142917`; pre-edit backup of the original checkout | `docs/Engineering/08_ARCHITECTURE_DECISION_LOG.md` — **corrected version 1.1.0**, also synchronized into the original checkout; not the verified original |
| Definition of Done | `fc55d998bb8079ff`, 4,392 bytes | same three locations | `docs/Engineering/07_DEFINITION_OF_DONE.md` — **corrected version 1.1.0**, also synchronized into the original checkout; not the verified original |

Notes recorded with the confirmation:

- **Historical approval records are incomplete.** ADR-009 says "Approved" (2026-10-30) but names no approver. The Decision Log is a "Living Document" with a `YYYY-MM-DD` date. The Definition of Done says "Approved" with a `YYYY-MM-DD` date and no approval record.
- **Two copies are corrected, not original.** The Decision Log and Definition of Done on the baseline differ from the verified originals. Their corrected text was approved by the Project Owner on 2026-12-04; the Project Owner then confirmed these corrected versions as the authoritative copies.
- The confirmation is the Project Owner's explicit decision of 2026-12-04 (Constitution §4); it was not inferred from the correction authorization or from the approval of the texts.

V1 Engineering Freeze (not in OD-4 scope): the integration-baseline copy, `docs/Engineering/11_V1_FREEZE.md` version 1.1.0, is designated canonical on content evidence, and the original-checkout copy is synchronized to it. A line-by-line comparison of all three pre-edit copies found no lost content (only intentional governance edits, formatting changes, and the backup snapshot's superseded pre-approval placeholders). The `KYRON_BACKUP_2026-11-27` copy is a historical snapshot. The Project Owner confirmed this designation on 2026-12-04.

Discrepancies found during inspection and how they were handled:

| Discrepancy | Handling |
|---|---|
| Architecture Authority named as "ChatGPT" in most documents but "ChatGPT + Project Owner" in the draft Master Engineering Board | Constitution §3: the role is held by ChatGPT; final approval is the Project Owner's. Board corrected. |
| Decision Log entries ADR-001 to ADR-008 collided with different ADR files (for example "ADR-005 Architecture Ownership" against the file "ADR-005 Engine SDK Standard") | Renumbered ED-001 to ED-008 with unchanged content; ADR-007 and ADR-008 left unassigned; ADR file index added |
| ADR-009 missing from the ADR index; "Accepted" against "Approved" | ADR index updated; "Accepted" defined as Approved |
| No Decision Log entry for ADR-009 Addendum A | Added |
| Passive approval wording ("must be proposed, reviewed, and approved"; "request approval"; "only the reviewer may approve a merge") | Approver named as the Project Owner, after Architecture Authority review where architectural |
| Definition of Done lists no Engineering Review | Not changed: NA-8 decided the review is a separate gate |

## 4. Still open

- Gate 7 (implementation authorization). Gate 6 is recorded in `GATE_6_OD1_BASELINE_RECORD_2026-12-04.md`.

## 5. Authorization boundary

This record authorizes no implementation, integration commit, merge or push. Implementation remains **NOT AUTHORIZED**.
