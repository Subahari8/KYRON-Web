# M4 Mission Manager — As-built Specification

> **RETROSPECTIVE — FOR REVIEW UNDER A-4 §4.5A. NOT APPROVED.** Written on 2026-12-19, after the implementation. It describes what was built and adds no requirement. Requirement labels are references inside this document, not package IDs.

| Field | Value |
|---|---|
| Package identity | Not assigned |
| As-built commit | `4fdf0a7253d51a46b7c2efa1f38d0f7d53c87177` |
| Version | 1.0, as-built, 2026-12-19 |
| Prepared by | Claude (A-6), from the committed source and tests |


## 1. Purpose and scope
One Mission Manager that queues and runs actions in order, records the result and stops safely. Area 4 and the registry of area 8 (ADR-011 D10, D15).

## 2. Requirements as built
| Ref | Behaviour as built | Implementation | Test evidence in the commit |
|---|---|---|---|
| M4-01 | An understood command for Blender, Godot or OBS becomes a mission with one step and one action. Everything else stays a direct request | `eren/planning/plan.py`, `eren/core/facade.py` | `test_only_host_application_commands_are_missions`, `test_other_requests_stay_direct_requests` |
| M4-02 | One active mission at a time, first in, first out, on one worker thread | `eren/execution/mission_manager.py` | `test_one_active_mission_and_fifo_queue`, `test_missions_run_on_the_mission_worker_never_the_caller` |
| M4-03 | Pause, resume and cancel take effect only between actions | `eren/execution/mission_manager.py` | `test_d10_1_cancel_between_actions_skips_the_rest`, `test_d10_2_cancel_while_an_action_runs_lets_it_finish`, `test_d10_3_pause_and_resume_take_effect_between_actions` |
| M4-04 | Shutdown starts no new action and waits at most 5 seconds. A blocked action is recorded as interrupted, never as completed | `eren/execution/mission_manager.py` | `test_d10_4_shutdown_cancels_starts_no_new_action_and_lets_the_current_return`, `test_d10_5_blocked_action_is_recorded_interrupted_and_shutdown_completes`, `test_d10_6_no_shutdown_path_records_an_interrupted_mission_as_completed` |
| M4-05 | No host application is ever ended | `eren/execution/mission_manager.py` | `test_d10_7_no_process_termination_calls_exist_in_eren_execution` |
| M4-06 | A mission left by a crash is recorded as failed (interrupted) at the next start. Nothing is resumed | `eren/execution/history.py` | `test_d10_8_mission_left_running_by_a_crash_is_failed_interrupted_on_next_start` |
| M4-07 | Up to 50 finished missions are kept in the per-user folder. A damaged file is moved aside, not overwritten | `eren/execution/history.py` | `test_history_is_capped`, `test_unreadable_file_is_moved_aside_not_overwritten` |
| M4-08 | The Missions panel shows the state and sends Pause, Resume and Cancel. It holds no mission state | `desktop/mission_manager/mission_view.py` | `test_panel_holds_no_mission_state_beyond_the_shown_view`, `test_buttons_emit_the_active_mission_id` |
| M4-09 | The registry has one executor for each engine. At this commit it is empty, so every mission fails with a clear message | `eren/execution/registry.py` | `test_production_registry_is_empty`, `test_missing_executor_fails_the_mission_with_a_clear_message` |

## 3. Excluded
Retry, scheduling, parallel missions, resuming after a restart, and plans with several steps from one request.

## 4. Exceptions and limitations
- **D-1:** built while the ADR-002 routing gate was bypassed. Settled later: the addendum was approved and recorded on 2026-12-12.
- **D-2:** built with a provisional executor contract. Settled later: ADR-005 r9 was approved on 2026-12-11, and M6 aligned this code with it.
- At this commit a cancelled queued mission was not saved at once. M6 corrected this (OD-6).
