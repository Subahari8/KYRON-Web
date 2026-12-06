# KYRON Constitution
## Governance and Decision Rights

| Field | Value |
|---|---|
| Document | KYRON Constitution |
| Version | 1.0.0 |
| Status | Approved by the Project Owner (2026-12-04); in effect |
| Established | 2026-12-04 |
| Authority | Project Owner — explicit authorization "KYRON RT-001 — Authorized Governance and Document Integrity Correction" (2026-12-04) |
| Drafted by | Claude (Claude Code), under that authorization |
| Final Approval | Project Owner |

---

## 1. Purpose and Scope

This document defines who decides what in KYRON Desktop V1: roles, decision rights, the approval and amendment procedure, the default approver, and how disputes about decision ownership are resolved.

It applies to every governing document, Architecture Decision Record (ADR), ADR addendum, decision record, package specification (KPS) and package record. It is deliberately small; engineering process detail stays in the Engineering documents.

---

## 2. Precedence

1. This Constitution — roles and decision rights.
2. Approved ADRs (as amended by approved addenda) and approved decision records, within their stated scope. A later approved decision on the same matter supersedes an earlier one within the later decision's stated scope.
3. Engineering governance documents: V1 Engineering Freeze, Definition of Done, Review Checklist, KPS template, Codex prompt template, Architecture Decision Log.
4. Package specifications and package records.

Where a lower-ranked document conflicts with a higher-ranked one, the higher-ranked one governs and the conflict is reported for correction.

---

## 3. Roles

| Role | Holder | Responsible for | Not responsible for |
|---|---|---|---|
| Project Owner | Project Owner | Product vision, scope and priorities; final approval of ADRs, ADR amendments, governance documents and KPS; implementation authorization; commit, merge, push and release authorization; resolving disputes about decision ownership | — |
| Architecture Authority | ChatGPT | Architecture design and review; drafting ADRs and amendments with impact analysis; within an already approved scope, independent decisions limited to internal implementation details, internal naming and non-behavioral refactoring (§4); KPS review; engineering documentation and quality validation | Final approval of ADRs, ADR amendments or governance documents; implementation authorization |
| Engineering Reviewer | Designated by the Project Owner for each review | Independent engineering review where one is required (for example RT-001, decision OD-2); recording findings and verdict in the package | Turning its own findings into approved decisions |
| Implementation Engineer | Codex, or another implementing agent designated by the Project Owner | Implementing only an approved and authorized KPS; tests; implementation reports | Architecture decisions; scope changes |

The Architecture Authority role is held by ChatGPT alone. Earlier wording that described the Architecture Authority as "ChatGPT + Project Owner" is superseded; it reflected the rule in §4 that architecture decisions need Architecture Authority review and Project Owner approval.

---

## 4. Decision Rights

| Decision | Prepared / reviewed by | Approved by | Recorded in |
|---|---|---|---|
| New ADR | Architecture Authority | Project Owner | ADR file and Architecture Decision Log |
| Amendment to an approved ADR, including any "broader ADR amendment" requiring "separate approval" | Architecture Authority (addendum with impact review) | Project Owner | Addendum or ADR revision, and Architecture Decision Log; original ADR text preserved |
| Technical decision within an already approved scope, limited to internal implementation details, internal naming or non-behavioral refactoring (see "Limits on independent decisions" below) | Architecture Authority | Issued by the Architecture Authority; takes effect when recorded; remains subject to the Project Owner's final approval authority, and the Project Owner may confirm, amend or override it at any time | Package decision record |
| KPS approval | Architecture Authority review, plus Engineering Review where required | Project Owner | Package changelog |
| Implementation authorization | Gate verification by the Architecture Authority and any required reviewer | Project Owner, explicitly, per package | Package record |
| Governance documents (this Constitution, V1 Engineering Freeze, Definition of Done, Review Checklist, templates, Architecture Decision Log rules) | Architecture Authority | Project Owner | Document change log; Architecture Decision Log governance entry |
| Documentation corrections to package or governing documents | — | Project Owner. The Architecture Authority may correct documentation only to record accurately decisions the Project Owner has already approved; it may not authorize or introduce a new decision through a documentation edit | Document changelog |
| Confirmation of an authoritative copy of a governing document | Architecture Authority (inspection and discrepancy report) | Project Owner | Package REFERENCES or the document's change log |
| Commit, merge, push, release | Reviewer approval where the process requires it | Project Owner, explicitly, for each action | Git history |
| Change to V1 scope or frozen structure | Architecture Authority impact review | Project Owner, through an ADR | ADR and Architecture Decision Log |
| Any material decision (see below) | Architecture Authority | Project Owner, explicitly, before it takes effect | Decision record for the affected scope |

