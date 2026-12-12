# Project Owner Approval Record — M8 / OBS-001 Governance Approvals (2026-12-12)

**Recorded:** 2026-12-12 by Claude, at the Project Owner's instruction. Claude records; it does not decide.

**Procedure:** as in the earlier Owner approval records. Each approval binds to the exact reviewed artifact by SHA-256 (all re-verified immediately before recording). Approved documents are placed in the repository **byte for byte**. Where a placed document still carries a draft banner ("DRAFT", "PROPOSED", "NOT APPROVED"), the banner is **not edited**: the approval binds to the hash, and **this record governs its status** (precedent: `PHASE0_STEP_0.4_APPROVAL_RECORD_2026-12-06.md` §3).

**Working tree only:** nothing is staged or committed. Commit C6 needs separate authorization.

## 1. Approvals 1–6 (given earlier on 2026-12-12)

Recorded verbatim, outside the repository, in `KYRON_Review\M8_OBS_Integration_2026-12-11\OWNER_APPROVAL_RECORD_M8_APPROVALS_1-6_2026-12-12.md` (SHA-256 `0e05ef95ce392ebfb84abf3026044b6e5b67e622ec7044799ba67f0512c6b5a0`), which is not edited:
1. L-2 accepted;
2. OBS-001 specification v0.3.2 (`c0233cfb3b77e246fb30497def06cd8bafd8ba76dac1bb647eac6dc8d4452a79`) and its chain approved;
3. ADR-002 V1 addendum r4 (`bf409d48…`) approved;
4. ADR-001 V1 addendum r3 (`6e754b4b…`) approved, authoritative ADR-001 copy (`31a61724…`) confirmed, adapter exceptions accepted within AA-3's boundaries;
5. ADR-005 r11 (`2ed17d38…`) approval confirmed (artifact verified byte-identical to the Authority-adopted copy; this is the formal approval record);
6. ED-021/ED-022 approved, with D13 recorded as a **deferred decision**.

## 2. Approvals 7–10 (Owner's words, verbatim)

| # | Owner's words | Approved artifact (review folder) and SHA-256 |
|---|---|---|
| 7 | "Decision Log 1.9.0 draft r4 — APPROVED. I authorize recording it as the living Decision Log, with the approved ADR addenda, ADR-005 r11, AD-0 = NO, ED-021 as a deferred decision with V1 scope unchanged, and ED-022 as drafted. I acknowledge the stated consequences for M6, including the Blender G2 gate. This does not authorize additional implementation, commits, or unrelated work." | `08_ARCHITECTURE_DECISION_LOG_1.9.0_DRAFT_r4.md` `841f93f241ec807bb95feefc958268ad72aa5bc01286c5f759a3a7f6846215fb` |
| 8 | "RT-001 CR-1 r2 — APPROVED. I authorize recording the change record, its changelog row, and the provenance note, subject to conditions C-1 through C-5. No additional code changes are authorized." | `RT-001_CHANGE_RECORD_D11_LOGMANAGER_DRAFT_r2_2026-12-12.md` `73e9134fe45f899aaf70921eff93be02591b4c7188f700c89a33149bcc2e4ce2` |
| 9 | "Package Index proposal r2 — APPROVED as Revision 3. I authorize recording the OBS-001 row only. Preserve Revision 2 as history. Resolve the Module-1 draft's revision-number conflict according to the applicable revision rules. Do not add GD-001 in this package." | `PACKAGE_INDEX_PROPOSED_REVISION_OBS-001_r2_2026-12-12.md` `a910b5fd3e0380062a2ef4daa9df4c9bb11ff2ee22b524017bc80b9434699265` |
| 10 | "Functionality Register Option B r2 — APPROVED and ADOPTED. I authorize replacing the in-effect register with the reviewed Option B content, preserving R-01 to R-17 and adding the approved M8 rows R-27 to R-33. Keep M6/M7 rows R-18 to R-26 outside this adoption." | `FUNCTIONALITY_REGISTER_PROPOSED_M8_OPTION_B_r2.md` `17b0dcc035c3531835df2fab4d18a39035885b4a880d98677f8bb5c94451947a` |

## 3. Effect

