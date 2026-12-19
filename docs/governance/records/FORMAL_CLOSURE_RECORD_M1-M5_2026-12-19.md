# Formal Closure Record — M1, M2, M3, M4 and M5 (2026-12-19)

> **M1 TO M5 ARE FORMALLY CLOSED BY THE PROJECT OWNER, 2026-12-19. M6 AND M7 ARE NOT CLOSED.**

**Recorded by:** Claude (A-6). Claude records; it does not decide. **Not placed in the repository yet.**

## 1. Project Owner's closure decision (verbatim, 2026-12-19)

~~~~text
I formally close M1, M2, M3, M4 and M5 as built, with all recorded gaps, historical limitations and evidence exceptions carried forward.
This closure does not:

* Change historical G1/G2 status.
* Authorize new implementation.
* Authorize a merge, push or release.
* Close M6 or M7.

Prepare and verify the formal closure records for M1–M5.
Do not commit, merge or push. Stop after preparing the records and report the final hashes.
~~~~

## 2. Basis

| Document | SHA-256 |
|---|---|
| A-4 §4.5A, revision 0.4, item 8 (`docs/governance/amendments/A-4_AMENDMENT_4.5A_M1-M7_RETROSPECTIVE_REVIEW.md`) | `5f5a3202338933291caaf4e65e24c1aef7816acbbba202424d33e4490d43cd9a` |
| `M1-M7_CONSOLIDATED_REVIEW_RECORD.md`, revision 6 | `49cfb04ea822e5b033ea127ba1729d9015a71b484666cb34e3da610ef413a345` |
| `OWNER_DECISION_RECORD_M1-M7_RETROSPECTIVE_APPROVAL_2026-12-19.md` | `70056e017199c4aa90eacd736fc478c211db9a31a4dd68cf9919ecdc83c97fa2` |
| `AA_RULING_RECORD_M1-M7_RETROSPECTIVE_REVIEW_2026-12-19.md` | `194961bcce07aa41c4be9897f1e9d999643d0a6e2aa8989b0c4b51fe7008d211` |
| `evidence/OWNER_CONFIRMATION_M1-M5_ACCEPTANCE_STATEMENTS_2026-12-19.md` | `68a2f6c88820d3e97fc4cee0d1171f72a70c23f3f65081344d2184dc67549ae8` |

**Repository at closure:** `experimental/m1-m6`, `6802c3e42917c4fdeaef85ac221e62ae53f898a8`. As-built commit of all five: `4fdf0a7253d51a46b7c2efa1f38d0f7d53c87177`.

## 3. The five closures, each recorded separately

### M1 — Boot and Foundation: FORMALLY CLOSED, 2026-12-19

| Field | Record |
|---|---|
| Package ID | Not assigned |
| Authority's disposition | Approved, as relayed 2026-12-19 |
| Owner's retrospective approval | Approved, 2026-12-19 |
| Gates of §4.5, as history | **G1, G2 and specification approval were not granted.** Closure does not change this |
| As-built specification | `specifications/M1_AS_BUILT_SPECIFICATION.md`, SHA-256 `5286d5689ced5cec69faadd032e050a918a8e6d415144c04aad3d0c789c10dcd` |
| Implementation files | 26 files, each with its SHA-256, in `M1-M7_IMPLEMENTATION_FILES_SHA256.md`. Source: `source/M1_SOURCE_4fdf0a7.zip`, SHA-256 `9dfebfc6eddd74fba2b1cda101f1afb5fe131d593a9b414ab6fe69480a646ab4` |
| Provenance | `docs/provenance/RT-004.md`, SHA-256 at the as-built commit `5dcb443870312028b0ac059e8fe5983b48f1b0faf901dd4186bb065ff9a51497` |
| Automated tests | **Shared run for M1 to M5 (2026-12-11), clean export:** 801 passed; validator 0 and provenance 0 findings. The executed log of that run is not on file. **New run on 2026-12-19 (retrospective):** this module's tests **95 passed, 0 failed, 0 skipped**; full suite at `4fdf0a7` 801 passed, 0 failed (`evidence/RETROSPECTIVE_TEST_RUN_2026-12-19.md`, with full logs). Static source check of 2026-12-19 (retrospective): 5 source files, 32 functions, **0 findings** |
| Manual acceptance | "M1 Boot & Foundation: Owner-tested and accepted." (2026-12-10), quoted in `M1-M5_EVIDENCE_INDEX_r2.md` §4. **Confirmed by the Owner on 2026-12-19 as accurate, as evidence of earlier acceptance only** (`evidence/OWNER_CONFIRMATION_M1-M5_ACCEPTANCE_STATEMENTS_2026-12-19.md`, SHA-256 `68a2f6c88820d3e97fc4cee0d1171f72a70c23f3f65081344d2184dc67549ae8`). **Test steps and results: missing** |
| Limitations carried forward | No splash screen; one theme. 6 files were changed by M2 to M5 before the first commit, so the version accepted first is not in Git |

