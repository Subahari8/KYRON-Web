# Owner Decision Record — RT-001 G1 (relocation specification v1.7.0)

**Decided by:** the Project Owner, by explicit instruction in this session on **2026-12-06** ("RT-001 G1 — Project Owner Approval").
**Recorded by:** Claude (implementing agent, A-6), as GR-1 of the governance-record sequence in the approved specification. Claude records; it does not decide. This record has no separate approval: it records a decision already made. If it misstates that decision, the Project Owner may correct its wording.

---

## 1. The decision (verbatim)

> "I approve RT-001 Relocation Specification v1.7.0 Draft r3 for G1.
> I accept the recommended decisions D-1 through D-12 as presented in r3, including D-12 option B-3.
> Architecture Authority's recommendation for G1 approval is accepted.
> Proceed with the governance-record sequence specified in r3:
> 1. Create GR-1 recording my actual G1 decision verbatim, including the specification SHA-256 and decisions D-1 through D-12.
> 2. Prepare GR-2 (Decision Log 1.6.0 with ED-017) and GR-3 (new Package Index version) for Architecture Authority review and Owner approval.
> 3. Prepare Blueprint Revision 2.3 addressing the identified RT-001 scope and test-count changes, for Architecture Authority review and Owner approval.
> 4. Preserve all historical records and approved files. Do not modify them in place.
> 5. Do not begin RT-001 implementation or request G2 until all required governance records and Blueprint Revision 2.3 are approved and in place.
> This approval authorizes G1 only. It does not authorize implementation, commits, merges, or pushes."

## 2. Approved specification (the approval binds to this exact file)

| Item | Value |
|---|---|
| File | `docs/packages/RT-001/G1_2026-12-06/RT-001_RELOCATION_SPECIFICATION_v1.7.0_DRAFT_r3.md` |
| Bytes | 50,596 |
| SHA-256 | `89afd7f0b732efc3c33baacfcbbc641e48eacb59bb4903e4554f384d64954c3a` |
| Package | RT-001 "Runtime Foundation"; package version **1.7.0** ("r3" numbers the draft) |
| Annexes (unchanged since r2; part of the approved specification) | `RT-001_RELOCATION_MAPPING_r2.tsv` `cb37d11b…`; `RT-001_EDIT_INVENTORY_r2.tsv` `518ec00b…`; `RT-001_TEST_TRACEABILITY_r2.tsv` `83071b3d…` |
| Source | KYRON `7485b607a0c315fc56c07dc70f9ff0b402d45af0` |
| Architecture Authority | Recommendation for G1 approval, as stated by the Project Owner above. The text of the Architecture Authority's final review is not held in this repository; this record relies on the Project Owner's statement |

The file keeps its "DRAFT r3" status line. As with the step 0.4 approval record, **this record governs over that marker**; the file is not edited.

## 3. Decisions D-1 to D-12, as presented in r3 and accepted

| ID | Accepted decision |
|---|---|
| D-1 | All **193** RT-001 tests at `7485b60` are accounted for; "192" (ADR-011, Blueprint R2.2) was counted at `d14c3e0`, before the F2 regression test. No approved text is edited in place |
| D-2 | **R-A.** RT-001 relocates its self-contained part in Phase 1: 12 RT-001 source files and 179 tests. `core/startup/startup_manager.py`, `main.py` and their 14 tests move to a separate Phase 2 package, working label **RT-004**, together with FR-020 and FR-021. RT-004's ID is assigned formally at its own G1 (Package Index §3) |
| D-3 | **C-A.** `ConfigManager` is reused unchanged at `shared/configuration/config_manager.py` within RT-001, with its 5 tests; it is a dependency, not RT-001 code |
| D-4 | **N-2.** Source basenames, flat in `desktop/system/` |
| D-5 | **T-1.** Tests mirror the package layout (`tests/desktop/system/…`, `tests/shared/configuration/…`) |
| D-6 | The only permitted differences are the **76** RT-001 line edits in `RT-001_EDIT_INVENTORY_r2.tsv` (62 E-1, 14 E-2, with the exact text given there). The 5 retained candidates stay unchanged, including the 4 test-internal logger names |
| D-7 | `config/settings/settings.json` carried unchanged |
| D-8 | `tests/qt_app.py` carried unchanged |
| D-9 | Test package markers added; `tests/tools/` unchanged |
| D-10 | v1.7.0 and the relocation are recorded in a new `RT-001_RELOCATION_RECORD_<date>.md` and a Decision Log entry at G2 completion; the historical `10_CHANGELOG.md` is not edited |
| D-11 | **K-1.** RT-001 keeps its ID and its name, "Runtime Foundation" |
| D-12 | **B-3.** This decision takes effect on the Project Owner's approval. As a later approved decision (Constitution §2 item 2), it supersedes decision **A-8** (Owner decision record 2026-12-05: "RT-001 relocated **by reuse** (Blueprint §4A.2)") within this record's scope: RT-001's relocation scope and test count. The relocation stays by reuse. The conflict with Blueprint R2.2 is reported for correction (Constitution §2) and corrected by **Blueprint Revision 2.3**, which needs Architecture Authority review and Project Owner approval |

**Expected result at RT-001 G2** (specification §Approved expected test count): 184 RT-001 package tests (179 + 5); the full `pytest` run passes 206 (184 + 22 tool tests), with 0 failed, 0 skipped and 0 errors.

## 4. Blueprint R2.2 passages corrected by Revision 2.3 (D-12)

Blueprint R2.2 (`a277b8f7…`):
- §4A.2: the Method, Behaviour preservation and Decision record rows;
- §3.1 rows 1–2;
- the §7.2 Phase 1 and Phase 2 rows;
- §8 B-0.

Until Revision 2.3 is approved, this record governs these passages for RT-001 and RT-004.

## 5. Effect and limits

- **G1 for RT-001 is approved.** Specification v1.7.0 (above) is the approved KPS. Under Constitution §4, KPS approval is recorded in the package changelog; because the historical changelog is a baseline copy, this record serves as that changelog entry until the D-10 relocation record exists.
- **Not authorized:** implementation; G2; any commit, merge or push.
- **Next, in order** (specification §Sequence):
  - GR-2 (Decision Log 1.6.0 with ED-017), GR-3 (Package Index, new version) and Blueprint Revision 2.3 are prepared for Architecture Authority review and Project Owner approval;
  - RT-001's G2 may be requested only after all of them are approved and in place.
- Historical records and approved files are preserved and not modified in place.
