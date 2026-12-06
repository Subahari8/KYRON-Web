# RT-001 — Gate 4 Independent Engineering Review

**Review date:** 2026-12-04  
**Reviewer:** Codex, designated Engineering Reviewer (P-1)  
**Review baseline:** `a1d31abba86dcb10ba23a06210bb4ca9db8e0c25`  
**Package status:** Implementation **NOT AUTHORIZED**  
**Review scope:** KPS v1.6.0, its committed governance records, ADR-009 and Addendum B, the Architecture Decision Log, Constitution, V1 Freeze, Definition of Done, and the source tree at the stated baseline.

## 1. Verdict

**APPROVED WITH CONDITIONS**

The lifecycle ownership, injection boundary, cleanup ordering, logging ownership, explicit Runtime-member model, and V1 exclusions are coherent at the package-design level. The baseline has no RT-001 production implementation or RT-001 tests; this verdict therefore approves neither implementation nor test results.

The conditions below must be resolved and recorded before the Project Owner may issue implementation authorization. This record does not complete gate 6 (clean implementation worktree) or gate 7 (Project Owner implementation authorization), and does not authorize implementation.

## 2. Verified review evidence

| Area | Result | Evidence |
|---|---|---|
| Architecture direction | Consistent with ADR-009 Option B | `00_OVERVIEW.md` §Target flow; `01_REQUIREMENTS.md` FR-001–FR-006; ADR-009 §§Decision, Startup Sequence and Shutdown Sequence |
| Lifecycle and cleanup | Deterministic target rules are specified | `01_REQUIREMENTS.md` FR-007–FR-013, FR-022; `02_ARCHITECTURE.md` §§Runtime lifecycle, Shutdown orchestration; Project Owner record L-1–L-3, E-3, NA-1, NA-4 and NA-11–NA-12 |
| Logging and shutdown | Addendum B resolves the former ordering conflict | `ADR-009_Addendum_B_Shutdown_Order.md` §2; `11_COMPOSITION_CONTRACTS.md` SM-2, LM-3–LM-4 |
| Threading and faults | Owner-thread/no-Qt Runtime boundary is specified | `01_REQUIREMENTS.md` FR-016 and FR-023; Project Owner record C-1–C-2; `02_ARCHITECTURE.md` §Threading |
| Scope | No Event, Capability, Mission, Memory, AI, UI redesign or fault-monitoring subsystem is included | `05_IMPLEMENTATION_PLAN.md` §Out of scope; `00_OVERVIEW.md` §Package scope |
| Test design | FR-001–FR-024 map to T-001–T-043 | `01_REQUIREMENTS.md` §Requirement-to-test traceability; `06_TEST_PLAN.md` |
| Present implementation | Not present at this baseline; no RT-001 tests are present | `03_FILE_STRUCTURE.md` §Baseline; baseline tree lacks `core/runtime/`, `core/application_context.py`, `core/service_container.py`, `core/shutdown/shutdown_manager.py`, `tests/runtime/`, and listed RT-001 tests |

## 3. Findings

### ER-RT001-G4-001 — C4 locations remain unapproved

| Field | Finding |
|---|---|
| Severity | Major |
| Blocks implementation authorization | **Yes** |
| Exact location | `DECISION_RECORD_2026-12-04_PROJECT_OWNER_DECISIONS.md` §7; `03_FILE_STRUCTURE.md` §Proposed paths; `01_REQUIREMENTS.md` FR-023–FR-024; `11_COMPOSITION_CONTRACTS.md` AC-2 |
| Evidence | C4 expressly defers the locations of the ApplicationContext-owned fault adapter and four application-level errors to this Engineering Review, requires Architecture Authority approval, and requires settlement before authorization. `03_FILE_STRUCTURE.md` lists neither the adapter nor an application-error location. |
| Problem and risk | An implementer could create a new, unreviewed infrastructure package, put Qt-dependent queued delivery inside `core/runtime/`, or scatter domain errors inconsistently. Any of those outcomes would violate the non-Qt Runtime boundary or create unnecessary architecture. |
| Recommendation | Submit the following locations to the Architecture Authority as a bounded C4 decision: (1) keep the owner-thread fault adapter in `core/application_context.py` as a private composition-layer collaborator, because C-1 and AC-2 assign ownership to ApplicationContext and FR-023 forbids Qt in Runtime; do not add a separate subsystem. (2) define the application-level errors beside the component that owns their contract: `ApplicationStartupError` in `core/startup/startup_manager.py`; `ServiceNotFoundError` and `DuplicateServiceError` in `core/service_container.py`; and `ShutdownInProgressError` in `core/shutdown/shutdown_manager.py`. This preserves FR-024's “outside Runtime” rule and avoids a speculative generic error package. |
| Required correction | Architecture Authority approval and an explicit update to `03_FILE_STRUCTURE.md`, with matching references in `04_INTERFACES.md` and relevant composition contracts/tests. If the Authority selects different locations, update the same cross-references consistently. |

### ER-RT001-G4-002 — Proposed-file test range is stale

| Field | Finding |
|---|---|
| Severity | Minor |
| Blocks implementation authorization | No, provided it is corrected with C4 before work starts |
| Exact location | `03_FILE_STRUCTURE.md` §Proposed paths, test-path row |
| Evidence | The row says automated tests are “T-001–T-037”; `01_REQUIREMENTS.md` declares complete traceability through T-043 and `06_TEST_PLAN.md` defines T-038–T-043. |
| Problem and risk | The implementation file manifest understates the approved validation scope, increasing the chance that lifecycle-transition, thread-delivery, error-model, and unrelated-registration tests are omitted. |
| Required correction | Change the range to T-001–T-043 (or enumerate the correct test allocation) before the implementation worktree is authorized. No test scope should be removed. |

## 4. C4 recommendation boundary

The locations above are recommendations only. They are not Architecture Authority decisions and do not amend the KPS. The Architecture Authority must approve the final locations; because C4 was explicitly reserved for that approval, the Project Owner should not treat this review as resolving it.

## 5. Required conditions before implementation authorization

1. Architecture Authority approves and records the C4 file locations, then the RT-001 KPS cross-references are reconciled.
2. The `03_FILE_STRUCTURE.md` test-range discrepancy is corrected without reducing T-001–T-043.
3. Gate 6 is completed: create a dedicated clean worktree from a recorded baseline commit.
4. The Project Owner issues separate, explicit RT-001 implementation authorization after verifying the preceding conditions and the Definition of Ready.

## 6. Verification performed

- Read the complete committed RT-001 KPS v1.6.0 document set and package governance records at the review baseline.
- Inspected ADR-009, ADR-009 Addendum B, the Architecture Decision Log, Constitution, Engineering Rules, Definition of Done, and V1 Freeze at the same baseline.
- Verified baseline paths and the absence of RT-001 production code/tests; no test suite was run because implementation is not authorized and no RT-001 test suite exists at this baseline.
- Performed documentation-reference searches for C4, fault adapter, application-level errors, threading, shutdown, and T-038–T-043.

## 7. Authorization boundary

This is the Gate 4 review record required by P-1, NA-8 and the Governance Resolution §1 G-4b. It records an independent verdict and findings only. It does not approve the C4 architecture decision, implementation, a worktree, tests, merge, commit, or release.

**RT-001 implementation remains NOT AUTHORIZED.**