### M2 — Desktop UI Core: FORMALLY CLOSED, 2026-12-19

| Field | Record |
|---|---|
| Package ID | Not assigned |
| Authority's disposition | Approved, as relayed 2026-12-19 |
| Owner's retrospective approval | Approved, 2026-12-19 |
| Gates of §4.5, as history | **G1, G2 and specification approval were not granted.** Closure does not change this |
| As-built specification | `specifications/M2_AS_BUILT_SPECIFICATION.md`, SHA-256 `7dc7ee9ab381fb6f29d56d4a991e400ec7602e508710bbc4f9400323eb768071` |
| Implementation files | 20 files, each with its SHA-256, in `M1-M7_IMPLEMENTATION_FILES_SHA256.md`. Source: `source/M2_SOURCE_4fdf0a7.zip`, SHA-256 `67269ba2d615a3c2271c6c83d17656e3044a80747fd8bae45dcbbd9a83930487` |
| Provenance | `docs/provenance/M2-DESKTOP-UI-CORE.md`, SHA-256 at the as-built commit `2ec4c5a3092e47e9e33eff37dc9a0cee4a00735807f1aae1b318a7ca0e61843f` |
| Automated tests | **Shared run for M1 to M5 (2026-12-11), clean export:** 801 passed; validator 0 and provenance 0 findings. The executed log of that run is not on file. **New run on 2026-12-19 (retrospective):** this module's tests **128 passed, 0 failed, 0 skipped**; full suite at `4fdf0a7` 801 passed, 0 failed (`evidence/RETROSPECTIVE_TEST_RUN_2026-12-19.md`, with full logs). Static source check of 2026-12-19 (retrospective): 9 source files, 23 functions, **0 findings** |
| Manual acceptance | "M2 Desktop UI Core: Owner-tested and accepted." (2026-12-10), quoted in `M1-M5_EVIDENCE_INDEX_r2.md` §4. **Confirmed by the Owner on 2026-12-19 as accurate, as evidence of earlier acceptance only** (`evidence/OWNER_CONFIRMATION_M1-M5_ACCEPTANCE_STATEMENTS_2026-12-19.md`, SHA-256 `68a2f6c88820d3e97fc4cee0d1171f72a70c23f3f65081344d2184dc67549ae8`). **Test steps and results: missing** |
| Limitations carried forward | Only Home has content. 5 files were changed by M3 to M5 before the first commit |

### M3 — EREN Core and Facade: FORMALLY CLOSED, 2026-12-19

