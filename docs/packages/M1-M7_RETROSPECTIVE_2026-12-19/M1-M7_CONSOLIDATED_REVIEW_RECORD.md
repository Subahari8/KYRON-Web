# M1 to M7 — Consolidated Retrospective Review Record (A-4 §4.5A)

> **M1 TO M7 ARE RETROSPECTIVELY APPROVED BY THE PROJECT OWNER, EACH BY NAME, ON 2026-12-19. M1 TO M5 AND M7 ARE FORMALLY CLOSED ON 2026-12-19. M6 HAS AN OPEN CONDITION AND IS NOT CLOSED.** The Architecture Authority's dispositions are recorded as relayed.

**Prepared by:** Claude (A-6), 2026-12-19, on the Project Owner's instruction "Start preparing". **Revision 7:** adds the formal closure of M7 and the approval of rows R-25 and R-26. Revisions 1 to 6 are kept in `review_record_r1\` to `review_record_r6\`; the decisions are based on revision 3.
**Basis:** A-4 §4.5A, revision 0.4 (`docs/governance/amendments/A-4_AMENDMENT_4.5A_M1-M7_RETROSPECTIVE_REVIEW.md`, SHA-256 `5f5a3202338933291caaf4e65e24c1aef7816acbbba202424d33e4490d43cd9a`), in effect through Decision Log 1.14.0, entry ED-027.
**Repository:** `experimental/m1-m6` at `6802c3e42917c4fdeaef85ac221e62ae53f898a8`.
**Tests:** run on 2026-12-19 with the Project Owner's permission ("Run the tests"), in temporary copies of the as-built commits: `evidence/RETROSPECTIVE_TEST_RUN_2026-12-19.md`, SHA-256 `868fa55d64f9c64c143fab90e31cef6790525e872cd8275bcbbbd7d771cee746`.

## Summary

| Module | Package ID | As-built specification | Automated tests | Owner's hands-on result | Static findings | Authority | Owner |
|---|---|---|---|---|---|---|---|
| M1 | Not assigned | Written | 95 passed, new run | Quote, confirmed 2026-12-19 | 0 | Approved | Approved 2026-12-19; **closed 2026-12-19** |
| M2 | Not assigned | Written | 128 passed, new run | Quote, confirmed 2026-12-19 | 0 | Approved | Approved 2026-12-19; **closed 2026-12-19** |
| M3 | Not assigned | Written | 188 passed, new run | Quote, confirmed 2026-12-19 | 0 | Approved | Approved 2026-12-19; **closed 2026-12-19** |
| M4 | Not assigned | Written | 117 passed, new run | Quote, confirmed 2026-12-19 | 0 | Approved | Approved 2026-12-19; **closed 2026-12-19** |
| M5 | Not assigned | Written | 67 passed, new run | Quote, confirmed 2026-12-19 | 0 | Approved | Approved 2026-12-19; **closed 2026-12-19** |
| M6 | Not assigned | Written | 343 passed, new run | On file | 10 | Approved with conditions | Approved with conditions 2026-12-19; not closed |
| M7 | `GD-001` | Written | 223 passed, new run | On file | 0 | Approved | Approved 2026-12-19; **closed 2026-12-19** |

## M1 — Boot and Foundation

