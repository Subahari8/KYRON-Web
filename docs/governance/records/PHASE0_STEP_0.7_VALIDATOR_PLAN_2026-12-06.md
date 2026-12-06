# KYRON_UNIFIED — Phase 0, Step 0.7: Architecture Validator Plan (for approval)

**Status:** PLAN ONLY. No code has been written. Executing step 0.7 needs the Project Owner's explicit approval of this plan and of decisions K-1 to K-4.
**Prepared:** 2026-12-06 by Claude, read-only.

**Governing text:**
- Blueprint Revision 2.2 §7.1 step 0.7 — "Validator foundation (`tools/architecture_validator.py`): required folders, import-boundary rules (§2.2), forbidden imports (`bpy` outside `integrations/blender/addon/`), secret-literal scan" (depends on A-1).
- Blueprint §2.2 and ADR-011 Revision 2.4 D4 (layer boundaries "enforced by the architecture validator"); ADR-011 Risks ("secret scan in the validator").
- V1 Freeze 1.4.0 (A-4 R6) §4.4 ("ADR-011 layer boundaries, enforced by the architecture validator") and §4.5 (G2 readiness: "the `KYRON_UNIFIED` architecture validator passes on the package's recorded baseline commit").

**Precedent:** KYRON's validator (`tools/architecture_validator.py`, 139 lines on `7485b60`) checks folders, `bpy` imports and tests, and computes a score. The Blueprint calls for it to be **rewritten** (§2.1, "architecture validator (rewritten)"). The new validator takes no code from it and drops the score.

---

## 1. Rules the validator enforces (from the sources)

| ID | Rule | Source |
|---|---|---|
| V-1 | **Required folders exist:** `desktop/` (`system`, `ui`, `workspaces`, `mission_manager`); `eren/` (`core`, `brain`, `ai`, `conversation`, `memory`, `voice`, `vision`, `files`, `planning`, `execution`, `engines`); `integrations/` (`blender`, `obs`, `godot`, `video_editing`); `shared/` (`configuration`, `contracts`, `storage`); `assets/`, `config/`, `tests/`, `tools/`, `docs/`. Each Python package folder has an `__init__.py` | ADR-011 D3; A-7; step 0.5 |
| V-2 | **`desktop`** may import `eren` only through the facade (K-1), and may import `shared`. It may not import `integrations` | D4; §2.2 |
| V-3 | **`eren`** may import `integrations` and `shared`. It may **not** import `desktop`, and may not import Qt (`PyQt6`, `PyQt5`, `PySide6`, `PySide2`) | D4 ("never `desktop` or Qt") |
| V-4 | **`integrations`** may import `shared` only among KYRON layers: no `desktop`, no `eren` | D4; D11 ("integrations never import `eren`") |
| V-5 | **`shared`** may import only the standard library and `shared` itself (K-2) | D4; §2.2 |
| V-6 | **`bpy`** (and `bmesh`, `mathutils`, which exist only inside Blender) may be imported only under `integrations/blender/addon/` | Step 0.7; D11 |
| V-7 | **Secret literals:** no credential-like literal in the repository (K-3) | Step 0.7; ADR-011 Risks; D6 (secrets only from the environment) |

**Not checked in this foundation** (stated so nobody relies on it):
- dynamic imports (`importlib`, `__import__`);
- the finer rules "integrations through transports" and "an engine imports only its matching adapter" (D11);
- the D15 threading rules and the D16 logging rules;
- `main.py` (absent until Phase 1);
- `tests/` and `tools/`, which are exempt from V-2 to V-6 but **not** from V-7.

Each can be added later through a package specification.

## 2. Behaviour

- **Command:** `python tools/architecture_validator.py [--root PATH]`. Default root: the repository containing the script. Standard library only; Python 3.12.
- **Import analysis:** parses each `.py` file with `ast`, never imports or executes it. Relative imports are resolved against the file's package path. Folders that are skipped: `.git`, `.venv`, `__pycache__`.
- **Output:** one line per finding, sorted — `<rule-id> <path>:<line> <message>` — then a summary line. Exit codes: **0** no findings; **1** findings; **2** usage or internal error.
- **Determinism:** no network, no file writes; the same tree gives the same output.

## 3. Files to create

| File | Content |
|---|---|
| `tools/__init__.py` | Empty (0 bytes), so that the step 0.9 self-tests can import `tools.architecture_validator` |
| `tools/architecture_validator.py` | The validator (§1–§2). LF line endings; no control characters |

No other file changes.

## 4. Decisions required

| ID | Decision | Recommendation |
|---|---|---|
| **K-1** | What counts as "through one facade" for `desktop` → `eren` | Until the facade module is fixed in the first `ER` package specification, `desktop` may import only from **`eren.core`** (the package and its modules; the Blueprint §2.1 tree places the facade there). The rule is narrowed to the exact facade module when that specification is approved |
| **K-2** | `shared` and third-party libraries | **Standard library only**, using Python's own list `sys.stdlib_module_names`. Blueprint §2.2 mentions "(and PyYAML if kept)", but PyYAML is not a dependency (step 0.6), so it is **not** allowed now. Adding it later needs a recorded need (V1 Freeze 1.4.0 §4.2) |
| **K-3** | Secret-literal scan | Two checks over every text file in the repository (`.py`, `.json`, `.toml`, `.ini`, `.cfg`, `.yaml`, `.yml`, `.env`, `.txt`, `.md`; excluding `.git`, `.venv`): (a) in `.py` files, a **non-empty string literal** assigned or passed to a name, attribute, dictionary key or keyword argument whose name contains `password`, `passwd`, `secret`, `token`, `api_key`/`apikey`, `access_key`, `private_key` or `credential`; (b) in all scanned files, **known credential formats**: private-key header blocks, `AKIA…` access-key IDs, `ghp_…`/`github_pat_…` tokens, `sk-…` API keys. A finding may be accepted only by an inline marker `validator: allow-secret-literal — <reason>`. Every use of the marker is listed in the output, so it cannot pass unnoticed |
| **K-4** | Run in step 0.7 | Run the validator once on the current tree, without writing bytecode. **Expected result: exit 1 with exactly one finding**, V-1 "required folder missing: `tests/`", because `tests/` is created in step 0.9 (step 0.5 plan, H-2). A pass on the full skeleton is the step 0.9 exit check |

## 5. Procedure (after approval)

1. **Pre-check:**
   - the repository is as after step 0.6 (85 untracked files);
   - the baseline manifest and approved files verify;
   - nothing is staged; `tools/` is absent.
2. **Write** `tools/__init__.py` and `tools/architecture_validator.py`; record their hashes; scan for control characters.
3. **Run** `.venv\Scripts\python.exe -B tools\architecture_validator.py` (K-4) and record the full output and exit code. Any finding other than the expected `tests/` one is reported to the Project Owner and **not fixed silently**.
4. **Verify:**
   - no `__pycache__` was created;
   - `git status` shows only the two new untracked files added;
   - nothing staged; no commit; no remote.
5. **Post-check:** originals, backup, bundle and snapshots unchanged.
6. **Write the step 0.7 record** and stop.

## 6. Approval requested

Approve step 0.7 with K-1 to K-4 as recommended, or state other choices.