| Field | Record |
|---|---|
| Package ID | Not assigned |
| Authority's disposition | Approved, as relayed 2026-12-19 |
| Owner's retrospective approval | Approved, 2026-12-19 |
| Gates of §4.5, as history | **G1, G2 and specification approval were not granted.** Closure does not change this |
| As-built specification | `specifications/M3_AS_BUILT_SPECIFICATION.md`, SHA-256 `a6bcec0124ee8fa7039e6358d51a294ce62bcc829fe2f29c73bfd439d8227320` |
| Implementation files | 36 files, each with its SHA-256, in `M1-M7_IMPLEMENTATION_FILES_SHA256.md`. Source: `source/M3_SOURCE_4fdf0a7.zip`, SHA-256 `66e6f1ea5dfb3bd9ec0083a65727fd7fcd95a9ab2212f642d8ab1994be5c8413` |
| Provenance | `docs/provenance/M3-EREN-CORE-FACADE.md`, SHA-256 at the as-built commit `610202df4d0357c8a26886896328943c36796bfaaf02b6ccfd1bd5ba5af5bfad`; today `f4e2852db3334156e0545bef598f872d7250d66a5078a2cf2c0da6e48fc192d8` (changed by a later module) |
| Automated tests | **Shared run for M1 to M5 (2026-12-11), clean export:** 801 passed; validator 0 and provenance 0 findings. The executed log of that run is not on file. **New run on 2026-12-19 (retrospective):** this module's tests **188 passed, 0 failed, 0 skipped**; full suite at `4fdf0a7` 801 passed, 0 failed (`evidence/RETROSPECTIVE_TEST_RUN_2026-12-19.md`, with full logs). Static source check of 2026-12-19 (retrospective): 10 source files, 84 functions, **0 findings** |
| Manual acceptance | "M3 EREN Core / Facade has passed my Windows owner acceptance testing." (2026-12-10), quoted in `M1-M5_EVIDENCE_INDEX_r2.md` §4. **Confirmed by the Owner on 2026-12-19 as accurate, as evidence of earlier acceptance only** (`evidence/OWNER_CONFIRMATION_M1-M5_ACCEPTANCE_STATEMENTS_2026-12-19.md`, SHA-256 `68a2f6c88820d3e97fc4cee0d1171f72a70c23f3f65081344d2184dc67549ae8`). **Test steps and results: missing** |
| Limitations carried forward | Negated requests were understood as commands at this commit (corrected by M6); misspellings are not understood. 4 files were changed by M4 and M5 before the first commit |

### M4 — Mission Manager: FORMALLY CLOSED, 2026-12-19

| Field | Record |
|---|---|
| Package ID | Not assigned |
| Authority's disposition | Approved, as relayed 2026-12-19 |
| Owner's retrospective approval | Approved, 2026-12-19 |
| Gates of §4.5, as history | **G1, G2 and specification approval were not granted.** Closure does not change this |
| As-built specification | `specifications/M4_AS_BUILT_SPECIFICATION.md`, SHA-256 `82cefe13b4cc423e35c9ba9b9f62f1e4e4eea6103161f620fce7a81fc90b03e9` |
| Implementation files | 20 files, each with its SHA-256, in `M1-M7_IMPLEMENTATION_FILES_SHA256.md`. Source: `source/M4_SOURCE_4fdf0a7.zip`, SHA-256 `d27d52ec7a4dd076340deb7c80de9c91e525dbdac02099df5067591d699a016a` |
| Provenance | `docs/provenance/M4-MISSION-MANAGER.md`, SHA-256 at the as-built commit `1f9234915200a3bb2ae9d0e8a48562e7b8631334bf300f6316dc3503eb3a8d88` |
| Automated tests | **Shared run for M1 to M5 (2026-12-11), clean export:** 801 passed; validator 0 and provenance 0 findings. The executed log of that run is not on file. **New run on 2026-12-19 (retrospective):** this module's tests **117 passed, 0 failed, 0 skipped**; full suite at `4fdf0a7` 801 passed, 0 failed (`evidence/RETROSPECTIVE_TEST_RUN_2026-12-19.md`, with full logs). Static source check of 2026-12-19 (retrospective): 6 source files, 50 functions, **0 findings** |
| Manual acceptance | "M4 has passed my Windows owner testing." (2026-12-11), quoted in `M1-M5_EVIDENCE_INDEX_r2.md` §4. **Confirmed by the Owner on 2026-12-19 as accurate, as evidence of earlier acceptance only** (`evidence/OWNER_CONFIRMATION_M1-M5_ACCEPTANCE_STATEMENTS_2026-12-19.md`, SHA-256 `68a2f6c88820d3e97fc4cee0d1171f72a70c23f3f65081344d2184dc67549ae8`). **Test steps and results: missing** |
| Limitations carried forward | Built while the ADR-002 gate (D-1) and the ADR-005 review (D-2) were bypassed; both settled later. A cancelled queued mission was not saved at once (corrected by M6) |

