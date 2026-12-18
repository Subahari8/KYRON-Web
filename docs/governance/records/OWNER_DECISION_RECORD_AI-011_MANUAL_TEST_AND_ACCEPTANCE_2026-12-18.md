# Project Owner Decision Record — AI-011 Manual Test and Acceptance (2026-12-18)

**Recorded by:** Claude (A-6), at the Project Owner's instruction. Claude records; it does not decide.
**Package:** AI-011 "Local AI Runtime Management". Specification v0.1.5 (SHA-256 `94fc448123dc9ecd8b06ba1d51d765ffba1872c7e7dcadcc2db229baa32396fd`), approved 2026-12-18 (`OWNER_APPROVAL_RECORD_AI-011_STAGE2_G1_SPEC_2026-12-18.md`); G2 granted 2026-12-18 (`OWNER_DECISION_RECORD_AI-011_G2_2026-12-18.md`).

## 1. Project Owner's decisions (verbatim, 2026-12-18)

Acceptance:

~~~~text
I grant Project Owner acceptance of AI-011 with all documented limitations preserved. Do not commit, merge, push, or close the package. Prepare the separate implementation commit authorization request for my review.
~~~~

Implementation commit, in reply to `AI-011_IMPLEMENTATION_COMMIT_REQUEST_2026-12-18.md` (SHA-256 `1b5dd0492886085fa60ba43842229065d274ead32a51145184868908e34f19a4`):

~~~~text
Authorize the commit
~~~~

Open Item A correction (earlier the same day):

~~~~text
I authorize the targeted correction for Open Item A — READY-transition race only.
~~~~

## 2. Effect

- **AI-011 is accepted** by the Project Owner on 2026-12-18, **with the documented limitations in §4 preserved**.
- **Implementation commit made:** `3d403afd4a19e6f2f78db041842bce7d0a6a6766` on `experimental/m1-m6` (parent `ec02e15`, 21 files).
- **Not authorized by these decisions:** closure of AI-011, merge, push, tag and release. Each needs its own authorization.

## 3. Evidence

| Evidence | Result |
|---|---|
| Manual test | `AI-011_MANUAL_TEST_RESULTS_2026-12-18.md` (SHA-256 `3623c4a12ab40692bca8b83e47feba6c47fa2756e229657e08a022351ed8569b`): M-1 to M-17 on the pre-correction code, and the M-16 re-check on the corrected code (PASS) |
| Readiness | `AI-011_ACCEPTANCE_READINESS_REPORT_2026-12-18.md` (SHA-256 `134a3af0157763d4fa0cded10129b8ee1cd110c611415170e8197f8cfe0c21ee`): READY FOR PROJECT OWNER ACCEPTANCE WITH DOCUMENTED LIMITATIONS |
| Implementation report | `AI-011_IMPLEMENTATION_REPORT_2026-12-18.md` (SHA-256 `9462f4960327bb5231fc62c63df2f30a7503837e3e4bb2cc33f2d2ceb8613f4c`), incl. §9 (Open Item A correction) |
| Automated, committed tree `3d403af` | 1,921 passed; architecture validator 0 findings; provenance `--verify-snapshots` 0 findings (201 entries, 1,397 snapshot files) |

The review documents are in the Owner's review folder `KYRON_Review\Local_AI_Runtime_Manager_2026-12-18\` (manifest `MANIFEST_SHA256.txt`).

## 4. Documented limitations (preserved with the acceptance)

1. **GPU memory comparisons.** M-5 and the pre-correction M-16 had no reading before the action. The post-correction M-16 readings (1.0 → 0.7 / 6.0 GB) show a reduction, but do not prove that all GPU memory was released.
2. **M-14.** KYRON's CPU while hidden before READY was not observed manually.
3. **M-15.** The log proves an exit during the first-message request but cannot separate loading from answering. The model was removed by KYRON's confirmed unload at exit; the 5-minute keep-alive fallback was not exercised.
4. **Screenshots and logging.** No screenshots exist for M-16 and M-17 (19:48–19:52) or for the post-correction M-16 (20:14–20:17); the M-17 hide itself is not logged.
5. **L-1, by design.** After a forced end of KYRON with an external Ollama, the model stays loaded (M-13).
6. **Pre-correction code.** M-1 to M-17 ran on the code before the Open Item A correction; only M-16 was repeated on the corrected code.

## 5. Observations kept open (not investigated)

- **B.** In the first M-15 attempt (19:22), the step that keeps the model loaded after the first external chat left no "ready (external)" log line.
- **C.** KYRON's shutdown is not logged on every Windows restart (for example 18:53, with KYRON hidden at READY). Windows was not blocked, and the job object ends KYRON's own Ollama when KYRON ends.
