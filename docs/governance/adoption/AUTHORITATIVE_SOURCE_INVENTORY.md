# Authoritative Source Inventory — Untracked Governance Documents (A-5)

**Status:** inventory only. It does **not** decide which copy is authoritative; that confirmation is the Project Owner's (Constitution §4, "Confirmation of an authoritative copy of a governing document"). Prepared 2026-12-05 by Claude, read-only.
**Method:** every copy under `C:\Users\Admin\Documents\Desktop  KYRON\`, `C:\Users\Admin\Documents\KYRON\` and this review folder, found by file name and hashed with SHA-256.
**Git status:** none of these documents is tracked in any KYRON branch or worktree, and none exists on `main` `f875bed`. They are absent from the integration worktree.

Location codes:

| Code | Folder |
|---|---|
| O | Original checkout `C:\Users\Admin\Documents\Desktop  KYRON\KYRON\` (live working tree, untracked files) |
| B | `C:\Users\Admin\Documents\Desktop  KYRON\KYRON_BACKUP_2026-11-27\` (backup dated before the 2026-12-04 governance work) |
| P1 | `C:\Users\Admin\Documents\Desktop  KYRON\preservation\UIK-02b-before-rebase-20261204-142917\` |
| P2 | `C:\Users\Admin\Documents\Desktop  KYRON\preservation\governance-correction-20261204\original\` |
| C | Older clone `C:\Users\Admin\Documents\KYRON\` (Blueprint: not used) |
| R | This review folder, `03_A-5_adoption_documents\untracked_from_original_checkout\` (copied from O on 2026-12-05, hash-verified) |

---

## Review Checklist v1.1.0 (`docs\Engineering\06_REVIEW_CHECKLIST.md`)

| Candidate | Size | SHA-256 | Version / status in file |
|---|---|---|---|
| **O** | 5,926 | `30cb90f229a0325d29495b74054e530913f25ea8065764b5f115d0a00a88335c` | 1.1.0 — "Approved by the Project Owner (1.1.0, 2026-12-04)" |
| R (copy of O) | 5,926 | same | same |
| B, P1, P2, C | 5,456 | `94925a104090c18893959d8efa3ef044b06505921ae555677ed7b0770d0896a4` | **1.0.0** — an older version, **not** a candidate for v1.1.0 |

**Finding:** there is only **one** source copy of v1.1.0 (O), and no independent second copy corroborates it. It is an untracked file in a live working tree; R is a verified copy taken from it today. There is no conflict between v1.1.0 copies.

## ADR-001 to ADR-006 (`docs\Architecture_Bible\ADR\`)

All candidates are byte-identical in O, B, P1, C and R:

| ADR | File | Size | SHA-256 | Copies |
|---|---|---|---|---|
| ADR-001 | `ADR-001-Queue-Based-Bridge.md` | 1,183 | `31a61724a9a4fbcf4aad8b61211eeb73b7c74d7e8ff287d5bc480144e6bbc63c` | O, B, P1, C, R |
| ADR-002 (already confirmed by the Project Owner) | `ADR-002-UCP-Central-Router.md` | 897 | `3734606d2734289705fd59f613f4149efc9aa11dddf8e8ca7d4d878a79b6847a` | O, B, P1, C, R |
| ADR-003 | `ADR-003-Provider-Abstraction.md` | 684 | `1167bf17783517d365236bc8742825c3abb97688722befe51a4157815f31ed09` | O, B, P1, C, R |
| ADR-004 | `ADR-004-Workspace-Oriented-Desktop.md` | 721 | `c7fcb9fba7a9afbe712afa96149087048cbb079a6ab500995a258dcc23c9a9a3` | O, B, P1, C, R |
| ADR-005 | `ADR-005-Engine-SDK-Standard.md` | 724 | `439707fa777392b3501ea6067101713aedb38cab37a0579de699e120f72523c1` | O, B, P1, C, R |
| ADR-006 | `ADR-006-Memory-Architecture.md` | 758 | `29d2f45568b87a64edf0ba3a599618cacfd069b8e028af83c4f1f4e5a70f8a92` | O, B, P1, C, R |

**Finding:** no content ambiguity. Each ADR has exactly one text, and the identical copy in the 2026-11-27 backup (B) shows the text has not changed since before the governance work. Each file's status is "Accepted"; Decision Log 1.4.0 (`f875bed`) records ADR-001 to ADR-006 as "Approved (recorded as 'Accepted')".

## Genuine ambiguities

None in content. Two points for the Project Owner's confirmation:

1. **Review Checklist v1.1.0 has a single source copy (O).** Its integrity rests on that file alone (and on R, copied from it). The v1.0.0 copies do not corroborate it.
2. **None of these documents is under version control.** Until they enter `KYRON_UNIFIED` (Phase 0 step 0.4, from snapshot S-KYR-1), O is a live, editable working tree. R and the manifests in this folder record their state on 2026-12-05.

## For the Project Owner's confirmation (not decided here)

| Document | Candidate offered for confirmation |
|---|---|
| Review Checklist v1.1.0 | `30cb90f2…` (O; verified copy R) |
| ADR-001 | `31a61724…` |
| ADR-003 | `1167bf17…` |
| ADR-004 | `c7fcb9fb…` |
| ADR-005 | `439707fa…` |
| ADR-006 | `29d2f455…` |
