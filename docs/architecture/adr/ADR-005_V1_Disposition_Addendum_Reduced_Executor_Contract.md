# ADR-005 V1 Disposition Addendum — Reduced Executor Contract

**Related Decision:** ADR-005 — Standard Engine SDK (`ADR-005-Engine-SDK-Standard.md`, text unchanged; Constitution §7.5)
**Status:** Approved by the Project Owner, 2026-12-11, after Architecture Authority approval of the Executor Contract Review r9 ("AA APPROVED — ADR-005 r9", as relayed by the Project Owner). Recording authorized by the Project Owner, 2026-12-11. **Takes effect when recorded in the Architecture Decision Log** (Constitution §7.4): recorded in Architecture Decision Log 1.8.0, section "ADR-005 V1 Disposition Addendum". V1 only.
**Drafted by:** the Architecture Authority (decision package on r5, Part 3), with reference corrections AD-1 to AD-3 as approved in r9 §6.2.
**Approved source:** r9 §6.1, `ADR-005_Executor_Contract_Review/EXECUTOR_CONTRACT_REVIEW_ADR-005_DRAFT_2026-12-11_r9.md` (SHA-256 `4f7e63d5592e79e983a2143e0b383ca7d4faebda09087234d96ce0a9723674b5`). The text below is r9 §6.1 word for word; only the blockquote markers were removed.
**Records:** `docs/governance/records/OWNER_APPROVAL_RECORD_ADR-005_r9_EXECUTOR_CONTRACT_2026-12-11.md`; `docs/governance/records/OWNER_APPROVAL_RECORD_ADR-005_GOVERNANCE_CLOSURE_2026-12-11.md`.
**Scope:** Amendment to an approved ADR (Constitution §4), V1 only. It does not approve the ADR-002 or ADR-001 addenda, does not close ADR-011 Q-4, and authorizes no implementation, G1 or G2, phase transition, commit, merge or push.

---

1. Purpose and scope
This addendum establishes a reduced Engine SDK contract for KYRON Desktop V1.
It applies to the V1 executor interface reviewed in the Executor Contract Review (ADR-005) r9, dated 2026-12-11.
This disposition is limited to V1. It does not replace ADR-005 for future versions or authorize capabilities outside the approved V1 scope.
2. V1 interface disposition
For KYRON Desktop V1, the executor interface may use the reduced contract defined in the reviewed ADR-005 r9 document:

* `metadata`
* `capabilities`
* `execute(request)`
* `shutdown()`

The V1 contract does not require `initialize()`, `get_status()`, or `health_check()`.
The lifecycle is limited to composition-time construction, use during mission execution, and shutdown during EREN stop.
3. V1 architecture constraints
The V1 executor contract shall preserve the applicable constraints of ADR-011 and the V1 Freeze:

* No UCP-managed lifecycle, continuous engine-state monitoring, discovery, plugins, or automatic retry.
* Executors shall not call the facade or other executors.
* Application-specific transport, queue and bridge responsibilities shall remain within `integrations/<app>`.
* Execution shall occur only on the mission worker.
* Registration shall occur only through the approved composition function.
* Destructive capabilities remain prohibited unless separately authorized by the Project Owner.

4. Required safety and outcome rules
The executor contract shall retain the normative rules R-1 through R-13 and the timeout, outcome, validation, and evidence requirements in §§4.2–4.8 of the reviewed r9 document.
In particular:

* `COMPLETED` requires valid application confirmation.
* `REFUSED` requires evidence that the action was not applied.
* `FAILED` requires a valid application-side failure result.
* `OUTCOME_UNKNOWN` shall be used whenever the available evidence cannot establish the outcome.
* A timeout, failed withdrawal, missing file, or ambiguous publication shall not be treated as proof that the application did or did not execute the command.
* Partial changes shall remain tri-state: `NO`, `YES`, or `UNKNOWN`.
* Atomic result writing and two-stage result validation are mandatory.
* No automatic retry or automatic rollback is permitted in V1.

5. Package-specific evidence
The outcome-consistency matrix in §4.8 is normative for the CREATE operation specified for M6.
Any additional operation or capability shall define its required evidence, allowed outcome combinations, and validation rules in its package specification before that capability is enabled.
6. Governance effect
This addendum is a proposed amendment to ADR-005 for V1 only.
It becomes effective only after:

1. Architecture Authority review;
2. explicit Project Owner approval;
3. authorization to record the amendment; and
4. its formal entry in the Architecture Decision Log.

This addendum does not approve the ADR-002 addendum, grant G1 or G2, authorize M6 implementation, approve any destructive capability, or authorize commits, merges, or pushes.
All other requirements of ADR-005 remain in effect unless explicitly modified by this addendum.
