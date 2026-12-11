# Provenance Record — M5 System & File Management: read-only file discovery (no package ID assigned)

Module group record (V1 Freeze 1.4.0 rule 11). Every source file below has an entry in `docs/provenance/provenance_manifest.json`, which `tools/provenance_check.py` verifies.

| Field | Value |
|---|---|
| Package | Module 5 (Blueprint working plan, M5), limited to read-only file discovery. **No package ID, specification, G1 or G2 exists.** |
| Authorization | The Project Owner approved the M5 impact map with decisions F-1 to F-8 (2026-12-11) as an experimental implementation only. F-1: the experimental governance bypass is extended to M5, limited to read-only file discovery; not formal ADR approval, G1/G2 closure or a governance amendment. F-2: compact Find files section on Home below the AI Core and Missions panel. F-3: no temporary/duplicate-file discovery. F-4: no cleanup or destructive operation (no delete, move, copy, rename). F-5: no system information; the System workspace stays a placeholder. F-6: folders chosen manually and saved under `%LOCALAPPDATA%\KYRON\files\folders.json`; none by default; no whole-drive scanning. F-7: one dedicated indexing thread, manual re-indexing only, 5-second shutdown limit. F-8: no file opening or application launching; metadata-only results. Additional Owner boundaries: never index contents; never follow symlinks or junctions; never log search text, file names or paths; preserve scanned files and timestamps; 200,000-entry index cap and 200-result cap; no background watching; no new third-party dependency; no typed "find" command enhancement. |
| Repository identities | `KYRON` (commit `7485b607a0c315fc56c07dc70f9ff0b402d45af0`) and `ErenAI` (commit `3509a41dfe7874fb3d045192ed797df45c000f57`), read through `docs/provenance/sources.json` with read-only `git cat-file` (`GIT_OPTIONAL_LOCKS=0`) |
| Destination baseline | `KYRON_UNIFIED` `main` at `5b1221b` plus the uncommitted M1–M4 working tree |
| Implementing agent | Claude (A-6) |

## Sources and destinations

Source SHA-256 = SHA-256 of the blob at the commit named above, computed at implementation.

| Repository | Source path | Source SHA-256 | Destination | Action |
|---|---|---|---|---|
| KYRON | `services/file_intelligence/metadata.py` | `4dd72b236747f9ce3baf9034f5d8e2aa6ccbf8d30ed3b0500f1ee2a579fea8a2` | `shared/contracts/files.py` | Rewrite |
| KYRON | `services/file_intelligence/scanner.py` | `6feb960e47490868b777525254867e95fe1c1969428a2e4abfbeb270311a824b` | `eren/files/scanner.py` | Rewrite |
| KYRON | `services/file_intelligence/indexer.py` | `8b08802cb1bff1fee74182fa243466cc77e614589b797de586e8a16858ea42a5` | `eren/files/service.py` | Combine |
| KYRON | `services/file_intelligence/index_manager.py` | `a9ff390979e659467c2b8ce1fcefbb5857bd388be3729cbd69e8839ad6886eac` | `eren/files/service.py` | Combine |
| KYRON | `services/file_intelligence/search_engine.py` | `7e717300ee31ba0d897cc333987c5d71209dfa530798259186edd3fb889e6cee` | `eren/files/service.py` | Combine |
| KYRON | `services/application/search_service.py` | `c37d74cec68f380cf4db0dda513794a14d29ab8f34046075b0b63d9fd2c31536` | `eren/files/service.py` | Combine |
| KYRON | `services/file_intelligence/providers/__init__.py` | `e72dfbb8b8b3882d92abdc666615fefe03d26ea7458341641733202bac6a7198` | — | Exclude |
| KYRON | `services/file_intelligence/providers/base_provider.py` | `70de00d99d2bcbddf4544008edb521cd02e6061aaf2e8de495cb2bfc111e0867` | — | Exclude |
| KYRON | `services/file_intelligence/providers/local_provider.py` | `27061fa3aace442f13c469f9c5575f916812f76003a0da52cb7886aa19a8f706` | — | Exclude |
| KYRON | `storage/database/sqlite_database.py` | `14b4bc9163b45ca4754b5b1dee92e6f08bd0fb2c59b573c81fa4774df6784986` | `shared/storage/file_index.py` | Combine |
| KYRON | `storage/database/file_database.py` | `8f91cce455b94e780c47b4bb91fb24b5681e5fbd6bf71f9c6964d334eba670dc` | `shared/storage/file_index.py` | Combine |
| KYRON | `storage/kyron_files.sqlite3` | `cbe1d77bea83a94898b41b67acf6b7ec4a4954cf67e3b838ed2cf12c732b2231` | — | Exclude |
| KYRON | `ui/widgets/search_bar.py` | `965b18bd06b9d02a099557a2e384c0e1ceb09d586bfd8bfb1ac8b54239c3f31c` | `desktop/ui/file_search.py` | Combine |
| KYRON | `ui/widgets/search_results.py` | `e514855dda07c83cd38073612704329a62e204f5fea6cf9c9dba91746b160aea` | `desktop/ui/file_search.py` | Combine |
| KYRON | `ui/widgets/status_panel.py` | `5df138a4c57596133055df0deaf70ebb0437ec65f2b8c8aa74ee277a75b73156` | `desktop/ui/file_search.py` | Combine |
| KYRON | `tests/test_scanner.py` | `58c006725432c5dfaaa83feef6931b5ca7601eadbd6ec1fd2358bdfdfb3b5eaa` | `tests/eren/files/test_scanner_and_folders.py` | Rewrite |
| KYRON | `tests/test_indexer.py` | `b1b1bd0475c5c18a254ba61ef9e0e089abeabd12466e3ef17221cd5c3ce8340a` | `tests/eren/files/test_service.py` | Combine |
| KYRON | `tests/test_index_manager.py` | `05732705841b1d9f64d9ead72a42a49dc6de9218de5fca422be9fa2a78ded0b7` | `tests/eren/files/test_service.py` | Combine |
| KYRON | `tests/test_search.py` | `6868476d0301c773159030a3a8813a5e572c8e91b03e531eff6e5dae8f87f93b` | `tests/eren/files/test_service.py` | Combine |
| KYRON | `tests/test_search_service.py` | `30e975aa5b96c97c7ee7f1c7906d858e5010f73e2469211193e45ad1db514da8` | `tests/eren/files/test_service.py` | Combine |
| KYRON | `tests/test_local_provider.py` | `afdc7f1f8633692434a463e8a145cf2f6623b9ff48a4fb738f71939ed2047e9f` | `tests/eren/files/test_service.py` | Combine |
| KYRON | `tests/test_base_provider.py` | `5fcb048a1ef82dbcc92876e8d159c4c4977e327b62285312ce1f4455131702f1` | `tests/eren/files/test_service.py` | Combine |
| KYRON | `tests/test_sqlite_database.py` | `50cd5c6a2b24e956e4a3d080ea30ee77d3468c3275d9f05f7f8559f60ca5e627` | `tests/shared/storage/test_file_index.py` | Rewrite |
| KYRON | `tests/test_search_bar.py` | `1c7a592712621729ad9d7881786c760dc521ac1af4cda616e3b90b1f3edcbeb1` | `tests/desktop/ui/test_file_search.py` | Combine |
| KYRON | `tests/test_search_results.py` | `b326b72bb2bda327fc8881eb7489da13c6b3f0a54e620393df5248dc44b0888a` | `tests/desktop/ui/test_file_search.py` | Combine |
| ErenAI | `Engines/file_engine.py` | `80547461b27033317073fddc80a1db2ec43a0d72ce70fe39fd2f31649095bfbe` | — | Exclude |
| ErenAI | `Engines/system_engine.py` | `12bfdf099ce7027065894b2e2baad5c7b8590567bf4faf4017696f48b74bfc3e` | — | Exclude |

