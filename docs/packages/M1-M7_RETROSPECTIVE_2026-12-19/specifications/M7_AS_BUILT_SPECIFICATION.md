# M7 Godot Integration — As-built Specification

> **RETROSPECTIVE — FOR REVIEW UNDER A-4 §4.5A. NOT APPROVED.** Written on 2026-12-19, after the implementation. It describes what was built and adds no requirement. Requirement labels are references inside this document, not package IDs.

| Field | Value |
|---|---|
| Package identity | **`GD-001`**, assigned with G1 on 2026-12-11, under the experimental bypass |
| As-built commit | `0f6bfcc2972461017e03e83eefd04b7b2329f22b` |
| Version | 1.0, as-built, 2026-12-19 |
| Prepared by | Claude (A-6), from the committed source and tests |
| Earlier draft | `GD-001_SPECIFICATION_DRAFT.md` v0.1.0, SHA-256 `bba3021a195085d498e96ee078d10522d53c60cb797a3d1dff297d63e967f8e5`, never approved. This document is that text with the test results and two limitations added. The draft is not edited |
| Gates | G1 granted 2026-12-11. G2 not granted |


## 1. Scope

| In scope (A-4 R6 §3 row 10; Q-A4-3) | Out of scope |
|---|---|
| OPEN: open the one configured project in the Godot editor | Project creation, scenes, nodes, the editor plugin, the bridge (V2; R-07) |
| RUN: run the configured project's game | Closing, stopping or killing Godot (ADR-011 D10) |
| Paths from the per-user configuration `%LOCALAPPDATA%\KYRON\godot.json` | Choosing among several projects; a settings screen |
| Godot 4.x (tested with 4.7) | Godot 3.x; detecting an already running Godot |

## 2. Requirements and traceability

| ID | Requirement | Implementation | Tests |
|---|---|---|---|
| FR-GD-01 | "open godot", "open/launch/start my godot project" → a mission with `GODOT OPEN` | `eren/brain/knowledge/brain_commands.json` (OPEN), `eren/planning/plan.py` (unchanged) | `test_godot_phrases_plan_open_or_run` |
| FR-GD-02 | "run godot", "run my godot project", "play my game in godot" → `GODOT RUN` (M7-D2) | `brain_commands.json` (RUN: *run*, *play*); `eren/brain/validation.py` (RUN needs a target) | same; `test_run_without_a_target_is_incomplete_not_a_mission`; `test_brain_commands_is_the_source_with_only_the_m7_run_action` |
| FR-GD-03 | OPEN starts `<executable> --editor --path <project>`; RUN starts `<executable> --path <project>` (source swap corrected) | `integrations/godot/launcher.py` (`GodotSettings.arguments`) | `test_open_starts_the_editor…`, `test_run_starts_the_game…`, end-to-end tests |
| FR-GD-04 | Settings read from `godot.json` at every launch and validated (program file exists; the folder holds `project.godot`); missing or invalid → nothing started | `load_settings` | configuration tests (8) |
| FR-GD-05 | Outcomes (M7-D4): REFUSED (not configured, invalid, not startable); COMPLETED (running after about 2 s, or ended with exit code 0); FAILED/NO (ended with an error code within the check) | `GodotLauncher._watch`; `eren/engines/godot.py` `result_for` | `test_launch_evidence_maps_to_outcomes` (7 cases); check tests (5) |
| FR-GD-06 | CLOSE and any other action are refused before any launch | `CAPABILITIES = {"OPEN", "RUN"}`; registry (r9 §4.4) | `test_close_is_refused…`, `test_end_to_end_close_godot_is_refused` |
| FR-GD-07 | The executor is registered in the composition function | `eren/core/facade.py` | `test_composition_registers_godot_with_open_and_run` |
| NFR-GD-01 | Architecture: executor in `eren/engines`, launcher in `integrations/godot` (standard library only); EREN never starts processes itself | ADR-011 D11 | boundary tests; `test_executor_never_starts_processes_itself`; `test_launcher_imports_only_the_standard_library`; validator |
| NFR-GD-02 | Argument list, no shell, detached, no console streams; never kill or terminate | `spawn_detached` | `test_spawn_detached…`, `test_launcher_never_uses_a_shell_kill_or_terminate` |
| NFR-GD-03 | Logs carry mode, result and exit code only; no paths or user text (D16) | named logger | `test_logs_never_contain_paths` |
| NFR-GD-04 | No new dependency; no runtime data in the repository (D9) | — | dependency files unchanged |

## 3. Acceptance

- **Automated:** the full suite, validator, provenance and a clean export: 1,011 passed, 0 findings.
- **Live:** the Project Owner's test on Godot 4.7: 7 of 7 passed on 2026-12-11 (`M7_MANUAL_TEST_RESULTS.md`).

## 4. Risks and limitations

- **One configured project only.** Editing `godot.json` switches the project.
- **About 2 s per launch** for the check. A program that crashes later than that is reported COMPLETED; the check is evidence of a start, not of a later state.
- **A second request opens a second Godot window** (no detection; M7-D4 (c) was not chosen).
- **Godot 3.x is untested.**
- **Not carried over** from the source file: running generated Blender scripts and creating workspace folders (rows R-25 and R-26 were proposed and never adopted).
- **"play" and "run" now mean RUN for every target.** For example, "run blender" is refused as "BLENDER cannot RUN yet" instead of "cannot OPEN yet".

## 5. Rollback

Remove `integrations/godot/launcher.py`, `eren/engines/godot.py` and their tests; restore the five modified source and test files and the provenance entries from the last commit. No data migration is needed; `godot.json` is a per-user file the user may delete.
