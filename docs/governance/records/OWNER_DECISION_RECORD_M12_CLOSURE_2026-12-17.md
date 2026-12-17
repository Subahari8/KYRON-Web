# Project Owner Decision Record — M12 / EX-004 Closure (2026-12-17)

**Recorded by:** Claude, at the Project Owner's instruction. Claude records; it does not decide.

**Question put to the Project Owner:** "Record the test as passed, accept EX-004, and authorize commit and closure?" **Answer (verbatim):** "Yes, all of it"

**Statement put to the Project Owner, which that answer adopts:**

> "I confirm the EX-004 manual test passed, including that the pages in steps 1–4 and 7 appeared in my browser. I accept the EX-004 implementation and authorize its commit and package closure on experimental/m1-m6. I do not authorize merge, push, tag, release, production designation or M13."

The implementation commit exists and every check below passed. **M12 / EX-004 is closed** by this record.

## 1. What is closed

**M12 / package EX-004 "Web Commands"** (V1 area 8; A-4 R6 §3 row 8; Q-A4-5).
- **Committed** in **`2aa0fcdfc18090b93539ee84f5aa715d6356efe5`** (parent `27a8c84604890ea88ba9f9a31e3ed6e7452c71f7`) on `experimental/m1-m6`: 15 files.
- **Closure recording:** the commit that adds this record. `main` (`5b1221b`) is unchanged. Nothing is pushed, merged or tagged.

## 2. Gates and records

| Item | Record |
|---|---|
| Owner decisions M12-D1 to M12-D7 | `KYRON_Review\M12_Web_Commands_2026-12-17\M12_PREPARATION_PACKAGE_EX-004_2026-12-17.md` |
| Package ID, G1; Package Index Revision 7 in effect | `OWNER_DECISION_RECORD_EX-004_G1_2026-12-17.md` (`52b90be1…`) |
| Specification | EX-004 **v0.1.1**, SHA-256 `5d9ec93929f1b906a255aec4bb27e0646dd9e1820dfaccf27da026b8c0439100`; v0.1.0 preserved |
| Architecture Authority | APPROVED WITH REQUIRED CLARIFICATION (AA-W1 to AA-W5, applied in v0.1.1); G2 READINESS CONFIRMED: `AA_DECISIONS_EX-004_SPEC_REVIEW_2026-12-17.md`, `AA_G2_CONFIRMATION_EX-004_2026-12-17.md` (review folder) |
| Specification approval | `OWNER_DECISION_RECORD_EX-004_SPEC_APPROVAL_2026-12-17.md` (`e9592f63…`) |
| G2 | `OWNER_DECISION_RECORD_EX-004_G2_2026-12-17.md` (`775ed2fe…`) |
| Manual test and implementation acceptance | `OWNER_DECISION_RECORD_EX-004_MANUAL_TEST_2026-12-17.md` (`262511bf…`) |
| Provenance | `docs/provenance/EX-004-WEB-COMMANDS.md`; manifest 199 entries |

## 3. Verification (executed by Claude)

| Check | Result |
|---|---|
| Pre-commit | Branch `experimental/m1-m6`, HEAD `27a8c84`; implementation files equal to the tested hashes; **1,677 passed**; validator 0; provenance 0 |
| Commit contents | Exactly the 15 EX-004 files; no whitespace errors |
| **Post-commit, clean export of `2aa0fcd`** | **1,677 passed** (EX-004: 175); validator **0** findings; provenance **0** findings, 199 entries, 1,397 snapshot files |

## 4. Scope confirmation

**Delivered** (experimental, personal use): open a site from the per-user list, and search Google or YouTube, in the default browser; only checked `https` addresses are handed over; typed addresses refused; answers never claim that a page loaded.

**Not delivered, as specified:** typed addresses, other search engines, reading or summarizing pages, browser control, a settings screen, AI access to web commands.

## 5. Known limitations and open items

- **Accepted limitations (specification §8):** the site list is trusted Owner input; no DNS lookup; redirects are not visible; KYRON cannot tell whether a page loaded.
- **Site list errors:** if `web.json` becomes invalid, only the six default names get the "could not be read" answer; the Owner's own sites get today's answer (FR-WB-04, §2.1).
- **Chat (M9, not EX-004):** the first chat after Ollama starts can exceed the 60 s limit while the model loads, as seen in the manual test.
- **Package Index:** Revision 7's EX-004 row describes the G1 state. Bringing it up to date belongs to the next revision, as for earlier packages.
- **Test isolation (pre-existing):** `test_stop_ends_both_workers_and_refuses_new_missions` fails when only a particular subset of test folders is run; not re-run for EX-004. The full suite passes.

## 6. Status

- **M12 / EX-004 is formally closed.**
- **M13 has not commenced.**
- Not authorized: merge to `main`, push, tag, release, production designation, M13.