1. **Architecture Decision Log 1.9.0 is the living Decision Log** of `KYRON_UNIFIED` (`docs/governance/08_ARCHITECTURE_DECISION_LOG_1.9.0.md`). Version 1.8.0 remains unchanged as history. **Recorded, and therefore in effect (Constitution §7.4):**
   - the ADR-002 V1 addendum r4;
   - the ADR-001 V1 addendum r3, with the OBS, Godot and Premiere adapter exceptions within AA-3's boundaries;
   - the ADR-005 V1 Disposition Addendum Correction 1 (r11, with CL-1 and CL-2; contract version "2"), so **r11 replaces r9 as the effective executor contract**;
   - the Authority disposition AD-0 = NO (PD-8 option (a) remains pending as an Owner decision);
   - **ED-021** (M8-D13 recorded as a deferred decision; **V1 scope unchanged**);
   - **ED-022** (M8-D17: OBS timestamp markers in V1 area 11).
   - **Acknowledged consequence:** the ADR-001/ADR-002 precondition of BL-001 (M6) G2 and of production routing is satisfied. This authorizes no implementation, G2, routing or commit.
2. **RT-001 change record CR-1 is approved and recorded** (`docs/packages/RT-001/CR-1_D11_LOGMANAGER_LIBRARY_SILENCING_2026-12-12.md`), with its `10_CHANGELOG.md` row and the `docs/provenance/RT-001.md` note (CR-1 §6a). Conditions C-1 to C-5 apply. No code change is authorized; the code change it records was already present.
3. **Package Index Revision 3 is in effect** (`docs/governance/PACKAGE_INDEX_R3.md`): Revision 2 plus the OBS-001 row only. Revisions 2 (`PACKAGE_INDEX_R2.md`) and 1 (`PACKAGE_INDEX.md`) remain unchanged as history. GD-001 is not added.
   - **Revision-number conflict resolved** under the rule stated in the proposal ("Whichever is approved first takes Revision 3, and the other is rebased"): OBS-001's revision is approved first and takes **Revision 3**. The unapproved Module-1 draft `docs/governance/drafts/PACKAGE_INDEX_R3_DRAFT.md` must be **rebased onto Revision 3 as Revision 4** if it proceeds. The draft file itself is untracked and **not edited**.
4. **Functionality register option B is adopted** (`docs/governance/FUNCTIONALITY_REGISTER.md` replaced): R-01 to R-17 unchanged, plus R-27 to R-33 and one disposition value. R-18 to R-26 remain outside. The previous first record (`7cdfb8d7b485cfcfca36076568360f9dcc32cef93477428dc99861021d7b62d1`, approved at step 0.4) is preserved in Git history at `0f6bfcc`.
5. **Baseline note:** `docs/governance/adoption/GOVERNANCE_BASELINE_MANIFEST.sha256` records the Phase 0.4 baseline, including `docs/packages/RT-001/10_CHANGELOG.md` at `d8635d7d…`. It is a historical baseline and **is not edited**. The changelog's new state is recorded in §4 below.

## 4. Files created or changed (working tree; approval binds to these exact files)

| File | Bytes | Lines | SHA-256 |
|---|---|---|---|
| `docs/governance/08_ARCHITECTURE_DECISION_LOG_1.9.0.md` | 66,494 | 1163 | `841f93f241ec807bb95feefc958268ad72aa5bc01286c5f759a3a7f6846215fb` |
| `docs/packages/RT-001/CR-1_D11_LOGMANAGER_LIBRARY_SILENCING_2026-12-12.md` | 11,097 | 119 | `73e9134fe45f899aaf70921eff93be02591b4c7188f700c89a33149bcc2e4ce2` |
| `docs/governance/PACKAGE_INDEX_R3.md` | 8,440 | 84 | `a910b5fd3e0380062a2ef4daa9df4c9bb11ff2ee22b524017bc80b9434699265` |
| `docs/governance/FUNCTIONALITY_REGISTER.md` | 9,084 | 41 | `17b0dcc035c3531835df2fab4d18a39035885b4a880d98677f8bb5c94451947a` |
| `docs/packages/RT-001/10_CHANGELOG.md` | 9,882 | 21 | `ad6cc341092b9805f6aa9562909df513fa0bfbc4673b5f017b82b75b00e8d9f8` |
| `docs/provenance/RT-001.md` | 9,927 | 71 | `21f478fab456bed90b89067b17f7e5b95d78500281b55b4322006cf8b031836b` |

**Previous hashes at `0f6bfcc`:**
- `FUNCTIONALITY_REGISTER.md`: `7cdfb8d7b485cfcfca36076568360f9dcc32cef93477428dc99861021d7b62d1`
- `10_CHANGELOG.md`: `d8635d7d7385617a48225002a91393028817f54e842397b4f26c11e9f7248710`
- `docs/provenance/RT-001.md`: `2b18229ab6ff20877b2a979c87fd9f35d2ae87143d6a26f2586d7212b1b7e9a0`

The other three files are new.

## 5. Not granted

No G2, experimental acceptance, C6 commit authorization, merge, push, M8 closure or M9 commencement (Owner's words: "Those require separate explicit authorization").
