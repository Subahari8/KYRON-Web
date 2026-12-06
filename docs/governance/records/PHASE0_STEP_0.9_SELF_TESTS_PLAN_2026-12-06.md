# KYRON_UNIFIED — Phase 0, Step 0.9: Self-Tests Plan (for approval)

**Status:** PLAN ONLY. No test has been written or run. Executing step 0.9 needs the Project Owner's explicit approval of this plan and of decisions M-1 to M-4.
**Prepared:** 2026-12-06 by Claude, read-only.
**Governing text:**
- Blueprint Revision 2.2 §7.1 step 0.9 — "Self-tests for the validator and provenance checker; `pytest` and the validator pass on the empty skeleton" (depends on steps 0.7 and 0.8).
- Phase 0 exit criteria (§7.1): "snapshot integrity verified again …; validator and provenance checker pass with their own tests".

---

## 1. Files to create (M-1)

| File | Content |
|---|---|
| `tests/tools/test_architecture_validator.py` | Self-tests for `tools/architecture_validator.py` |
| `tests/tools/test_provenance_check.py` | Self-tests for `tools/provenance_check.py` |

**No `__init__.py` files under `tests/`.** If `tests/tools/` became a package named `tools`, it could shadow the real `tools` package. The two test file names are unique, so pytest's default import mode works. `tests/` mirrors the layout (`tests/tools/` for `tools/`), as Blueprint §2.1 says.

Every test builds its own small, temporary repository or snapshot in pytest's `tmp_path`, outside `KYRON_UNIFIED`. Only the two "real repository" tests (V-R, P-R) read the actual repository, and only read it.

## 2. Test cases

**Validator** (`tools/architecture_validator.py`):

| ID | Case | Expected |
|---|---|---|
| V-T1 | Complete skeleton | No V-1 finding |
| V-T2 | A required folder missing; a package without `__init__.py` | V-1 for each |
| V-T3 | `desktop` imports `eren.core` (absolute and `from eren import core`) | No finding |
| V-T4 | `desktop` imports `eren.memory`, `import eren`, `integrations.obs` | V-2 for each |
| V-T5 | `eren` imports `desktop.ui` or `PyQt6.QtCore`; a relative import that resolves into `desktop` | V-3 for each |
| V-T6 | `integrations` imports `eren` or `desktop` | V-4 |
| V-T7 | `shared` imports `PyQt6` or `eren`; `shared` imports `json`, `pathlib` | V-5 for the first two; none for the standard library |
| V-T8 | `bpy` imported in `eren/engines/x.py`; and in `integrations/blender/addon/x.py` | V-6 for the first only |
| V-T9 | Credential-like literal bound to a sensitive name; known-format key in a `.md` file | V-7 for each |
| V-T10 | Allow marker with a reason; marker without a reason | The first is listed as allowed (no finding); the second is a finding |
| V-T11 | Unparsable file; relative import beyond the top package | V-0 |
| V-T12 | Exit codes through `main()`: clean tree 0, findings 1, missing root 2 | 0 / 1 / 2 |
| **V-R** | **The real repository** | **0 findings** — the "validator passes on the empty skeleton" check |

**Provenance checker** (`tools/provenance_check.py`):

| ID | Case | Expected |
|---|---|---|
| P-T1 | Valid empty manifest | 0 findings |
| P-T2 | Snapshot manifest hash differs from `sources.json` | P-5 |
| P-T3 | Malformed entries (bad action, bad hash, wrong snapshot, commit not allowed, exclude with destinations) | P-1 for each |
| P-T4 | Valid snapshot entry; file hash differs; snapshot manifest lists another hash | none / P-2 / P-2 |
| P-T5 | Commit entry against a temporary Git repository (M-2): correct hash; wrong hash; missing path | none / P-3 / P-3 |
| P-T6 | Missing destination; missing record | P-4 |
| P-T7 | `verify_snapshots`: a modified, a missing and an unlisted snapshot file | P-6 for each |
| P-T8 | Exit codes through `main()` | 0 / 1 / 2 |
| **P-R** | **The real repository, empty manifest** (without snapshot re-verification) | **0 findings** |

**Fake secrets inside the tests:** the test sources must not themselves trip V-7, which also scans `tests/`. Any credential-like text is therefore **assembled at run time** (for example from string fragments) and written only into `tmp_path`. No real credential is used anywhere.

## 3. Decisions required

| ID | Decision | Recommendation |
|---|---|---|
| **M-1** | Test layout | `tests/tools/` with the two files, and no `__init__.py` (§1) |
| **M-2** | Git in P-T5 | Create a throw-away Git repository in `tmp_path` with one commit, using a per-command identity (`-c user.name=kyron-test -c user.email=kyron-test@example.invalid`). No global configuration is changed, and nothing is created in or near the real repositories |
| **M-3** | Runs in step 0.9 | (a) `pytest` (all tests); (b) `architecture_validator.py`, **expected exit 0, 0 findings** (`tests/` now exists); (c) `provenance_check.py`, expected exit 0; (d) `provenance_check.py --verify-snapshots`, expected exit 0 with 1,397 files (the Phase 0 exit criterion "snapshot integrity verified again"). All with `PYTHONDONTWRITEBYTECODE=1`, using the `.venv` interpreter |
| **M-4** | If a test fails because of a defect in a tool | **Stop and report.** No change to `tools/architecture_validator.py` or `tools/provenance_check.py` without the Project Owner's approval of the specific fix. A defect in a test itself (not in a tool) may be corrected within this step and is reported in the record |

## 4. Procedure (after approval)

1. **Pre-check:**
   - the repository is as after step 0.8 (92 untracked files);
   - the baseline manifest, the approved documents and both tools match their recorded hashes;
   - nothing is staged; `tests/` absent.
2. **Write** the two test files (LF, no control characters); record their hashes.
3. **Run** M-3 (a) to (d); record the full outputs and exit codes.
4. **Verify:**
   - the tools are unchanged;
   - no `__pycache__` or `.pytest_cache` in the repository;
   - `git status` shows only the two new test files added;
   - nothing staged; no commit; no remote.
5. **Post-check:** originals, backup and bundle unchanged.
6. **Write the step 0.9 record** and stop. The next step, **0.10**, is the first commit, which needs the Project Owner's explicit authorization.

## 5. Approval requested

Approve step 0.9 with M-1 to M-4 as recommended, or state other choices.
