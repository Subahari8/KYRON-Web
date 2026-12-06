# KYRON_UNIFIED — Phase 0, Step 0.6: Tooling Plan (for approval)

**Status:** PLAN ONLY. Nothing has been created, installed or downloaded. Executing step 0.6 needs the Project Owner's explicit approval of this plan, decisions J-1 and J-2, and **permission J-3 to download the listed files**.
**Prepared:** 2026-12-06 by Claude. Read-only, except that PyPI's public JSON metadata (names, sizes, hashes; **no package files**) was fetched to prepare the download list.
**Governing text:** Blueprint Revision 2.2 §7.1 step 0.6 — "`pyproject.toml` (pytest config), `requirements.txt` (PyQt6 >=6.7,<7), `requirements-dev.txt` (pytest >=8,<9), Python 3.12.10 virtual environment inside the destination" (depends on A-7). V1 Freeze 1.4.0 §4.2: "Python 3.12.10, PyQt6, pytest; no new dependency without a recorded need".

---

## 1. Facts verified today

| Item | Value |
|---|---|
| Base interpreter | `C:\Users\Admin\AppData\Local\Programs\Python\Python312\python.exe` — **3.12.10** (64-bit). Python 3.14 is also installed and is **not** used |
| Known-working package set | The KYRON environment (`…\KYRON\.venv`, Python 3.12.10), under which the 192 RT-001 tests passed: PyQt6 6.12.1, PyQt6-Qt6 6.12.1, PyQt6_sip 13.13.1, pytest 8.4.2, iniconfig 2.3.1, packaging 26.4, pluggy 1.7.0, Pygments 2.21.0, colorama 0.4.6. All are within the Blueprint's ranges |
| Local pip cache | Does not contain these packages, so installation needs downloads from PyPI |
| KYRON precedent `pyproject.toml` | `[tool.pytest.ini_options]` with `minversion = "8.0"`, `testpaths = ["tests"]`, `pythonpath = ["."]`, `addopts = "-ra -p no:cacheprovider"`, plus KYRON-specific `norecursedirs` |
| `.gitignore` (step 0.3) | Already ignores `.venv/` and `.pytest_cache/` |

## 2. Files to create in the repository (J-2)

`pyproject.toml`:

```
[tool.pytest.ini_options]
minversion = "8.0"
testpaths = ["tests"]
pythonpath = ["."]
addopts = "-ra -p no:cacheprovider"
```

(The KYRON precedent without the KYRON-specific `norecursedirs`.)

`requirements.txt`:

```
PyQt6>=6.7,<7
```

`requirements-dev.txt`:

```
-r requirements.txt
pytest>=8,<9
```

The ranges are exactly the Blueprint's. `-r requirements.txt` makes one development install bring both.

## 3. Decisions and permission required

| ID | Item | Recommendation |
|---|---|---|
| **J-1** | Which versions to install | **The known-working set of §1, exact versions, installed with `--require-hashes`** against the PyPI SHA-256 hashes below, binary wheels only. The hashed install list is kept **outside** the repository, in the step 0.6 record. The repository files stay exactly as the Blueprint ranges (J-2). Alternative: the latest versions within the ranges (not yet tested with RT-001) |
| **J-2** | Repository files | As in §2 |
| **J-3** | **Download permission** | See §4 |

## 4. Download request (J-3)

- **Source:** the Python Package Index, files served from `files.pythonhosted.org` (pypi.org).
- **Saved to:** the new virtual environment only, as installed packages in `KYRON_UNIFIED\.venv`, which `.gitignore` excludes. pip may also keep its normal download cache under `%LOCALAPPDATA%\pip\cache`.

| File | Bytes | SHA-256 (from PyPI) |
|---|---|---|
| `pyqt6-6.12.1-cp310-abi3-win_amd64.whl` | 7,092,507 | `91c3a6a520f3e35e022bb7e05a6bf7d47d5b25eb0f0d6ca9c734c18d12d470ff` |
| `pyqt6_qt6-6.12.1-py3-none-win_amd64.whl` | 77,883,468 | `1ab5f90b863cbc074f8f097a9ddf8bfff7efa6a3048e4bb59bb94fc904a5ac91` |
| `pyqt6_sip-13.13.1-cp312-cp312-win_amd64.whl` | 53,756 | `5413111b1d3bf4e6672b97bfb2cc47eaa781d8e215d96ea2c62733e1373dfe4f` |
| `pytest-8.4.2-py3-none-any.whl` | 365,750 | `872f880de3fc3a5bdc88a11b39c9710c3497a547cfa9320bc3c5e62fbf272e79` |
| `iniconfig-2.3.1-py3-none-any.whl` | 7,552 | `9121e2c1fdb355232495be3194c8dfe87ccc2d5dee45947b78e68f499790d7a7` |
| `packaging-26.4-py3-none-any.whl` | 140,049 | `81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2` |
| `pluggy-1.7.0-py3-none-any.whl` | 27,082 | `7dd7b0d8832ba3cb632c306926ded123429211b83641b35dc5c41ad2d34f9bec` |
| `pygments-2.21.0-py3-none-any.whl` | 1,250,147 | `2363c69b61c4a97c838da3b130dcd6468f4848992b21a82f2a63ec34377137d9` |
| `colorama-0.4.6-py2.py3-none-any.whl` | 25,335 | `4f1d9991f5acc0ca119f9d443620b77f9d6b33703e51011c16baf57afb285fc6` |
| **Total** | **86,845,646** (about 83 MB) | |

pip itself comes from the Python installation (`ensurepip`, pip 25.0.1); it is not downloaded and not upgraded.

## 5. Procedure (after approval)

1. **Pre-check:**
   - the repository contents are as after step 0.5 (82 untracked files, no `.venv`);
   - the baseline manifest and approved files verify;
   - nothing is staged.
2. **Write** `pyproject.toml`, `requirements.txt`, `requirements-dev.txt` (§2): LF line endings, only if absent; hashes recorded.
3. **Create the virtual environment:** `C:\Users\Admin\AppData\Local\Programs\Python\Python312\python.exe -m venv C:\Users\Admin\Documents\KYRON_UNIFIED\.venv`; confirm 3.12.10.
4. **Install:** `.venv\Scripts\python.exe -m pip install --require-hashes --only-binary :all: --disable-pip-version-check -r <hashed list>`, with exactly the nine files of §4. Any hash mismatch aborts the install.
5. **Verify:**
   - `pip list` equals the expected set; `pip check` reports no problems;
   - the Python version is 3.12.10;
   - `import PyQt6.QtCore` reports Qt 6.12.1 (import only; no window, no application);
   - `pytest --version` is 8.4.2.

   **No tests are run** (self-tests are step 0.9).
6. **Check the repository:**
   - `git status` shows only the 3 new files added to the untracked list (`.venv` ignored);
   - nothing staged; no commit; no remote.
7. **Post-check:** originals, backup, bundle and snapshots unchanged.
8. **Write the step 0.6 record** (including the hashed install list and the installed package list) and stop.

## 6. Approval requested

Approve step 0.6 with J-1 and J-2 as recommended, and **grant J-3, permission to download the nine files of §4 (86,845,646 bytes) from PyPI** — or state other choices.
