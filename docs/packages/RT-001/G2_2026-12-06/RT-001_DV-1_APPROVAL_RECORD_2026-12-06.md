# RT-001 — DV-1 Approval Record

**Recorded:** 2026-12-06 by Claude, at the Project Owner's instruction. Claude records; it does not decide.
**Procedure:** as in the step 0.4 approval record and the RT-001 governance-records approval record. The approval binds to the exact file below. The file is **not edited**, so its "DRAFT — PENDING PROJECT OWNER APPROVAL" banner and the §6 "[pending]" fields stay in it. **This record governs over those markers and completes DV-1 §6.**

## 1. Decision (verbatim)

> "Approve DV-1"

**Preceded by:** the Architecture Authority's recommendation of A1, as relayed by the Project Owner on 2026-12-06 (DV-1 §5).

## 2. Approved document

| Document | Bytes | SHA-256 |
|---|---|---|
| `docs/packages/RT-001/G2_2026-12-06/RT-001_DV-1_DEVIATION_RECORD_DRAFT_2026-12-06.md` | 5,154 | `59283ed256207fdb970e0b7c3f1796e2651498a9475914a09f358f66fa29ef6b` |

DV-1 §6 is completed by this record:

| Field | Value |
|---|---|
| Decision | Approved |
| Date | 2026-12-06 |
| Wording | "Approve DV-1" |
| Approved file SHA-256 | as in the table above |

## 3. Effect

- **Authorized:** the single change of DV-1 §3 in `tests/tools/test_provenance_check.py`, line 175, from `assert stats["entries"] == 0` to `assert stats["entries"] == 29`. The baseline file SHA-256 before the change is `896a60d0e8bc9612d485e7f772de6ed0b5c7db32b6ed26261a08f64a5355cfc4`.
- **Scope of the exception:** within RT-001 v1.7.0's protected-file scope, DV-1 supersedes §Files Protected, §Scope "SHALL NOT" and the tool tests' "unchanged" wording **for this one line only**. Specification v1.7.0 (`89afd7f0…`) itself remains unchanged.
- **Resumption:** RT-001 G2 implementation resumes under the existing G2 authorization, limited to this change and the verification required by DV-1 §4: the full suite must give 206 passed, with 0 failures, 0 skips and 0 errors.
- **Not authorized:** any other change, and any commit, merge, push, remote creation or destructive Git operation.
