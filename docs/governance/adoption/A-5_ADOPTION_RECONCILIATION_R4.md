# A-5 Governance Adoption — Reconciliation Record (Review Draft 4)

**Status:** PROPOSED — review draft for the Architecture Authority's review (the open condition of A-5) and the Project Owner's approval. It records nothing as adopted, changes no legacy document, and authorizes nothing (Phase 0 is not authorized).
**Prepared:** 2026-12-05 by Claude, at the Project Owner's instruction. **Draft 3** adds the C-10 KPS template revision draft and the authoritative source inventory, and separates completed work from pending decisions (§5). Draft 2 (SHA-256 `33149726f73e0a53d30309cfa96bee087f5a131c43d1c8929e921c3c0195c717`) and draft 1 (`fe2f8717…`) are preserved unchanged. C-8 and C-9 are carried unchanged.
**Basis:**
- **A-5:** conditionally approved, using the Blueprint §4A.1 mechanism. Approvals do not transfer automatically; the Project Owner adopts the baseline by explicit record; documents are copied byte-identical in Phase 0 step 0.4. Condition: Architecture Authority review of the adopted documents (Owner decision record 2026-12-05).
- **Already decided:** A-6 (Claude as implementing agent under A-4 §4.7), and A-4 Revision 6 (§4.7A replaces the Codex requirements; Q-A4-6 and Q-A4-9).
- **Documents reviewed:** the copies in `C:\Users\Admin\Documents\KYRON_Review\Phase0_Review_2026-12-05\03_A-5_adoption_documents\`, verified by `MANIFEST_SHA256.txt`.

**Categories:**
- **Retained:** adopted and applies in `KYRON_UNIFIED` as written.
- **Re-scoped:** adopted, but applies in `KYRON_UNIFIED` only as stated by an approved or proposed later decision; the text is not edited.
- **Superseded:** adopted as history only; replaced for `KYRON_UNIFIED` by the decision named.
- **Repository-specific:** a record of the original repository; copied as history and not applicable in `KYRON_UNIFIED`.

No legacy text is changed (Constitution §7.5). Every copy is byte-identical, with its hash.

---

## 1. Legacy decisions and documents

| Item | Category | Treatment in `KYRON_UNIFIED` | Basis |
|---|---|---|---|
| Constitution 1.0.0 | **Retained** | Applies unchanged. Its §3 role "Implementation Engineer: Codex, or another implementing agent designated by the Project Owner" is filled by A-6 (Claude). Its §2 item 3 mention of the "Codex prompt template": see §2, row C-9 | Constitution §3; A-6 |
| V1 Freeze 1.3.0 | **Re-scoped** | Copied as the baseline; amended for `KYRON_UNIFIED` by V1 Freeze 1.4.0 (A-4 R6), including the line-by-line replacement of its Codex requirements (A-4 §4.7A) | A-4 R6 §1 (provenance), §4.7A |
| Architecture Decision Log 1.4.0 | **Retained** | Copied as the history of decisions; `KYRON_UNIFIED` continues it (ADR-011, the ADR-002 addendum and later entries are recorded there) | Constitution §7.4 |
| Definition of Done 1.1.0 | **Retained** | Applies. Who performs the §9 reviews: A-4 §4.7 (the Architecture Authority performs all four; Q-A4-9) | A-4 R6 §4.2, §4.7 |
| Review Checklist 1.1.0 (untracked) | **Retained** | Applies; reviewer roles per A-4 §4.7. Its authoritative copy (SHA-256 `30cb90f2…`) needs the Project Owner's confirmation; the other copies found are v1.0.0 | A-4 R6 §4.2; Blueprint §4A.3 |
| ADR-001 Queue-Based Bridge (untracked; authoritative copy `31a61724…` not yet confirmed) | **Re-scoped — formal disposition drafted, pending** | V1 disposition proposed in the separate **ADR-001 addendum draft r1** (PROPOSED): its UCP-only sentence does not apply as written, and its intent (no direct application access from the runtime) is kept through the facade and the executor registry. Its queue-and-bridge sentence is met by Blender, with proposed adapter exceptions for OBS, Godot and Premiere **[D]**. Consistent with ADR-002 addendum r3. Unchanged beyond V1 | ADR-001 addendum r1; ADR-002 addendum r3 §11 |
| ADR-002 UCP Central Router (untracked; authoritative copy confirmed by the Project Owner, `3734606d…`) | **Re-scoped — addendum pending** | Not applied in V1, by addendum (draft r3, PROPOSED); unchanged beyond V1. Gate: before G2 of the first routing package | ADR-011 R2.4 Q-2; addendum r3 |
| ADR-003 Provider Abstraction (untracked) | **Retained** | Applies; V1 implements the local Ollama provider only (a scope boundary, not an ADR change) | A-4 R6 C-4, Q-A4-2 |
| ADR-004 Workspace-Oriented Desktop (untracked) | **Retained** | Applies to `desktop/workspaces` | ADR-011 R2.4 |
| ADR-005 Engine SDK Standard (untracked) | **Retained** | Applies in principle; detailed review before approval of the first executor-contract specification | ADR-011 R2.4 Q-4 |
| ADR-006 Memory Architecture (untracked) | **Re-scoped** | V1 implements the User Memory and Session Cache domains only | ADR-011 R2.4 D14, Q-3 |
| ADR-009 and Addenda A, B | **Retained** | Behaviour unchanged; RT-001 is relocated by reuse with path changes only (A-8; package RT-001 under G1/G2) | ADR-011 R2.4; A-8 |
| ED-001 Package-Based Development | **Re-scoped** | One package at a time retained. "Codex implementation" means the designated implementing agent (A-6). An "approved KPS" means the package specification approved before G2 | A-6; A-4 R6 §4.5 |
| ED-002 Dependency Injection | **Retained** | Mandatory | A-4 R6 §4.4 |
| ED-003 Frozen Repository Structure | **Superseded** (for `KYRON_UNIFIED`) | Replaced by the ADR-011 layout frozen by V1 Freeze 1.4.0; it remains valid for the original repository | ADR-011 R2.4 relationship table; A-4 R6 §4.3 |
| ED-004 One Package per Codex Cycle | **Re-scoped** | "One package per implementation cycle", by the designated implementing agent | A-4 R6 §4.4; A-6 |
| ED-005 Architecture Ownership | **Re-scoped** | First sentence retained (detailed by the Constitution). "Codex implements only approved architecture" applies to the designated implementing agent | Constitution §3, §4; A-6 |
| ED-006 Queue-Based Blender Integration | **Retained** | `bpy` only inside `integrations/blender/addon/` (validator rule). The Blender path (B-1) is decided before the Blender package's G1 | Blueprint §7.1 step 0.7; ADR-011 R2.4 D6, D11 |
| ED-007 Intent-Based Desktop Navigation | **Retained** | Applies; the Learn workspace stays a placeholder (Q-A4-4) | A-4 R6 §3 |
| ED-008 V1 Scope Freeze | **Retained** | Applies as Engineering Rule 7 with A-4 §3 as the scope | A-4 R6 §4.8 |
| ED-010 Constitution adoption | **Retained** | As the Constitution | — |
| ED-011 V1 Freeze Readiness Ruling | **Re-scoped** | Per-package readiness and the status-record principle retained. The interim coding-standard rule (RT-001 only) and "Repository validated" are replaced for `KYRON_UNIFIED` by A-4 §4.5 | A-4 R6 §2, §4.5 |
| ED-012 Alternate Implementation Engineer for RT-001 | **Repository-specific** | Applies to the original repository only. Superseded for `KYRON_UNIFIED` by A-6 | A-4 R6 §4.7A (last row) |
| RT-001 package records (KPS v1.6.2, Gate 4/6/7 records, decision records, `05_IMPLEMENTATION_PLAN.md`, etc.) | **Repository-specific** (history) | Copied unchanged, marked "historical, original repository". Gates 4 and 7 do not transfer as authorization gates (C-8). The applicable technical review criteria of Gate 4 are preserved (C-8). The relocated RT-001 runs as package RT-001 through G1/G2; KPS v1.7.0 changes paths only | Blueprint §4A.2, §4A.3; A-8; C-8 (Owner decision record, Supplement 1 (2026-12-05)) |
| KPS template 1.0.0 (untracked, "Draft", "Primary Implementation: Codex") | **Re-scoped — conditional** | **C-10: approved conditionally as a reusable structural template.** Its implementation-agent field must be made configurable; Codex is not hardcoded as the implementer for new `KYRON_UNIFIED` specifications. **Revision drafted:** `04_C-10_KPS_template_revision\04_KPS_TEMPLATE_C-10_REVISION_DRAFT_2026-12-05.md` (SHA-256 `cbb0a844f20cd953eda9705eb4544cac922fb63ed4c4364c70ed64f5c5dc8f87`) (`{{IMPLEMENTATION_AGENT}}` in "Primary Implementation" and "Implementation Report"; the Codex prompt template referenced only when the agent is Codex). **Condition still open** until the Project Owner approves that revision. The original 1.0.0 (`8ce9664b…`) is preserved | C-10 (Owner decision record, Supplement 1 (2026-12-05)) |
| Codex prompt template 1.1.0 (untracked, approved 2026-12-04) | **Re-scoped — Codex-specific use only** | **C-9: approved for Codex-specific use only.** It does not govern Claude's implementation workflow for `KYRON_UNIFIED`; that workflow is A-4 R6 §4.5–§4.7 | C-9 (Owner decision record, Supplement 1 (2026-12-05)) |
| Status records (Engineering Board, Package Index, Milestones, Dependency Matrix) | **Superseded** / **repository-specific** | Milestones replaced by phases and the old index replaced by a new Package Index (Q-A4-7); the board and dependency matrix are records of the original repository | A-4 R6 §4.2 |

---

## 2. Codex-specific legacy rules reconciled with the Claude-primary / Codex-auditor model

Approved model for `KYRON_UNIFIED`:
- **Claude:** primary implementing agent (A-6).
- **ChatGPT:** Architecture Authority; performs the per-package Architecture, Documentation, Code and Testing reviews (Q-A4-9).
- **Codex:** one final independent audit after the reconstruction. Codex has no authority over the process, is not a gate, and authorizes no commit, merge or push (Q-A4-6; A-4 §4.7A).
- **The Project Owner:** approves every commit, merge, push, remote creation and release (A-4 §4.7).

| # | Legacy rule | Source | Reconciliation in `KYRON_UNIFIED` | Basis |
|---|---|---|---|---|
| C-1 | Status "Pending Implementation Engineer Sign-off (Codex, V1-wide)"; "Primary Implementation: Codex"; "Implementation Engineer — Codex — Pending"; "not approved as a whole until Codex signs off" | V1 Freeze 1.3.0, lines 12, 18, 258, 263 | Replaced: 1.4.0 is approved by the Project Owner after Architecture Authority review; primary implementation Claude; Codex is final auditor, not an approver | A-4 R6 §4.7A |
| C-2 | Workflow "Codex Implementation"; "Codex Implementation Mode … Implement with Codex" | V1 Freeze 1.3.0, lines 129, 231–237 | Replaced by Reconstruction Mode (G1 → specification review and approval → G2 → implementation → reviews → Owner approval) | A-4 R6 §4.5, §4.6 |
| C-3 | "Codex: package implementation, test implementation, documentation updates, implementation reports"; "Codex is not responsible for architectural decisions" | V1 Freeze 1.3.0, lines 171–180 | The responsibilities pass to Claude. The limit **stays**: the implementing agent makes no architecture decisions or scope changes | A-4 R6 §4.7A; Constitution §3 |
| C-4 | "RT-001 may be merged only after Codex's V1-wide sign-off, the DoD §9 reviews (… Code and Testing by Codex)" | V1 Freeze 1.3.0, line 267 | Replaced: merges need the Project Owner's explicit approval; Code and Testing reviews by ChatGPT, on the evidence package of A-4 §4.6 step 7; Codex audits the relocated RT-001 in the final audit | A-4 R6 §4.7A, §4.6 |
| C-5 | ED-001 "Codex implementation"; ED-004 "Each Codex session implements only one approved package"; ED-005 "Codex implements only approved architecture" | Decision Log 1.4.0 | Read as "the designated implementing agent" (A-6). Every constraint stays: one package per cycle, approved architecture only, no scope change | A-6; A-4 R6 §4.4 |
| C-6 | ED-012: alternate Implementation Engineer for RT-001 only; Codex keeps the V1-wide sign-off and the Code and Testing reviews (decisions 4, 6c, 7, 8); Codex-return procedure (decision 10) | Decision Log 1.4.0 | Repository-specific: superseded for `KYRON_UNIFIED` by A-6. The independence safeguard of decision 6b — the implementer does not review its own implementation — **stays in substance**: Claude performs none of the DoD §9 reviews (ChatGPT does, Q-A4-9). Decision 10 has no counterpart, because Codex does not implement in `KYRON_UNIFIED` | A-4 R6 §4.7, §4.7A |
| C-7 | ED-012 decision 7 reviewer split (ChatGPT: checklist §§1, 2, 5, 7, 10; Codex: §§3, 4, 6, 8, 9) | Decision Log 1.4.0 | For `KYRON_UNIFIED`, ChatGPT completes all review sections (Architecture, Documentation, Code, Testing). The workflow order and the "no stage skipped" rule are unchanged | Q-A4-9; A-4 R6 §4.7 |
| C-8 | Codex's Gate 4 Engineering Review of RT-001 (APPROVED WITH CONDITIONS) | RT-001 records | **Decided — approved conditionally:** "Preserve applicable technical review criteria. Do not transfer the legacy Gate 4 as a new authorization gate. RT-001 relocation remains subject to its applicable G1/G2 requirements." The Gate 4 record stays unchanged as history | C-8 (Owner decision record, Supplement 1 (2026-12-05)) |
| C-9 | Constitution §2 item 3 lists the "Codex prompt template" among engineering governance documents; the template itself (1.1.0) instructs Codex as implementer | Constitution 1.0.0; Codex prompt template 1.1.0 | **Decided:** "Approved for Codex-specific use only. It must not govern Claude's implementation workflow for KYRON_UNIFIED." The Constitution is not edited. Claude's work is governed by A-4 R6 §4.5–§4.7 | C-9 (Owner decision record, Supplement 1 (2026-12-05)) |
| C-10 | KPS template "Primary Implementation: Codex"; "Completed by Codex after implementation" | KPS template 1.0.0 (Draft) | **Decided — approved conditionally:** "Approved conditionally as a reusable structural template. The implementation-agent field must be configurable. Do not hardcode Codex as the implementer for new KYRON_UNIFIED specifications." **Revision drafted:** `04_C-10_KPS_template_revision\04_KPS_TEMPLATE_C-10_REVISION_DRAFT_2026-12-05.md` (SHA-256 `cbb0a844f20cd953eda9705eb4544cac922fb63ed4c4364c70ed64f5c5dc8f87`); the condition is met only when the Project Owner approves it | C-10 (Owner decision record, Supplement 1 (2026-12-05)) |

---

## 3. ADR-001 and ADR-002: relationship

| | ADR-001 addendum draft r1 | ADR-002 addendum draft r3 |
|---|---|---|
| Amends | ADR-001 (Q-1 to Q-3), V1 only | ADR-002 (P-1, P-2), V1 only |
| V1 dispatch | Executor registry for mission Actions; EREN facade for direct requests (cites r3 §4) | Same (§4, §7) |
| Status | PROPOSED; Architecture Authority adoption and Project Owner decision pending | Same |
| Gate | No later than the ADR-002 addendum: before G2 of the first package that implements request routing **[P]** | Before G2 of the first routing package (ADR-011 Q-2; A-4 §4.5) |
| Phase 0 prerequisite | No | No |

Each addendum amends only its own ADR; together they cover V1's non-adoption of the UCP. No contradiction was found between them.

## 4. Open items for the Architecture Authority and the Project Owner

1. **The Architecture Authority's review** of the adoption set and of this reconciliation. This is the A-5 condition; it is not satisfied by this draft.
2. **Authoritative-copy confirmation** of the untracked documents. Candidates are listed in `AUTHORITATIVE_SOURCE_INVENTORY_2026-12-05.md`: Review Checklist v1.1.0 (`30cb90f2…`, single source copy), ADR-001 (`31a61724…`), ADR-003 to ADR-006 (byte-identical in every copy). ADR-002 is already confirmed (`3734606d…`).
3. **ADR-001 addendum r1 and ADR-002 addendum r3:** Architecture Authority adoption under Constitution §7.1, then the Project Owner's decisions. This includes the proposed OBS, Godot and Premiere adapter exceptions in the ADR-001 addendum.
4. **C-10 condition:** the Project Owner's approval of the drafted template revision (`04_C-10_KPS_template_revision\04_KPS_TEMPLATE_C-10_REVISION_DRAFT_2026-12-05.md` (SHA-256 `cbb0a844f20cd953eda9705eb4544cac922fb63ed4c4364c70ed64f5c5dc8f87`)) before the template is used for a `KYRON_UNIFIED` specification.
5. **C-8 application:** at package RT-001's G1, its specification identifies which Gate 4 technical review criteria apply to the relocated RT-001.

Decided since draft 1 (`OWNER_DECISION_RECORD_SUPPLEMENT_1_C-8_C-9_C-10_2026-12-05.md`): C-8 (conditional), C-9, C-10 (conditional).

## 5. Completed work versus pending decisions

**Completed (documentation prepared; none of it is an approval):**

| Item | Artifact |
|---|---|
| Decisions C-8, C-9, C-10 recorded | `OWNER_DECISION_RECORD_SUPPLEMENT_1_C-8_C-9_C-10_2026-12-05.md` (`30b50bde…`) |
| C-10 template revision drafted | `04_C-10_KPS_template_revision\04_KPS_TEMPLATE_C-10_REVISION_DRAFT_2026-12-05.md` (SHA-256 `cbb0a844f20cd953eda9705eb4544cac922fb63ed4c4364c70ed64f5c5dc8f87`) |
| Authoritative source inventory | `AUTHORITATIVE_SOURCE_INVENTORY_2026-12-05.md` |
| ADR-001 addendum drafted | `ADR-001_ADDENDUM_PROPOSED_V1_DISPOSITION_2026-12-05_r1.md` (`3f5f91ce…`) — PROPOSED |
| ADR-002 addendum corrected | `ADR-002_ADDENDUM_PROPOSED_V1_UCP_DISPOSITION_2026-12-05_r3.md` (`2d44cadc…`) — PROPOSED |
| Adoption documents preserved with hashes | `03_A-5_adoption_documents\`; manifests in the review folder |

**Pending — Architecture Authority:**

1. Review of the adoption set and this reconciliation (the A-5 condition).
2. Adoption, revision or replacement of the ADR-001 addendum r1 and the ADR-002 addendum r3 (Constitution §7.1), including the proposed OBS, Godot and Premiere adapter exceptions to ADR-001.
3. Review of Blueprint Revision 2.2 (if the Project Owner treats it as architectural).

**Pending — Project Owner:**

1. Confirmation of the authoritative copies (Review Checklist v1.1.0, ADR-001, ADR-003 to ADR-006).
2. Approval of the C-10 template revision.
3. Decisions on the ADR-001 and ADR-002 addenda, after the Architecture Authority — gate: before G2 of the first routing package, not Phase 0.
4. Confirmation that A-5's condition is satisfied, after the Architecture Authority's review.
5. Approval of Blueprint Revision 2.2.
6. Phase 0 authorization.

**Deferred to package gates (not Phase 0):** the C-8 application at package RT-001's G1; the ADR-005 review before the first executor-contract specification; B-0 to B-11 at their phases.

**Draft 4 (2026-12-06):** correction only. Four path references to the C-10 KPS template revision (lines 48, 73, 94 and 106 of draft 3) contained the control character 0x04 where the path separator and "04" belong. They now read `04_C-10_KPS_template_revision\04_KPS_TEMPLATE_C-10_REVISION_DRAFT_2026-12-05.md`. No decision, status or pending item changed. Draft 3 is preserved unchanged (SHA-256 `a4f457038ab95a8d2a2090f8095d59f714c0150b2b8d22abbedc4b722a3180bd`).
