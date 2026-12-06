# KYRON_UNIFIED — Phase 0, Step 0.4: Governance Baseline Plan (for approval)

**Status:** PLAN ONLY. Nothing has been copied into `KYRON_UNIFIED`. Executing step 0.4 needs the Project Owner's explicit approval of this plan and of decisions G-1 to G-4.
**Prepared:** 2026-12-06 by Claude, read-only.

**Governing text:**
- Blueprint Revision 2.2 §7.1 step 0.4: "Governance baseline: Constitution, V1 Freeze 1.3.0, Decision Log 1.4.0, DoD 1.1.0, Review Checklist 1.1.0, ADR-001–006, ADR-009 with Addenda A and B, RT-001 records copied byte-identical with hashes; adoption record; new ADR (ADR-011); V1 Freeze 1.4.0 amendment; the `KYRON_UNIFIED` Package Index with the phase traceability table; the first functionality-register record". Depends on A-3, A-4, A-5 (all met).
- Blueprint §3.6 (target folders) and §4A.1 (adoption mechanism).
- Constitution §7.4: an ADR or amendment takes effect only once recorded in the Architecture Decision Log; §7.5: approved text is never rewritten.

---

## 1. Two parts, kept separate

| Part | Nature | Approval |
|---|---|---|
| **0.4a — Byte-identical copies** | Mechanical: approved or confirmed documents copied unchanged into the repository and hash-verified | Approval of this plan |
| **0.4b — New records** | New text: Decision Log entries recording ADR-011, V1 Freeze 1.4.0 (A-4), A-5, A-6 and C-8 to C-10; the Package Index; the first functionality-register record. They are **drafted in the repository (uncommitted), then presented for review** | Approval of this plan **to draft**; then the Project Owner's approval of the drafts, after Architecture Authority review where the Constitution requires it (governance documents, §4). **Nothing takes effect until approved** |

Nothing is staged or committed in step 0.4. The first commit is step 0.10.

## 2. Part 0.4a — files and sources

Committed sources are taken as raw Git blobs at `f875bed`, so Windows line-ending conversion cannot touch them. Untracked sources come from the verified snapshot S-KYR-1, as §4A.1 says. Review-folder documents come from their verified copies. Every copy is checked against its source hash.