| # | Field | Record |
|---|---|---|
| 1 | Module identity | M1 Boot and Foundation; as built in `4fdf0a7`. Built under an experimental bypass: Owner instruction 2026-12-10, this module only |
| 2 | Package identity | Not assigned |
| 3 | As-built specification | `specifications/M1_AS_BUILT_SPECIFICATION.md`, SHA-256 `5286d5689ced5cec69faadd032e050a918a8e6d415144c04aad3d0c789c10dcd`. **Retrospective, written 2026-12-19, not approved** |
| 4 | Implementation files | 26 files, each with its SHA-256, in `M1-M7_IMPLEMENTATION_FILES_SHA256.md`. Source: `source/M1_SOURCE_4fdf0a7.zip`, SHA-256 `9dfebfc6eddd74fba2b1cda101f1afb5fe131d593a9b414ab6fe69480a646ab4` |
| 5 | Provenance evidence | `docs/provenance/RT-004.md`, SHA-256 at the as-built commit `5dcb443870312028b0ac059e8fe5983b48f1b0faf901dd4186bb065ff9a51497` |
| 6 | Automated test results | **Shared run for M1 to M5 (2026-12-11), clean export:** 801 passed; validator 0 and provenance 0 findings. The executed log of that run is not on file. **New run on 2026-12-19 (retrospective):** this module's tests **95 passed, 0 failed, 0 skipped**; full suite at `4fdf0a7` 801 passed, 0 failed (`evidence/RETROSPECTIVE_TEST_RUN_2026-12-19.md`, with full logs). Static source check of 2026-12-19 (retrospective): 5 source files, 32 functions, **0 findings** |
| 7 | Manual acceptance evidence | "M1 Boot & Foundation: Owner-tested and accepted." (2026-12-10), quoted in `M1-M5_EVIDENCE_INDEX_r2.md` §4. **Confirmed by the Owner on 2026-12-19 as accurate, as evidence of earlier acceptance only** (`evidence/OWNER_CONFIRMATION_M1-M5_ACCEPTANCE_STATEMENTS_2026-12-19.md`, SHA-256 `68a2f6c88820d3e97fc4cee0d1171f72a70c23f3f65081344d2184dc67549ae8`). **Test steps and results: missing** |
| 8 | Defects, limitations, exceptions | No splash screen; one theme. 6 files were changed by M2 to M5 before the first commit, so the version accepted first is not in Git |
| – | Gates of §4.5 not passed | Specification approval, G1, G2 |
| 9 | Architecture Authority's disposition | **APPROVED**, as relayed by the Project Owner on 2026-12-19 (`AA_RULING_RECORD_M1-M7_RETROSPECTIVE_REVIEW_2026-12-19.md`, SHA-256 `194961bcce07aa41c4be9897f1e9d999643d0a6e2aa8989b0c4b51fe7008d211`) |
| 10 | Project Owner's decision | **APPROVED**, 2026-12-19 (`OWNER_DECISION_RECORD_M1-M7_RETROSPECTIVE_APPROVAL_2026-12-19.md`, SHA-256 `70056e017199c4aa90eacd736fc478c211db9a31a4dd68cf9919ecdc83c97fa2`). Status: Retrospectively approved — as built. **Formally closed: yes, 2026-12-19** (`FORMAL_CLOSURE_RECORD_M1-M5_2026-12-19.md`) |

## M2 — Desktop UI Core

