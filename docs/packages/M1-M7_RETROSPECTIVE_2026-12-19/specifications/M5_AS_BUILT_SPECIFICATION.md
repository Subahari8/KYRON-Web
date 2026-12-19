# M5 Read-only File Discovery — As-built Specification

> **RETROSPECTIVE — FOR REVIEW UNDER A-4 §4.5A. NOT APPROVED.** Written on 2026-12-19, after the implementation. It describes what was built and adds no requirement. Requirement labels are references inside this document, not package IDs.

| Field | Value |
|---|---|
| Package identity | Not assigned |
| As-built commit | `4fdf0a7253d51a46b7c2efa1f38d0f7d53c87177` |
| Version | 1.0, as-built, 2026-12-19 |
| Prepared by | Claude (A-6), from the committed source and tests |


## 1. Purpose and scope
Find files by name in folders the user has chosen, from the Home panel. Read-only. Part of areas 13 and 16 (ADR-011 D12; decisions F-1 to F-8).

## 2. Requirements as built
| Ref | Behaviour as built | Implementation | Test evidence in the commit |
|---|---|---|---|
| M5-01 | Nothing is indexed until the user adds a folder. Drive roots, missing folders and links are refused | `eren/files/folders.py` | `test_nothing_is_indexed_by_default`, `test_validate_folder`, `test_linked_folders_are_refused` |
| M5-02 | Scanning reads names and metadata only. It opens, changes and follows nothing | `eren/files/scanner.py` | `test_scanning_changes_nothing`, `test_junctions_are_never_followed`, `test_scanner_source_has_no_modifying_or_opening_calls` |
| M5-03 | Indexing runs only on request, on one thread, up to 200,000 entries, and says when it stops at the limit | `eren/files/service.py` | `test_index_cap_stops_indexing_and_says_so`, `test_no_file_watching_anywhere` |
| M5-04 | An interrupted scan keeps the previous index | `eren/files/service.py` | `test_stop_during_a_scan_keeps_the_previous_index` |
| M5-05 | Search ignores upper and lower case and returns at most 200 results with the total | `shared/storage/file_index.py`, `eren/files/service.py` | `test_search_is_case_insensitive_including_unicode`, `test_search_caps_results_and_reports_the_total` |
| M5-06 | Search still works while a re-index is running | `eren/core/facade.py` | `test_search_is_answered_while_a_reindex_is_blocked` |
| M5-07 | The index is stored per user, never in the repository. Logs contain no names, paths or search text | `eren/files/service.py`, `shared/storage/file_index.py` | `test_no_database_file_exists_inside_the_repository`, `test_logs_never_contain_names_paths_or_search_text` |
| M5-08 | The Home panel shows metadata only and opens nothing | `desktop/ui/file_search.py` | `test_panel_opens_nothing_and_calls_nothing_in_eren` |

## 3. Excluded
Opening, moving, copying or deleting files; duplicate search; system information; background watching; file search by typed or spoken request (outside V1, Addendum C).

## 4. Limitations
Names only, not contents. The index is out of date until the user re-indexes.
