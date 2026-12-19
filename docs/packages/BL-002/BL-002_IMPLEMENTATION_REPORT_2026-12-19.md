# BL-002 — Implementation Report (2026-12-19)

**Revision 3** (revision 1 is kept in `report_r1\`; revision 2, SHA-256 `a3f5fd1c8069034668524a1a98aa07579e4d5247736b9a7ee2133a9b2f1962d2`, in `report_r2\`). It adds the Authority's required correction to the BL-002 test (§6).

**Status:** implemented and verified by Claude (A-6). **T-7 passed. The Authority's final review: approved with one required correction, now applied. Not committed; not yet accepted by the Project Owner.** Specification v0.1.1 (`b4e4e55238f0ec66a3f7cb3bf4de6a88469b414f5c03f86c554ca77d47dc9c80`). Baseline `f5fc7e07dc76b41f1d1fdde8e5933c893ef40041`.

## 1. Files (exactly the five approved)

| File | SHA-256 |
|---|---|
| `integrations/blender/addon/kyron_bridge/adapter.py` | `905c994d15c4e989e1512279554cba729830113f613d4cff0bde94ccb023ade8` |
| `integrations/blender/addon/kyron_bridge/bridge_server.py` | `8fbd35291a91fbba82f9f3e9329f90edaa0bd26343e031f8a8334a03d23ce004` |
| `integrations/blender/addon/kyron_bridge/executors/create.py` | `43b4c01b93a84c83cf92c9a7305d86855f6af0011d447dde3b3f8d541c86aa56` |
| `tests/integrations/test_blender_addon.py` | `da71a68463092591d9d373d36f72acf45fc4e38affc47e5ac7df4358de94255d` |
| `docs/provenance/BL-002-BLENDER-TYPE-HINTS.md` | `1e19f71d6deb8735dac4c3475577446654c4163414b2d3d16fc114735c996a5e` |

The full difference is in `evidence/BL-002_CHANGES.diff`.

## 2. Results

| # | Check | Result |
|---|---|---|
| T-1 | New test on the unchanged add-on | **Failed as required**, naming exactly the ten functions; the other 23 tests passed |
| T-2 | New test after the change | Passed; 24 of 24 in the file |
| T-3 | Code without hints and the import, before and after | Identical in all three files |
| T-4 | Full suite, working tree | **First run: 1 failed, 2,044 passed** (§3). **Second run: 2,045 passed** |
| T-5 | Architecture validator; provenance check | 0 findings each |
| T-6 | Clean copy: full suite and both checks | 2,045 passed; 0 findings each |
| T-7 | Owner's check in Blender 5.1.x | **PASSED**, 2026-12-19, confirmed by the Project Owner: the red cube was created, and one Ctrl+Z removed it (`evidence/OWNER_CONFIRMATION_T-7_2026-12-19.md`) |
| Final rerun | After T-7, on the same five files | 24 of 24 in the add-on test file; full suite **2,045 passed**; both validators 0 findings |

All test runs used separate temporary data folders. KYRON's real data was unchanged after the first full runs.

## 3. The failure in the first T-4 run

- **Test:** `tests/eren/ai/test_runtime.py::test_t11_ai_json_timeout_300_does_not_change_the_60_s_loading_limit`, part of the closed package AI-011. BL-002 changes nothing it uses.
- **What happened:** the remaining time was calculated as 60.000000000000455 s. The test allows at most 60.
- **Cause, confirmed by calculation:** decimal rounding. Adding 60 to the clock value and subtracting it again can give slightly more than 60 only while the Windows clock counter is in the last minute before a power of two, here 4,096 s. In that minute it happened in about 25% of calculated cases, with exactly the excess seen; just before and after it, never. The failed run covered clock values 4053 to 4153 s. The second run started at 4171 s.
- **Effect on KYRON:** none of practical importance; the excess is less than a billionth of a second.
- **Treatment:** not changed here, because it is outside BL-002's scope. The test can fail again, rarely. It should be handled before final V1 release through its own authorization.

## 4. The add-on used for T-7

`kyron_bridge.zip`, SHA-256 `f28ca85dbeba11096973f872ebbab421ea629842da670301945ed0608f89a056`. It differed from the version installed before only in the three changed files. The add-on installed now is identical to it.

## 5. Open

The Authority's confirmation that the correction is applied, the Owner's acceptance of the package (T-7 is a test result, not that acceptance), placement of the records and register rows, commit, and closure of BL-002 and M6.

## 6. The Authority's required correction (2026-12-19)

**Ruling:** approved with required correction (`AA_RULING_RECORD_BL-002_FINAL_REVIEW_2026-12-19.md`, SHA-256 `f07e3e62a5261d26c3dbb562f8106fcae66666c21e3f586a200fb2c367066e4f`).
**Required:** the test must verify the exact hints of specification v0.1.1, not only that hints exist.
**Changed:** only `test_bl002_functions_have_complete_type_hints` and its table of expected hints, in `tests/integrations/test_blender_addon.py` (before: `62c279f3195aceeb6e33a7c89bb9490fcc8749705003e25cd9f6f73a8bf06635`). The specification needed no change: FR-4 already asks for the hints "required by FR-2". The expected values were compared with FR-2 and are equal for all ten functions.

| # | Check | Result |
|---|---|---|
| C-1 | Corrected test on the original add-on | **Failed as required**, naming all ten functions |
| C-2 | One wrong or missing hint in each of the ten functions, in a temporary copy | **All ten caught.** Correct hints pass. Another function without hints is ignored, as FR-4 requires |
| C-3 | Add-on test file | 24 of 24 passed |
| C-4 | Full suite and both validators, working tree | **2,045 passed**; 0 findings each |
| C-5 | Full suite and both validators, clean copy | **2,045 passed**; 0 findings each |

**Production files:** the three add-on files and the provenance record are unchanged since T-7, so T-7 and `kyron_bridge.zip` stay valid. The results in §2 were obtained with the earlier form of the test and are kept as they were.