| # | Field | Record |
|---|---|---|
| 1 | Module identity | M2 Desktop UI Core; as built in `4fdf0a7`. Built under an experimental bypass: Owner instruction 2026-12-10, M2 only |
| 2 | Package identity | Not assigned |
| 3 | As-built specification | `specifications/M2_AS_BUILT_SPECIFICATION.md`, SHA-256 `7dc7ee9ab381fb6f29d56d4a991e400ec7602e508710bbc4f9400323eb768071`. **Retrospective, written 2026-12-19, not approved** |
| 4 | Implementation files | 20 files, each with its SHA-256, in `M1-M7_IMPLEMENTATION_FILES_SHA256.md`. Source: `source/M2_SOURCE_4fdf0a7.zip`, SHA-256 `67269ba2d615a3c2271c6c83d17656e3044a80747fd8bae45dcbbd9a83930487` |
| 5 | Provenance evidence | `docs/provenance/M2-DESKTOP-UI-CORE.md`, SHA-256 at the as-built commit `2ec4c5a3092e47e9e33eff37dc9a0cee4a00735807f1aae1b318a7ca0e61843f` |
| 6 | Automated test results | **Shared run for M1 to M5 (2026-12-11), clean export:** 801 passed; validator 0 and provenance 0 findings. The executed log of that run is not on file. **New run on 2026-12-19 (retrospective):** this module's tests **128 passed, 0 failed, 0 skipped**; full suite at `4fdf0a7` 801 passed, 0 failed (`evidence/RETROSPECTIVE_TEST_RUN_2026-12-19.md`, with full logs). Static source check of 2026-12-19 (retrospective): 9 source files, 23 functions, **0 findings** |
| 7 | Manual acceptance evidence | "M2 Desktop UI Core: Owner-tested and accepted." (2026-12-10), quoted in `M1-M5_EVIDENCE_INDEX_r2.md` §4. **Confirmed by the Owner on 2026-12-19 as accurate, as evidence of earlier acceptance only** (`evidence/OWNER_CONFIRMATION_M1-M5_ACCEPTANCE_STATEMENTS_2026-12-19.md`, SHA-256 `68a2f6c88820d3e97fc4cee0d1171f72a70c23f3f65081344d2184dc67549ae8`). **Test steps and results: missing** |
| 8 | Defects, limitations, exceptions | Only Home has content. 5 files were changed by M3 to M5 before the first commit |
| – | Gates of §4.5 not passed | Specification approval, G1, G2 |
| 9 | Architecture Authority's disposition | **APPROVED**, as relayed by the Project Owner on 2026-12-19 (`AA_RULING_RECORD_M1-M7_RETROSPECTIVE_REVIEW_2026-12-19.md`, SHA-256 `194961bcce07aa41c4be9897f1e9d999643d0a6e2aa8989b0c4b51fe7008d211`) |
| 10 | Project Owner's decision | **APPROVED**, 2026-12-19 (`OWNER_DECISION_RECORD_M1-M7_RETROSPECTIVE_APPROVAL_2026-12-19.md`, SHA-256 `70056e017199c4aa90eacd736fc478c211db9a31a4dd68cf9919ecdc83c97fa2`). Status: Retrospectively approved — as built. **Formally closed: yes, 2026-12-19** (`FORMAL_CLOSURE_RECORD_M1-M5_2026-12-19.md`) |

## M3 — EREN Core and Facade

| # | Field | Record |
|---|---|---|
| 1 | Module identity | M3 EREN Core and Facade; as built in `4fdf0a7`. Built under an experimental bypass: Owner instruction 2026-12-10, M3 only |
| 2 | Package identity | Not assigned |
| 3 | As-built specification | `specifications/M3_AS_BUILT_SPECIFICATION.md`, SHA-256 `a6bcec0124ee8fa7039e6358d51a294ce62bcc829fe2f29c73bfd439d8227320`. **Retrospective, written 2026-12-19, not approved** |
| 4 | Implementation files | 36 files, each with its SHA-256, in `M1-M7_IMPLEMENTATION_FILES_SHA256.md`. Source: `source/M3_SOURCE_4fdf0a7.zip`, SHA-256 `66e6f1ea5dfb3bd9ec0083a65727fd7fcd95a9ab2212f642d8ab1994be5c8413` |
| 5 | Provenance evidence | `docs/provenance/M3-EREN-CORE-FACADE.md`, SHA-256 at the as-built commit `610202df4d0357c8a26886896328943c36796bfaaf02b6ccfd1bd5ba5af5bfad`; today `f4e2852db3334156e0545bef598f872d7250d66a5078a2cf2c0da6e48fc192d8` (changed by a later module) |
| 6 | Automated test results | **Shared run for M1 to M5 (2026-12-11), clean export:** 801 passed; validator 0 and provenance 0 findings. The executed log of that run is not on file. **New run on 2026-12-19 (retrospective):** this module's tests **188 passed, 0 failed, 0 skipped**; full suite at `4fdf0a7` 801 passed, 0 failed (`evidence/RETROSPECTIVE_TEST_RUN_2026-12-19.md`, with full logs). Static source check of 2026-12-19 (retrospective): 10 source files, 84 functions, **0 findings** |
| 7 | Manual acceptance evidence | "M3 EREN Core / Facade has passed my Windows owner acceptance testing." (2026-12-10), quoted in `M1-M5_EVIDENCE_INDEX_r2.md` §4. **Confirmed by the Owner on 2026-12-19 as accurate, as evidence of earlier acceptance only** (`evidence/OWNER_CONFIRMATION_M1-M5_ACCEPTANCE_STATEMENTS_2026-12-19.md`, SHA-256 `68a2f6c88820d3e97fc4cee0d1171f72a70c23f3f65081344d2184dc67549ae8`). **Test steps and results: missing** |
| 8 | Defects, limitations, exceptions | Negated requests were understood as commands at this commit (corrected by M6); misspellings are not understood. 4 files were changed by M4 and M5 before the first commit |
| – | Gates of §4.5 not passed | Specification approval, G1, G2 |
| 9 | Architecture Authority's disposition | **APPROVED**, as relayed by the Project Owner on 2026-12-19 (`AA_RULING_RECORD_M1-M7_RETROSPECTIVE_REVIEW_2026-12-19.md`, SHA-256 `194961bcce07aa41c4be9897f1e9d999643d0a6e2aa8989b0c4b51fe7008d211`) |
| 10 | Project Owner's decision | **APPROVED**, 2026-12-19 (`OWNER_DECISION_RECORD_M1-M7_RETROSPECTIVE_APPROVAL_2026-12-19.md`, SHA-256 `70056e017199c4aa90eacd736fc478c211db9a31a4dd68cf9919ecdc83c97fa2`). Status: Retrospectively approved — as built. **Formally closed: yes, 2026-12-19** (`FORMAL_CLOSURE_RECORD_M1-M5_2026-12-19.md`) |

