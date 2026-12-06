# RT-001 — Deviation Record DV-1: Phase 0 provenance self-test, line 175

> **DRAFT — PENDING PROJECT OWNER APPROVAL.** This record proposes a deviation; it does not authorize it. Implementing DV-1 (editing the test line) is **not authorized** until the Project Owner explicitly approves this record. Prepared 2026-12-06 by Claude (implementing agent, A-6), at the Project Owner's instruction.

| Field | Value |
|---|---|
| Package | RT-001 "Runtime Foundation" |
| Specification | v1.7.0, `docs/packages/RT-001/G1_2026-12-06/RT-001_RELOCATION_SPECIFICATION_v1.7.0_DRAFT_r3.md`, SHA-256 `89afd7f0b732efc3c33baacfcbbc641e48eacb59bb4903e4554f384d64954c3a`. **Remains unchanged by DV-1** |
| G2 | Authorized by the Project Owner on 2026-12-06 (quoted in `docs/provenance/RT-001.md`); implementation stopped under the specification's Stop Rule |
| Baseline | `KYRON_UNIFIED` `main` at `02d7f7e5424d99d56be92f29e2a89f2c225aacbe` |
| Deviation type | Formally approved deviation from the approved specification. It is not a specification revision |

## 1. Conflict

- RT-001 v1.7.0 requires **29 provenance entries** in `docs/provenance/provenance_manifest.json` (§Provenance requirements; acceptance criterion 4).
- It also protects `tests/tools/*` (§Files Protected; §Scope "SHALL NOT"; tool tests "collected and passed, unchanged").
- And it requires the full suite to give **206 passed**.
- `tests/tools/test_provenance_check.py` (committed in `cf657e7`; SHA-256 at baseline `896a60d0e8bc9612d485e7f772de6ed0b5c7db32b6ed26261a08f64a5355cfc4`), line 175, in `test_real_repository_passes`, reads `assert stats["entries"] == 0`. That states the Phase 0 fact of an empty manifest.
- **G2 result (executed 2026-12-06):** the full suite gave **205 passed, 1 failed** (`assert 29 == 0` at line 175). Line 174 (`findings == []`) passes. `tools/provenance_check.py --verify-snapshots` reports **0 findings**, 29 manifest entries and 1,397 snapshot files verified.

## 2. Resolution options

| Option | Content | Status |
|---|---|---|
| **A1** | Change the literal on line 175 from `0` to `29` | **Accepted** (Architecture Authority recommendation, §5) |
| A2 | Delete line 175 | Rejected: loses the exact-count check |
| A3 | Omit the 29 provenance entries | Rejected: breaks the specification's provenance requirement |

## 3. Exact deviation (scope)

- **File:** `tests/tools/test_provenance_check.py`
- **Line:** 175 only
- **Change:**
  ```diff
  -    assert stats["entries"] == 0
  +    assert stats["entries"] == 29
  ```
- **Only this one-line exception** to the protected-file scope of RT-001 v1.7.0 is proposed. No other line of this file, no other file in `tests/tools/` or `tools/`, and no other protected file is affected. Indentation, line ending and encoding are unchanged.
- The **29 provenance entries are preserved** unchanged.
- **Relation to the specification:** RT-001 v1.7.0 is not edited or revised. Once approved, DV-1 supersedes, for this single line only, §Files Protected, §Scope "SHALL NOT" (`tests/tools/`), and the wording "collected and passed, unchanged" for the 22 tool tests (Constitution §2 item 2; §4 "Any material decision").

## 4. Conditions after approval

1. Only the change in §3 is made. Then the full verification is re-run:
   - the full suite must give **206 passed, with 0 failures, 0 skips and 0 errors**;
   - **184** RT-001 package tests passed, with collected IDs equal to the traceability annex;
   - the 22 tool tests are still collected and pass;
   - validator: 0 findings; provenance check: 0 findings with 29 entries; snapshots verified;
   - the mechanical diff still shows the 76 inventoried RT-001 edits only;
   - the governance baseline is 46/46.
2. Any other result is a STOP, to be reported to the Project Owner.
3. **Rollback footprint** (readiness record §6): adds `tests/tools/test_provenance_check.py`, which would be restored to `02d7f7e` only with the Project Owner's explicit approval of that action.
4. **Maintenance rule:** any later package that changes the number of provenance entries updates this literal in the same change and lists `tests/tools/test_provenance_check.py` under "Files to Modify" in its specification.
5. **Recording:** DV-1 is cited in the RT-001 relocation record (D-10). The Architecture Authority's DoD §9 Testing and Code reviews include the DV-1 diff.
6. **Not authorized by DV-1:** any other change, and any commit, merge, push, remote creation or destructive Git operation.

## 5. Architecture Authority recommendation

| Field | Value |
|---|---|
| Recommendation | A1 accepted as the recommended deviation resolution; A2 and A3 not recommended |
| Source | As relayed by the Project Owner on 2026-12-06. The Architecture Authority's review text is not held in this repository |

## 6. Project Owner approval

| Field | Value |
|---|---|
| Decision | **[pending]** |
| Date | **[pending]** |
| Wording (verbatim) | **[pending]** |
| Approved file SHA-256 | **[pending]**, recorded in the approval record, not in this file |

Until this section is completed by an approval record, DV-1 has no effect, and RT-001 G2 implementation remains stopped.
