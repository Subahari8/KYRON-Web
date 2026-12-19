# M3 EREN Core and Facade — As-built Specification

> **RETROSPECTIVE — FOR REVIEW UNDER A-4 §4.5A. NOT APPROVED.** Written on 2026-12-19, after the implementation. It describes what was built and adds no requirement. Requirement labels are references inside this document, not package IDs.

| Field | Value |
|---|---|
| Package identity | Not assigned |
| As-built commit | `4fdf0a7253d51a46b7c2efa1f38d0f7d53c87177` |
| Version | 1.0, as-built, 2026-12-19 |
| Prepared by | Claude (A-6), from the committed source and tests |


## 1. Purpose and scope
One entry point from the desktop to EREN, and the rule-based Brain that understands typed requests. Areas 3 and part of 6.

## 2. Requirements as built
| Ref | Behaviour as built | Implementation | Test evidence in the commit |
|---|---|---|---|
| M3-01 | Submitting text returns at once; one worker thread answers requests one at a time, in order | `eren/core/facade.py` | `test_submit_returns_immediately_while_the_worker_is_busy`, `test_result_is_delivered_on_the_worker_thread` |
| M3-02 | Empty, non-text or over-long requests (more than 2,000 characters) are refused | `eren/core/contracts.py` | `test_empty_request_is_rejected`, `test_overlong_request_is_rejected` |
| M3-03 | An error in a request or in a listener does not stop the worker | `eren/core/facade.py` | `test_handler_failure_becomes_an_error_result_and_the_worker_keeps_going`, `test_a_raising_observer_does_not_stop_the_worker` |
| M3-04 | EREN updates reach the window only on the Qt main thread, through one bridge | `desktop/ui/eren_bridge.py` | `test_bridge_delivers_worker_callbacks_on_the_main_thread`, `test_ui_stays_responsive_while_eren_works` |
| M3-05 | The Brain is deterministic and keeps no state. It behaves like the original ErenAI Brain | `eren/brain/brain.py`, `eren/brain/extraction.py`, `eren/brain/validation.py` | `test_matches_the_source_brain`, `test_think_is_deterministic_and_stateless` |
| M3-06 | Each request is understood, incomplete, ambiguous or not understood. Ambiguous requests are not guessed | `eren/conversation/handler.py` | `test_incomplete_commands_name_the_missing_part`, `test_ambiguous_requests_are_not_guessed`, `test_text_without_a_command_is_not_understood` |
| M3-07 | EREN starts after the desktop has started, and stops through one bounded cleanup | `eren/core/facade.py`, `desktop/system/startup_manager.py` | `test_eren_starts_only_after_startup_is_running`, `test_stop_ends_the_worker_refuses_requests_and_is_idempotent` |

## 3. Excluded
Chat, memory, voice, vision and AI providers. Missions were added by M4.

## 4. Limitations at this commit
- **Negation is ignored:** "don't open blender" is read as "open blender" (`test_quirk_negation_is_ignored`). At this commit no executor existed, so such a mission could only fail. M6 corrected it (OD-5).
- Entries with several words never match (`test_quirk_multi_word_entries_never_match`).
- Misspelled words are not understood. Addendum C §3 covers future work.
- "run" and "open" mean the same. M7 separated them.
- 4 files were changed by M4 and M5 before the first commit.