## M4 — Mission Manager

| # | Field | Record |
|---|---|---|
| 1 | Module identity | M4 Mission Manager; as built in `4fdf0a7`. Built under an experimental bypass: Owner decisions D-1 to D-6, 2026-12-10 |
| 2 | Package identity | Not assigned |
| 3 | As-built specification | `specifications/M4_AS_BUILT_SPECIFICATION.md`, SHA-256 `82cefe13b4cc423e35c9ba9b9f62f1e4e4eea6103161f620fce7a81fc90b03e9`. **Retrospective, written 2026-12-19, not approved** |
| 4 | Implementation files | 20 files, each with its SHA-256, in `M1-M7_IMPLEMENTATION_FILES_SHA256.md`. Source: `source/M4_SOURCE_4fdf0a7.zip`, SHA-256 `d27d52ec7a4dd076340deb7c80de9c91e525dbdac02099df5067591d699a016a` |
| 5 | Provenance evidence | `docs/provenance/M4-MISSION-MANAGER.md`, SHA-256 at the as-built commit `1f9234915200a3bb2ae9d0e8a48562e7b8631334bf300f6316dc3503eb3a8d88` |
| 6 | Automated test results | **Shared run for M1 to M5 (2026-12-11), clean export:** 801 passed; validator 0 and provenance 0 findings. The executed log of that run is not on file. **New run on 2026-12-19 (retrospective):** this module's tests **117 passed, 0 failed, 0 skipped**; full suite at `4fdf0a7` 801 passed, 0 failed (`evidence/RETROSPECTIVE_TEST_RUN_2026-12-19.md`, with full logs). Static source check of 2026-12-19 (retrospective): 6 source files, 50 functions, **0 findings** |
| 7 | Manual acceptance evidence | "M4 has passed my Windows owner testing." (2026-12-11), quoted in `M1-M5_EVIDENCE_INDEX_r2.md` §4. **Confirmed by the Owner on 2026-12-19 as accurate, as evidence of earlier acceptance only** (`evidence/OWNER_CONFIRMATION_M1-M5_ACCEPTANCE_STATEMENTS_2026-12-19.md`, SHA-256 `68a2f6c88820d3e97fc4cee0d1171f72a70c23f3f65081344d2184dc67549ae8`). **Test steps and results: missing** |
| 8 | Defects, limitations, exceptions | Built while the ADR-002 gate (D-1) and the ADR-005 review (D-2) were bypassed; both settled later. A cancelled queued mission was not saved at once (corrected by M6) |
| – | Gates of §4.5 not passed | Specification approval, G1, G2 |
| 9 | Architecture Authority's disposition | **APPROVED**, as relayed by the Project Owner on 2026-12-19 (`AA_RULING_RECORD_M1-M7_RETROSPECTIVE_REVIEW_2026-12-19.md`, SHA-256 `194961bcce07aa41c4be9897f1e9d999643d0a6e2aa8989b0c4b51fe7008d211`) |
| 10 | Project Owner's decision | **APPROVED**, 2026-12-19 (`OWNER_DECISION_RECORD_M1-M7_RETROSPECTIVE_APPROVAL_2026-12-19.md`, SHA-256 `70056e017199c4aa90eacd736fc478c211db9a31a4dd68cf9919ecdc83c97fa2`). Status: Retrospectively approved — as built. **Formally closed: yes, 2026-12-19** (`FORMAL_CLOSURE_RECORD_M1-M5_2026-12-19.md`) |

