# Provenance Record — Daily Session Continuity (package SY-004)

| Field | Value |
|---|---|
| Package | SY-004 "Daily Session Continuity", V1 area 16 (System Services) |
| G1 and package ID | Granted 2026-12-18 (`OWNER_DECISION_RECORD_G1_SY-004_2026-12-18.md`) |
| Specification | **v0.1.0**, SHA-256 `bad888ff9c67c145ceeafdec297cc53b8a21c6a10dbfbf4a45f42950e7ef6adb`, approved by the Project Owner 2026-12-18 (`OWNER_APPROVAL_RECORD_SY-004_SPECIFICATION_v0.1.0_2026-12-18.md`) |
| G2 | Granted by the Project Owner 2026-12-18 for 14 files (`OWNER_DECISION_RECORD_SY-004_G2_2026-12-18.md`). Architecture Authority readiness confirmation: 2026-12-19 (C-1) |
| 15th file | Authorized separately by the Project Owner 2026-12-19, before any change (`OWNER_DECISION_RECORD_SY-004_15TH_FILE_2026-12-19.md`); approved by the Architecture Authority 2026-12-19 (C-3, `AA_RULING_RECORD_SY-004_CLOSURE_REVIEW_2026-12-19.md`) |
| Scope | Owner decisions D-1 to D-8 and S-1 to S-4: one briefing per local calendar day with the previous day's mission summary; today's summary on six fixed phrases; read-only history-load status |
| Architecture | ADR-011 D3, D4, D5, D10, D15, D16; Authority rulings Q-B1 to Q-B5, Q-1 to Q-6 and C-1 to C-7 |
| Destination baseline | `KYRON_UNIFIED` `experimental/m1-m6` at `6477fca5458282c707a30259320dd2b3eaf8ca01` |
| Implementation commit | `987fc0f9acb74d769943b4ff799d11880ffb1517` (2026-12-19) |
| Implementing agent | Claude (A-6) |

## Origin

The code of this package was written new, against specification v0.1.0. No file of the source repositories or snapshots (KYRON, ErenAI) was copied or adapted for it, so no entry is added to `provenance_manifest.json`.

This does not mean that existing files were left alone: the package **created 6 files and modified 9 existing files** of `KYRON_UNIFIED`, listed below.

## The 15 files of commit `987fc0f`

| # | File | Action | What changed |
|---|---|---|---|
| 1 | `eren/conversation/continuity.py` | **New** | Summaries, texts, phrases, coverage rule, briefing-date store |
| 2 | `eren/conversation/daily.py` | **Modified** | Optional summary sentence in the briefing |
| 3 | `eren/core/contracts.py` | **Modified** | Result kind `mission_summary` |
| 4 | `eren/core/facade.py` | **Modified** | Once-a-day rule, yesterday's summary, routing of the six phrases |
| 5 | `eren/execution/history.py` | **Modified** | `HistoryLoadStatus`; status set on each load path |
| 6 | `eren/execution/mission_manager.py` | **Modified** | Keeps the load status; read-only property |
| 7 | `main.py` | **Modified** | Briefing requested on every first-instance start |
| 8 | `tests/desktop/system/test_application_bootstrap.py` | **Modified** | 15th file: one no-op `show_briefing` method on `FakeStartup` |
| 9 | `tests/desktop/system/test_main_briefing.py` | **New** | AC-4 to AC-6 |
| 10 | `tests/desktop/system/test_tray.py` | **Modified** | Expected value for a plain start (SY-003 T-07) |
| 11 | `tests/eren/conversation/test_continuity.py` | **New** | Summary logic and briefing date |
| 12 | `tests/eren/core/test_facade_continuity.py` | **New** | Behaviour through the facade |
| 13 | `tests/eren/core/test_facade_daily.py` | **Modified** | Expected briefing text (SY-003 T-11) |
| 14 | `tests/eren/execution/test_history_load_status.py` | **New** | AC-26 to AC-31 |
| 15 | `tests/eren/test_sy004_sources.py` | **New** | Source checks AC-22 to AC-24, AC-31, AC-32 |

Accepted SHA-256 of each file: `implementation_evidence/CHANGED_FILES_SHA256_2026-12-19.txt` in the review folder.

## Behaviour replaced or not carried over

- **Replaced, within SY-004 only:** SY-003 FR-ST-14 (briefing only after a Windows sign-in start) by DS-1 (once per local calendar day, on any start). SY-003 stays closed.
- **Not carried over:** none from a source repository. Register row R-14 (conversation history across sessions) stays deferred; SY-004 restores no conversation.

## Dependencies

None added. Python standard library only.

## Verification

| Check | Command | Result, clean export of `987fc0f`, 2026-12-19 |
|---|---|---|
| Full suite | `python -m pytest -q -p no:cacheprovider` | 2044 passed |
| Architecture validator, with secret scan | `python tools/architecture_validator.py` | 0 findings |
| Provenance | `python tools/provenance_check.py --verify-snapshots` | 0 findings; 1397 snapshot files |

Evidence in the review folder: `implementation_evidence/CLEAN_EXPORT_987fc0f_2026-12-19.txt`, `TARGETED_TESTS_FINAL_2026-12-19.txt`, `FAULT_INJECTION_2026-12-19.txt`, `FAULT_INJECTION_RERUN_2026-12-19.txt`.

## Known limitations

- **MT-3 not performed:** a real Windows sign-in on a new day was not tested manually (exception to AC-5, accepted by the Project Owner).
- **MT-6:** the automated result NOT VALID is preserved; the test was accepted by the Project Owner. The cause was a measurement defect in the test script; its exact trigger was not recorded.
- Daylight-saving changes are not tested.
- History is limited to 50 missions; counts that may be cut are marked "(at least)".
- The test name `test_t07_only_a_windows_start_asks_for_the_briefing` no longer fits its content.
- Full list: the SY-004 closure record, §7.
