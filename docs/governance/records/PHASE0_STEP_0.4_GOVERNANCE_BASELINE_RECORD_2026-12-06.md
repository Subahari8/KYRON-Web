# KYRON_UNIFIED — Phase 0, Step 0.4: Governance Baseline Record

**Executed:** 2026-12-06 by Claude, after the Project Owner's approval ("Approve as recommended") of `PHASE0_STEP_0.4_GOVERNANCE_BASELINE_PLAN_2026-12-06.md` (SHA-256 `b51e8bcf915ba0bbd91d52d849ca1567b9d1642a9fdf8ec8c30b3705b4ffe851`), with G-1 to G-4 as recommended.
**Status:**
- **0.4a (byte-identical copies):** complete and verified.
- **0.4b (new records):** **drafted only**, awaiting Architecture Authority review and the Project Owner's approval. Until 0.4b is approved, ADR-011 and V1 Freeze 1.4.0 are **not yet recorded** and do not yet take effect (Constitution §7.4).
- **Repository:** nothing staged or committed.

---

## 1. Pre-check (passed)

S-ERN-1 and S-KYR-1 against their manifests; the review folder against `MANIFEST_SHA256_v12.txt`; `f875bed` readable; `KYRON_UNIFIED` contained only `.git`, `.gitignore`, `.gitattributes`.

## 2. Part 0.4a — byte-identical copies (46 files)

| Group | Files | Source |
|---|---|---|
| `docs/governance/`: Constitution 1.0.0, V1 Freeze 1.3.0, Decision Log 1.4.0, DoD 1.1.0 | 4 | Raw Git blobs `f875bed` |
| `docs/architecture/adr/`: ADR-009, ADR-009 Addendum B | 2 | Raw Git blobs `f875bed` |
| `docs/packages/RT-001/`: all RT-001 records, incl. ADR-009 Addendum A (historical) | 21 | Raw Git blobs `f875bed` |
| `docs/governance/06_REVIEW_CHECKLIST.md`, `templates/05_CODEX_PROMPT_TEMPLATE.md`, `docs/architecture/adr/` ADR-001 to ADR-006 | 8 | Snapshot S-KYR-1 (confirmed copies) |
| `templates/04_KPS_TEMPLATE.md` (C-10 revision), `amendments/A-4_V1_FREEZE_1.4.0_AMENDMENT_R6.md`, `docs/architecture/adr/ADR-011-Unified-KYRON-Platform.md`, `adoption/A-5_ADOPTION_RECONCILIATION_R4.md`, `adoption/AUTHORITATIVE_SOURCE_INVENTORY.md`, 6 records in `records/` | 11 | Review folder (verified copies) |

**Verification:**
- **Copies:** every source hash checked before copying; every copy re-read and verified; `sha256sum -c` of the copy manifest passes for all 46.
- **Control characters:** none.
- **Line endings:** 10 copies keep CRLF line endings because their sources have them (ADR-001 to ADR-006, ADR-011, Review Checklist, both templates). `* -text` preserves this byte for byte.

**Generated files** (in `docs/governance/adoption/`):

| File | Purpose | SHA-256 |
|---|---|---|
| `GOVERNANCE_BASELINE_MANIFEST.sha256` | `sha256sum`-format list of the 46 copies | `648c2e673f4a7fbff4f7207ca6529fdd69d6973d710b9649a4d6d762829d463f` |
| `GOVERNANCE_BASELINE_SOURCES.tsv` | target → source → SHA-256 → bytes | `a0a8a047f0c4193dd2a33110507096f26e76e980a3537ef8b93b8a2f7bca8539` |

**Deviation from the plan:** the plan described one manifest listing targets, sources and hashes. I wrote it as **two files**, so that the hash manifest stays directly checkable with `sha256sum -c`. The content is the same.

## 3. Part 0.4b — drafts (NOT effective; for review)

| Draft (in `KYRON_UNIFIED`) | Bytes | SHA-256 | Content |
|---|---|---|---|
| `docs/governance/08_ARCHITECTURE_DECISION_LOG_1.5.0.md` | 39,501 | `a737d38d5bd7e784cb0631f4ba5675f5ef423ee59d8bfc706e6230ae01bcedd3` | 1.4.0 text unchanged, plus: a draft banner; ADR File Index rows ADR-010 (not assigned, withdrawn drafts) and ADR-011; the section "KYRON_UNIFIED entries" with ADR-011, ED-013 (V1 Freeze 1.4.0), ED-014 (governance adoption, C-8 to C-10 verbatim), ED-015 (implementing agent), ED-016 (A-1, A-2, A-7, A-8, AA-04, AA-09, AA-14, the Blender phase, Blueprint 2.2, Phase 0 authorization); and the 1.5.0 change-log row. Entry numbers are proposed. The KPS template's version number is left "[to be assigned]" |
| `docs/governance/PACKAGE_INDEX.md` | 4,675 | `da0532e5c243cb943a3ae1b33dfdd8ee78660cbdbec18b01973deac349740399` | Package rules; prefix table; carried-over IDs (RT-001, UIK-02a, UIK-02b) and retired draft IDs; phase traceability table. **No new package ID assigned** |
| `docs/governance/FUNCTIONALITY_REGISTER.md` | 4,645 | `7cdfb8d7b485cfcfca36076568360f9dcc32cef93477428dc99861021d7b62d1` | First record, R-01 to R-17: capabilities deferred, not carried forward, excluded, or pending (B-6, B-11), each with a source path verified against the snapshot manifests and its decision reference |

The baseline copy `08_ARCHITECTURE_DECISION_LOG.md` is unchanged (`4037f77c…`).

## 4. Repository state

- **Files:** 53 files outside `.git`: the 46 copies, 2 generated manifests, 3 drafts, `.gitignore`, `.gitattributes`. All untracked.
- **Git:** nothing staged; no commit (unborn `main`); no remote.

## 5. Post-check

Snapshots S-ERN-1 and S-KYR-1 intact. ErenAI (files and status), the KYRON original (`e6e3ade`), integration (`f875bed`) and `rt001/implementation` (`7485b60`) worktrees, the backup and the bundle — all unchanged.

## 6. Open, to complete step 0.4

1. **Architecture Authority review** of the three 0.4b drafts (governance documents, Constitution §4).
2. **Project Owner approval** of the drafts. This includes the entry numbers ED-013 to ED-016 and the KPS template's version number. On approval, Decision Log 1.5.0 becomes the living log, and ADR-011 and V1 Freeze 1.4.0 are recorded and take effect.

Steps 0.5 to 0.10 need their own approvals and have not started.