## M5 — Read-only File Discovery

| # | Field | Record |
|---|---|---|
| 1 | Module identity | M5 Read-only File Discovery; as built in `4fdf0a7`. Built under an experimental bypass: Owner decisions F-1 to F-8, 2026-12-11 |
| 2 | Package identity | Not assigned |
| 3 | As-built specification | `specifications/M5_AS_BUILT_SPECIFICATION.md`, SHA-256 `c3c024b771f0acba072d37acc5e478586bd76ef5e831df9d22f7bc66dec2d0e8`. **Retrospective, written 2026-12-19, not approved** |
| 4 | Implementation files | 17 files, each with its SHA-256, in `M1-M7_IMPLEMENTATION_FILES_SHA256.md`. Source: `source/M5_SOURCE_4fdf0a7.zip`, SHA-256 `d7f3845e72d5eda7d26c7df77073e1541bd60c75a631b1f2d13b97b13555739b` |
| 5 | Provenance evidence | `docs/provenance/M5-FILE-DISCOVERY.md`, SHA-256 at the as-built commit `f8ac6e0623a04c53a4e1accf59e32a92e4164ca14a0124dd9f9c33393b8041b5` |
| 6 | Automated test results | **Shared run for M1 to M5 (2026-12-11), clean export:** 801 passed; validator 0 and provenance 0 findings. The executed log of that run is not on file. **New run on 2026-12-19 (retrospective):** this module's tests **67 passed, 0 failed, 0 skipped**; full suite at `4fdf0a7` 801 passed, 0 failed (`evidence/RETROSPECTIVE_TEST_RUN_2026-12-19.md`, with full logs). Static source check of 2026-12-19 (retrospective): 6 source files, 49 functions, **0 findings** |
| 7 | Manual acceptance evidence | "M5 has passed my Windows owner acceptance testing." (2026-12-11), quoted in `M1-M5_EVIDENCE_INDEX_r2.md` §4. **Confirmed by the Owner on 2026-12-19 as accurate, as evidence of earlier acceptance only** (`evidence/OWNER_CONFIRMATION_M1-M5_ACCEPTANCE_STATEMENTS_2026-12-19.md`, SHA-256 `68a2f6c88820d3e97fc4cee0d1171f72a70c23f3f65081344d2184dc67549ae8`). **Test steps and results: missing** |
| 8 | Defects, limitations, exceptions | Read-only; names only; manual re-indexing; no file opening |
| – | Gates of §4.5 not passed | Specification approval, G1, G2 |
| 9 | Architecture Authority's disposition | **APPROVED**, as relayed by the Project Owner on 2026-12-19 (`AA_RULING_RECORD_M1-M7_RETROSPECTIVE_REVIEW_2026-12-19.md`, SHA-256 `194961bcce07aa41c4be9897f1e9d999643d0a6e2aa8989b0c4b51fe7008d211`) |
| 10 | Project Owner's decision | **APPROVED**, 2026-12-19 (`OWNER_DECISION_RECORD_M1-M7_RETROSPECTIVE_APPROVAL_2026-12-19.md`, SHA-256 `70056e017199c4aa90eacd736fc478c211db9a31a4dd68cf9919ecdc83c97fa2`). Status: Retrospectively approved — as built. **Formally closed: yes, 2026-12-19** (`FORMAL_CLOSURE_RECORD_M1-M5_2026-12-19.md`) |

