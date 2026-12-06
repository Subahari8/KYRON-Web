# KYRON_UNIFIED — Phase 0, Step 0.5: Skeleton Plan (for approval)

**Status:** PLAN ONLY. Nothing has been created. Executing step 0.5 needs the Project Owner's explicit approval of this plan and of decisions H-1 and H-2.
**Prepared:** 2026-12-06 by Claude, read-only.
**Governing text:**
- Blueprint Revision 2.2 §7.1 step 0.5: "Skeleton: the §2.1 folders with empty package markers only; `main.py` absent until Phase 1" (depends on A-1, A-7).
- ADR-011 Revision 2.4 D3 (in effect).
- A-7 (Decision Log 1.5.0, ED-016): "lowercase package names; ADR-011 D3 layout including `eren/ai`, `eren/conversation`, `eren/vision`, `eren/files`, `shared/storage`".

---

## 1. Source check

| Folder | ADR-011 D3 | Blueprint §2.1 | A-7 | In the skeleton |
|---|---|---|---|---|
| `desktop/` + `system`, `ui`, `workspaces`, `mission_manager` | yes | yes | yes | yes |
| `eren/` + `core`, `brain`, `ai`, `conversation`, `memory`, `voice`, `vision`, `planning`, `execution`, `engines` | yes | yes | yes | yes |
| `eren/files` | **no** (named in D12; Q-5) | **no** | **yes** | **yes**, per A-7 |
| `integrations/` + `blender`, `obs`, `godot`, `video_editing` | yes | yes | yes | yes |
| `shared/` + `configuration`, `contracts`, `storage` | yes | yes | yes | yes |
| `assets/`, `config/` | yes | yes | yes | yes (H-2) |
| `tests/`, `tools/` | yes | yes | yes | created when they get content: steps 0.7 and 0.9 (H-2) |
| `docs/` | yes | yes | yes | exists already (step 0.4) |

**Note:** `eren/files` is approved by A-7 but missing from the D3 drawing and the Blueprint tree. The skeleton follows A-7, the later and more specific decision. The two drawings are not edited.

## 2. What is created (H-1)

**26 empty package markers** (`__init__.py`, 0 bytes):

```
desktop/__init__.py
desktop/system/__init__.py
desktop/ui/__init__.py
desktop/workspaces/__init__.py
desktop/mission_manager/__init__.py
eren/__init__.py
eren/core/__init__.py
eren/brain/__init__.py
eren/ai/__init__.py
eren/conversation/__init__.py
eren/memory/__init__.py
eren/voice/__init__.py
eren/vision/__init__.py
eren/files/__init__.py
eren/planning/__init__.py
eren/execution/__init__.py
eren/engines/__init__.py
integrations/__init__.py
integrations/blender/__init__.py
integrations/obs/__init__.py
integrations/godot/__init__.py
integrations/video_editing/__init__.py
shared/__init__.py
shared/configuration/__init__.py
shared/contracts/__init__.py
shared/storage/__init__.py
```

**Not created in step 0.5:**
- **`main.py`:** Phase 1.
- **Lower-level folders and files named in Blueprint §2.1:** for example `desktop/system/runtime/`, `application_context.py`, `eren/brain/knowledge/` and `integrations/blender/addon/`. They are created by the packages that fill them, under their own G1/G2.
- **`pyproject.toml` and the requirements files:** step 0.6.

## 3. Decisions required

| ID | Decision | Recommendation |
|---|---|---|
| **H-1** | Package folders and markers | The 26 folders above, each with an empty (0-byte) `__init__.py`. Lowercase names, per A-7 |
| **H-2** | Non-package folders | `assets/` and `config/` get an empty `.gitkeep`, so they exist in the first commit (the step 0.7 validator checks required folders). `tests/` and `tools/` are **not** created now; they are created in steps 0.7 and 0.9 with their first real files. That avoids placeholder files that would later need deleting |

## 4. Procedure (after approval)

1. **Pre-check:**
   - the repository contains only `.git`, `.gitignore`, `.gitattributes` and `docs/`;
   - the step 0.4 baseline manifest verifies;
   - the three approved files match their hashes;
   - nothing is staged and there are no commits.
2. **Create** the 26 package folders with empty `__init__.py`, and `assets/.gitkeep` and `config/.gitkeep`. Each file is written only if absent.
3. **Verify:**
   - all 28 new files are 0 bytes;
   - no other file changed (baseline manifest and approved files re-verified);
   - `git status` shows only untracked additions; nothing staged; no commit; no remote.
4. **Post-check:** originals, backup, bundle and snapshots unchanged.
5. **Write the step 0.5 record** and stop.

## 5. Approval requested

Approve step 0.5 with H-1 and H-2 as recommended, or state other choices.
