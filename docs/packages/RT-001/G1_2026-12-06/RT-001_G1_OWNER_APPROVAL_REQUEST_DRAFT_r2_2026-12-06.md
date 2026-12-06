# RT-001 — Consolidated G1 Approval Request, DRAFT r2 (not yet open for decision)

**Status:** prepared in advance. It opens for decision only **after** the Architecture Authority's review of specification DRAFT r2 is recorded. It supersedes the r1 draft, which is kept unchanged. It covers G1 only. G2 is a separate, later request, and it may be requested only after GR-1 to GR-3 are recorded.

**Requested decision:** approve the RT-001 relocation specification **v1.7.0** (`RT-001_RELOCATION_SPECIFICATION_v1.7.0_DRAFT_r2.md`, SHA-256 as recorded at the decision) and these decisions:

| ID | Decision | Recommended |
|---|---|---|
| D-1 | All 193 RT-001 tests at `7485b60` are accounted for. "192" was counted at `d14c3e0`; no approved text is edited | Approve |
| D-2 | R-A: RT-001 carries 12 RT-001 files and 179 tests in Phase 1. `startup_manager.py`, `main.py` and their 14 tests go to a separate Phase 2 package, working label RT-004, whose ID is assigned at its G1. FR-020 and FR-021 move with them | Approve |
| D-3 | ConfigManager unchanged at `shared/configuration/config_manager.py`, with its 5 tests | Approve |
| D-4 / D-5 | Flat source basenames in `desktop/system/`; mirrored test layout | Approve |
| D-6 | Only the 76 inventoried line edits (62 E-1, 14 E-2, exact text as inventoried); the 5 retained candidates stay unchanged | Approve |
| D-7 / D-8 / D-9 | Carry `settings.json` and `tests/qt_app.py` unchanged; add the test package markers | Approve |
| D-10 | Relocation record and Decision Log entry at G2 completion | Approve |
| D-11 | Keep RT-001's ID and name ("Runtime Foundation") | Approve |
| D-12 | No Blueprint revision. GR-1 lists the affected passages and governs them for RT-001/RT-004 | Approve |
| Expected G2 result | 184 RT-001 package tests; full run 206 passed, 0 failed, 0 skipped | Approve |
| Records | Authorize Claude to prepare GR-1 (Owner decision record), GR-2 (Decision Log 1.6.0, ED-017) and GR-3 (Package Index new version) for AA review and your approval | Approve |

**Not requested:** G2, implementation, commit, merge, push.