## M6 — Blender Integration (CREATE)

| # | Field | Record |
|---|---|---|
| 1 | Module identity | M6 Blender Integration (CREATE); as built in `c2779a5` and `b1d0ecb`. Built under an experimental bypass: Owner decisions OD-1 to OD-11; r11 change authorized separately, 2026-12-11 |
| 2 | Package identity | Not assigned |
| 3 | As-built specification | `specifications/M6_AS_BUILT_SPECIFICATION.md`, SHA-256 `1ae541e17e3a2a516251714a419074794770a11a378a2c2a72c6d646fa20369a`. **Retrospective, written 2026-12-19, not approved** |
| 4 | Implementation files | 36 files, each with its SHA-256, in `M1-M7_IMPLEMENTATION_FILES_SHA256.md`. Source: `source/M6_SOURCE_b1d0ecb.zip`, SHA-256 `3f3492a9a715709be42b1f8dbc8a916c33d9fff50657f4f540f51ececccc917c` |
| 5 | Provenance evidence | `docs/provenance/M6-BLENDER-INTEGRATION.md`, SHA-256 at the as-built commit `8bbece08ff71857618b08bad669f8dbb2d4347000f13c0b3c22a822c8ab08554` |
| 6 | Automated test results | 959 passed at `b1d0ecb`, of which 142 in the M6 test folders; 926 at `c2779a5`; clean export; validator 0 and provenance 0 findings; 2,000 of 2,000 marker races correct. The figures are recorded in reports; the full executed log is not on file. **New run on 2026-12-19 (retrospective):** this module's tests **343 passed, 0 failed, 0 skipped**; full suite at `b1d0ecb` 959 passed, 0 failed (`evidence/RETROSPECTIVE_TEST_RUN_2026-12-19.md`, with full logs). Static source check of 2026-12-19 (retrospective): 16 source files, 159 functions, **10 findings** |
| 7 | Manual acceptance evidence | First acceptance 2026-12-11 (`PO_M6_ACCEPTANCE_RESULTS_2026-12-11.md`). After r11: **8 of 8 live tests passed** on Blender 5.1.2. Tests 3 and 4 rest on the Owner's confirmation only |
| 8 | Defects, limitations, exceptions | **Deviation found in this review: 10 functions in the Blender add-on have no complete type hints** (Definition of Done §3). Still so today. Also: CREATE only, Blender 5.1.x; objects can overlap; Edit Mode undo untested; withdrawn files not cleaned up; add-on reload can give "outcome unknown" |
| – | Gates of §4.5 not passed | Specification approval, G1, G2 |
| 9 | Architecture Authority's disposition | **APPROVED WITH CONDITIONS**, as relayed by the Project Owner on 2026-12-19 (`AA_RULING_RECORD_M1-M7_RETROSPECTIVE_REVIEW_2026-12-19.md`, SHA-256 `194961bcce07aa41c4be9897f1e9d999643d0a6e2aa8989b0c4b51fe7008d211`). **Condition:** the ten type hints are corrected before final V1 release |
| 10 | Project Owner's decision | **APPROVED WITH CONDITIONS**, 2026-12-19 (`OWNER_DECISION_RECORD_M1-M7_RETROSPECTIVE_APPROVAL_2026-12-19.md`, SHA-256 `70056e017199c4aa90eacd736fc478c211db9a31a4dd68cf9919ecdc83c97fa2`). **Condition:** the ten incomplete type hints are corrected before final V1 release. State: open. Status: Retrospectively approved — as built. **Formally closed: no** |

## M7 — Godot Integration

