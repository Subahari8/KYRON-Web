# M1 Boot and Foundation — As-built Specification

> **RETROSPECTIVE — FOR REVIEW UNDER A-4 §4.5A. NOT APPROVED.** Written on 2026-12-19, after the implementation. It describes what was built and adds no requirement. Requirement labels are references inside this document, not package IDs.

| Field | Value |
|---|---|
| Package identity | Not assigned (working label `RT-004`) |
| As-built commit | `4fdf0a7253d51a46b7c2efa1f38d0f7d53c87177` |
| Version | 1.0, as-built, 2026-12-19 |
| Prepared by | Claude (A-6), from the committed source and tests |
| Earlier draft | `docs/packages/RT-004/` v1.0.3, 11 files, never approved. This document replaces it for the review; the draft is not edited |


## 1. Purpose and scope
Start KYRON, show its main window and shut it down in order, on the relocated RT-001 runtime. Area 1 (start-up and entry point) and the foundation of area 2.

## 2. Requirements as built
| Ref | Behaviour as built | Implementation | Test evidence in the commit |
|---|---|---|---|
| M1-01 | `main()` creates the application, the context and the startup manager in that order, returns the event-loop exit code, returns 1 on a startup error, and always runs shutdown | `main.py` | `test_main_creation_order_event_loop_and_shutdown`, `test_main_returns_one_on_startup_error_and_still_shuts_down`, `test_main_shuts_down_when_the_event_loop_raises` |
| M1-02 | Start-up runs once, in a fixed order: logging and configuration, runtime, metadata, theme, window | `desktop/system/startup_manager.py` | `test_startup_order`, `test_second_start_raises` |
| M1-03 | A failure is recorded and logged, runs shutdown once, and raises `ApplicationStartupError` with the original error | `desktop/system/startup_manager.py` | `test_configuration_failure_is_recorded_logged_shut_down_and_chained`, `test_failure_after_runtime_start_records_stage_and_cleans_up_once` |
| M1-04 | Closing the application triggers the one shutdown sequence; a second trigger does nothing | `desktop/system/startup_manager.py` | `test_about_to_quit_runs_shutdown_once`, `test_second_about_to_quit_emission_is_a_no_op` |
| M1-05 | Only the KYRON Dark theme is accepted, with one documented old name; malformed values are rejected | `desktop/ui/theme_manager.py` | `test_official_theme_is_loaded_from_configuration`, `test_unsupported_theme_name_is_rejected`, `test_malformed_theme_is_rejected` |
| M1-06 | Window title and size come from the configuration; `window.maximize` is checked but not applied | `desktop/ui/window_manager.py` | `test_title_and_size_come_from_configuration`, `test_theme_background_is_applied_and_maximize_is_not` |
| M1-07 | No splash screen; the shipped settings are unchanged | – | `test_no_splash_module_exists`, `test_shipped_settings_are_unchanged` |

## 3. Differences from draft v1.0.3
| Draft | As built at the commit |
|---|---|
| M1-FR-003, AC-15: the window shows a placeholder only | M2 replaced the placeholder with the desktop shell before the first commit |
| M1-FR-005, AC-12: no files under `eren/`, `desktop/workspaces/` or `desktop/mission_manager/` | True for M1 alone. M2 to M5 added those files before the first commit |
| AC-11: 206 earlier tests and an expected provenance count | Replaced by the shared result: 801 tests and 130 provenance entries |

The versions accepted first, before these changes, are not in Git.

## 4. Limitations
No splash screen. One theme. Maximized start is not supported.
