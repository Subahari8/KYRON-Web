# KYRON_UNIFIED — Phase 0, Step 0.8: Provenance Foundation Plan (for approval)

**Status:** PLAN ONLY. Nothing has been written. Executing step 0.8 needs the Project Owner's explicit approval of this plan and of decisions L-1 to L-4.
**Prepared:** 2026-12-06 by Claude, read-only.
**Governing text:**
- Blueprint Revision 2.2 §7.1 step 0.8 — "Provenance foundation: `docs/provenance/` template, manifest format, `tools/provenance_check.py` that verifies recorded source hashes against the snapshots" (depends on step 0.2).
- Blueprint §0.2 (record fields; "one Markdown file per module group plus a machine-readable manifest that `tools/` can check against the snapshots") and §0.3 items 3–5 (snapshot integrity verified before Phase 1 and at the end of Phase 0; a mismatch stops the work).
- V1 Freeze 1.4.0 rule 11 (A-4 R6 §4.8: "Every reconstructed module has a provenance record (repository, commit, source path, SHA-256, destination, action, explanation, tests)") and §4.6 step 6 ("provenance check").

---

## 1. Source identities (verified today)

| Source | Identity |
|---|---|
| KYRON code | commit `7485b607a0c315fc56c07dc70f9ff0b402d45af0` (`rt001/implementation`) |
| KYRON governance | commit `f875bed1b55776e187b64c377c217e77bf807962` (`main`) |
| ErenAI | commit `3509a41dfe7874fb3d045192ed797df45c000f57`, plus its working tree as captured in **S-ERN-1** |
| KYRON uncommitted state | **S-KYR-1** |
| Snapshot manifests (step 0.2) | `S-ERN-1.sha256` `c838d5179e1b822f0985d776bb2c0632a1ceeacae192747644f113278cb77a26`; `S-KYR-1.sha256` `a788f983645c27c55e2fcaa8abf9f126ca737e554e897237224f4ec519eee389` |

## 2. Files to create

| File | Purpose |
|---|---|
| `docs/provenance/PROVENANCE_RECORD_TEMPLATE.md` | Markdown template for one module group. Its fields are exactly Blueprint §0.2: repository identity; original commit; source path(s); source SHA-256; destination file(s); action (Reuse / Rewrite / Combine / Split / Exclude); explanation, including behaviours not carried over; tests (files, commands, results) |
| `docs/provenance/MANIFEST_FORMAT.md` | Specification of the machine-readable manifest (L-1) and of the checker's rules |
| `docs/provenance/provenance_manifest.json` | The manifest, starting with **no entries**, because no module has been reconstructed yet |
| `docs/provenance/sources.json` | Source configuration (L-2): snapshot roots and the expected SHA-256 of each snapshot manifest; the KYRON repository location for commit sources; the allowed commits of §1 |
| `tools/provenance_check.py` | The checker (L-3). Standard library only; reads only; uses `git` read-only (`cat-file`) for commit sources |

## 3. Manifest format (L-1)

**JSON** (standard library):

```
{
  "format": "kyron-provenance-manifest",
  "format_version": 1,
  "entries": [
    {
      "record": "docs/provenance/<group>.md",
      "repository": "KYRON" | "ErenAI",
      "source_kind": "commit" | "snapshot",
      "commit": "<full 40-hex commit>",
      "snapshot": "S-ERN-1" | "S-KYR-1",
      "source_path": "<path relative to the repository or snapshot root>",
      "source_sha256": "<64 hex>",
      "destinations": ["<repository-relative path>", ...],
      "action": "reuse" | "rewrite" | "combine" | "split" | "exclude"
    }
  ]
}
```

`commit` is used with `"commit"` sources, and `snapshot` with `"snapshot"` sources. One entry per source file. A module built from several sources ("combine") has several entries pointing to the same destination and record.

## 4. Checker rules (L-3)

`python tools/provenance_check.py [--root PATH] [--verify-snapshots]`

| ID | Check |
|---|---|
| P-1 | The manifest and `sources.json` are valid against §3. Required fields present; values in the allowed sets; hashes 64 hex; commit is one of the allowed commits |
| P-2 | **Snapshot sources:** the file exists in the snapshot, its SHA-256 equals `source_sha256`, and the snapshot's manifest lists the same path with the same hash |
| P-3 | **Commit sources:** the blob at `<commit>:<source_path>` (read with `git cat-file`) has SHA-256 `source_sha256` |
| P-4 | Every destination exists in the repository (none for `exclude`); the `record` file exists |
| P-5 | Each snapshot manifest's own SHA-256 equals the value in `sources.json` (always checked) |
| P-6 | With `--verify-snapshots`: **every** file of S-ERN-1 and S-KYR-1 is re-hashed against its manifest, and files that are missing or not listed are reported. This is the integrity check Blueprint §0.3 requires at the end of Phase 0 and before Phase 1 |

**Output and exit codes:** findings sorted, then a summary line. Exit codes: 0 no findings, 1 findings, 2 usage or internal error. The checker never repairs, rewrites or regenerates anything (§0.3 item 6).

## 5. Decisions required

| ID | Decision | Recommendation |
|---|---|---|
| **L-1** | Manifest format | JSON as in §3, one entry per source file |
| **L-2** | Where the source locations live | `docs/provenance/sources.json` **in the repository**, holding the local absolute paths (`C:\Users\Admin\Documents\KYRON_UNIFIED_SOURCES\…`, `…\Desktop  KYRON\KYRON-main-integration-20261204`), the expected manifest hashes and the allowed commits. The paths are machine-specific; the command line can override them (`--sources`). No personal data beyond the folder paths |
| **L-3** | Checker scope | P-1 to P-6 as above. Not included: verifying the step 0.4 governance-baseline sources (that has its own manifest) and the development audit log (Blueprint §3.6; not part of step 0.8) |
| **L-4** | Runs in step 0.8 | (a) `provenance_check.py` on the empty manifest: **expected exit 0**. (b) `provenance_check.py --verify-snapshots`: **expected exit 0**, with 1,083 + 314 files verified. That is the first post-creation integrity check. (c) The architecture validator again: **expected only** "V-1 `tests/` missing", which shows the new files raise no secret or boundary finding. All runs without writing bytecode |

## 6. Procedure (after approval)

1. **Pre-check:**
   - the repository is as after step 0.7 (87 untracked files);
   - the baseline manifest and approved files verify;
   - nothing is staged; `docs/provenance/` is absent;
   - the snapshots verify against their manifests.
2. **Write** the five files (LF, no control characters, only if absent); record their hashes.
3. **Run** L-4 (a), (b), (c); record the full outputs and exit codes. Any unexpected finding is reported to the Project Owner, not fixed silently.
4. **Verify:**
   - no `__pycache__`;
   - `git status` shows only the five new files added;
   - nothing staged; no commit; no remote.
5. **Post-check:** originals, backup and bundle unchanged.
6. **Write the step 0.8 record** and stop.

## 7. Approval requested

Approve step 0.8 with L-1 to L-4 as recommended, or state other choices.
