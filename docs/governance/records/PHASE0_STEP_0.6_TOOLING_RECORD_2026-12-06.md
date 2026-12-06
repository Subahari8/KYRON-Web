# KYRON_UNIFIED — Phase 0, Step 0.6: Tooling Record

**Executed:** 2026-12-06 by Claude, after the Project Owner's approval ("Approve and allow download") of `PHASE0_STEP_0.6_TOOLING_PLAN_2026-12-06.md` (SHA-256 `b5a6f233f77d89e2b2050a4c24fdf0d0f21a08a994c71e0a115a722e8b68b2c3`). That approval covers J-1 (exact versions, hash-checked), J-2 (repository files as in the plan) and J-3 (permission to download the nine listed files from PyPI).
**Governing text:** Blueprint Revision 2.2 §7.1 step 0.6; A-7; V1 Freeze 1.4.0 §4.2.

## 1. Pre-check (passed)

- **Repository:** as after step 0.5 (82 untracked files, no `.venv`).
- **Earlier files:** the baseline manifest and the three approved documents verify.
- **Git:** nothing staged.
- **Base interpreter:** `C:\Users\Admin\AppData\Local\Programs\Python\Python312\python.exe`, 3.12.10.

## 2. Repository files written (LF, no control characters)

| File | Bytes | SHA-256 |
|---|---|---|
| `pyproject.toml` | 122 | `d1b089e0557a1c08a6cb260893bf61746c9cb2faaf48fb5c8b6f12a5f90e1db6` |
| `requirements.txt` | 14 | `c0156409aa8b2988054fec7029566c3acd8e521bd53849d0a46157860b910595` |
| `requirements-dev.txt` | 33 | `b2cf40cfde63ffcd654d233d12aebeb06ea2092d1cbd22aa25c34efacfcfd804` |

The content is exactly as in plan §2.

**Hashed install list** (kept outside the repository, per J-1): `05_phase0_records\PHASE0_STEP_0.6_HASHED_INSTALL_LIST.txt` (1,026 bytes, SHA-256 `57b63489d84babd192ab957f264aeea1c09e2d8c37bae97430c220dd697229e4`). It lists the nine packages with the PyPI SHA-256 hashes from the plan.

## 3. Virtual environment and install

1. **Created** with `Python312\python.exe -m venv C:\Users\Admin\Documents\KYRON_UNIFIED\.venv`. The virtual environment reports Python 3.12.10.
2. **Installed** with `.venv\Scripts\python.exe -m pip install --require-hashes --only-binary :all: --disable-pip-version-check --no-input -r <hashed list>`. Result: "Successfully installed PyQt6-6.12.1 PyQt6-Qt6-6.12.1 PyQt6-sip-13.13.1 Pygments-2.21.0 colorama-0.4.6 iniconfig-2.3.1 packaging-26.4 pluggy-1.7.0 pytest-8.4.2".
3. **Download note:**
   - **Served from cache:** pip reported "Using cached" for the packages visible in the last 15 lines of its output (PyQt6-sip, pytest, iniconfig, packaging, pluggy, Pygments, colorama). It took them from its local download cache (`%LOCALAPPDATA%\pip\cache`, populated by earlier KYRON installs) rather than downloading them again.
   - **Not visible:** the lines for PyQt6 and PyQt6-Qt6 were not in the captured output, so whether those two were downloaded or taken from the cache is **not recorded**.
   - **Integrity:** in every case pip verified each file against the approved SHA-256 hashes (`--require-hashes`); nothing outside the approved list was installed.
4. **pip itself:** pip 25.0.1 came from the Python installation (`ensurepip`); it was not upgraded.

## 4. Verification

| Check | Result |
|---|---|
| `pip list` | colorama 0.4.6, iniconfig 2.3.1, packaging 26.4, pip 25.0.1, pluggy 1.7.0, Pygments 2.21.0, PyQt6 6.12.1, PyQt6-Qt6 6.12.1, PyQt6_sip 13.13.1, pytest 8.4.2 — exactly the expected set |
| `pip check` | "No broken requirements found." |
| PyQt6 import (no window, no application) | PyQt 6.12.1; runtime Qt `qVersion()` **6.12.1** |
| `pytest --version` | 8.4.2 (no tests run; self-tests are step 0.9) |

**Correction to the plan:** the plan expected `import PyQt6.QtCore` to "report Qt 6.12.1". The constant `QT_VERSION_STR` reports **6.12.0**, the Qt version PyQt6 was compiled against. The runtime library (`qVersion()`) is 6.12.1. The KYRON reference environment shows the identical pair (compile-time 6.12.0, runtime 6.12.1), so this is expected, not a fault.

## 5. Repository state

- **Top level:** `.git`, `.gitattributes`, `.gitignore`, `.venv`, `assets`, `config`, `desktop`, `docs`, `eren`, `integrations`, `pyproject.toml`, `requirements-dev.txt`, `requirements.txt`, `shared`.
- **Git:**
  - 85 untracked files: the 82 from earlier steps plus the 3 tooling files;
  - `.venv` is ignored and does not appear;
  - nothing staged; no commit; no remote.
- **`__pycache__`:** none outside `.venv`.

## 6. Post-check

Baseline manifest (46) and the three approved documents unchanged. Snapshots S-ERN-1 and S-KYR-1 intact. ErenAI (files and status), the KYRON original (`e6e3ade`), integration (`f875bed`) and `rt001/implementation` (`7485b60`) worktrees, the backup and the bundle — all unchanged.

## 7. Next step

**Step 0.7** (validator foundation, `tools/architecture_validator.py`: required folders, import-boundary rules, forbidden imports, secret-literal scan) requires its own approval. **Not started.**