**Limits on independent decisions.** Within an already approved scope, the Architecture Authority may independently decide only internal implementation details, internal naming, and non-behavioral refactoring. It must not independently change architecture boundaries, public interfaces, dependencies, security, safety, scope, acceptance criteria, governance, or implementation authorization; each of these requires the Project Owner's explicit approval before it takes effect.

**Material decisions.** Any decision that is material to architecture, governance, scope, safety or implementation, including every change listed in the previous paragraph, requires the Project Owner's explicit approval before it takes effect, whoever prepares it. No decision by the Architecture Authority, including one within an approved scope, overrides the Project Owner's final approval authority. When it is uncertain whether a decision is material, it is treated as material and the Project Owner's approval is requested.

---

## 5. Default Approver

Where any document requires an approval, review outcome or confirmation without naming who gives it — for example "shall require separate approval", "must be proposed, reviewed, and approved", "request approval", or "confirm authoritative copies" — the Project Owner gives it. If the matter is architectural, Architecture Authority review comes first.

---

## 6. Escalation and Dispute Resolution

1. Whoever finds disputed or unclear decision ownership, or conflicting governing text, stops the dependent work and reports it.
2. Architecture questions go to the Architecture Authority, which decides within an approved scope or escalates to the Project Owner.
3. The Project Owner decides every dispute about who owns a decision and every conflict the Architecture Authority escalates. The ruling is recorded, with date and scope, in the Architecture Decision Log or the affected package's decision record.
4. The Project Owner's ruling is final for KYRON Desktop V1.

---

## 7. ADR and Amendment Procedure

1. The Architecture Authority drafts the ADR or addendum: context, decision, alternatives, consequences, scope and, for an amendment, the exact text it supersedes.
2. An Engineering Review is held where the Project Owner requires one.
3. The Project Owner approves, approves with changes, or rejects.
4. An approved ADR or addendum is recorded in the Architecture Decision Log; it takes effect only once recorded.
5. Approved ADR text is never rewritten. Amendments are addenda or new revisions that reference the original.
6. Status vocabulary: Proposed, Approved, Superseded, Deprecated, Rejected. "Accepted" in older ADRs means Approved.

---

## 8. Decisions Recorded Before This Constitution

Decisions recorded before 2026-12-04 by the Project Owner or the Architecture Authority — including ADR-001 to ADR-006, ADR-009, ADR-009 Addendum A as approved for RT-001, and the RT-001 Architecture Authority decision and decision record of 2026-12-04 — remain in effect as recorded. This Constitution governs how they are amended from now on; it does not reopen them.

---

## 9. Amending This Constitution

Architecture Authority review, then Project Owner approval, recorded in the change log below and in the Architecture Decision Log.

---

## Related Documents

- `docs/Engineering/08_ARCHITECTURE_DECISION_LOG.md`
- `docs/Engineering/11_V1_FREEZE.md`
- `docs/Engineering/07_DEFINITION_OF_DONE.md`
- `docs/Architecture_Bible/ARCHITECTURE_BIBLE.md`

---

## Change Log

| Version | Date | Description |
|---|---|---|
| 1.0.0 | 2026-12-04 | Established under explicit Project Owner authorization and amended before first commit after Project Owner review: Architecture Authority decisions within an approved scope never override the Project Owner's final approval, and material architecture, governance, scope, safety and implementation decisions require explicit Project Owner approval. Defines roles, decision rights, default approver, escalation and dispute resolution, and the ADR amendment procedure. Resolves the conflicting Architecture Authority definitions, the unnamed approver in RT-001 Decision §9, and the unassigned decision-ownership questions identified by the RT-001 G-7 investigation. Further amended after Project Owner review of the approval packet: the Architecture Authority's independent decisions are limited to internal implementation details, internal naming and non-behavioral refactoring within an already approved scope, and its documentation corrections are limited to recording decisions the Project Owner has already approved; the §3 role description was aligned with these limits. Approved by the Project Owner on 2026-12-04. |
