# RT-001 — Consolidated G1 Approval Request (DRAFT, not yet open for decision)

**Status:** prepared in advance. It becomes open for decision only **after** the Architecture Authority's review of the specification is recorded. If that review changes anything, this request is re-issued with the corrected file's version and SHA-256. It covers G1 only. G2 (implementation) is a separate, later request.

**Requested decision:** approve the RT-001 relocation specification **v1.7.0** (file `RT-001_RELOCATION_SPECIFICATION_v1.7.0_DRAFT.md`, SHA-256 recorded at the time of the decision), together with the following decisions:

| ID | Decision | Recommended |
|---|---|---|
| D-1 | Carry all 193 RT-001 tests at `7485b60`. Record that "192" (ADR-011, Blueprint) was counted at `d14c3e0`; no approved text is edited | Approve |
| D-2 | R-A: RT-001 relocates the self-contained part in Phase 1 (12 RT-001 files and 179 tests). `startup_manager.py`, `main.py` and their 14 tests become new package **RT-004** in Phase 2, with FR-020 and FR-021 moving to it. The Package Index adds RT-004 | Approve |
| D-3 | `ConfigManager` reused unchanged at `shared/configuration/config_manager.py` within RT-001, with its 5 tests | Approve |
| D-4 | Flat source basenames in `desktop/system/` | Approve |
| D-5 | Tests mirror the package layout | Approve |
| D-6 | Only edit classes E-1 and E-2 (the 14 enumerated literals) are permitted | Approve |
| D-7 | Carry `config/settings/settings.json` unchanged | Approve |
| D-8 | Carry `tests/qt_app.py` unchanged | Approve |
| D-9 | Add test package markers; `tests/tools/` unchanged | Approve |
| D-10 | Record v1.7.0 in a new relocation record and a Decision Log entry; do not edit the historical changelog | Approve |

**Not requested:** G2, implementation, commit, merge, push.