### M5 — Read-only File Discovery: FORMALLY CLOSED, 2026-12-19

| Field | Record |
|---|---|
| Package ID | Not assigned |
| Authority's disposition | Approved, as relayed 2026-12-19 |
| Owner's retrospective approval | Approved, 2026-12-19 |
| Gates of §4.5, as history | **G1, G2 and specification approval were not granted.** Closure does not change this |
| As-built specification | `specifications/M5_AS_BUILT_SPECIFICATION.md`, SHA-256 `c3c024b771f0acba072d37acc5e478586bd76ef5e831df9d22f7bc66dec2d0e8` |
| Implementation files | 17 files, each with its SHA-256, in `M1-M7_IMPLEMENTATION_FILES_SHA256.md`. Source: `source/M5_SOURCE_4fdf0a7.zip`, SHA-256 `d7f3845e72d5eda7d26c7df77073e1541bd60c75a631b1f2d13b97b13555739b` |
| Provenance | `docs/provenance/M5-FILE-DISCOVERY.md`, SHA-256 at the as-built commit `f8ac6e0623a04c53a4e1accf59e32a92e4164ca14a0124dd9f9c33393b8041b5` |
| Automated tests | **Shared run for M1 to M5 (2026-12-11), clean export:** 801 passed; validator 0 and provenance 0 findings. The executed log of that run is not on file. **New run on 2026-12-19 (retrospective):** this module's tests **67 passed, 0 failed, 0 skipped**; full suite at `4fdf0a7` 801 passed, 0 failed (`evidence/RETROSPECTIVE_TEST_RUN_2026-12-19.md`, with full logs). Static source check of 2026-12-19 (retrospective): 6 source files, 49 functions, **0 findings** |
| Manual acceptance | "M5 has passed my Windows owner acceptance testing." (2026-12-11), quoted in `M1-M5_EVIDENCE_INDEX_r2.md` §4. **Confirmed by the Owner on 2026-12-19 as accurate, as evidence of earlier acceptance only** (`evidence/OWNER_CONFIRMATION_M1-M5_ACCEPTANCE_STATEMENTS_2026-12-19.md`, SHA-256 `68a2f6c88820d3e97fc4cee0d1171f72a70c23f3f65081344d2184dc67549ae8`). **Test steps and results: missing** |
| Limitations carried forward | Read-only; names only; manual re-indexing; no file opening |

## 4. Gaps and exceptions carried forward with the closure

1. G1, G2 and specification approval were never granted for M1 to M5.
2. The original implementation reports, manual test steps and test logs are not on file.
3. Some file versions first accepted by the Owner are not in Git: 6 files of M1, 5 of M2 and 4 of M3.
4. The as-built specifications and the separate test results were made on 2026-12-19, after the implementation.
5. The Authority's ruling is on file as one relayed disposition for each module, without its full text or separate Architecture, Documentation, Code and Testing results (Definition of Done §9).
6. No package ID is assigned.

## 5. Modules not closed

| Module | State |
|---|---|
| **M6** Blender Integration (CREATE) | Approved with conditions. **Open** until the ten incomplete type hints in the Blender add-on are corrected. Register rows R-18 to R-24 also need a decision |
| **M7** Godot Integration (`GD-001`) | Approved. **Open** until the Owner decides register rows R-25 and R-26. G1 granted 2026-12-11; G2 not granted |

## 6. Effect and limits

- The records of M1 to M5 as built are final. A later change needs a new package. Changes already made by later packages stay covered by those packages' own approvals.
- This closure does not change historical G1 or G2 status, authorize new implementation, or authorize a merge, push or release.
- No commit is authorized by this record.