**New files (no source entry):** `eren/files/folders.py` (the chosen-folder list; neither source had one), the M5 tests not listed above (`tests/eren/files/support.py`, `tests/eren/core/test_facade_files.py`, `tests/desktop/ui/test_file_search_integration.py`, `tests/test_m5_boundaries.py`), empty test package markers, and this record.

**Modified files:** `eren/core/contracts.py` (file values through `eren.core`), `eren/core/facade.py` (file calls, searches on the request worker, indexing thread started and stopped inside EREN's one stop step), `desktop/ui/eren_bridge.py` (file signals and requests), `desktop/ui/main_window.py` (Find files wiring), `desktop/workspaces/home.py` (optional section below the upper row); guard tests `tests/desktop/test_boot_foundation_boundaries.py`, `tests/desktop/test_desktop_ui_core_boundaries.py` (allow `eren.files` to load) and `tests/eren/test_eren_boundaries.py` (`eren/files` no longer empty); `tests/tools/test_provenance_check.py` line 175: `103` → `130` (DV-1 §4 item 4).

## Explanation

- **Metadata (rewrite).** Retained: name, path, parent, extension, size, modified time, directory flag. Changed: a frozen value in `shared/contracts` with string paths; `created_time` is not carried (unused). Never contains file contents.
- **Scanner (rewrite).** Retained: directories before their contents, unreadable entries skipped, link cycles impossible. Changed: `os.scandir` with `stat(follow_symlinks=False)`; symbolic links **and junctions** are skipped entirely (the source yielded links); Windows system folders skipped; an entry cap and a stop check; already-seen paths not repeated across overlapping folders. Never opens a file.
- **Index and search (combine).** Retained: index a folder, count, clear/replace, case-insensitive substring search by name. Changed: one dedicated indexing thread; a re-index replaces the index in one transaction only after a complete scan; search runs in SQL with a result cap and a total; Unicode case folding. Not carried: extension and path searches, the in-memory search history (privacy), multi-provider registration.
- **Providers (exclude).** One implementation only; ADR-011 D7 allows interfaces only where two implementations exist or tests need a fake.
- **SQLite storage (combine).** Retained: SQLite, upsert by path, count, search. Changed: the path is always injected and defaults to `%LOCALAPPDATA%\KYRON\files\index.sqlite3`; one connection per call; a folded-name column. **Not carried:** the default path `storage/kyron_files.sqlite3` inside the repository (ADR-011 D9), which also made 4 source tests fail in clean checkouts (verified: 28 passed, 4 failed from a `7485b60` export).
- **`storage/kyron_files.sqlite3` (exclude).** Runtime data committed to the source repository; not carried (D9).
- **Widgets (combine).** Retained: search box with a search signal, results list, status panel. Changed: one compact section with folder controls; theme-token styling; results are text lines with metadata only; no selection/activation signal (nothing can be opened, F-8).
- **KYRON tests (combine/rewrite).** Their intent is carried with an isolated temporary database per test; no source test body is reused verbatim.
- **ErenAI engines (exclude).** `file_engine.py`: hard-coded drives, an index file in `C:\Eren\Memory`, bare `except`, voice prompts, and move/copy (B-6, F-4). `system_engine.py`: application closing and power commands, outside M5 (F-5; AA-04).
- **Behaviour not carried over:** none removed from V1. Temporary/duplicate discovery, cleanup and system information are not approved V1 scope (F-3, F-4, F-5); file modification remains pending B-6 (Functionality Register R-15).

## Tests

Recorded in the M5 implementation report (executed runs only).
