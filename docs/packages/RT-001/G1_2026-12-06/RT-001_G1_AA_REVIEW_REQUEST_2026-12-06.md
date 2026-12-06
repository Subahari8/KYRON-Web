# Architecture Authority Review Request — RT-001 G1 Specification (relocation, v1.7.0 DRAFT)

**To:** ChatGPT, Architecture Authority (Constitution §3).
**From:** Claude, implementing agent (A-6), on the Project Owner's G1 for RT-001 (2026-12-06).
**Scope:** specification review only (A-4 §4.5). This review authorizes no implementation, commit or approval. The Project Owner decides after it.

## Documents to review

| File | Role |
|---|---|
| `RT-001_RELOCATION_SPECIFICATION_v1.7.0_DRAFT.md` | The specification (KPS template 1.1.0) |
| `RT-001_RELOCATION_MAPPING.tsv` | 34 source → destination rows, with SHA-256 values of git blobs at `7485b60` |
| `RT-001_EDIT_INVENTORY.tsv` | Every import and module-path line that may change, with line numbers |
| `RT-001_G1_AUTHORIZATION_RECORD_2026-12-06.md` | G1 basis; snapshot and repository verification |

The SHA-256 of each file is in `MANIFEST_SHA256.txt`.

Approved basis: ADR-011 R2.4 (D3, D4, D5, D15, D16), V1 Freeze 1.4.0 (A-4 R6 §3 area 1, §4.2, §4.5), Blueprint R2.2 §4A.2 and §7.2, Decision Log 1.5.0 (C-8), RT-001 KPS v1.6.2.

## Summary

- RT-001 is relocated by reuse from `7485b60` into `desktop/system/`. Only import paths and module-path literals change (edit classes E-1 and E-2, each line listed).
- **Finding 1 (D-2), a conflict with Blueprint §4A.2:** the 14 listed files are **not self-contained**. `core/startup/startup_manager.py` imports `ThemeManager` and `WindowManager` at module level, and `WindowManager` imports `MainWindow`. The transitive closure is 93 modules, including UI, workspaces, AI, missions, file intelligence and storage. Without `startup_manager.py` and `main.py`, the closure is 16 modules: 12 RT-001 files, `ConfigManager` and markers.
- **Finding 2 (D-1):** 193 RT-001 tests exist and pass at `7485b60`. ADR-011 and the Blueprint say 192, a count taken at `d14c3e0`, before the F2 regression test.
- **Recommendation:** R-A. RT-001 relocates the self-contained part now (179 RT-001 tests, plus ConfigManager with its 5 tests). `startup_manager.py`, `main.py` and their 14 tests go to a new package RT-004 in Phase 2, after `desktop/ui` exists.

## Questions

**AA-Q1 (D-2).** Do you agree that relocating `startup_manager.py` and `main.py` with RT-001 now is not possible without either:

- bringing the UI and service closure into Phase 1 (R-B); or
- changing code beyond paths (R-C)?

Is R-A — a separate package RT-004 in Phase 2, with FR-020 and FR-021 moving to it — architecturally acceptable? The alternative is R-D: postpone all of RT-001 to Phase 2. Under R-A, does the move of FR-020 and FR-021 make v1.7.0 a scope change rather than "paths only", needing a recorded Project Owner decision?

**AA-Q2 (D-3).** Is it acceptable to place `ConfigManager` unchanged at `shared/configuration/config_manager.py` inside RT-001? It is a dependency, not RT-001 code. The later configuration package (SY area) would then extend it. It imports only the standard library (D4 `shared` rule; validator V-5).

**AA-Q3 (D-6).** Does the edit-class definition satisfy Blueprint §4A.2 ("only import-path edits; … unchanged in assertions")? E-1 covers import statements. E-2 covers 14 enumerated module-path literals:

- `__module__` expectations;
- `caplog` logger names;
- the boundary test's package path and prefix, plus one assertion message.

Should anything else be allowed or forbidden?

**AA-Q4.** Four test-internal logger names (`core.runtime.test_t010…`, `core.shutdown.test_t024…`) are left unchanged to keep the diff minimal. Keep them, or rename them for clarity (4 more E-2 edits)?

**AA-Q5 (D-4, D-5).** Do you agree with:

- flat source basenames in `desktop/system/` (N-2), instead of the Blueprint §2.1 illustrative names, including `logging.py`?
- a mirrored test layout (T-1)?

**AA-Q6 (C-8).** Is the mapping of Gate 4 technical criteria to relocation evidence complete? Do you agree that Gate 4 conditions 3–4 are replaced by this package's G1 and G2 and are not transferred?

Please return findings with IDs, severity and required corrections, or "no findings". If you choose different options, corrected text is produced only after the Project Owner's direction.
