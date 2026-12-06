# KYRON_UNIFIED — Phase 0, Step 0.8: Provenance Foundation Record

**Executed:** 2026-12-06 by Claude, after the Project Owner's approval ("Approve as recommended") of `PHASE0_STEP_0.8_PROVENANCE_PLAN_2026-12-06.md` (SHA-256 `434ba9cf04bc5a4bd9d2fb8d2b0994a7359273b81ad06a1b00d5854d32e8f171`), with L-1 to L-4 as recommended.

## 1. Pre-check (passed)

- **Repository:** as after step 0.7 (87 untracked files); `docs/provenance/` absent.
- **Earlier files:** the baseline manifest and the three approved documents verify.
- **Git:** nothing staged.
- **Snapshots:** S-ERN-1 and S-KYR-1 verify against their manifests.
- **ErenAI commit:** `3509a41d…` is readable from the snapshot copy of ErenAI's `.git`.

## 2. Files written (LF, no control characters)

| File | Bytes | SHA-256 |
|---|---|---|
| `docs/provenance/PROVENANCE_RECORD_TEMPLATE.md` | 1,194 | `c4adc7ec5635ac02fb11e50e0f5b9c35235a218e6d35253addd34b2737dc435e` |
| `docs/provenance/MANIFEST_FORMAT.md` | 2,521 | `d46d50b410beb161a67261c36138cd7644829cc5457c62e7d32f750393ad6663` |
| `docs/provenance/provenance_manifest.json` (no entries) | 84 | `5dfb3d6ec7a6bf71964b43df4ddd004483f64b30cf23bc1d55d81ead3af1f272` |
| `docs/provenance/sources.json` | 1,347 | `977d2be67c44f94103fc64137f0b920a7ca01b04444c584b3d3ffc7d6a5c4fca` |
| `tools/provenance_check.py` | 9,255 | `203a9a26da832d65ed98b204903797881b9f7e5eb4608d52c474e4246695847b` |

**Implementation notes:**
- **Path separators:** `sources.json` writes Windows paths with forward slashes, which avoids escaping in JSON; Windows accepts them.
- **ErenAI commit sources** are read from the snapshot copy of ErenAI's `.git` (S-ERN-1), **not** from the original repository (also stated in `MANIFEST_FORMAT.md`). The plan named the allowed ErenAI commit but did not say where it is read from; this keeps the original repository untouched.
- **KYRON commit sources** are read with `git cat-file` from the integration worktree (read-only, `GIT_OPTIONAL_LOCKS=0`).
- **Templates:** the record template uses `{{IMPLEMENTATION_AGENT}}`, consistent with C-10.

## 3. Runs (L-4; `.venv\Scripts\python.exe -B`, `PYTHONDONTWRITEBYTECODE=1`)

```
== (a) provenance_check
summary: 0 finding(s); 0 manifest entr(y/ies); 0 snapshot file(s) verified
EXIT=0
== (b) provenance_check --verify-snapshots
summary: 0 finding(s); 0 manifest entr(y/ies); 1397 snapshot file(s) verified
EXIT=0
== (c) architecture_validator
V-1 tests:0 required folder missing: tests/
summary: 1 finding(s), 0 allowed secret marker(s)
EXIT=1
```

**All three are as expected:**
- **(a)** passes on the empty manifest.
- **(b)** is the first snapshot integrity re-verification after creation: all **1,397** files (S-ERN-1 1,083 + S-KYR-1 314) match their manifests, with nothing missing or unlisted, and both manifest hashes match (P-5).
- **(c)** shows the new files add no boundary or secret finding; the only finding is the `tests/` folder of step 0.9.

## 4. Verification

| Check | Result |
|---|---|
| `__pycache__` outside `.venv` | None |
| Git | 92 untracked files (87 + 5); nothing staged; no commit; no remote |
| Baseline manifest; approved documents; `tools/architecture_validator.py` | Unchanged |
| S-ERN-1 after the Git reads | Still 1,083 files, all matching the manifest (`.git` included) |
| Post-check | ErenAI (files and status), KYRON original (`e6e3ade`), integration (`f875bed`), `rt001/implementation` (`7485b60`), backup, bundle — all unchanged |

## 5. Next step

**Step 0.9** (self-tests for the validator and the provenance checker; `pytest` and the validator pass on the empty skeleton) requires its own approval. **Not started.**
