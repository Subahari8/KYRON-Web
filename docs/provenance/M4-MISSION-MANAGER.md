# Provenance Record — M4 Mission Manager & Execution Queue (no package ID assigned)

Module group record (V1 Freeze 1.4.0 rule 11). Every source file below has an entry in `docs/provenance/provenance_manifest.json`, which `tools/provenance_check.py` verifies.

| Field | Value |
|---|---|
| Package | Module 4 "Mission Manager & Execution Queue" (Blueprint working plan, M4). **No package ID, specification, G1 or G2 exists.** |
| Authorization | The Project Owner approved the M4 impact map with decisions D-1 to D-6 as an experimental implementation only (2026-12-10). D-1: the ADR-002 gate (request routing) is bypassed for M4 only; the UCP router addendum remains PROPOSED. D-2: the ADR-005 review is bypassed for M4 only; the executor contract is provisional and must be reviewed before real execution capability is introduced. D-3: minimal frozen Plan → Steps → Actions, one action per understood command. D-4: Option A — a host-application command creates a mission that fails because no executor exists. D-5: constructor defaults, including a 5-second shutdown wait; no protected configuration changed. D-6: compact Missions panel on Home. These decisions are not formal governance approval, ADR approval, G2 closure, or authorization for real software execution. |
| Repository identities | `KYRON` (commit `7485b607a0c315fc56c07dc70f9ff0b402d45af0`) and `ErenAI` (commit `3509a41dfe7874fb3d045192ed797df45c000f57`), read through `docs/provenance/sources.json` with read-only `git cat-file` |
| Destination baseline | `KYRON_UNIFIED` `main` at `5b1221b` plus the uncommitted M1–M3 working tree |
| Implementing agent | Claude (A-6) |

## Sources and destinations

Source SHA-256 = SHA-256 of the blob at the commit named above, computed at implementation.

| Repository | Source path | Source SHA-256 | Destination | Action |
|---|---|---|---|---|
| KYRON | `services/application/models/mission_status.py` | `23b93ce6b8f799c811dc534347dbd0ac25835cbf3f4ea787eb3ba454231b95a1` | `eren/execution/models.py` | Combine |
| KYRON | `services/application/models/mission.py` | `9dd028cfd39d443513e2b4d3b50f931dbdee3135130041cf93da7fbc46e38933` | `eren/execution/models.py` | Combine |
| KYRON | `services/application/mission_service.py` | `2b718653dc491bd150ba643b501d5c2488ecb6436f50a0e1ab259a0b33409342` | `eren/execution/mission_manager.py` | Combine |
| KYRON | `services/execution/mission_executor.py` | `ede7af5f54b5550b40d88e5cb770e8b5033d3ff005557b5ed8df1178efe94a1b` | `eren/execution/mission_manager.py` | Combine |
| KYRON | `services/execution/executor_registry.py` | `91829f9cec36aa29747becd311662a8e2d0f135eca0c4637ef0773533161be76` | `eren/execution/registry.py` | Combine |
| KYRON | `services/execution/base_executor.py` | `323961e9ba182a3b14e81c101799085bd342e46d3852c0bee98c13488758149c` | `eren/execution/registry.py` | Combine |
| KYRON | `services/execution/execution_result.py` | `0bcef1d6321f492c14330d4a5fab2f0eb2f278e2ad927b32abf845fe636e73ce` | `eren/execution/registry.py` | Combine |
| KYRON | `services/execution/execution_context.py` | `f651ba4cd09d1839f5cbf146b437153c238cbe22757e852be3f8be4ff06086a5` | — | Exclude |
| KYRON | `ui/widgets/mission_panel.py` | `29367445599df6fa35eb28fccf73c7e919cd7aec412c52505d42696ab0e31411` | `desktop/mission_manager/mission_view.py` | Rewrite |
| KYRON | `tests/test_mission_service.py` | `5df8ede56424b11490cc67fe5849eb0fc6ca4ed549debf459ff0720386a1e90e` | `tests/eren/execution/test_mission_manager.py` | Combine |
| KYRON | `tests/test_mission_executor.py` | `e48417804e365d63cd718f8350eed104ea2a0008cbf76fe3ac4cc09402f8a4a4` | `tests/eren/execution/test_mission_manager.py` | Combine |
| KYRON | `tests/test_executor_registry.py` | `ebc9f056f922d7871615294f90ac5a5d7f2e16d2292ba73a186e1e007ab720a6` | `tests/eren/execution/test_models_registry_history.py` | Combine |
| KYRON | `tests/test_mission_model.py` | `1a4848f4441417a0597360e14b54a8771a1bbb1cd77d91b18a429ab190e8edb7` | `tests/eren/execution/test_models_registry_history.py` | Combine |
| KYRON | `tests/test_execution_models.py` | `f8f6d33a688de806fc3c5a7aae1dda6b44235a2cfaea7585da4e6a563ed52374` | `tests/eren/execution/test_models_registry_history.py` | Combine |
| ErenAI | `Managers/task_manager.py` | `5101def9eb04f94b2fa2f631395139c2694ae80b30bee4e1f643c9b07c4fb5bb` | — | Exclude |
| ErenAI | `Managers/task_executor.py` | `907a4099a963f30bd9368f6ba739be0f96499e489ecf23bcc71792509d531f9d` | — | Exclude |
| ErenAI | `Managers/project_executor.py` | `50389d16b6ad0aa9df19a349e59422de9d4f01b4a941be28b22e1faa522908d2` | — | Exclude |
| ErenAI | `Planning/planner.py` | `9dc657815c94b5e3c5a85231efbdc3396eae597392c3a63a8fd8275441e984e0` | — | Exclude |
| ErenAI | `Planning/planning_engine.py` | `6c13d14787fc7a82141cf3cfb3e808241cf64d18b8c82a2cfff5117a714fb7de` | — | Exclude |
| ErenAI | `Planning/task_decomposer.py` | `68a6bb00c85842fb32fceb8978032d2a391030f4cd6ace633a3ee4ec6ee05724` | — | Exclude |
| ErenAI | `Planning/goal_manager.py` | `835bbb261c188679fbde8ff7b23b6cf99246c3daf57574c16b840453ab680b50` | — | Exclude |
| ErenAI | `Planning/project_memory.py` | `f2ba339edbfd03556a37ec0e52bb1321312a3c92888d055cc12d7afe416960e0` | — | Exclude |

