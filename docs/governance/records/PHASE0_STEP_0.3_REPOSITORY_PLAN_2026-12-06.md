# KYRON_UNIFIED — Phase 0, Step 0.3: Repository Creation Plan (for approval)

**Status:** PLAN ONLY. Nothing has been created. Executing step 0.3 needs the Project Owner's explicit approval of this plan and of decisions E-1 to E-3.
**Prepared:** 2026-12-06 by Claude, read-only.
**Governing text:** Blueprint Revision 2.2 §7.1 step 0.3 — "`C:\Users\Admin\Documents\KYRON_UNIFIED` created; `git init`; `.gitignore` (bytecode, runtime data, local secrets)"; depends on A-1 (destination and name, given). A-4 R6 §4.7: no commit, push, remote creation or release without explicit approval.

---

## 1. Facts verified today (read-only)

| Item | Value |
|---|---|
| Destination | `C:\Users\Admin\Documents\KYRON_UNIFIED` — **does not exist**; parent folder present |
| Git | 2.55.0.windows.1 |
| System Git settings | `core.autocrlf=true`; `init.defaultBranch=main`. No global override of either |
| Commit identity | A global user name and e-mail are set. They are not used in this step (no commit) |
| Precedent in KYRON | `.gitignore` covers bytecode, virtual environments, editor folders, logs, pytest cache, `.env`. `.gitattributes` marks hash-verified files `-text` "Without this, core.autocrlf=true rewrites … and the recorded hashes no longer match" |

**Why line endings matter here:** step 0.4 copies the governance baseline **byte-identical, with hashes**, and the provenance records (A-4 rule 11) record SHA-256 hashes of source files. With `core.autocrlf=true`, Git would normalize line endings on commit and rewrite them on checkout. A fresh checkout would then no longer match the recorded hashes. KYRON hit exactly this problem. → **E-1**.

## 2. Decisions required

| ID | Decision | Options | Recommendation |
|---|---|---|---|
| **E-1** | Line-ending handling | **(a)** a `.gitattributes` file with `* -text`: Git stores and checks out every file byte for byte, in every clone; **(b)** `-text` only for hash-verified paths (`docs/governance/**`, `docs/packages/**`, provenance files), as KYRON does per file; **(c)** a repository-local setting `core.autocrlf=false` (not stored in the repository, so it doesn't travel with clones) | **(a).** Hashes recorded anywhere in the repository stay valid in every checkout, and no path list needs maintenance. It adds one file (`.gitattributes`) that Blueprint step 0.3 does not list, so it needs your approval |
| **E-2** | `.gitignore` content | As proposed in §3, or with changes | Approve §3 |
| **E-3** | Initial branch name | `main` (the system default) or another | `main` |

**Fixed by existing rules (not decisions here):** no remote is configured (A-4 §4.7). No commit is made: the first commit is step 0.10, with your authorization. Nothing is staged.

## 3. Proposed `.gitignore` (E-2)

Covers the three categories named in step 0.3 (bytecode, runtime data, local secrets), plus the virtual environment that step 0.6 creates inside the repository, and tool and editor files, following the KYRON precedent:

```
# Bytecode
__pycache__/
*.py[cod]

# Virtual environment (created inside the repository in step 0.6)
.venv/

# Test and tool caches
.pytest_cache/

# Runtime data. KYRON keeps runtime data in %LOCALAPPDATA%\KYRON (ADR-011 D9);
# these patterns guard against local leftovers, such as test databases or logs.
*.log
*.sqlite3
*.db

# Local secrets. Secrets come only from the environment (ADR-011 D6).
.env
.env.*

# Editor and operating-system files
.vscode/
.idea/
Thumbs.db
Desktop.ini
```

Proposed `.gitattributes` (if E-1 (a)):

```
# Store and check out every file byte for byte, so recorded SHA-256 hashes
# (governance baseline, provenance records) match in every clone (Phase 0 step 0.3, E-1).
* -text
```

## 4. Procedure (executed only after approval)

1. **Pre-check:**
   - `KYRON_UNIFIED` absent;
   - the snapshots verify against their manifests (S-ERN-1 1,083 files, S-KYR-1 314 files);
   - the originals are unchanged.
2. **Create** `C:\Users\Admin\Documents\KYRON_UNIFIED`.
3. **`git init`** with the initial branch from E-3. No remote; no other configuration change, apart from the repository-local `core.autocrlf=false` if E-1 (c) is chosen.
4. **Write** `.gitignore` (§3), and `.gitattributes` if E-1 (a). Record their SHA-256 hashes. Check for control characters.
5. **Verify:**
   - `git status` shows an unborn branch, no commits, and only these files untracked;
   - `git remote -v` is empty;
   - nothing is staged.

   If Git reports a "dubious ownership" error, **stop and report**: adding a `safe.directory` exception changes global configuration and needs your approval.
6. **Post-check:** originals, backup, bundle and snapshots unchanged.
7. **Write the step 0.3 record** (`05_phase0_records\PHASE0_STEP_0.3_REPOSITORY_RECORD_2026-12-06.md`).

## 5. Not part of step 0.3

- **Governance baseline** — step 0.4.
- **Skeleton folders** — step 0.5.
- **Tooling and virtual environment** — step 0.6.
- **Validator** — step 0.7.
- **Provenance foundation** — step 0.8.
- **Self-tests** — step 0.9.
- **First commit** — step 0.10.
- **Out of Phase 0 entirely:** any remote, push, code, or test run.

## 6. Approval requested

Approve step 0.3 execution with E-1, E-2 and E-3 (recommended: (a), as proposed, `main`), or state other choices.
