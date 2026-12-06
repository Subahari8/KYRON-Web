# KYRON_UNIFIED — Phase 0, Step 0.2: Source Snapshot Plan (for approval)

**Status:** PLAN ONLY — nothing has been copied or created. Executing step 0.2 needs the Project Owner's explicit approval of this plan and of decisions D-1 to D-3 (Phase 0 is authorized step by step; step 0.1 record and Supplement 1).
**Prepared:** 2026-12-06 by Claude, read-only.
**Governing text:**
- Blueprint Revision 2.2 §0.3 (snapshots and integrity process) and §7.1 step 0.2: "Source snapshots S-ERN-1 and S-KYR-1 created outside all repositories; SHA-256 manifests generated at creation and stored separately from the snapshots".
- Decision A-2 (approved 2026-12-05): snapshots under `C:\Users\Admin\Documents\KYRON_UNIFIED_SOURCES\`, with manifests in `_manifests\`.

---

## 1. Facts verified today (read-only)

| Source | State |
|---|---|
| ErenAI `C:\Users\Admin\Documents\Eren-Ai` | 1,083 files: 204 under `.git\`, 341 in `__pycache__\` folders, 538 others. About 3.5 MB without `.git`, 1.1 MB `.git`. **Byte-identical to the 2026-12-05 integrity baseline** (`r21_eren.sha256`, 1,083 entries); status unchanged (407 entries) |
| KYRON original checkout `C:\Users\Admin\Documents\Desktop  KYRON\KYRON` (`e6e3ade`) | **285 untracked files** (about 2.2 MB) and **34 modified or deleted tracked files** (30 modified, 4 deleted), unchanged against the 2026-12-05 status baseline. A pattern scan of the untracked files found no API key, password or token literals |
| Committed KYRON sources (`7485b60` code, `f875bed` governance) | Traceable by commit; no snapshot needed (Blueprint §0.3) |

**Gap in the Blueprint's S-KYR-1 definition:** §0.3 defines S-KYR-1 as "untracked documents … (ADR-001–006, Architecture Bible chapters, Review Checklist v1.1.0, KPS drafts, test-isolation fix)". But the test-isolation fix is **not** untracked: it lies among the **modified tracked files**. The candidates are `storage/database/file_database.py` and the modified tests `tests/test_index_manager.py`, `tests/test_indexer.py`, `tests/test_local_provider.py`, `tests/test_search.py` and `tests/test_executor_registry.py` (the 4 baseline test failures come from shared-database isolation, Blueprint §1.1). The exact file set of the fix is not documented anywhere; it is not determined here. A snapshot of untracked files alone would miss it. → **D-2**.

## 2. Decisions required from the Project Owner

| ID | Decision | Options | Recommendation |
|---|---|---|---|
| **D-1** | Scope of S-ERN-1 (ErenAI) | **(a)** the complete folder, all 1,083 files including `.git\` and `__pycache__\`; **(b)** the working tree without `.git\` (879 files); **(c)** without `.git\` and `__pycache__\` (538 files) | **(a).** The snapshot is then byte-for-byte provable against the 2026-12-05 integrity baseline (same 1,083 entries), and the commit state (`3509a41`) travels with it. Its small size (about 4.6 MB) makes this cheap |
| **D-2** | Scope of S-KYR-1 (KYRON original checkout) | **(a)** all uncommitted state: the 285 untracked files, plus the working-tree content of the 30 modified tracked files, plus a list of the 4 deleted files and the full `git status` output; **(b)** a selected list of untracked documents only, per the Blueprint's wording, plus the test-isolation candidates listed above | **(a).** It captures everything that has no commit, without case-by-case judgment ("no silent loss", A-4 rule 12), and covers the test-isolation fix whatever its exact file set. Total about 2.3 MB |
| **D-3** | Read-only protection | **(a)** set the Windows read-only attribute on every snapshot file after its manifest is generated; **(b)** none | **(a)**, as a guard against accidental edits. The integrity check (manifests) remains the real control |

**Folder names:** the approved Blueprint names are kept even though the capture date is 2026-12-06: `ErenAI_2026-12-05` and `KYRON_untracked_2026-12-05`. For ErenAI, the content is proven identical to the 2026-12-05 baseline before copying. If D-2 (a) is chosen, `KYRON_untracked_2026-12-05` also holds the modified tracked files. Its manifest and README state this exactly, so the folder name is not relied on.

## 3. Procedure (executed only after approval)

1. **Pre-check (stop on any difference):**
   - ErenAI matches `r21_eren.sha256` (1,083 files) and its 407-entry status;
   - the KYRON original checkout's status matches its 2026-12-05 baseline (319 entries);
   - the backup and bundle match their baselines;
   - `KYRON_UNIFIED_SOURCES\` does not exist.
2. **Create** `C:\Users\Admin\Documents\KYRON_UNIFIED_SOURCES\` with `ErenAI_2026-12-05\`, `KYRON_untracked_2026-12-05\` and `_manifests\`. Nothing else is created; `KYRON_UNIFIED` is **not** created (step 0.3).
3. **Source manifests first:** hash every file in scope at the source and write `_manifests\S-ERN-1_source.sha256` and `_manifests\S-KYR-1_source.sha256`. For S-KYR-1 (if D-2 (a)), also write `_manifests\S-KYR-1_git_status.txt` (the exact `git status --porcelain --untracked-files=all` output, including the 4 deletions).
4. **Copy byte for byte** (read source, write destination, keep relative paths and file timestamps). Nothing in the originals is opened for writing.
5. **Snapshot manifests:** hash every copied file and write `_manifests\S-ERN-1.sha256` and `_manifests\S-KYR-1.sha256`. They must equal the source manifests line for line. For S-ERN-1, the manifest must also equal `r21_eren.sha256`. Any difference stops the work for the Project Owner's review; nothing is repaired or regenerated (§0.3 items 5–6).
6. **Read-only attribute** (if D-3 (a)) on the snapshot files, then re-verify the manifests.
7. **Record each manifest's own SHA-256** in a step 0.2 record (`05_phase0_records\PHASE0_STEP_0.2_SNAPSHOT_RECORD_2026-12-06.md`, plus a copy in `_manifests\`), together with file counts, sizes and the pre-check and post-check results.
8. **Post-check:** the originals, backup and bundle are verified unchanged again; `KYRON_UNIFIED` does not exist.

## 4. Not part of step 0.2

- Creating `KYRON_UNIFIED`, `git init`, or any repository work (step 0.3, separate approval).
- Copying governance documents into a repository (step 0.4).
- Any code, test run, commit or push.
- Integrity re-verification "before Phase 1" and "at the end of Phase 0" (§0.3 items 3–4): these happen at those points, against the manifests created here.

## 5. Approval requested

Approve step 0.2 execution with decisions D-1, D-2 and D-3 (recommended: (a), (a), (a)), or state other choices.