**New files (no source entry):** `eren/planning/plan.py` (minimal frozen plan, decision D-3; the ErenAI planning model is excluded, see below), `eren/execution/history.py` (the mission file; neither source persisted missions), `tests/conftest.py` (suite-wide temporary `LOCALAPPDATA`), `tests/eren/execution/support.py`, `tests/eren/planning/test_plan.py`, `tests/eren/core/test_facade_missions.py`, `tests/desktop/mission_manager/test_mission_view.py`, `tests/desktop/ui/test_mission_integration.py`, `tests/desktop/system/test_mission_composition.py`, `tests/desktop/test_mission_boundaries.py`, empty test package markers, and this record.

**Modified files:** `eren/core/contracts.py` (re-exports the mission values through `eren.core`; `ErenResult.mission_id`), `eren/core/facade.py` (classification, mission API, start/stop order), `desktop/ui/eren_bridge.py` (mission signal and commands), `desktop/ui/main_window.py` (Missions panel wiring), `desktop/ui/stylesheet.py` (action-button rule), `desktop/workspaces/home.py` (optional panel slot); the guard tests `tests/desktop/test_boot_foundation_boundaries.py`, `tests/desktop/test_desktop_ui_core_boundaries.py`, `tests/eren/test_eren_boundaries.py`, `tests/desktop/ui/test_main_window.py`; the M3 test `tests/eren/core/test_facade.py::test_default_facade_understands_a_real_command`; `tests/tools/test_provenance_check.py` line 175: `81` → `103` (DV-1 §4 item 4).

## Explanation

- **Mission model (combine).** Retained: the seven lifecycle states and their names; timestamps. Changed: a mission is an immutable snapshot carrying action records; `metadata` and `description` are not carried. Added: action records, `failure`, `interrupted`, `MissionsView`.
- **Mission Manager (combine).** Retained from `mission_service.py`: one active mission at a time, a FIFO queue, cancel of queued missions, terminal missions moved to history. Retained from `mission_executor.py`: dispatch through the registry, a cancellation request. Changed: the whole mission is no longer handed to one executor; its actions run one by one on one standard-library mission worker; cancel and pause are cooperative and checked between actions (the source cancel flag was never checked); the D10 shutdown and crash rules are added; state is persisted. Not carried: `execute_async`, `clear_history`, `complete_mission` as a caller API, `metadata`, the injectable working directory.
- **Registry (combine).** Retained: one executor per name; duplicate rejection; lookup. Changed: routing by engine name instead of `supports(mission)` scanning; `register` renamed `add`; `ActionResult` (success, message) replaces `ExecutionResult`'s timing fields. **Provisional contract** (decisions D-1, D-2). The production registry is empty.
- **`execution_context.py` (exclude).** Working directory, environment and variables have no consumer without real executors.
- **Missions panel (rewrite).** Retained: a mission panel showing the current mission. Not carried: the static mock cards ("Waiting...", "0%", "System Status"), the fixed hard-coded colours. The rewrite shows real snapshots and has Pause, Resume and Cancel; it holds no mission state.
- **KYRON tests (combine).** Their intent (lifecycle transitions, one active mission, queue, cancel, registry lookup and duplicates, model defaults) is carried as new tests against the new API; no source test body is reused verbatim.
- **ErenAI planning and task queue (exclude).** ADR-011 D10 states that `Managers/task_manager.py`, `task_executor.py`, `project_executor.py` and the planning prototype are absorbed, not reconstructed. `Planning/task_decomposer.py` only decomposes the hard-coded goal "Build Small Room"; decision D-3 excludes decomposition and autonomous planning.
- **Behaviour not carried over:** none removed from V1. Retry, scheduling, parallel missions and resume after restart are excluded by V1 Freeze area 4.

## Tests

Recorded in the M4 implementation report (executed runs only).