| # | Field | Record |
|---|---|---|
| 1 | Module identity | M7 Godot Integration; as built in `0f6bfcc`. Built under an experimental bypass: Owner decisions M7-D1 to M7-D5, 2026-12-11 |
| 2 | Package identity | **`GD-001`** |
| 3 | As-built specification | `specifications/M7_AS_BUILT_SPECIFICATION.md`, SHA-256 `4c023cbbd85ecaa73e1ed560653c8a006eb83aedd5dc4c7fcbc26e156c05cd7e`. **Retrospective, written 2026-12-19, not approved** |
| 4 | Implementation files | 15 files, each with its SHA-256, in `M1-M7_IMPLEMENTATION_FILES_SHA256.md`. Source: `source/M7_SOURCE_0f6bfcc.zip`, SHA-256 `ce164c1150aaed34f75b46c24285dc98e8e996f0e05d1c9eef6ade1d296768c0` |
| 5 | Provenance evidence | `docs/provenance/M7-GODOT-INTEGRATION.md`, SHA-256 at the as-built commit `6a8eac6210ef58ee378d06f5695e17adb5dd278e6f3b0dda25afa85ad39b2440` |
| 6 | Automated test results | 1,011 passed, working tree and clean export; validator 0 and provenance 0 findings. The figures are recorded in a report; the full executed log is not on file. **New run on 2026-12-19 (retrospective):** this module's tests **223 passed, 0 failed, 0 skipped**; full suite at `0f6bfcc` 1011 passed, 0 failed (`evidence/RETROSPECTIVE_TEST_RUN_2026-12-19.md`, with full logs). Static source check of 2026-12-19 (retrospective): 4 source files, 46 functions, **0 findings** |
| 7 | Manual acceptance evidence | **7 of 7 live tests passed** on Godot 4.7, 2026-12-11 (`M7_MANUAL_TEST_RESULTS.md`). Test 7 rests on the Owner's confirmation only |
| 8 | Defects, limitations, exceptions | One configured project; a later crash is not seen; a second request opens a second window; Godot 3.x untested |
| – | Gates of §4.5 not passed | Specification approval, G2. **G1 was granted on 2026-12-11** |
| 9 | Architecture Authority's disposition | **APPROVED**, as relayed by the Project Owner on 2026-12-19 (`AA_RULING_RECORD_M1-M7_RETROSPECTIVE_REVIEW_2026-12-19.md`, SHA-256 `194961bcce07aa41c4be9897f1e9d999643d0a6e2aa8989b0c4b51fe7008d211`) |
| 10 | Project Owner's decision | **APPROVED**, 2026-12-19 (`OWNER_DECISION_RECORD_M1-M7_RETROSPECTIVE_APPROVAL_2026-12-19.md`, SHA-256 `70056e017199c4aa90eacd736fc478c211db9a31a4dd68cf9919ecdc83c97fa2`). Status: Retrospectively approved — as built. **Formally closed: yes, 2026-12-19** (`FORMAL_CLOSURE_RECORD_M7_GD-001_2026-12-19.md`) |

## Evidence gaps and their state

| # | Modules | Missing | What can be done |
|---|---|---|---|
| 1 | M1 to M5 | A separate test result for each module | **Supplied on 2026-12-19** by a new run. Separate results from December 11 do not exist |
| 2 | M1 to M7 | Full executed test logs | **New logs supplied on 2026-12-19.** The old logs stay missing |
| 3 | M1 to M5 | Confirmation of the quoted acceptance statements | **Supplied on 2026-12-19.** It is evidence only, not an approval or closure |
| 4 | M1 to M5 | The original implementation reports and manual test steps | Not found. They stay missing |
| 5 | M1 to M3 | The exact file versions accepted first (6, 5 and 4 files) | Not in Git. They stay missing |
| 6 | M1 to M6: G1; M1 to M7: G2 | These gates | They were not granted. They stay recorded as not passed |
| 7 | M6, M7 | Adopted register rows R-18 to R-26 | **R-25 and R-26 approved by the Owner on 2026-12-19;** placement pending. R-18 to R-24 (M6): a separate Owner decision |

## Questions put to the Architecture Authority

For each module, please give the Architecture, Documentation, Code and Testing review result (A-4 §4.7) and **one disposition**: approved, approved with conditions, or not approved. Please also say whether M6's missing type hints are acceptable as a recorded deviation, or need a correction through a package under §4.5.
