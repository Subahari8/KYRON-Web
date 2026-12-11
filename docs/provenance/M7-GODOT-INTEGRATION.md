# Provenance Record — M7 Godot Integration: open and run the configured project (package GD-001)

| Field | Value |
|---|---|
| Package | Module 7 (working module plan), V1 area 10 "Godot Integration" (A-4 R6 §3 row 10). Package ID **GD-001** assigned and **G1** granted by the Project Owner (M7-D1 (b), 2026-12-11). **No approved specification and no G2 exist**; the specification is prepared for a later Architecture Authority review |
| Scope | Owner decision Q-A4-3 (Option A): open and run one configured Godot project; executable and project paths from configuration. Godot 4.x, tested on 4.7. Deferred to V2: project creation, scene and node automation, the editor plugin, the bridge (Functionality Register R-07) |
| Authorization | The Project Owner accepted the M7 Owner Decision Package with "Accept all" (2026-12-11), recorded word for word in `KYRON_Review\M7_Godot_Integration_2026-12-11\PO_M7_DECISION_2026-12-11.md`: <ul><li>M7-D1 (b): experimental bypass on `experimental/m1-m6`, uncommitted until authorized, not production routing; GD-001 and G1;</li><li>M7-D2 (a): the Brain's RUN action (*run*, *play*);</li><li>M7-D2b (a): "open godot" opens the configured project in the editor;</li><li>M7-D3 (a+): paths in `%LOCALAPPDATA%\KYRON\godot.json`;</li><li>M7-D4 (a): launch outcomes from a short check of the process;</li><li>M7-D5 (a): register rows R-25 and R-26.</li></ul> It is not a G2 record |
| Architecture | ADR-011 D11 and AA-05: EREN facade → Mission Manager → executor registry → `eren/engines/godot.py` (executor: OPEN, RUN) → `integrations/godot/launcher.py` (adapter: starts the process) → Godot. The adapter imports the standard library only; the executor imports only the launcher from `integrations`. Godot is never closed or killed (ADR-011 D10). The adapter exception to ADR-001 Q-2 is accepted in principle by the Architecture Authority (ADR-001 addendum r3, AA-3), pending the Project Owner's approval and recording |
| Repository identity | `ErenAI` snapshot **S-ERN-1** (`KYRON_UNIFIED_SOURCES\ErenAI_2026-12-05`). Files read directly; no Git command run in the snapshot |
| Destination baseline | `KYRON_UNIFIED` `experimental/m1-m6` at `b1d0ecb` |
| Implementing agent | Claude (A-6) |

## Sources and destinations

| Source path (S-ERN-1) | Source SHA-256 | Destination | Action |
|---|---|---|---|
| `Engines/development_engine.py` | `966f7e46702d76d897b6d06f0d91f474864831bf49ed1fd950d496a93f249667` | `integrations/godot/launcher.py`, `eren/engines/godot.py` | Rewrite (only `open_game_project` and `run_game_project`) |

Source SHA-256 is the snapshot file's SHA-256, equal to the S-ERN-1 manifest value.

## What changed in the rework

- **Open and run were swapped in the source.** `open_game_project` ran `godot --path <project>`, which runs the game in Godot 4; `run_game_project` added `--editor`, which opens the editor. Now open = `--editor --path <project>` and run = `--path <project>`.
- **Paths:** the hard-coded `GODOT_PATH` and `GAME_PROJECT_PATH` (ErenAI `Core/config.py`) became the per-user file `%LOCALAPPDATA%\KYRON\godot.json` (`executable`, `project`), read at every launch and validated: the program file exists, and the project folder holds `project.godot` (ADR-011 D9).
- **Launch:** an argument list (never a shell), a detached process with no console streams. Instead of "fire and forget" with printed errors and spoken apologies, a short check (about 2 s) of the process gives evidence-based outcomes: not configured, invalid or not startable → `REFUSED`; still running or ended normally → `COMPLETED`; ended with an error code → `FAILED`, `partial=NO` (M7-D4).
- **Logging:** named loggers only, with mode, result and exit code; no paths or user text (D16).
- **Not carried forward** from the same file (Functionality Register, proposed rows R-25 and R-26, not effective until approved):
  - `save_blender_script` and `run_blender_script`: arbitrary Blender script generation and execution;
  - `setup_eren_workspace`: creating `C:\Eren\…` and Google Drive folders.

## Related changes in M7

- `eren/brain/knowledge/brain_commands.json`: **rewrite** (was reuse in M3). *run* moved from OPEN to a new RUN action, with *play* added (M7-D2); the manifest entry's action was changed accordingly. `eren/brain/validation.py`: RUN requires a target, like OPEN.
- `eren/core/facade.py`: the Godot executor is registered in the composition function (r9 R-10).
- **Boundary tests:** the M1, M2, M3 and EREN boundary tests now allow `integrations/godot` and the launcher, as M6 did for Blender. The Brain test pins the M7 knowledge hash and checks that only the RUN change was made.
