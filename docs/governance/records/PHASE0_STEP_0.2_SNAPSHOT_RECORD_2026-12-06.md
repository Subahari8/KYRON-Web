# KYRON_UNIFIED — Phase 0, Step 0.2: Source Snapshot Record

**Executed:** 2026-12-06 by Claude, after the Project Owner's approval ("Approve all (a)") of `PHASE0_STEP_0.2_SNAPSHOT_PLAN_2026-12-06.md` (SHA-256 `7bca9ad8e3bb8baddc59ec146030fef4caf2e8e4554718b2d3899cc602f9175c`), with decisions **D-1 (a)**, **D-2 (a)** and **D-3 (a)**.
**Governing text:** Blueprint Revision 2.2 §0.3 and §7.1 step 0.2; A-2 (snapshot location).
**Scope of this step:** snapshots only. `KYRON_UNIFIED` was **not** created (step 0.3). No code, test, commit or push. No original repository, backup or bundle was written to.

---

## 1. Pre-check (all passed before anything was created)

| Check | Result |
|---|---|
| ErenAI `C:\Users\Admin\Documents\Eren-Ai`: 1,083 files against the 2026-12-05 baseline (`r21_eren.sha256`) | Pass |
| ErenAI status (407 entries) against its baseline | Pass |
| KYRON original checkout (`e6e3ade`) status (319 entries) against its baseline | Pass |
| ErenAI backup against its baseline; bundle SHA-256 `5fcc0fa8…93b2d` | Pass |
| `KYRON_UNIFIED_SOURCES` and `KYRON_UNIFIED` absent | Pass |

## 2. Snapshots created

Location: `C:\Users\Admin\Documents\KYRON_UNIFIED_SOURCES\` (A-2).

| ID | Folder | Content | Files | Bytes |
|---|---|---|---|---|
| **S-ERN-1** | `ErenAI_2026-12-05\` | The complete ErenAI folder, including `.git\` and `__pycache__\` (D-1 a): HEAD `3509a41` plus the 407 working-tree entries, including the two applied repairs. **Byte-identical to the 2026-12-05 integrity baseline** (`r21_eren.sha256`) | 1,083 | 2,590,372 |
| **S-KYR-1** | `KYRON_untracked_2026-12-05\` | All uncommitted state of the KYRON original checkout at HEAD `e6e3ade7d95583e9d447237485196f0207a4a3a9` (D-2 a): **285 untracked files** and the working-tree content of **29 modified tracked files**. The 5 deleted tracked files are listed (not copied, since they no longer exist): `data/blender_queue.json`, `docs/01_MASTER_ARCHITECTURE.md`, `docs/Architecture_Bible/ARCHITECTURE_BIBLE.md`, `docs/Design_Bible/DESIGN_BIBLE.md`, `docs/Sprint_Notes/SPRINT_0.md`. Despite the folder name, it also holds the modified tracked files, including the test-isolation fix candidates | 314 | 2,324,838 |

**Correction to the plan's figures:** the plan said "30 modified, 4 deleted". The actual split of the 34 tracked changes is **29 modified, 5 deleted**: `data/blender_queue.json` is deleted, not modified. The decision (D-2 a: all uncommitted state) is unaffected.

The folder names are the ones in the approved Blueprint (`…_2026-12-05`). The content is proven equal to the 2026-12-05 baselines (§1).

## 3. Manifests

Location: `C:\Users\Admin\Documents\KYRON_UNIFIED_SOURCES\_manifests\`, separate from the snapshot folders (§0.3 item 2). Each manifest lists `SHA-256  relative-path`, sorted.

| Manifest | Bytes | SHA-256 of the manifest |
|---|---|---|
| `S-ERN-1_source.sha256` (hashed from the source before copying) | 121,870 | `c838d5179e1b822f0985d776bb2c0632a1ceeacae192747644f113278cb77a26` |
| `S-ERN-1.sha256` (hashed from the snapshot) | 121,870 | `c838d5179e1b822f0985d776bb2c0632a1ceeacae192747644f113278cb77a26` |
| `S-KYR-1_source.sha256` | 35,231 | `a788f983645c27c55e2fcaa8abf9f126ca737e554e897237224f4ec519eee389` |
| `S-KYR-1.sha256` | 35,231 | `a788f983645c27c55e2fcaa8abf9f126ca737e554e897237224f4ec519eee389` |
| `S-KYR-1_git_status.txt` (full `git status --porcelain=v1 --untracked-files=all`, with HEAD) | 15,779 | `821047c0624b0e9cf3bc0cd2f692cf5c6e6fb95b7716422b32888502cbfdc9b9` |

The source and snapshot manifests are byte-identical. A copy of this record is placed in `_manifests\`.

## 4. Verification

| Check | Result |
|---|---|
| Snapshot hashes equal the source hashes (in the script, then independently with `sha256sum -c`) | S-ERN-1: 1,083 of 1,083; S-KYR-1: 314 of 314 |
| S-ERN-1 equals the 2026-12-05 baseline `r21_eren.sha256` | Pass |
| Read-only attribute (D-3 a) applied, then hashes re-verified | 0 writable files; hashes unchanged |
| Post-check: ErenAI (files and status), KYRON original (`e6e3ade`), integration (`f875bed`) and `rt001/implementation` (`7485b60`) worktrees, backup and bundle | All unchanged |
| `KYRON_UNIFIED` | Absent (step 0.3 not started) |

## 5. Integrity process from here (Blueprint §0.3)

- Verified again **at the end of Phase 0**, and **before Phase 1 begins**, against these manifests.
- Any mismatch stops the workflow for the Project Owner's review. Nothing is repaired, overwritten or regenerated without the Project Owner's explicit approval.

## 6. Next step

**Step 0.3** (create `C:\Users\Admin\Documents\KYRON_UNIFIED`, `git init`, `.gitignore`) requires its own approval. **Not started.**
