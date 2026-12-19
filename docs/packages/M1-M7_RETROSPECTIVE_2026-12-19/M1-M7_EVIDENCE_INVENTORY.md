# M1 to M7 — Evidence Inventory, Governance Status and Missing Evidence

**Prepared by:** Claude (A-6), 2026-12-19, read-only, at `dead99ee1846807b60bbb6cd9ae94f8b327055c9`. **This is an inventory. It approves and decides nothing.**
Paths starting with `docs/` are in the repository. The others are under `KYRON_Review\`. The full hashes are in §5.

## 1. Governance status by module

| Module | Package ID | Specification | G1 | G2 | Authority review of the module | Owner's hands-on acceptance | Formal approval or closure |
|---|---|---|---|---|---|---|---|
| **M1** Boot and Foundation | Not assigned (`RT-004` proposed) | v1.0.3, draft, not approved | None | None | None on file | Stated 2026-12-10 | **None** |
| **M2** Desktop UI Core | Not assigned | **None** | None | None | None on file | Stated 2026-12-10 | **None** |
| **M3** EREN Core and Facade | Not assigned | **None** | None | None | None on file | Stated 2026-12-10 | **None** |
| **M4** Mission Manager | Not assigned | **None** | None | None | None on file for the module; its executor contract was reviewed (ADR-005 r9 and r11) | Stated 2026-12-11 | **None** |
| **M5** Read-only File Discovery | Not assigned | **None** | None | None | None on file | Stated 2026-12-11 | **None** |
| **M6** Blender CREATE | Not assigned (`BL-001` proposed) | v0.1.0, draft, not approved | None | None | Contract r11 adopted 2026-12-11; no disposition of the module | 2026-12-11, recorded | **None** |
| **M7** Godot | **`GD-001`** | v0.1.0, draft, not approved | **Granted 2026-12-11**, under the bypass | Not granted | None on file | 2026-12-11, 7 of 7 | **None** |

**Owner acceptance is not formal approval.** All seven were accepted as experimental work.

## 2. Evidence by module

The file lists, with a SHA-256 for every file, are in `M1-M7_IMPLEMENTATION_FILES_SHA256.md`.

| Module | As-built commit | Files | Source and assets / tests / documents | Files changed by later modules or packages | Provenance record in `docs/provenance/` |
|---|---|---|---|---|---|
| M1 | `4fdf0a7` | 26 | 5 / 9 / 12 | 6 | `RT-004.md` |
| M2 | `4fdf0a7` | 20 | 10 / 9 / 1 | 2 | `M2-DESKTOP-UI-CORE.md` |
| M3 | `4fdf0a7` | 36 | 22 / 13 / 1 | 11 | `M3-EREN-CORE-FACADE.md` |
| M4 | `4fdf0a7` | 20 | 6 / 13 / 1 | 11 | `M4-MISSION-MANAGER.md` |
| M5 | `4fdf0a7` | 17 | 6 / 10 / 1 | 0 | `M5-FILE-DISCOVERY.md` |
| M6 | `c2779a5`, `b1d0ecb` | 36 (21 added, 15 changed) | 16 / 18 / 2 | 8 | `M6-BLENDER-INTEGRATION.md` |
| M7 | `0f6bfcc` | 15 (5 added, 10 changed) | 5 / 7 / 3 | 9 | `M7-GODOT-INTEGRATION.md` |

M1 to M5 have 119 files of their own and two shared files, 121 in all. RT-001, the relocated runtime, passed its own G1 and G2 and is not part of this review.

### M1 Boot and Foundation
- **Authorization:** Owner instruction of 2026-12-10, a bypass for this module only (`RT-004.md`).
- **Specification:** `docs/packages/RT-004/`, 11 files, v1.0.3. It lists package ID, gate model and Coding Standard questions as not resolved at that time.
- **Automated tests:** shared run with M2 to M5: **801 passed**, validator 0 and provenance 0 findings, from a clean export of `4fdf0a7`.
- **Manual acceptance:** Owner statements quoted in the evidence index: "M1 Boot & Foundation: Owner-tested and accepted."
- **Limitations:** 6 of its files were changed by M2 to M5 before the first commit.

### M2 Desktop UI Core
- **Authorization:** Owner instruction of 2026-12-10, M2 only.
- **Automated tests:** the same shared run.
- **Manual acceptance:** "M2 Desktop UI Core: Owner-tested and accepted."
- **Limitations:** 5 of its files were changed by M3 to M5 before the first commit. Icons and animations beyond the existing elements are deferred to V2 (Addendum C).

### M3 EREN Core and Facade
- **Authorization:** Owner instruction of 2026-12-10, M3 only.
- **Automated tests:** the same shared run. It includes a comparison with recorded output of the original Brain.
- **Manual acceptance:** "M3 EREN Core / Facade has passed my Windows owner acceptance testing."
- **Limitations:** 4 of its files were changed by M4 and M5 before the first commit. Misspelled requests are not understood (routing test of 2026-12-19; Addendum C §3 covers the future work).

### M4 Mission Manager
- **Authorization:** decisions D-1 to D-6 of 2026-12-10.
- **Automated tests:** the same shared run.
- **Manual acceptance:** "M4 has passed my Windows owner testing."
- **Exceptions:** built while the ADR-002 routing gate (D-1) and the ADR-005 contract review (D-2) were bypassed. Both were settled later: ADR-005 r9 on 2026-12-11, and the ADR-001 and ADR-002 addenda on 2026-12-12. M6 aligned the registry with r9.

### M5 Read-only File Discovery
- **Authorization:** decisions F-1 to F-8 of 2026-12-11.
- **Automated tests:** the same shared run.
- **Manual acceptance:** "M5 has passed my Windows owner acceptance testing."
- **Limitations by decision:** read-only; no file opening; manual re-indexing; Home panel only (Addendum C).

### M6 Blender CREATE
- **Authorization:** decisions OD-1 to OD-11, with the experimental bypass OD-8; the r11 change authorized separately on 2026-12-11.
- **Specification:** `BL-001_SPECIFICATION_DRAFT.md` describes commit `c2779a5` only. **It does not describe the r11 change in `b1d0ecb`.**
- **Automated tests:** 926 passed at `c2779a5`; **959 passed** at `b1d0ecb`; validator 0 and provenance 0 findings; 2,000 of 2,000 marker races correct.
- **Manual acceptance:** first acceptance recorded; after r11, **8 of 8 live tests passed** on Blender 5.1.2. Tests 3 and 4 (undo) rest on the Owner's confirmation only.
- **Limitations:** CREATE only; Blender 5.1.x; new objects can overlap existing ones; undo in Edit Mode untested; withdrawn files are not cleaned up; reloading the add-on at the wrong moment gives "outcome unknown"; no protection against two KYRON processes at that time.

### M7 Godot (GD-001)
- **Authorization:** decisions M7-D1 to M7-D5, "Accept all", 2026-12-11: package ID and G1, under the bypass.
- **Automated tests:** **1,011 passed**, working tree and clean export; validator 0 and provenance 0 findings.
- **Manual acceptance:** **7 of 7 live tests passed** on Godot 4.7. Test 7 rests on the Owner's confirmation only.
- **Limitations:** one configured project; a crash after about 2 seconds is not seen; a second request opens a second window; Godot 3.x untested.

## 3. Missing evidence

**"Missing" means not found** in the repository or in `KYRON_Review\`.

| # | Modules | Missing | Can it be supplied? |
|---|---|---|---|
| G-1 | M2, M3, M4, M5 | Any specification | As an as-built specification, dated when written |
| G-2 | M1, M6, M7 | An approved specification. M6's draft also omits the r11 change | By review and correction of the drafts |
| G-3 | M1 to M6 | An assigned package ID | Only by the Owner's separate decision |
| G-4 | M1 to M6 | G1 | **No.** It did not happen; it stays recorded as missing |
| G-5 | M1 to M7 | G2 | **No.** As G-4 |
| G-6 | M1 to M7 | The Authority's Architecture, Documentation, Code and Testing reviews of the module | By the consolidated review |
| G-7 | M1 to M5 | The implementation reports that their provenance records cite | Not found as files |
| G-8 | M1 to M5 | A separate test result for each module | A new run per module, dated when run |
| G-9 | M1 to M5 | A list of the manual test steps and results. Only the Owner's statements exist, quoted in an index and not in a governance record | The Owner can confirm the statements today. The old steps cannot be reconstructed |
| G-10 | M1, M2, M3 | The exact file versions first accepted, where later modules changed them before the first commit (6, 5 and 4 files) | **No.** Only the final state is in Git |
| G-11 | M6, M7 | Approved register rows R-18 to R-26, which were proposed and never adopted | By the Owner's separate decision |
| G-12 | M1 to M5 | A recorded check against Coding Standard 0.3.5 for each module | By the consolidated review |

## 4. Present condition of the code

The validators were run today at `dead99e`: architecture validator 0 findings; provenance check 0 findings, 201 entries and 1,397 snapshot files verified. This shows the present state. **It is not evidence of the state when each module was accepted.** The test suite was not run.

## 5. Evidence files

| File | SHA-256 |
|---|---|
| `M6_Production_Readiness_2026-12-11\G_M1-M5_baseline_adoption\M1-M5_EVIDENCE_INDEX_r2.md` | `f709610b5829f8dff14b01d9f3a5fe3711374aa489f52a61f09d6c76aee73894` |
| `M6_Production_Readiness_2026-12-11\D_BL-001\BL-001_SPECIFICATION_DRAFT.md` | `ba53a4b43b280ee13897a10ecb0e124a356a32fc94b3648cebd788c83740794a` |
| `M6_Blender_Preparation_2026-12-11\PO_M6_DECISION_2026-12-11.md` | `c11d30c6405eef7b7c143a66e1da901edfb5d62206fdbdf69f36f689a19c1bb9` |
| `M6_Blender_Preparation_2026-12-11\PO_M6_ACCEPTANCE_RESULTS_2026-12-11.md` | `3c1fef00093521faa1927849243a1b151e3d38fabd1397a5db513f3f7e8ccb73` |
| `M6_Blender_Preparation_2026-12-11\M6_ACCEPTANCE_CLOSEOUT_2026-12-11.md` | `5d27a727ec087a3aca669cd27e84a92da1a702899dbb28c1c903870d6c55e584` |
| `M6_r11_Migration_2026-12-11\M6_R11_CLOSEOUT_REPORT.md` | `3620680db18e4303e61da89500a4a1209ec87fd44be9eb52d29c836cf72449d9` |
| `M6_r11_Migration_2026-12-11\M6_R11_FINAL_POST_TEST_VERIFICATION.md` | `d6930020cd9880c27c1003e5a7783b18874c158cd9b1fd411c8c063e4eba56e2` |
| `M6_r11_Migration_2026-12-11\evidence\KYRON_AA_DISPOSITION_M6_2026-12-11.md` | `aea56ad2299b927a071a872723200540af33ef2868d36a8b13fcae7952c07c1b` |
| `M7_Godot_Integration_2026-12-11\PO_M7_DECISION_2026-12-11.md` | `25f3253775b4225f07b6d7fdc3ea0745b681b6b9a4329be424c416383e4a21b4` |
| `M7_Godot_Integration_2026-12-11\GD-001_SPECIFICATION_DRAFT.md` | `bba3021a195085d498e96ee078d10522d53c60cb797a3d1dff297d63e967f8e5` |
| `M7_Godot_Integration_2026-12-11\M7_CLOSEOUT_REPORT.md` | `69f90ec98f8ec1f782fac230a26e7893df9f7b86811add6b028b47d4fccfcb8c` |
| `M7_Godot_Integration_2026-12-11\M7_MANUAL_TEST_RESULTS.md` | `fa62a5bcf15163067f14c7f7352303522fad832deda10bb7ccf23828314d55d8` |