| Target in `KYRON_UNIFIED` | Content | Source | SHA-256 (source) |
|---|---|---|---|
| `docs/governance/KYRON_CONSTITUTION.md` | Constitution 1.0.0 | `f875bed:docs/Constitution/KYRON_CONSTITUTION.md` | `02bb089c…` |
| `docs/governance/11_V1_FREEZE.md` | V1 Freeze 1.3.0 | `f875bed:docs/Engineering/11_V1_FREEZE.md` | `8fedbff1…` |
| `docs/governance/08_ARCHITECTURE_DECISION_LOG.md` | Decision Log 1.4.0 | `f875bed:docs/Engineering/08_ARCHITECTURE_DECISION_LOG.md` | `4037f77c…` |
| `docs/governance/07_DEFINITION_OF_DONE.md` | DoD 1.1.0 | `f875bed:docs/Engineering/07_DEFINITION_OF_DONE.md` | `b011e99b…` |
| `docs/governance/06_REVIEW_CHECKLIST.md` | Review Checklist 1.1.0 (confirmed copy) | S-KYR-1 `docs/Engineering/06_REVIEW_CHECKLIST.md` | `30cb90f2…` |
| `docs/governance/templates/04_KPS_TEMPLATE.md` | KPS template, C-10 revision (approved) | review folder `04_C-10_KPS_template_revision\` | `cbb0a844…` |
| `docs/governance/templates/05_CODEX_PROMPT_TEMPLATE.md` | Codex prompt template 1.1.0 — Codex-specific use only (C-9) | S-KYR-1 `docs/Engineering/05_CODEX_PROMPT_TEMPLATE.md` | `e40c2676…` |
| `docs/governance/amendments/A-4_V1_FREEZE_1.4.0_AMENDMENT_R6.md` | V1 Freeze 1.4.0 amendment (approved A-4 Revision 6) | review folder `02_…` | `39ab284a…` |
| `docs/governance/adoption/A-5_ADOPTION_RECONCILIATION_R4.md` | Adoption reconciliation (Architecture Authority review closed; A-5 confirmed) — serves as the **adoption record** (G-4) | review folder `01_…` | `55f71db7…` |
| `docs/governance/adoption/AUTHORITATIVE_SOURCE_INVENTORY.md` | Inventory behind the authoritative-copy confirmations | review folder `01_…` | `10aaa25e…` |
| `docs/governance/records/` (6 files) | Owner decision record 2026-12-05 and Supplement 1; step 0.1 record and Supplement 1; step 0.2 record; step 0.3 record | review folder `02_…`, `05_…` | `7b05e779…`, `30b50bde…`, `e897b7ca…`, `14fc00d4…`, `56608a2d…`, `7de2d9e7…` |
| `docs/architecture/adr/` | ADR-001 to ADR-006 (confirmed copies) | S-KYR-1 `docs/Architecture_Bible/ADR/` | `31a61724…`, `3734606d…`, `1167bf17…`, `c7fcb9fb…`, `439707fa…`, `29d2f455…` |
| `docs/architecture/adr/` | ADR-009 and ADR-009 Addendum B | `f875bed:docs/Architecture_Bible/ADR/…` | `9488240d…`, `a1c72d23…` |
| `docs/architecture/adr/ADR-011-Unified-KYRON-Platform.md` | ADR-011 Revision 2.4 (approved, A-3) | review folder `02_…` | `8452bb67…` |
| `docs/packages/RT-001/` (21 files) | RT-001 package records, including ADR-009 Addendum A — **historical, original repository** (C-8: Gate 4 not an authorization gate) | `f875bed:docs/Implementation_Packages/RT-001_Runtime_Bootstrap/*` | per file, from the blobs |

**Not copied in step 0.4:**
- **Proposed documents:** the ADR-001 and ADR-002 addenda (PROPOSED; their gate is G2 of the first routing package).
- **Planning documents:** Blueprint Revision 2.2 (approved; a planning document, not governance — see G-1 note).
- **Material for later review:** the untracked Architecture Bible chapters and KPS drafts (Blueprint §3.6: "brought in through the Constitution procedure", later); the ErenAI documents (`docs/eren/`, later).

A generated **copy manifest** (`docs/governance/adoption/GOVERNANCE_BASELINE_MANIFEST.sha256`) lists every target path, its source and its SHA-256.

## 3. Part 0.4b — records to draft (for review; not effective until approved)

| Draft | Purpose | Content basis |
|---|---|---|
| Decision Log continuation (G-3) | Constitution §7.4: record ADR-011 and V1 Freeze 1.4.0 so they take effect; also record A-5 (adoption), A-6 (implementing agent), A-7, A-8, AA-04/09/14, C-8, C-9, C-10, and the Blender phase decision | Owner decision record 2026-12-05, Supplement 1, step 0.1 record and Supplement 1 — wording quoted, not re-decided. Entry numbers proposed in the draft, assigned on approval |
| `docs/governance/PACKAGE_INDEX.md` | A-4 §4.2 (Q-A4-7, AA-09): prefixes; carried-over IDs (RT-001, UIK-02a, UIK-02b); retired draft IDs (EV-001, CP-001, MS-001, MM-001, K001-01, PKG-001); phase traceability table (phase → V1 areas → former milestone) | A-4 R6 §3, §4.2; Blueprint 2.2 §7 |
| `docs/governance/FUNCTIONALITY_REGISTER.md` | A-4 rule 12: first record of source capabilities deferred or not carried forward, at capability level | A-4 R6 §3 (Q-A4-3, Q-A4-4, Q-A4-5, Q-A4-8), ADR-011 D13, D14 |

## 4. Decisions required

| ID | Decision | Recommendation |
|---|---|---|
| **G-1** | Folder layout | As in §2: `docs/governance/` (with `templates/`, `amendments/`, `adoption/`, `records/`), `docs/architecture/adr/`, `docs/packages/RT-001/`. One deviation from Blueprint §3.6 is proposed: ADR-009 and its Addendum B go to `docs/architecture/adr/` with the other ADRs, not to `docs/governance/`, so all ADR files are in one place. Addendum A stays with the RT-001 records, where it was committed |
| **G-2** | How V1 Freeze 1.4.0 and ADR-011 are "recorded" | The **approved files themselves**, unchanged (A-4 Revision 6 as the amendment to 1.3.0; ADR-011 Revision 2.4 as the ADR file), plus Decision Log entries. **No consolidated 1.4.0 text is written**: that would be new drafting of approved text |
| **G-3** | Form of the Decision Log continuation | `08_ARCHITECTURE_DECISION_LOG.md` stays the byte-identical 1.4.0 copy. The continuation is drafted as **1.5.0** in a new file, `docs/governance/08_ARCHITECTURE_DECISION_LOG_1.5.0.md`: the 1.4.0 text unchanged plus new entries and a change-log row. The baseline copy is never edited. On approval, 1.5.0 becomes the living log |
| **G-4** | Adoption record | The Architecture-Authority-reviewed reconciliation r4, unchanged, plus the generated copy manifest. No new adoption prose |

## 5. Procedure (after approval)

1. **Pre-check:**
   - snapshots against their manifests;
   - the review folder against `MANIFEST_SHA256_v11.txt`;
   - `f875bed` blobs readable;
   - `KYRON_UNIFIED` contains only `.git`, `.gitignore`, `.gitattributes`.
2. **0.4a:** copy each file, verify each against its source hash, write the copy manifest, and scan for control characters. Stop on any mismatch.
3. **0.4b:** draft the three records in the repository (uncommitted), clearly marked "DRAFT — not effective until approved".
4. **Verify:** `git status` shows only new untracked files; nothing staged; no commit; no remote. Post-check: originals, backup, bundle and snapshots unchanged.
5. **Write the step 0.4 record** in the review folder and **stop for review** of the 0.4b drafts.

## 6. Approval requested

Approve step 0.4 (0.4a copies and 0.4b drafting) with G-1 to G-4 as recommended, or state other choices.
