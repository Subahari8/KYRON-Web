# Executor Contract Review (ADR-005) — before the first real execution (M6 Blender)

**Status:** DRAFT — Pending Final Architecture Authority Verification and Project Owner Decision. **Revision r9** is r8 with a corrected timing wording (admission checks) and a short deadline-versus-readiness clarification. It approves nothing, amends nothing and authorizes no implementation. It is not Project Owner approval, does not make ADR-005 or its V1 addendum effective, does not approve ADR-002, and grants neither G1 nor G2.
**Date:** 2026-12-11 (r2 to r9: same day)
**Architecture Authority review of r8 (as relayed by the Project Owner in the r9 instruction, recorded word for word as `R9_TIMING_AND_SCOPE_INSTRUCTION_2026-12-11.md`, SHA-256 `3237fdd30d17468a3c178a8778a204795f86923a684449d36ce47c75314f618f`):** remaining timing blocker. r8's T-2 claimed that no file-system operation *starts* at or after the cutoff, but the monotonic-clock check and the operation's actual start are separate events, and OS scheduling can delay the start past the cutoff. The Project Owner also asked for a minimal clarification that executor deadlines are not user-requested readiness, and confirmed the V1 scope boundary (no task-priority management, autonomous activity switching or context-aware transitions in V1).
**Revision r9:** restates every timing guarantee as an **admission check** (KYRON initiates an operation only when its immediately preceding clock check observes that the cutoff has not been reached; scheduling latency may still delay the start). This changes T-1 to T-5, "What is not guaranteed", R-1, R-11, D-3, §4.5 shutdown and bounds summary, §4.7 rule 5, IP-3 and the §5 notes. It adds §4.9, a non-normative scope note: deadlines are not completion, saving, abandonment or readiness. It adds no new rule, value or V1 feature. The §6 revision references follow the AD rule (now r9). r8 (SHA-256 `06f1ce96595813956e9bfa85e913217ebc8c45008375f409d2fa3bbd337fac48`) and r1 to r7 are preserved unchanged.
**Earlier status (r8):** r7 with the timing guarantee restated as start cutoffs (T-1 to T-5).
**Architecture Authority final review of r7 (as relayed by the Project Owner in the r8 instruction, recorded word for word as `R8_TIMING_CORRECTION_INSTRUCTION_2026-12-11.md`, SHA-256 `b32fa9d41d7e2688dd830852d9d019ec5c714e4801caa9942e824341ca446387`):** one outstanding substantive blocker. The deadline procedure contains several file-system operations whose individual completion times are not bounded, so r7 could not substantiate a strict 17-second total. Required: one focused timing correction; no other change.
**Revision r8:** resolves that blocker by **revising the timing guarantee** (Option B): §4.5 timing guarantees T-1 to T-5 and a statement of what is not guaranteed replace r7's "bound arithmetic". The 15 s wait, the margin of at most 2 s, the 30 s ceiling, the 5 s shutdown bound and the 1 s grace are unchanged as values; they are now stated as enforceable start cutoffs rather than as completion times. Timing wording is aligned in §4.2, R-1, R-11, R-13, §4.5, §4.7, §5, §6 (revision references only) and §7. Nothing else changed. r7 (SHA-256 `d4639d4286715af8b21de3c78e1d14bea4e681a327827b296c09784a3dcb3e5e`) and r1 to r6 are preserved unchanged.
**Earlier status (r7):** final consolidated revision (PC-1 to PC-14, AD-1 to AD-3, 1 s grace, CC-5 to CC-15).
**Accepted for r7 (r7 consolidation instruction supplied by the Project Owner on 2026-12-11, Part A "Apply all final AA decisions", recorded word for word as `R7_CONSOLIDATION_INSTRUCTION_2026-12-11.md`, SHA-256 `df1f7d44ca67b6f2d56786258bb2d6a060d81d77bf2740d3e07acfba9aa0d714`):** technical clarifications PC-1 to PC-14 accepted; addendum reference corrections AD-1 to AD-3 accepted; the 1 s withdrawal grace period accepted as the bounded V1 proposal. AQ-1 to AQ-10, G-1 and G-2 unchanged.
**Revision r7:** applies those acceptances (§4.3, §4.5, §4.6, §4.7, §4.8, §5.2, §6, §7). Adds the consistency corrections CC-5 to CC-15 found in a full-document review (§5.3). Lists implementation prerequisites that are not open ADR-005 decisions (§7). Rows A-1 to A-5, X-1 to X-5 and B-1 to B-12 are unchanged. r6 (SHA-256 `c27ee57569ddce1be38fb10d3e49058aabeb8c20e77b527191ba2a50c66d085f`) and r1 to r5 are preserved unchanged.
**Earlier status (r6):** DRAFT r6, recording the AA decisions on r5, with PC-1 to PC-14 proposed.
**Architecture Authority outcome on r5 (decision package supplied by the Project Owner on 2026-12-11, recorded word for word as `AA_DECISION_PACKAGE_ADR-005_r5_REVIEW_2026-12-11.md`, SHA-256 `7ff8bd6b32f26f7907ccb5706de2ac45447d42d9c904255a70978ba43a9d489f`):** **APPROVE WITH CHANGES** — r5 is not fully approved. G-1 and G-2: accepted / resolved. Explicit decisions on AQ-1 to AQ-10 (§5.1). Proposed exact ADR-005 V1 Disposition Addendum — Reduced Executor Contract (§6). Required technical clarifications TC-1 (exhaustive `error_code` list), TC-2 (exhaustive `unknown_reason` list), TC-3 (exhaustive CREATE evidence rules) and TC-4 (matrix consistency). Implementation authorization: not granted. Project Owner approval: not granted.
**Revision r6:** records the AQ-1 to AQ-10 decisions (§5.1) and the addendum (§6.1) verbatim from that source; applies the decisions to the clauses they govern (§2, §4.1, §4.2 comments, R-1, R-2, R-3, R-5, §4.5, §4.6, §4.7, §4.8 introduction, §7); closes TC-1 to TC-3 in §4.7 and §4.8 with **proposed technical clarifications that await AA review** (register §5.2); proposes reference corrections to the addendum without applying them (§6.2). The §4.8 rows A-1 to A-5, X-1 to X-5 and B-1 to B-12 and the §4.5 deadline procedure D-1 to D-6 are unchanged (TC-4). G-1 and G-2 are preserved unchanged. r5 (SHA-256 `29affea7f4f9a601400b766a0bf9bcc5538238617d7f6413cc4c0aa4c5f7cb3e`) and r1 to r4 are preserved unchanged.
**Earlier status (r5):** DRAFT r5, applying G-1 and G-2 to r4.
**Architecture Authority outcome on r4 (as relayed by the Project Owner, 2026-12-11):** **APPROVE WITH CHANGES.** F-1 to F-6 addressed in principle. Two corrections required before the Project Owner can approve the technical contract: (G-1) §4.8 row B-3 — absence of `inbox\<id>.json` after a failed write is not evidence of non-delivery (the add-on may already have claimed the command, or processed it and written a result); `REFUSED/NO` only when KYRON can positively prove the command was never made available to the add-on; an ambiguous write, or one where the command may have been claimed, processed or delivered, is `OUTCOME_UNKNOWN/UNKNOWN`; the decision must not depend solely on absence from `inbox`; evidence and state checks explicit; timeout and withdrawal safeguards not weakened. (G-2) the `FAILED/NO` user message must reflect that E-F0 proves no scene change from the action **remains**, not that none ever occurred — for example "Blender reported an error. No scene changes from this action remain."
**Revision r5:** applies G-1 (§4.5 step 1 publication rule, §4.8 rows B-3 and new B-12, R-12, the §4.5 "nothing was changed" sentence) and G-2 (§4.6 partial table and messages, §4.8 E-F0 note). r4 (SHA-256 `d356b4764b9c9741c7871977deaa5d442e0294057cb7129c42f061dee6483838`) and r1 to r3 are preserved unchanged.
**Earlier status (r4):** review revision applying F-1 to F-6 to r3.
**Architecture Authority outcome on r3 (as relayed by the Project Owner, 2026-12-11):** **APPROVE WITH FURTHER CHANGES.** C-1 to C-4 incorporated at a high level, but internal contradictions and incomplete validation rules remain. Required corrections: (F-1) resolve the R-13 / §4.7 V-7 conflict with a consistent distinction between ignored results and matching-but-inconsistent results; (F-2) complete failure-result validation — V-6 must define and validate allowed combinations for `failed`, including phase and partial values; (F-3) specify evidence for all partial-change states, including `failed/NO` and `failed/UNKNOWN`; (F-4) reconcile R-8 with R-12 for local executor exceptions; (F-5) a complete outcome-consistency matrix of result status, phase, partial value and required evidence, accepting no undefined or contradictory combination; (F-6) preserve the timeout and withdrawal safeguards — a failed withdrawal alone does not prove Blender executed the command. Governance completeness unresolved: the individual answers to AQ-1 to AQ-10 and the revised addendum text are not included and must not be reconstructed from r2 draft positions.
**Revision r4:** applies F-1 (R-13, §4.7 two-stage classification), F-2 and F-5 (new §4.8 outcome-consistency matrix; V-6/V-7 point to it), F-3 (evidence for every allowed row, §4.8), F-4 (R-8, R-12, matrix row B-9), F-6 (§4.5 safeguards kept; wording aligned only). §5 and §6 now hold placeholders only; the r2 draft positions and r2 addendum draft are removed from this file (they remain in r2, SHA-256 `ca8b6b6ea640d7b2927b3bc1377dd7e7fcffa44f11bb3dbb0bcb65dc49e23e5e`). r3 (SHA-256 `f28c4c5c5996c6e8672303c8e73d4282385e12923a1e1886ae2096f96df5159f`), r2 and r1 are preserved unchanged.
**Earlier status (r3):** incorporated the Architecture Authority's corrections C-1 to C-4 to r2.
**Architecture Authority outcome on r2 (as relayed by the Project Owner, 2026-12-11):** **APPROVE WITH CHANGES.** AQ-1 to AQ-10 answered. ADR-005 V1 disposition addendum: **ADOPT WITH CHANGES**, using the revised text supplied in the AA review outcome. Required corrections: (C-1) "Make the partial-change field tri-state so an unknown extent of changes is not represented as false." (C-2) "Clarify timeout state transitions. Failed withdrawal alone must not be treated as proof that Blender executed the command." (C-3) "Clarify REFUSED, FAILED, partial changes, and OUTCOME_UNKNOWN semantics." (C-4) "Require atomic result-file writing and validation of the contract version, command ID, nonce, operation, and postconditions." The Project Owner stated that this outcome is not Project Owner approval, does not amend governance documents and does not authorize M6 implementation.
**Revision r3:** applies C-1 (§4.2 `PartialChanges`, §4.4), C-2 (§4.5 state transitions), C-3 (§4.6 outcome semantics, rule R-12), C-4 (§4.7 result validation, rule R-13) and records the AA outcome (§5, §6). The AA's individual answers to AQ-1 to AQ-10 and its revised addendum text were **not supplied to the implementing agent**; they are not reproduced or reconstructed here (§5, §6). r1 (SHA-256 `b750f01199c214a860186c649cc83313ea2780c55c1fb21e114bc2bce8b5e8cc`) and r2 (SHA-256 `ca8b6b6ea640d7b2927b3bc1377dd7e7fcffa44f11bb3dbb0bcb65dc49e23e5e`) are preserved unchanged.
**Revision r2:** adds §4.5 (how the Blender 15-second limit is enforced and what happens if Blender keeps working after it), §4.6 (FAILED versus REFUSED, including partial application changes) and §4.7 (what counts as application-side confirmation), requested by the Project Owner after a preliminary reading of r1; adds `partial` to `ActionResult` (§4.2), rule R-12 (§4.3) and questions AQ-8 to AQ-10 (§5). r1 is preserved unchanged (SHA-256 `b750f01199c214a860186c649cc83313ea2780c55c1fb21e114bc2bce8b5e8cc`). Every "draft position" below is the implementing agent's proposal, **not** an Architecture Authority answer.
**Prepared by:** Claude (implementing agent, A-6), at the Project Owner's request ("Review contract first", answer to M6 impact-map item H-1).
**Why now:** the Project Owner's M4 decision D-2 states that the executor contract "remains provisional and must be reviewed before real execution capability is introduced". M6 (Blender) would be the first module that changes something outside KYRON. ADR-011 Q-4 / AA-08 also requires ADR-005's detailed review before the specification of the first package that defines the executor contract is approved.

## 0. Documents reviewed

| Document | Role | SHA-256 |
|---|---|---|
| `KYRON_UNIFIED/docs/architecture/adr/ADR-005-Engine-SDK-Standard.md` | Approved ADR ("Accepted" = Approved, Constitution §7.6) | `439707fa777392b3501ea6067101713aedb38cab37a0579de699e120f72523c1` |
| `KYRON_UNIFIED_SOURCES/KYRON_untracked_2026-12-05/docs/Architecture_Bible/05_ENGINE_SDK.md` (snapshot S-KYR-1) | The SDK text ADR-005 refers to ("Related documents: 05_ENGINE_SDK.md"); Draft 1.0.0 | `5abf7a199148da53f4cad80afce19d74a11924799dfd1e7d66213a8e256c906d` |
| `KYRON_UNIFIED/eren/execution/registry.py` (M4, uncommitted) | The provisional contract under review | `3cd21e95f34cd7cb24222d29d18eea0630bd5756134067d99f03c6db258c48af` |
| `KYRON_UNIFIED/docs/architecture/adr/ADR-011-Unified-KYRON-Platform.md` R2.4 | D7, D10, D11, D15, D16; Q-2, Q-4 | (approved baseline) |
| `KYRON_UNIFIED/docs/governance/amendments/A-4_V1_FREEZE_1.4.0_AMENDMENT_R6.md` | V1 scope (area 3 "routing through the executor registry", area 8 "sequential executor registry", area 9 Blender) | (in effect) |

## 1. What ADR-005 and its SDK require

ADR-005 (approved): "All official KYRON engines must implement the Engine SDK. The SDK defines: Lifecycle; Metadata; Capabilities; Status reporting; Execution interface."

The SDK document (`05_ENGINE_SDK.md`, draft) specifies:

| # | SDK element | SDK text (summary) |
|---|---|---|
| S-1 | Interface | `initialize()`, `shutdown()`, `get_metadata()`, `get_capabilities()`, `execute(request)`, `get_status()`, `health_check()` — "All engines should implement these methods." |
| S-2 | Lifecycle | Created → Initialized → Registered → Ready → Executing → Idle → Stopping → Stopped; "UCP manages engine lifecycle." |
| S-3 | Metadata | id, name, version, application, supported application versions; "allows UCP to identify compatible engines." |
| S-4 | Capabilities | Registered at initialization; immutable while running. |
| S-5 | Executors inside an engine | An engine may contain several executors (object, camera, material, animation, render, scene). |
| S-6 | Queue management | Each engine manages its own queue: creation, serialization, monitoring, cleanup, **retry**. |
| S-7 | Bridge | Engine → Queue → Bridge → Application. |
| S-8 | States | Initializing, Ready, Busy, Idle, Stopping, Offline, Error; "UCP monitors these states continuously." |
| S-9 | Workflow | Request → capability validation → executor selection → queue → bridge → application → result. |
| S-10 | Errors | Never crash the Runtime; structured, logged, isolated. |
| S-11 | Logging | Structured logs (initialization, registration, capability loading, execution start/complete/failed, shutdown). |
| S-12 | Independence | Engines never talk to each other; "UCP remains the only communication hub." |
| S-13 | Expansion | New engines need no Runtime change: implement SDK, register with UCP, declare capabilities. |

## 2. Constraints that override parts of the SDK in V1

- **No UCP in V1** (ADR-011 D7; ADR-002 formal amendment pending, Q-2). Every SDK element that depends on the UCP (S-2 "UCP manages lifecycle", S-3 "for UCP", S-8 "UCP monitors continuously", S-12 "UCP the only hub", S-13 "register with UCP") has no V1 counterpart.
- **No retry** (V1 Freeze area 4 excludes retry; ADR-011 D10 "no automatic retry in V1") — conflicts with S-6 retry handling.
- **"Interfaces only where two implementations exist or tests need a fake"** (D7).
- **Executors vs adapters** (D11): the EREN-side executor decides *what*; the transport, queue and bridge belong to `integrations/<app>` — so S-6/S-7 queue and bridge management move out of the "engine" into the adapter.
- **Threading** (D15): actions run only on the mission worker; it is the only thread that calls `integrations`.
- **Missions** (D10): sequential; cooperative pause/cancel only between actions; a running action is never killed; shutdown waits a bounded time, then records failed (interrupted) with "outcome unknown"; KYRON never force-kills a host application.
- **Logging** (D16): named loggers only; never user text.

**Consequence.** A V1 executor that implements only part of S-1 does not "implement the Engine SDK" as ADR-005 states. Adopting a reduced V1 contract therefore **changes the decision of an approved ADR**. By the same reasoning ADR-011 applied to ADR-002 (AA-07; Constitution §4 "Amendment to an approved ADR"; uncertain = material), this review recommends an **ADR-005 V1 disposition addendum** (r6: AQ-1 decides that a formal addendum is required; the Architecture Authority's proposed text is in §6), approved by the Project Owner after Architecture Authority review and recorded in the Architecture Decision Log. The review alone does not amend ADR-005.

## 3. The provisional contract (M4) against ADR-005

| ADR-005 element | Provisional M4 contract | Gap |
|---|---|---|
| Lifecycle | None. Executors are plain objects; no start/stop. | No way to stop sending commands at shutdown or release a transport handle (D10 "integrations only close their own connections and stop sending new commands"). |
| Metadata | `engine` name only | No version / application information; nothing to show the user. |
| Capabilities | None | The registry cannot refuse an unsupported action before it reaches the adapter; no allow-list in the contract itself. |
| Status reporting | `ActionResult(success, message)` | Cannot express "outcome unknown" (timeout after the command may already have been delivered — D10 requires saying so) or "refused without sending". |
| Execution interface | `execute(action) -> ActionResult`, called on the mission worker | No stated time bound; no stated rules on exceptions, threads, process termination, destructive operations or logging. |
| Errors (S-10) | Mission Manager catches executor exceptions → mission failed | Covered, but not part of the contract text. |
| Registration (S-13) | `ExecutorRegistry.add`, one per engine, duplicates rejected; production registry empty | Registration point not fixed (composition only? discovery?). |

## 4. Proposed V1 executor contract (for review)

### 4.1 Disposition of each ADR-005 / SDK element

| # | Element | Proposed V1 disposition |
|---|---|---|
| S-1 | Interface | **Adapt** (r6, AQ-2): `metadata`, `capabilities`, `execute`, `shutdown` — the routing key is `metadata.engine` (§4.2), not a separate member. `initialize()` **not adopted** (construction performs no I/O; anything lazy happens in `execute` on the mission worker). `get_status()` / `health_check()` **deferred** (no UCP monitor; no V1 consumer — D7; agreed, AQ-2). |
| S-2 | Lifecycle | **Reduced**: constructed at composition → usable → `shutdown()` once at EREN stop. No UCP-managed states. |
| S-3 | Metadata | **Adapt**: engine id, display name, contract version; supported application versions only as a documented note. |
| S-4 | Capabilities | **Adopt**: a fixed, immutable set of action names per executor; the registry refuses others before `execute`. (r6, AQ-5) The names are fixed in executor code; knowledge data may describe capabilities but never grants, expands or overrides them. |
| S-5 | Sub-executors | **Implementation detail**: an executor may organize internally as it likes; one registry entry per engine. |
| S-6 | Queue management | **Moved to the adapter** (`integrations/<app>`, D11). **No retry** (V1). |
| S-7 | Bridge | **Adopt** through the adapter; command format in `shared/contracts` (D11). |
| S-8 | States | **Deferred** with S-1 status/health (agreed, AQ-2). |
| S-9 | Workflow | **Adopt**: capability check (registry) → `execute` → adapter → application → typed result. |
| S-10 | Errors | **Adopt**: return a result; an exception is still caught and never crashes the worker. (r6, consistency correction CC-2) It is recorded as `OUTCOME_UNKNOWN`, `partial=UNKNOWN` (R-8, §4.8 B-9), not as a failed action. |
| S-11 | Logging | **Adopt with D16**: named loggers; engine, action name, outcome and duration only; never user text, file paths or object names chosen by the user. |
| S-12 | Independence | **Adopt without UCP**: executors never call each other or the facade; routing only through the registry by engine name. |
| S-13 | Expansion | **Adapt**: a new executor is added in the composition function only (no discovery, no plugins — D7). |

### 4.2 Proposed interface (Python, for review; not implemented)

```python
class ActionOutcome(str, Enum):
    COMPLETED = "completed"          # the application confirmed success
    FAILED = "failed"                # r6 (CC-3): only a valid application failure result (§4.8 A-3 to A-5; R-12) — never an executor exception
    REFUSED = "refused"              # r6 (CC-3): evidence that the action was not applied (§4.8 A-2, B-1 to B-5)
    OUTCOME_UNKNOWN = "outcome_unknown"  # r6 (CC-3): the evidence cannot establish the outcome (§4.8 B-6 to B-12); it may still run in the application

class PartialChanges(str, Enum):      # r3 (C-1): tri-state; replaces r2's `partial: bool`
    NO = "no"                        # known: only the intended changes remain (COMPLETED); none were applied (REFUSED); r6 (CC-4, G-2): none from this action remain after the post-check (FAILED) — not proof that no transient change occurred
    YES = "yes"                      # known: some, but not all, intended changes were applied and remain
    UNKNOWN = "unknown"              # the extent of changes in the application cannot be determined

@dataclass(frozen=True)
class ActionResult:
    outcome: ActionOutcome
    message: str                     # user-facing; no secrets, no user text echoed into logs
    partial: PartialChanges          # r3 (C-1): required, no default; r4: allowed pairs only per §4.8
    applied: tuple[str, ...] = ()    # r3: what the application reported as applied (e.g. created object names)

@dataclass(frozen=True)
class ExecutorMetadata:
    engine: str                      # routing key, e.g. "BLENDER"
    name: str                        # display name, e.g. "Blender"
    contract_version: str            # "1"
    action_timeout: float            # seconds; the wait deadline (Blender: 15 s); r8: the cutoff is this plus the executor's fixed margin (R-1, §4.5 T-1 to T-5)

class Executor(Protocol):
    @property
    def metadata(self) -> ExecutorMetadata: ...
    @property
    def capabilities(self) -> frozenset[str]: ...      # e.g. frozenset({"CREATE"})
    def execute(self, action: Action) -> ActionResult: ...
    def shutdown(self) -> None: ...                    # once; never raises; stop sending, close own handles
```

### 4.3 Rules every executor must follow

| # | Rule |
|---|---|
| R-1 | `execute` runs only on the mission worker (D15) and (r8, r9) initiates a file-system or channel operation for the action only when its immediately preceding monotonic-clock check observes that the cutoff — `metadata.action_timeout` plus the executor's fixed margin, never above the 30 s ceiling — has not been reached. This admission check does not guarantee that the operation actually starts before the cutoff (scheduling latency). Once a check observes the cutoff, `execute` returns, or returns as soon as the one call then in flight returns (§4.5 T-1 to T-5). (r6, AQ-4) Bounds: ceiling 30 s for any executor action; Blender: KYRON waits 15 s plus a margin of at most 2 s (§4.5); KYRON shutdown bound 5 s (the Mission Manager's wait for a running action at shutdown, M4 decision D-5; §4.5). The implementation must demonstrate that these bounds are honoured. The bounds never authorize force-killing Blender or the host application. |
| R-2 | `execute` never runs generated code, never calls `eval`/`exec`, never terminates a process, never deletes, moves or overwrites user files, and never closes or quits the host application. A destructive capability needs its own Project Owner decision. (r6, AQ-7) R-2 is a shared executor-contract rule; a package-specific specification cannot override it. |
| R-3 | Only actions in `capabilities` are accepted; the registry refuses the rest with `REFUSED` before `execute` is called. (r6, AQ-5) Capability names are fixed in executor code; knowledge data may describe capabilities but never grants, dynamically expands or overrides them; the registry and the fixed allow-list are authoritative. (r6, AQ-10) A capability for any operation other than CREATE is not enabled until its package specification defines that operation's own evidence matrix (§4.8). |
| R-4 | A result is `COMPLETED` only if the application confirmed success. A timeout after sending is `OUTCOME_UNKNOWN`, never `COMPLETED` (D10), unless KYRON proves that the command never reached the application (r3: own successful withdrawal, §4.5 D-2), which is `REFUSED`. |
| R-5 | No retry. One attempt per action (V1). (r6, §6 addendum part 4) No automatic rollback (§4.6 item 3). |
| R-6 | No own threads; if one is unavoidable it stops in `shutdown()` within a bound. No Qt (D4). |
| R-7 | Executors never call the facade, other executors or the desktop. They talk to their application only through their `integrations/<app>` adapter, using a typed, versioned command from `shared/contracts` (D11). |
| R-8 | (r4, F-4) An exception that escapes `execute` is **not** failure evidence. The Mission Manager cannot tell whether the command had reached the application, so it records the action as `OUTCOME_UNKNOWN`, `partial=UNKNOWN` (§4.8 row B-9) — never `FAILED`. Executors must therefore handle their own errors: a problem before the publication rename is attempted is returned as `REFUSED` (rows B-2, B-3). (r7, CC-6, G-1) A failure during or after that attempt follows row B-12, and after publication the outcome follows §4.5 and §4.7. *(This changes the provisional M4 behaviour, in which an exception became a failed action; the change would be made in M6 if approved.)* |
| R-9 | Logs: D16 rules (no user text, names or paths). |
| R-10 | Registration only in the composition function (`create_default_facade`); one executor per engine; duplicates rejected; no discovery or plugins. |
| R-11 | `shutdown()` is called once by EREN's stop step **after** the Mission Manager has stopped (D15 rule 8 order), never raises, and makes later `execute` calls return `REFUSED`. (r7, grace period accepted) Its withdrawal attempts share one 1 s grace period in total; (r8, r9) an attempt is initiated only when the preceding clock check observes that the grace has not ended; an admitted call may start late and may overrun (§4.5 T-5). |
| R-12 | (r4, F-4/F-5) Outcomes and `partial` values are assigned **only** through the outcome-consistency matrix in §4.8: rows A-1 to A-5 for application results, rows B-1 to B-12 for KYRON-side evidence. `COMPLETED` requires a valid result in row A-1; `REFUSED` requires row A-2 or one of B-1 to B-5; **`FAILED` requires a valid application result in rows A-3, A-4 or A-5 — no other source, including a local executor exception (R-8), yields `FAILED`**; every other case is `OUTCOME_UNKNOWN` with `partial=UNKNOWN`. A combination not listed in §4.8 is never accepted. KYRON never raises certainty, and messages say "may" — never "did" or "did not" — unless the matrix row proves it. |
| R-13 | (r4, F-1) A result file is accepted only if written atomically (§4.7) and is then classified in two stages. **Stage 1 — does it belong to this command?** Checks V-1 to V-5 (complete and schema-valid, same contract version, same id, same nonce, same operation). A file that fails any of them is a **non-matching result**: it is ignored, it is not evidence of anything, waiting continues, and the deadline procedure (§4.5) decides. **Stage 2 — is the matching result consistent?** Checks V-6 (the status/phase/partial combination is an allowed row of §4.8) and V-7 (the evidence that row requires is present and agrees with the command). If both pass, the result is **valid** and its row gives the outcome. If either fails, it is a **matching-but-inconsistent result**: the application has answered this command and will not answer again (§4.7, one result per command), but its answer cannot be trusted, so KYRON stops waiting and records `OUTCOME_UNKNOWN`, `partial=UNKNOWN` (row B-8). A matching result read after the cutoff (V-8; r8, §4.5 T-3) is neither: it is late and is handled by §4.5. |

### 4.4 Effect on the Mission Manager (M4) — proposal only

- `REFUSED` and `FAILED` fail the mission with the message (as today).
- `OUTCOME_UNKNOWN` fails the mission with "outcome unknown" in the failure note, like the shutdown interruption rule.
- The capability check moves into the registry (`REFUSED: "BLENDER cannot <ACTION> yet."`).
- The 5-second shutdown bound stays (M4 decision D-5; r7, CC-9); an action still running at shutdown is recorded failed (interrupted) as now.
- (r4) An exception escaping `execute` → `OUTCOME_UNKNOWN`, `partial=UNKNOWN` (R-8, row B-9). An `ActionResult` whose outcome/`partial` pair is not allowed by §4.8 → `OUTCOME_UNKNOWN`, `partial=UNKNOWN` (row B-11).
- (r3) The mission's action record keeps `outcome`, `partial` and `applied`. `FAILED` with `partial=YES` names what remains; `FAILED` or `OUTCOME_UNKNOWN` with `partial=UNKNOWN` says "some changes may remain in Blender"; a mission is never `COMPLETED` unless every action is `COMPLETED` with `partial=NO`.

### 4.5 (r2, corrected in r3 for C-2) Enforcing the Blender 15-second limit, and Blender working on after it

This section applies the contract to the M6 Blender design proposed in the M6 impact map (Path B: a KYRON add-on inside Blender, one file per command under `%LOCALAPPDATA%\KYRON\blender\`). That design is itself still subject to the Owner's M6 decisions H-2 to H-8.

**The limit is enforced on the KYRON side only.** Blender runs operator calls on its own main thread, synchronously; nothing outside Blender can interrupt an operator that has started, and the add-on cannot interrupt itself mid-operation either. So the 15 seconds bound how long KYRON *waits*, not how long Blender *works*.

**Command hand-over is an atomic claim.** Folders: `inbox\`, `processing\`, `outbox\`, `withdrawn\`.

1. KYRON writes the command to `inbox\<id>.json` atomically (temporary file, then rename). The command carries the contract version, a random per-command `nonce`, and `expires_at` (UTC, creation time + 15 s).
   **(r5, G-1) Publication.** The command becomes available to the add-on only through one step, the **publication rename** of `inbox\<id>.json.tmp` to `inbox\<id>.json` (`os.replace`). The add-on claims only files whose names match `<id>.json` exactly, never `*.tmp` (§4.7 add-on rules).
   KYRON records, in its own memory, whether it had **attempted** the publication rename. The flag is set immediately before the call, so an exception from the call itself still counts as attempted. This record — not the presence or absence of any file — decides how a write failure is classified (§4.8 B-3, B-12):
   - a failure **before** the publication rename was attempted proves the command was never available to the add-on;
   - any failure **during or after** the attempt leaves publication ambiguous, so the command is treated as possibly published.
2. The add-on (a `bpy.app.timers` callback, about every 0.5 s) **claims** a command by renaming `inbox\<id>.json` to `processing\<id>.json`. On NTFS, a rename within one volume is atomic: exactly one of the add-on's claim or KYRON's withdrawal (step 5) can succeed.
3. Before touching the scene, the add-on refuses a command whose `expires_at` has passed, whose version it does not support, or that fails validation; it writes a `rejected` result without any `bpy` change. (r7, CC-13) The complete list of reasons is the §4.7 `reason_code` table.
4. After executing, the add-on writes `outbox\<id>.json` atomically (temporary file, then rename; §4.7) and only then removes its `processing\<id>.json`.
5. KYRON waits on its own monotonic clock, checking `outbox\` for a **matching** result (R-13). A valid matching result, or a matching-but-inconsistent one, ends the wait at once (§4.8 rows A-1 to A-5, B-8). At 15 s without either, it runs the deadline procedure below. *(r4: the r3 safeguards of this section are unchanged; only the result wording is aligned to R-13.)*

**r3 correction (C-2).** r2 treated a failed withdrawal as "Blender started it". That was wrong. A withdrawal can fail for reasons that say nothing about Blender:
- the file is briefly locked by antivirus or the Windows indexer;
- the user deleted it;
- the folder's permissions changed;
- Blender claimed it at the same moment.

**A failed withdrawal alone is never treated as proof that Blender executed — or even received — the command.** It only means KYRON could not prove that Blender did not.

**Command states, as seen by KYRON (r3):**

| State | Evidence KYRON holds |
|---|---|
| `WRITTEN` | KYRON's atomic write to `inbox\<id>.json` succeeded |
| `POSSIBLY_PUBLISHED` | (r7, CC-14) The write failed during or after the publication rename attempt (§4.8 B-12). Handled exactly like `WRITTEN` |
| `CONFIRMED` / `FAILED_REPORTED` / `REJECTED_REPORTED` | A **valid** matching result (R-13) in row A-1 / rows A-3 to A-5 / row A-2 of §4.8 |
| `ANSWER_UNTRUSTED` | (r4) A matching-but-inconsistent result (R-13, row B-8) |
| `WITHDRAWN` | KYRON's own atomic rename `inbox\<id>.json` → `withdrawn\<id>.json` succeeded |
| `CLAIM_OBSERVED` | `processing\<id>.json` exists (Blender's claim was seen; execution is **not** proven) |
| `UNRESOLVED` | None of the above can be established |

**Deadline procedure (r3), in this order:**

(r7, CC-9) In this document, D-1 to D-6 are these deadline steps. Where §4.4, the shutdown paragraph below and §4.8 B-10 cite "D-5" for the 5-second shutdown bound, they mean the Project Owner's M4 decision D-5, not deadline step D-5.

| Step | Check | Result |
|---|---|---|
| D-1 | A matching result is in `outbox\` (R-13) | Classify it (§4.8): valid → its row's outcome (`COMPLETED`, `REFUSED` or `FAILED`); inconsistent → `OUTCOME_UNKNOWN`, `partial=UNKNOWN` (B-8). Non-matching files are ignored. |
| D-2 | Try the withdrawal rename | **Succeeded** → `WITHDRAWN` → `REFUSED`, `partial=NO`: "Blender did not pick up the command within 15 seconds; nothing was changed. Is the KYRON add-on running?" |
| D-3 | Withdrawal failed and `inbox\<id>.json` still exists (for example, a lock) | Retry the withdrawal for a bounded grace period of 1 s (accepted, r7); (r8, r9) a retry is initiated only when the preceding clock check observes that neither the grace nor the cutoff has been reached (T-2). If it then succeeds → as D-2. If not → `UNRESOLVED` |
| D-4 | Withdrawal failed and `processing\<id>.json` exists | `CLAIM_OBSERVED` → check `outbox\` once more (as D-1); if still no matching result → `OUTCOME_UNKNOWN`, `partial=UNKNOWN`: "Blender took the command but did not answer within 15 seconds. It may or may not have changed the scene, and it may still finish." |
| D-5 | The command file is in none of the folders | Check `outbox\` once more (as D-1); if still no matching result → `UNRESOLVED` |
| D-6 | `UNRESOLVED` | `OUTCOME_UNKNOWN`, `partial=UNKNOWN`: "KYRON could not confirm what happened to the command in Blender. Check the scene." |

**The add-on's side:**
- The add-on refuses any command after `expires_at`. So a command that stays in `inbox\` after D-3 is very unlikely to run later.
- KYRON still does **not** report that as "nothing was changed", because it cannot prove it. Only these support "nothing was changed" (r5):
  - proof that the command was never published (§4.8 B-1 to B-4);
  - KYRON's own successful withdrawal (D-2, D-3; B-5);
  - a valid `rejected` result (A-2).
  **The absence of a command file from any folder is never, by itself, such proof** (G-1; D-5).

**Timing guarantees (r8; admission wording corrected in r9).** All times are on KYRON's monotonic clock, measured from the publication rename attempt (step 1). The values are unchanged from r7 (AQ-4; 1 s grace accepted in r7). **(r9) Every guarantee below is an admission check:** KYRON reads the monotonic clock immediately before an operation and initiates the operation only if that reading shows the applicable limit has not been reached. The clock reading and the operation's actual start are separate events. OS scheduling can delay the start, so an admitted operation may actually begin after the limit. KYRON does not claim a start-time guarantee it cannot enforce.

| # | Guarantee | How it is enforced |
|---|---|---|
| T-1 | **Wait deadline.** A new result check of the waiting phase (step 5) is initiated only when the preceding clock check observes that `action_timeout` (Blender: 15 s) has not been reached. | Admission check before each check |
| T-2 | **Cutoff.** A file-system operation for this action is initiated only when its immediately preceding clock check observes that the cutoff has not been reached. The cutoff is `action_timeout` plus the executor's fixed margin (Blender: 15 s + 2 s = 17 s; any executor: ≤ 30 s). This covers every existence check, read and rename of the deadline procedure. A D-3 retry is initiated only if that check also observes that the 1 s grace has not ended. **This is an admission rule, not a start-time guarantee:** scheduling latency between the check and the call may make the call begin after the cutoff. | Admission check immediately before every file-system call |
| T-3 | **Evidence.** A call contributes evidence only if the clock check made after it returns observes that the cutoff has not been reached. The clock is monotonic and read after the call returns, so this rule can only discard evidence; it never accepts a call that completed after the cutoff. If no outcome is established when a check observes the cutoff — including when a call is still in flight — the action is `UNRESOLVED` → `OUTCOME_UNKNOWN`, `partial=UNKNOWN` (D-6, B-7). A call that completes after the cutoff never makes the outcome more certain, even if it succeeded. | Clock check after each call returns |
| T-4 | **Return.** `execute` returns as soon as the outcome is known. Otherwise it returns once a clock check observes the cutoff, or, if a call is in flight then, as soon as that one call returns. The procedure runs once, in order, on the mission worker with no extra thread (R-6), so at most one admitted call can be in flight. The actual return time is also subject to scheduling latency. | Sequential procedure; no loop back |
| T-5 | **Shutdown.** The Mission Manager stops waiting for a running action after 5 s (M4 decision D-5) through a timed wait on another thread. It depends neither on the worker nor on any file-system call; it returns after about 5 s, subject only to scheduling latency. The executor's `shutdown()` initiates a withdrawal attempt only when its preceding clock check observes that the shared 1 s grace has not ended. An admitted attempt may start late and may overrun. | Timed thread wait; admission check before each call |

**What is not guaranteed (r8, r9).** KYRON cannot bound or interrupt the duration of a file-system call (for example, a call held by antivirus scanning or a file lock), and it cannot control OS scheduling. Therefore:
- r9 does **not** claim that `execute` always returns within 17 s (or within the 30 s ceiling). It also does **not** claim that no file-system operation starts at or after the cutoff.
- Beyond the cutoff, the return can be delayed by two things, and KYRON bounds neither of them:
  - scheduling latency;
  - the duration of **at most one** admitted call (T-2, T-4).
- On the local `%LOCALAPPDATA%` folder these calls normally take milliseconds and scheduling latency is small, so an action normally ends within about 17 s. This is an expectation, not a guarantee.
- A late or blocked call delays only KYRON's own report. It cannot make the outcome more certain (T-3). It does not extend the command's `expires_at`, so the add-on still refuses an unclaimed command after it. It does not delay the Mission Manager's 5 s shutdown wait (T-5).
- KYRON never kills Blender, the host application or its own worker thread to enforce a bound (R-1). No wait is unlimited: every wait is ended by a clock check or a timed wait, and only an already admitted call can outlast it.

**Other points:**
- Every outcome other than D-1 `COMPLETED` fails the mission.
- `expires_at` uses UTC wall-clock time, while KYRON's deadline uses its monotonic clock. A large system clock change could make the add-on accept or refuse slightly early or late. That case also ends in `OUTCOME_UNKNOWN`, never `COMPLETED`.

**If Blender finishes after KYRON gave up** (the `OUTCOME_UNKNOWN` case): the add-on still writes its result to `outbox\`. KYRON does **not** change the mission record afterwards: missions are not resumed or re-graded in V1 (D10), and the record already says the outcome is unknown. At the next `execute` and at start, KYRON removes late result files for commands it no longer waits for, and logs only their count. (r6, AQ-8) Late results do not re-grade or change the mission outcome in V1. Mission records are not resumed or automatically reconciled in V1. No late-result mechanism may increase the certainty of the original mission outcome. The user checks Blender. (r7, PC-11 accepted) No automatic mission-history entry such as "Blender later reported" is added. The cleanup and count-only logging described above change no mission record and do not change its certainty.

**Why `expires_at` exists:** it protects against a command left in `inbox\` by a KYRON crash between steps 1 and 5. Without it, Blender started hours later would execute a stale command. With it, the add-on rejects the command and nothing happens.

**Interaction with shutdown (5 s, M4 decision D-5):**
- The Mission Manager's stop gives up on a blocked action after 5 s and records the mission failed (interrupted), outcome unknown — that rule is unchanged.
- The executor's `shutdown()` (R-11, after the Mission Manager has stopped) tries to withdraw any of its commands still in `inbox\`. (r7) All of these attempts share one 1 s grace period in total (as D-3); (r8, r9) an attempt is initiated only while the preceding clock check observes the grace has not ended (T-5). A command it cannot withdraw is left to expire; the add-on refuses it after `expires_at`.
- A command already claimed cannot be stopped; the interrupted record already says "commands already sent to the application may still run there" (D10).
- (r6, AQ-4, AQ-8) The bounds do not authorize force-killing Blender or the host application. A command already claimed by Blender is never assumed stopped. Shutdown keeps the timeout, withdrawal and uncertainty safeguards of this section.

**Bounds summary (r8, r9):** KYRON admits result checks only before 15 s and file-system operations only before the 17 s cutoff (15 s + margin of at most 2 s; ceiling for any executor: 30 s; AQ-4). Each admission is decided by a clock check; an admitted operation may start after the limit because of scheduling latency. It returns once a check observes the cutoff, or when the one admitted call then in flight returns (T-1 to T-4). (r7, CC-9) At shutdown, KYRON stops waiting for a running action after 5 s (M4 decision D-5); the executor's `shutdown()` admits withdrawal attempts only while its 1 s grace has not ended (T-5). A Blender action can outlive KYRON inside Blender only if Blender had already claimed it, or, very unlikely, claimed it just before `expires_at` while KYRON could not withdraw it.

### 4.6 (r2, rewritten in r3 for C-1 and C-3; aligned in r4) Outcome and partial-change semantics

*(r4: §4.8 is the normative matrix. This section explains the meaning of each outcome; where wording differs, §4.8 governs.)*

**Outcomes (r3).** Each outcome is defined by the **evidence** KYRON holds, not by what probably happened.

| Outcome | Required evidence | Meaning for the application | Allowed `partial` |
|---|---|---|---|
| `COMPLETED` | A valid matching result in §4.8 row A-1 | The intended change was applied, confirmed at that moment | `NO` only |
| `REFUSED` | §4.8 rows B-1 to B-4 (never published; r7, CC-7), B-5 (KYRON's own withdrawal succeeded) or A-2 (valid `rejected` result, written only before any scene-changing call) | Nothing was changed by this action | `NO` only |
| `FAILED` | A valid matching result in §4.8 rows A-3, A-4 or A-5 — the application attempted the action and reported an error. **Nothing else yields `FAILED`** (R-8, R-12) | Depends on `partial` | `NO` (A-3), `YES` (A-4) or `UNKNOWN` (A-5) |
| `OUTCOME_UNKNOWN` | §4.8 rows B-6 to B-11, and B-12 when §4.5 gives no proof: claim observed without a result, unresolved withdrawal, matching-but-inconsistent result, local executor exception, interruption at shutdown, disallowed executor result, ambiguous publication after a failed write | Anything from nothing to everything may have happened, and the action may still finish | `UNKNOWN` only |

**Partial changes (r3, C-1).** `partial` is tri-state. "Unknown" is never shown as "no".

| `partial` | With `FAILED`, it means | Evidence the add-on must report |
|---|---|---|
| `NO` | The application attempted the action, failed, and its post-check shows that **no scene change from this action remains**. (r5, G-2) This does **not** prove that no transient change happened during the attempt. | §4.8 evidence E-F0 |
| `YES` | Some, but not all, intended changes were applied and remain | §4.8 evidence E-F1 |
| `UNKNOWN` | The application cannot establish what remains. (r6, TC-2) Either the post-check could not finish (`postcheck_failed`), or it finished but what remains matches neither E-F0 nor E-F1 (`unclassified_changes`); §4.7 | §4.8 evidence E-FU |

**Rules (r3):**
- (r4) The add-on reports `partial`; KYRON classifies the result as R-13 states: non-matching → ignored; matching but inconsistent → `OUTCOME_UNKNOWN`/`UNKNOWN` (B-8); valid → the §4.8 row. KYRON never raises certainty and never invents a `partial` value.
- `COMPLETED` and `REFUSED` always carry `partial=NO`. `OUTCOME_UNKNOWN` always carries `partial=UNKNOWN`. Any other pairing is not accepted (§4.8 B-11).
- **User messages follow the evidence:**
  - `REFUSED`: "nothing was changed";
  - `FAILED`/`NO` (r5, G-2): "Blender reported an error. No scene changes from this action remain." — never "changed nothing";
  - `FAILED`/`YES`: "Blender reported an error after applying part of the request: … These remain in the scene. Undo (Ctrl+Z) in Blender may remove them; please check the scene" (r7, CC-10: no claim of complete reversibility);
  - `FAILED`/`UNKNOWN` and `OUTCOME_UNKNOWN`: "some changes may remain in the scene — please check it".
- `FAILED` versus `REFUSED`: a valid `rejected` result is `REFUSED` **only** because the add-on writes `rejected` exclusively before its first scene-changing call (§4.7 `phase`; evidence E-R). A problem at or after that call is always `failed`, never `rejected`; and a `failed` result before that call is not an allowed combination (§4.8) — the add-on must report it as `rejected` with the applicable `reason_code`, or, (r7, CC-15) if no `reason_code` applies, write no result (§4.7 rule 0b).

**Reducing partial changes.** (r7, PC-12 accepted) All four items are the V1 CREATE behaviour. Item 3 is also an AA decision (§6 addendum, part 4). None of them claims automatic rollback or complete reversibility.

1. **Validate everything before the first change.** The add-on checks the whole command first: primitive in the allow-list, material preset known, quantity within a cap (20 per command; PC-6), all values in range. Any problem → `rejected` → `REFUSED`. With full validation, most failures happen before anything changes.
2. **One undo step.** The add-on pushes one Blender undo step named "KYRON: <action>" before the command (`bpy.ops.ed.undo_push`), intended to let the user undo the command with one Ctrl+Z. (r7, CC-11) This is not a guarantee of complete reversibility. Whether one Ctrl+Z removes exactly this command's changes must be verified in every supported Blender version before implementation (§7, implementation prerequisite IP-2).
3. **No automatic rollback in V1.** Undoing a half-finished command would mean deleting objects. Even objects KYRON itself just created count as a deletion under R-2, which needs a separate Owner decision. So it is not done automatically.
4. **Honest partial report.** If an error happens after some changes (for example, 6 of 10 cubes created), the add-on reports `failed` with `partial: "yes"` and what was applied: counts and the names of the objects it created. KYRON returns `FAILED`, `partial=YES`, message: "Blender created 6 of 10 objects before an error. The 6 remain in the scene. Undo (Ctrl+Z) in Blender may remove them; please check the scene." If the add-on cannot establish what remains, it reports `partial: "unknown"` and KYRON says "some changes may remain". The mission fails; it is never `COMPLETED`.

### 4.7 (r2, extended in r3 for C-4) What counts as application-side confirmation

**Atomic result writing (r3, C-4) — required of the add-on:**

0. (r4) Write **at most one result per command id**. Never overwrite or replace a result once written.
0a. (r5, G-1) Claim only command files whose names are exactly `<id>.json` with a well-formed id. Never read, claim, rename or delete `*.tmp` files in `inbox\`.
0b. (r6, PC-8; accepted r7) A `rejected` result echoes `contract_version`, `id`, `nonce` and `operation` exactly as read from the command. If the command cannot be parsed far enough to read them, the add-on writes no result, and KYRON's deadline procedure decides (§4.5 D-4: `OUTCOME_UNKNOWN`). (r7, CC-12) Likewise, if the add-on's own code fails before its first scene-changing call for a reason that has no `reason_code`, it writes no result, and KYRON's deadline procedure decides. It never reports such a case as `failed` (X-5) or with a reason that does not apply.
0c. (r6, PC-5; accepted r7) CREATE changes the scene only through Blender data-API calls (creating meshes and objects, assigning materials, linking objects to the scene's collection), never through scene-changing `bpy.ops` operators, so selection, active object and mode are not changed. Before its first scene-changing call the add-on takes the before-snapshot (scope under `postconditions`, below). If the snapshot cannot be taken, the add-on changes nothing and writes `rejected` with `reason_code = precheck_failed`.

1. Write the complete result to `outbox\<id>.json.tmp` in the same folder, flush it to disk, then rename it to `outbox\<id>.json` (`os.replace`, atomic on one NTFS volume).
2. Only then remove `processing\<id>.json`.
3. Never write a result in place.
4. KYRON never reads `*.tmp` files.
5. If a result file is momentarily locked (sharing violation), KYRON retries within T-1 and T-2 (r8, r9: a retry is initiated only when the preceding clock check observes that the cutoff has not been reached) and does not treat the lock as a result.

**Result fields (r3):**
- `contract_version`;
- `id`;
- `nonce`;
- `operation` (for example `CREATE`);
- `status`: `completed`, `failed` or `rejected`;
- `phase`: `before_changes` or `after_changes` — (r4) the boundary is the add-on's **first scene-changing call** (an operator or data-block creation that can modify the scene); read-only look-ups do not cross it;
- `partial`: `no`, `yes` or `unknown`;
- `applied`: (r7, CC-8) the names of the objects in `new_objects` (§4.8 field table); their types are in `new_objects`;
- `postconditions` — (r4) an object with:
  - `performed` (true/false): whether the post-check ran to the end;
  - `scene_changing_calls`: how many scene-changing calls were made;
  - `new_objects`: identity, name, type and material of every object that exists after but not before the command (by object identity, not by name);
  - `modified_objects`: identities of pre-existing objects whose data changed;
  - (r6, PC-4; accepted r7) `new_data`: identity, kind (`mesh` or `material`) and name of every mesh or material data-block that exists after but not before the command;
  - (r6, PC-4; accepted r7) **scope and identity:** the before- and after-snapshots cover `bpy.data.objects`, `bpy.data.meshes`, `bpy.data.materials` and the objects linked to the scene's collections. Identity is Blender's per-session identifier `ID.session_uid`, never the name. (r7) Verifying that `ID.session_uid` is available in every supported Blender version is an implementation prerequisite (§7, IP-1), not an open ADR-005 decision. An object is *modified* if it existed before and was removed, or its mesh, material slots, transform or collection membership changed. `postconditions` is required in every result (§4.8 field table);
- (r4) `reason_code` (only for `rejected`): one of `expired`, `unsupported_version`, `unsupported_operation`, `invalid_parameters` and (r6, PC-3; accepted r7) `precheck_failed`; meanings in the `reason_code` table below;
- (r4) `error_code` (only for `failed`): (r6, TC-1) exactly one of the four values in the `error_code` table below; no other value is valid;
- (r4) `unknown_reason` (only for `failed` with `partial=unknown`): (r6, TC-2) exactly one of the two values in the `unknown_reason` table below; no other value is valid. r4's four example values are replaced (mapping below the table);
- `message`: short, no user text.

**(r6, TC-1, TC-2) Fixed value lists for CREATE — technical clarifications PC-1 to PC-3 and PC-10, accepted in r7 (§5.2).** The lists are exhaustive. A value that is not listed, or a combination these tables do not allow, fails V-6: the result is matching-but-inconsistent (§4.8 B-8). The lists apply to CREATE only; any other operation defines its own lists in its package specification before its capability is enabled (R-3, §4.8).

`reason_code` — only with `status = rejected`, `phase = before_changes`, `partial = no` (row A-2, evidence E-R):

| Value | Meaning and triggering condition |
|---|---|
| `expired` | The add-on read the command after its `expires_at` |
| `unsupported_version` | The command's `contract_version` is not one the add-on supports |
| `unsupported_operation` | The command's `operation` is not one the add-on implements |
| `invalid_parameters` | A command parameter is missing, of the wrong type, out of range, or not in its allow-list (§4.8 CREATE parameters) |
| `precheck_failed` | (PC-3, accepted r7) A read-only step required before the first scene-changing call failed: the before-snapshot (rule 0c) or the undo-step push (§4.6 item 2) |

`error_code` — only with `status = failed`, which always has `phase = after_changes` (rows A-3 to A-5; `failed` with `before_changes` is X-5, not accepted). `error_code` names the **first** error that occurred (PC-10):

| Value | Meaning | Triggering condition | Allowed `partial` (row, evidence) | Required with it | Forbidden with it |
|---|---|---|---|---|---|
| `operator_error` | A Blender call that changes the scene failed | A scene-changing data-API call raised an exception or did not create what it should | `no` (A-3, E-F0); `yes` (A-4, E-F1); `unknown` (A-5, E-FU) with `unknown_reason` `postcheck_failed` or `unclassified_changes` | the fields and evidence of that row (§4.8) | `reason_code`; `unknown_reason` unless `partial = unknown` |
| `internal_error` | The add-on's own code failed | An error outside any Blender call, after the first scene-changing call and before the post-check | as `operator_error` | as `operator_error` | as `operator_error` |
| `postcheck_error` | The post-check itself failed | Every scene-changing call returned without error, but the post-check could not finish | `unknown` (A-5, E-FU) only, with `unknown_reason = postcheck_failed` | `postconditions.performed = false` | `reason_code`; `partial = no` or `yes`; `unknown_reason = unclassified_changes` |
| `postcondition_mismatch` | The scene does not match the request although no call failed | Every scene-changing call returned without error and the post-check finished, but E-C does not hold | `no` (A-3, E-F0); `yes` (A-4, E-F1); `unknown` (A-5, E-FU) with `unknown_reason = unclassified_changes` only | `postconditions.performed = true`; the fields and evidence of that row | `reason_code`; `unknown_reason = postcheck_failed` |

`unknown_reason` — only with `status = failed`, `phase = after_changes`, `partial = unknown` (row A-5, evidence E-FU); forbidden in every other row:

| Value | Meaning and valid context | `postconditions.performed` | Allowed `error_code` | Required evidence |
|---|---|---|---|---|
| `postcheck_failed` | The post-check started but could not finish, so what remains cannot be established | `false` (required) | `operator_error`, `internal_error`, `postcheck_error` | E-FU; any `new_objects`, `new_data` or `applied` reported are information only |
| `unclassified_changes` | The post-check finished, but what remains satisfies neither E-F0 (nothing from this action remains) nor E-F1 (a correct subset of the request remains). Examples, not a complete list of cases: a pre-existing object was modified; a new object has the wrong type; a new mesh or material is not used by a new object; the full requested result is present although an error occurred | `true` (required) | `operator_error`, `internal_error`, `postcondition_mismatch` | E-FU; the reported `postconditions` must satisfy neither E-F0 nor E-F1 (PC-7) |

r4's example values that are not kept:
- `snapshot_unavailable` — a before-snapshot failure now stops the command before any change (`rejected`, `precheck_failed`), and an after-change failure is `postcheck_failed`;
- `error_inside_operator` — an error inside a call is reported as `error_code = operator_error`, and the post-check then decides `partial` (E-F0, E-F1 or E-FU);
- `scene_changed_during_command` — now part of `unclassified_changes`.

`postcheck_failed` is kept unchanged.

**Validation by KYRON (r4, F-1/F-2). Two stages, as R-13 defines:**

| # | Stage | Check | If it fails |
|---|---|---|---|
| V-1 | 1 — belongs to this command? | Complete JSON document matching the result schema. (r6, PC-9; accepted r7) The schema check covers field names (all known), value types, and the fields required in every row; the per-row presence rules are checked at V-6 | **Non-matching**: ignored; waiting continues; §4.5 decides |
| V-2 | 1 | `contract_version` equals the command's | Non-matching: ignored |
| V-3 | 1 | `id` equals the command id | Non-matching: ignored |
| V-4 | 1 | `nonce` equals the command's nonce | Non-matching: ignored |
| V-5 | 1 | `operation` equals the command's operation | Non-matching: ignored |
| V-6 | 2 — consistent? | The (`status`, `phase`, `partial`) combination is an **allowed row** A-1 to A-5 of §4.8, and (r6) that row's field rules hold: required fields present, forbidden fields absent (§4.8 field table), values from the fixed lists, and the `error_code` / `partial` / `unknown_reason` combination allowed by the §4.7 tables | **Matching-but-inconsistent**: `OUTCOME_UNKNOWN`, `partial=UNKNOWN` (B-8); stop waiting |
| V-7 | 2 | The **evidence** required by that row (§4.8 E-C, E-R, E-F0, E-F1, E-FU) is present and agrees with the command | Matching-but-inconsistent: as V-6 |
| V-8 | — | (r8) Read by a call that completed before the cutoff (§4.5 T-3) | Late: not evidence for this action; removed later (§4.5) |

**A Blender action is `COMPLETED` only when** a matching result passes V-6 and V-7 in row A-1 and was read before the cutoff (r8, §4.5 T-3). The `applied` list is kept in the mission's action record.

**Not confirmation:**
- the command file leaving `inbox\` (only a claim);
- Blender running;
- the add-on being enabled;
- no error file;
- an add-on "heartbeat";
- a result whose nonce does not match;
- a result read after the cutoff (r8, §4.5 T-3);
- (r3) a failed withdrawal (§4.5);
- (r3) a `*.tmp` or partially written file;
- (r3/r4) a non-matching result (fails V-1 to V-5), a matching-but-inconsistent result (fails V-6 or V-7) or a late result (V-8).

**Limits of the confirmation:**
- **Point in time.** It does not show that the user kept the change (they may undo it).
- **Not a security boundary.** Another program running as the same Windows user could write a fake result file in `%LOCALAPPDATA%`. The nonce prevents accidental mix-ups (stale or foreign results), not deliberate forgery.

(r6, AQ-10) The atomic result-writing mechanism and two-stage result validation are acceptable for a single-user personal-use V1. The confirmation mechanism is not a security boundary. Late results are not accepted as evidence for the original action (V-8).

### 4.8 (r4, F-2/F-3/F-5) Outcome-consistency matrix — normative

Every action outcome comes from exactly one row below. **A combination or source not listed is never accepted**; KYRON records it as `OUTCOME_UNKNOWN`, `partial=UNKNOWN`. The evidence rules are stated for CREATE, the only operation proposed for M6. Any other operation must define its evidence for each allowed row in its package specification before its capability may be enabled. (r6, AQ-10; §6 addendum part 5) CREATE evidence is not automatically sufficient for any other operation and is never generalized to one: each operation defines its own required evidence, allowed outcome combinations and validation rules.

**A. Results written by the application (add-on), after passing stage 1 (V-1 to V-5).** All 18 combinations of `status` × `phase` × `partial`:

| Row | `status` | `phase` | `partial` | Outcome | Required evidence (V-6, V-7) |
|---|---|---|---|---|---|
| **A-1** | `completed` | `after_changes` | `no` | `COMPLETED`, `NO` | **E-C** |
| **A-2** | `rejected` | `before_changes` | `no` | `REFUSED`, `NO` | **E-R** |
| **A-3** | `failed` | `after_changes` | `no` | `FAILED`, `NO` | **E-F0** |
| **A-4** | `failed` | `after_changes` | `yes` | `FAILED`, `YES` | **E-F1** |
| **A-5** | `failed` | `after_changes` | `unknown` | `FAILED`, `UNKNOWN` | **E-FU** |
| X-1 | `completed` | `before_changes` | any (3) | not accepted → B-8 | — (completion without a change) |
| X-2 | `completed` | `after_changes` | `yes` or `unknown` (2) | not accepted → B-8 | — (contradicts completion) |
| X-3 | `rejected` | `after_changes` | any (3) | not accepted → B-8 | — (a rejection after a change is a failure) |
| X-4 | `rejected` | `before_changes` | `yes` or `unknown` (2) | not accepted → B-8 | — (nothing can remain before any change) |
| X-5 | `failed` | `before_changes` | any (3) | not accepted → B-8 | — (a problem before any change must be reported as `rejected`) |

Rows A-1 to A-5 are 5 combinations; X-1 to X-5 cover the other 13 (3 + 2 + 3 + 2 + 3). Total 18.

**Evidence definitions (CREATE).** Every field named must be present; any disagreement with the command makes the result matching-but-inconsistent (B-8).

(r6, TC-3) **The rules below are exhaustive for CREATE.** (r7) The technical clarifications they use (PC-4, PC-6, PC-7) are accepted (§5.2). They apply to CREATE only.

CREATE command parameters (PC-6, accepted r7):
- `primitive` (from the package specification's allow-list);
- `quantity` (an integer from 1 to 20);
- `material` (optional; a preset from the package specification's allow-list).

**Field presence by row** (required in every row, checked at V-1: `contract_version`, `id`, `nonce`, `operation`, `status`, `phase`, `partial`, `message`, `postconditions`):

| Field | A-1 (E-C) | A-2 (E-R) | A-3 (E-F0) | A-4 (E-F1) | A-5 (E-FU) |
|---|---|---|---|---|---|
| `reason_code` | forbidden | required (§4.7 list) | forbidden | forbidden | forbidden |
| `error_code` | forbidden | forbidden | required (§4.7 list, `partial = no` allowed) | required (§4.7 list, `partial = yes` allowed) | required (§4.7 list, `partial = unknown` allowed) |
| `unknown_reason` | forbidden | forbidden | forbidden | forbidden | required (§4.7 list, allowed with the `error_code`) |
| `postconditions.performed` | `true` | `false` | `true` | `true` | `false` for `postcheck_failed`; `true` for `unclassified_changes` |
| `postconditions.scene_changing_calls` | ≥ 1 | 0 | ≥ 1 | ≥ 1 | ≥ 1 |
| `postconditions.new_objects` | exactly `quantity` entries | empty | empty | 1 to `quantity` entries | any (information only) |
| `postconditions.modified_objects` | empty | empty | empty | empty | any (information only) |
| `postconditions.new_data` (PC-4, accepted r7) | each entry used by an object in `new_objects` | empty | empty | each entry used by an object in `new_objects` | any (information only) |
| `applied` | exactly the names of `new_objects` | empty | empty | exactly the names of `new_objects` | any (information only) |

**Evidence rules:**

| Code | Row | Evidence required (in addition to the field table) |
|---|---|---|
| **E-C** | A-1 | Every new object has the requested `primitive` type and, if `material` was requested, that material. Nothing else changed: no modified object, and no new mesh or material that a new object does not use |
| **E-R** | A-2 | `reason_code` from the §4.7 list. Nothing was changed: no scene-changing call was made (`scene_changing_calls = 0`) |
| **E-F0** | A-3 | `error_code` from the §4.7 list, allowed with `partial = no`. The completed post-check — an identity comparison of the snapshot scope (§4.7) before and after the command, not by names — shows that **no scene change from this action remains**. (r5, G-2) This is not evidence that none occurred transiently; user message per §4.6 |
| **E-F1** | A-4 | `error_code` from the §4.7 list, allowed with `partial = yes`. Each new object has the requested `primitive` type and either the requested material or none. E-C does not hold: fewer objects than `quantity`, or at least one object lacks the requested material. CREATE must not modify existing objects, so a non-empty `modified_objects` makes the result inconsistent |
| **E-FU** | A-5 | `error_code` and `unknown_reason` from the §4.7 lists, in an allowed combination — **evidence explaining why the extent of changes cannot be determined**. For `postcheck_failed`, `performed = false`. For `unclassified_changes`, `performed = true` and the reported `postconditions` satisfy neither E-F0 nor E-F1; if they satisfy either, the result is inconsistent (B-8; PC-7, accepted r7). Any `new_objects`, `new_data` or `applied` reported are kept **for information only** and never turned into `YES` or `NO` |

**B. Outcomes from KYRON-side evidence (no valid application result).**

| Row | Source | Outcome | Evidence KYRON holds |
|---|---|---|---|
| B-1 | Registry refuses an action not in `capabilities` (R-3) | `REFUSED`, `NO` | `execute` was never called |
| B-2 | Executor validation fails before writing a command | `REFUSED`, `NO` | The executor returns before any write to `inbox\` |
| B-3 | (r5, G-1) Writing the command fails **before** the publication rename was attempted (§4.5 step 1): creating, writing, flushing or closing `inbox\<id>.json.tmp` failed | `REFUSED`, `NO` | **KYRON's own publication record shows the rename was never attempted.** Because the add-on never touches `*.tmp` files (§4.7 rule 0a), the command was never available to it. KYRON then removes its own temporary file. **No folder check is used as evidence.** |
| B-4 | Executor already shut down (R-11) | `REFUSED`, `NO` | No write after `shutdown()` |
| B-5 | KYRON's own withdrawal rename succeeded (§4.5 D-2, D-3) | `REFUSED`, `NO` | The command file is in `withdrawn\` by KYRON's rename |
| B-6 | Claim observed, no matching result by the deadline (§4.5 D-4) | `OUTCOME_UNKNOWN`, `UNKNOWN` | `processing\<id>.json` seen; no result |
| B-7 | Unresolved at the deadline (§4.5 D-3 failing, D-5, D-6) — **including a failed withdrawal, which alone never proves execution (F-6)** | `OUTCOME_UNKNOWN`, `UNKNOWN` | None sufficient |
| B-8 | Matching-but-inconsistent result (R-13; rows X-1 to X-5; failed V-6/V-7) | `OUTCOME_UNKNOWN`, `UNKNOWN` | The application answered, but not credibly |
| B-9 | Exception escaping `execute` (R-8) | `OUTCOME_UNKNOWN`, `UNKNOWN` | Delivery cannot be ruled out |
| B-10 | Mission Manager shutdown interruption (D10, D-5 bound) | `OUTCOME_UNKNOWN`, `UNKNOWN`; mission failed (interrupted) | The action had not returned in time |
| B-11 | `ActionResult` from an executor whose outcome/`partial` pair is not one of `COMPLETED/NO`, `REFUSED/NO`, `FAILED` with `NO`, `YES` or `UNKNOWN`, `OUTCOME_UNKNOWN/UNKNOWN` | `OUTCOME_UNKNOWN`, `UNKNOWN` | Contract violation by the executor |
| B-12 | (r5, G-1) Writing the command fails **during or after** the publication rename attempt (the rename call raised, or a later step of the write failed). Publication is **ambiguous**: the command may be in `inbox\`, already claimed into `processing\`, processed, or answered | **No immediate outcome.** The command is treated as **possibly published** and §4.5 continues unchanged: a valid matching result decides (A-1 to A-5); an inconsistent one gives B-8; at the deadline, D-1 to D-6 apply. `REFUSED` is possible only through KYRON's own successful withdrawal (B-5) or a valid `rejected` result (A-2). Otherwise → `OUTCOME_UNKNOWN`, `UNKNOWN` | KYRON's own publication record (attempted), plus whatever §4.5 establishes. **The absence of `inbox\<id>.json` is never used to conclude non-delivery.** |

**Consequences.** `COMPLETED` comes only from A-1. `FAILED` comes only from A-3, A-4 and A-5. `REFUSED` comes only from A-2 and B-1 to B-5. All else is `OUTCOME_UNKNOWN`. (r5) A write failure gives `REFUSED` only under B-3; under B-12 it is decided like any published command.

### 4.9 (r9) Scope note — executor deadlines are not readiness (clarification; adds no rule)

**Two different concepts:**
- The deadlines and cutoffs in R-1 and §4.5 bound how long KYRON *waits* for one executor action and keep shutdown responsive.
- Whether KYRON can honestly tell the user that something they asked for is done or ready depends only on the evidence for each action (§4.8).

Reaching a deadline or cutoff **never** means, by itself, that:
- the action completed (`COMPLETED` requires row A-1; R-4, R-12);
- work was saved;
- an in-flight operation was abandoned or stopped. KYRON does not terminate it (R-1, R-2), and it may still be running in the application, which is why the outcome is `OUTCOME_UNKNOWN` (§4.5);
- the system is ready for anything.

**Three distinct cases, all already defined:**
- **Safe cancellation:** an action is cancelled safely only before publication (B-1 to B-4) or by KYRON's own successful withdrawal (B-5) → `REFUSED`. Missions are paused or cancelled only between actions (D10).
- **Unresolved in-flight operation:** `OUTCOME_UNKNOWN` → the mission fails and the user is told that changes may remain and to check the application (§4.4, §4.6). KYRON never kills the operation and never claims it finished. Example: if a supported application were still saving a project after 17 s, KYRON would report that the outcome is unknown. It would neither stop the save nor say it was saved.
- **Readiness reporting:** any workflow that tells the user "ready" may do so only if every action it depends on is `COMPLETED` (§4.4: a mission is never `COMPLETED` unless every action is `COMPLETED` with `partial=NO`). A deadline, a cutoff or an `OUTCOME_UNKNOWN` action means the workflow must not report readiness.

**Where the fuller workflow belongs:**
- A user-requested preparation workflow (for example "Eren, start GTA 5": save work, prepare the PC, then report "Your system is ready") is **not specified here and is not in the approved V1 scope**. The V1 Freeze 1.4.0 (A-4 §3) contains no such workflow, and ADR-011 requires a separate Project Owner decision for anything outside A-4 §3.
- If such a workflow is ever authorized:
  - its multi-step behaviour belongs to the mission and workflow rules (ADR-011 D10, Mission Manager) and to that feature's own package specification;
  - its behaviour is to be decided with the Project Owner first.
- **Not V1 requirements** (Project Owner, 2026-12-11; possible V2/V3 candidates after a hardware upgrade): advanced task-priority management, autonomous activity switching, context-aware transition systems.

## 5. Questions for the Architecture Authority — decisions

**Architecture Authority outcomes (r9 record).**
- On r2: APPROVE WITH CHANGES (C-1 to C-4).
- On r3: APPROVE WITH FURTHER CHANGES (F-1 to F-6; header).
- On r4: APPROVE WITH CHANGES (G-1 to G-2; header).
- On r5: APPROVE WITH CHANGES; G-1 and G-2 **accepted / resolved**; AQ-1 to AQ-10 decided; addendum text proposed; TC-1 to TC-4 required (source: `AA_DECISION_PACKAGE_ADR-005_r5_REVIEW_2026-12-11.md`, SHA-256 `7ff8bd6b32f26f7907ccb5706de2ac45447d42d9c904255a70978ba43a9d489f`).
- On r6: PC-1 to PC-14, AD-1 to AD-3 and the 1 s withdrawal grace period accepted (r7 consolidation instruction, `R7_CONSOLIDATION_INSTRUCTION_2026-12-11.md`, SHA-256 `df1f7d44ca67b6f2d56786258bb2d6a060d81d77bf2740d3e07acfba9aa0d714`).
- On r7 (final review): one blocker — the strict 17 s total could not be substantiated. Resolved in r8 by §4.5 T-1 to T-5 (instruction: `R8_TIMING_CORRECTION_INSTRUCTION_2026-12-11.md`, SHA-256 `b32fa9d41d7e2688dd830852d9d019ec5c714e4801caa9942e824341ca446387`).
- On r8: remaining timing blocker — the start-time wording of T-2 was not enforceable. Resolved in r9 by admission-check wording (§4.5 T-1 to T-5); readiness scope note added as §4.9 (instruction: `R9_TIMING_AND_SCOPE_INSTRUCTION_2026-12-11.md`, SHA-256 `3237fdd30d17468a3c178a8778a204795f86923a684449d36ce47c75314f618f`).

**G-1 and G-2 (accepted / resolved on r5) are preserved unchanged:** §4.5 step 1 publication rule, §4.5 list of proofs, §4.7 rule 0a, §4.8 rows B-3 and B-12 (G-1); the §4.6 partial table `NO` row, the `FAILED`/`NO` message and the E-F0 note (G-2). Neither r6 nor r7 identifies a contradiction that would reopen them.

**Earlier gap closed.** The outstanding-decisions package (`ADR-005_AA_OUTSTANDING_DECISIONS_PACKAGE.md`, SHA-256 `fde08c5844e7ad9bd8c7c2df36acc54548a6fa5b50ece195b35e7eaf1eba9405`) recorded the AQ answers and the addendum text as missing. They are now supplied by the source above. The earlier r2 answers, which were never supplied, are not reconstructed. The decisions below are on the r5 wording (AQ-8 to AQ-10 cite r5 sections).

### 5.1 AQ-1 to AQ-10 — Architecture Authority decisions (verbatim)

#### AQ-1 — Formal Addendum or ADR-011 Resolution?

**Question (r5 wording, unchanged):** Is adopting this reduced V1 contract an amendment to ADR-005 that needs a formal addendum (as for ADR-002), or can it be recorded as an ADR-011 Q-4 resolution?

**AA decision (verbatim from the source):**

> AA Decision: Formal ADR-005 V1 Disposition Addendum required.
> The reduced V1 executor interface departs from the approved ADR-005 SDK requirements. An ADR-011 resolution alone is insufficient to amend ADR-005.
> The reduced interface must be explicitly documented through a formal V1 disposition addendum, reviewed by the AA, approved by the Project Owner, and formally recorded before becoming effective.

**Classification:** Decision. It confirms the §2 recommendation. **Required change:** the reduced interface must be documented in a formal ADR-005 V1 disposition addendum, reviewed by the AA, approved by the Project Owner and formally recorded before it is effective.
**Incorporated in:** §2 (reference), §6 (addendum text), §7 (steps)

#### AQ-2 — Defer `get_status()`, `health_check()`, and Engine States?

**Question (r5 wording, unchanged):** Defer `get_status()` / `health_check()` and the engine states in V1?

**AA decision (verbatim from the source):**

> AA Decision: AGREE — defer in V1.
> There is no current V1 consumer requiring these interfaces. V1 shall not implement unused lifecycle, health-check, or continuous engine-state monitoring machinery.
> The V1 interface may be reduced to:
>
> * `metadata`
> * `capabilities`
> * `execute(request)`
> * `shutdown()`

**Classification:** **Accepted position** (r5 S-1, S-8).
**Incorporated in:** §4.1 S-1, S-8; §4.2 interface (unchanged); consistency correction CC-1

#### AQ-3 — Are Four `ActionOutcome` Values Sufficient?

**Question (r5 wording, unchanged):** Is the four-value `ActionOutcome` sufficient, in particular `OUTCOME_UNKNOWN` for timeouts after sending?

**AA decision (verbatim from the source):**

> AA Decision: AGREE.
> The four values are sufficient:
>
> * `COMPLETED`
> * `FAILED`
> * `REFUSED`
> * `OUTCOME_UNKNOWN`
>
> Outcome classification must remain strictly evidence-based.
> A timeout after possible publication must not be classified as `FAILED` or `REFUSED` without the required evidence. Ambiguous publication or execution must remain `OUTCOME_UNKNOWN`.

**Classification:** **Accepted position.** Outcome classification remains evidence-based.
**Incorporated in:** §4.2 comments (CC-3); §4.6, §4.8 (rows unchanged)

#### AQ-4 — Execution and Shutdown Bounds

**Question (r5 wording, unchanged):** Bounds: ceiling 30 s per action; Blender 15 s; shutdown 5 s (D-5 / B-7).

**AA decision (verbatim from the source):**

> AA Decision: AGREE WITH CLARIFICATION.
> Retain the proposed bounds:
>
> * General executor action ceiling: 30 seconds.
> * Blender KYRON wait: 15 seconds plus a margin not exceeding 2 seconds.
> * KYRON shutdown bound: 5 seconds.
>
> The implementation must demonstrate that these bounds are honored.
> These bounds do not authorize force-killing Blender or the host application. Shutdown must preserve the existing timeout, withdrawal, and uncertainty safeguards.

**Classification:** **Accepted with clarification.** **Required:** the implementation must demonstrate the bounds; the bounds never authorize force-killing Blender or the host application.
**Incorporated in:** R-1; §4.5 (other points, shutdown, bounds summary)
**Note (r7, CC-9):** in the r5 question, "D-5" is the Project Owner's M4 decision D-5 (the 5-second shutdown bound). "B-7" dates from r1, before §4.8 existed, and does not refer to §4.8 row B-7. The question wording is unchanged.

#### AQ-5 — Capability Names: Code or Knowledge Data?

**Question (r5 wording, unchanged):** Where do capability names come from — executor code (fixed set) or knowledge data?

**AA decision (verbatim from the source):**

> AA Decision: Capability names shall be fixed in executor code for V1.
> Knowledge data may describe capabilities, but it must not grant, dynamically expand, or override executor capabilities.
> The approved registry and fixed allow-list remain authoritative.

**Classification:** **Decision** (r5 asked the question without a rule).
**Incorporated in:** R-3; §4.1 S-4

#### AQ-6 — Relationship to ADR-002 Addendum

**Question (r5 wording, unchanged):** Does approving this contract depend on the ADR-002 addendum (the registry is the V1 router)?

**AA decision (verbatim from the source):**

> AA Decision: Separate but prerequisite for production routing.
> ADR-005 review does not approve ADR-002.
> The relevant ADR-002 addendum must be approved before production routing through the V1 registry is authorized.
> This decision does not grant G1 or G2.

**Classification:** **Decision.** ADR-002 is separate; its addendum is a prerequisite for production routing through the V1 registry. Not G1/G2.
**Incorporated in:** §7 step 5

#### AQ-7 — R-2 Destructive Capability Restriction

**Question (r5 wording, unchanged):** Is R-2 (no destructive capability without a separate Owner decision) correctly placed in the executor contract rather than per package?

**AA decision (verbatim from the source):**

> AA Decision: AGREE — retain at the shared executor-contract level.
> Destructive capabilities remain prohibited unless separately authorized by an explicit Project Owner decision.
> A package-specific specification cannot silently override R-2.

**Classification:** **Accepted position**, with the clarification that a package-specific specification cannot override R-2.
**Incorporated in:** R-2

#### AQ-8 — Timeout Handling, §4.5

**Question (r5 wording, unchanged):** Timeout handling (§4.5).

**AA decision (verbatim from the source):**

> AA Decision: AGREE WITH r5 SAFEGUARDS.
> Preserve the r5 timeout, grace-period, withdrawal, and expiry rules.
> Specifically:
>
> * Failed withdrawal is not proof that a command was never published.
> * Absence of a command file is not proof that it was never published.
> * Ambiguous publication or execution must remain `OUTCOME_UNKNOWN`.
> * A command already claimed by Blender cannot be assumed stopped.
> * Late results shall not re-grade or change the mission outcome in V1.
> * Mission records shall not be resumed or automatically reconciled in V1.
>
> No late-result mechanism may increase the certainty of the original mission outcome.

**Classification:** **Accepted position** (r5 safeguards preserved). **Required:** late results never re-grade or reconcile; no late-result mechanism increases certainty.
**Incorporated in:** §4.5 (late results, shutdown); D-1 to D-6 unchanged; PC-11

#### AQ-9 — FAILED, REFUSED, and Partial-Change Semantics, §§4.6 and 4.8

**Question (r5 wording, unchanged):** FAILED vs REFUSED and partial changes (§4.6, §4.8).

**AA decision (verbatim from the source):**

> AA Decision: AGREE WITH THE NORMATIVE MATRIX, WITH REQUIRED SPECIFICATION CHANGES.
> The evidence-based distinction among `FAILED`, `REFUSED`, and `OUTCOME_UNKNOWN` is accepted.
> The tri-state partial field is accepted:
>
> * `NO`
> * `YES`
> * `UNKNOWN`
>
> The following meanings must remain:
>
> * `REFUSED`: evidence establishes that nothing was changed by the action.
> * `FAILED` with `partial=NO`: the post-check establishes that no scene changes from this action remain. It does not prove no transient change ever occurred.
> * `FAILED` with `partial=YES`: some intended changes remain.
> * `FAILED` with `partial=UNKNOWN`: the application cannot establish what remains.
> * `OUTCOME_UNKNOWN`: the available evidence cannot establish the action outcome.
>
> The complete allowed `error_code` list must be enumerated. Examples are not a complete list.
> Each code must have a defined meaning, allowed context, required evidence, and required/forbidden fields.

**Classification:** **Accepted:** the normative matrix, the evidence-based distinction and the tri-state `partial`. **Required change:** an exhaustive `error_code` list with meaning, context, evidence and required/forbidden fields.
**Incorporated in:** §4.2 comments (CC-3, CC-4); §4.6; §4.7 `error_code` table (PC-1); §4.8 field table and evidence rules

#### AQ-10 — Application-Side Confirmation, §§4.7 and 4.8

**Question (r5 wording, unchanged):** Confirmation (§4.7, §4.8).

**AA decision (verbatim from the source):**

> AA Decision: AGREE WITH CHANGES.
> The atomic result-writing mechanism and two-stage result validation are acceptable for a single-user personal-use V1.
> The following must be preserved:
>
> * Atomic result writing.
> * Matching command ID.
> * Matching nonce.
> * Matching operation.
> * Required postcondition evidence.
> * Strict validation against the normative outcome matrix.
> * Non-matching results are ignored.
> * Matching-but-inconsistent results produce `OUTCOME_UNKNOWN`.
> * Late results are not accepted as evidence for the original action.
>
> The confirmation mechanism is not a security boundary.
> The `unknown_reason` list and all required/forbidden field combinations must be exhaustive.
> CREATE evidence is not automatically sufficient for future operations. Each future operation must define its own evidence requirements before its capability can be enabled.

**Classification:** **Accepted:** atomic result writing, two-stage validation, not a security boundary. **Required changes:** an exhaustive `unknown_reason` list and field combinations; per-operation evidence before any other capability.
**Incorporated in:** §4.7 `unknown_reason` table (PC-2), V-1, V-6, AQ-10 paragraph; §4.8 introduction and field table; R-3

### 5.2 Technical clarifications PC-1 to PC-14 — accepted (r7)

These items were proposed in r6 to close TC-1 to TC-3 or to align the text. **All fourteen are accepted** (r7 consolidation instruction, Part A, items 3 to 7). They remain subject to the final Architecture Authority verification of r7 and to the Project Owner's decision. Their acceptance is not Project Owner approval.

| # | Where | Clarification | Reason | Status |
|---|---|---|---|---|
| PC-1 | §4.7 `error_code` table | Four codes — `operator_error`, `internal_error`, `postcheck_error`, `postcondition_mismatch` — with meaning, trigger, allowed `partial`, required and forbidden fields | TC-1, AQ-9 | Accepted (r7) |
| PC-2 | §4.7 `unknown_reason` table | Two values — `postcheck_failed`, `unclassified_changes` — replacing r4's four examples (mapping given) | TC-2, AQ-10 | Accepted (r7) |
| PC-3 | §4.7 `reason_code` table, rule 0c | `reason_code` `precheck_failed`: a failed before-snapshot or undo push before any change → `rejected` | A snapshot failure cannot yield an unverifiable `failed` result | Accepted (r7) |
| PC-4 | §4.7 `postconditions`; §4.8 field table | Snapshot scope (objects, meshes, materials, collection membership); field `new_data`; identity by `ID.session_uid`; definition of *modified*. Availability of `ID.session_uid` is implementation prerequisite IP-1 (§7) | TC-3: makes E-C, E-F0 and E-F1 checkable | Accepted (r7) |
| PC-5 | §4.7 rule 0c | CREATE uses data-API calls only, never scene-changing `bpy.ops`; before-snapshot taken before the first change | Operators change selection and active object, so E-F0 could not be established | Accepted (r7) |
| PC-6 | §4.8 CREATE parameters; §4.6 item 1 | `primitive`, `quantity` 1–20, optional `material`; allow-lists in the package specification | The evidence rules need the command parameters | Accepted (r7) |
| PC-7 | §4.8 E-FU | An `unclassified_changes` result whose `postconditions` satisfy E-F0 or E-F1 is inconsistent (B-8) | Strict validation (AQ-10) | Accepted (r7) |
| PC-8 | §4.7 rule 0b | A `rejected` result echoes the command's identifiers; an unparseable command gets no result, and the deadline decides | Keeps rejections matching (V-2 to V-5) | Accepted (r7) |
| PC-9 | §4.7 V-1, V-6 | V-1 checks names, types and fields required in every row; per-row presence rules are V-6 | Keeps the non-matching / matching-but-inconsistent distinction precise (AQ-10) | Accepted (r7) |
| PC-10 | §4.7 `error_code` table | `error_code` names the first error | One value per result | Accepted (r7) |
| PC-11 | §4.5 late results | No late-result reconciliation: no re-grading, no automatic "Blender later reported" entry; cleanup and count-only logging kept | AQ-8 | Accepted (r7) |
| PC-12 | §4.6 items 1 to 4 | Validate the complete command before the first change; one undo step; no automatic rollback; honest partial report | Item 3 is also an AA decision (addendum part 4) | Accepted (r7) |
| PC-13 | §6.1, §6.2 | Reference corrections AD-1 to AD-3 — applied in §6.1 (r7) | The addendum cited r5, which lacked the TC-1 to TC-3 content | Accepted (r7) |
| PC-14 | §4.1 S-1, S-10; §4.2 comments | Consistency corrections CC-1 to CC-4 | Alignment with AQ-2, R-8, R-12 and G-2 | Accepted (r7) |

The 1 s withdrawal grace period (§4.5 D-3) is accepted as the bounded V1 proposal (r7). Its bound is stated in §4.5 T-2 and T-5 and R-11 (r8: as a start cutoff; r9: as an admission check).

### 5.3 Consistency corrections CC-5 to CC-15 (r7, full-document review) — for final AA verification

A full-document review of r6 found the inconsistencies below. Each is resolved from an accepted decision or rule, as the Basis column shows. None reopens AQ-1 to AQ-10, G-1 or G-2, and none adds a governance decision.

| # | Where | Inconsistency in r6 | Correction | Basis | Type |
|---|---|---|---|---|---|
| CC-5 | R-1; §4.2 `action_timeout` | R-1 required `execute` to return within `action_timeout`, but §4.5 allows Blender 15 s plus a margin of up to 2 s | `execute` returns within `action_timeout` plus a fixed margin; the total never exceeds 30 s. (r8: restated as a start cutoff; r9: as an admission check, §4.5 T-1 to T-5) | AQ-4 | Normative |
| CC-6 | R-8 | "Before the command is written → `REFUSED` (B-3)" conflicted with G-1: `REFUSED` applies only before the publication rename | Publication-rename terms; failures during or after the attempt → B-12 | G-1 | Normative |
| CC-7 | §4.6 outcome table, `REFUSED` row | "B-1 to B-4 (never written)": under B-3 the temporary file may have been written | "never published" | G-1 | Editorial |
| CC-8 | §4.7 `applied` | "object names and types" against the field table's "exactly the names of `new_objects`" | Names only; types are in `new_objects` | PC-4 field table | Normative |
| CC-9 | §4.4; §4.5; R-1; §5.1 AQ-4 note | "D-5" meant both M4 decision D-5 and deadline step D-5; "cannot outlive the 5 s bound" overstated what KYRON controls | Terminology note; "M4 decision D-5" where meant; bounds sentence restated | AQ-4 | Editorial |
| CC-10 | §4.6 messages (rules; item 4) | "use Undo (Ctrl+Z) to remove them" implied complete reversibility | "Undo … may remove them; please check the scene" | PC-12; R-12 (messages say "may") | Normative (user message) |
| CC-11 | §4.6 item 2 | "so the user can undo the whole command with one Ctrl+Z" stated a guarantee | Stated as intent; verification is implementation prerequisite IP-2 | PC-12 | Normative |
| CC-12 | §4.7 rule 0b | An add-on error before the first change with no `reason_code` had no valid way to be reported | The add-on writes no result; the deadline procedure decides (`OUTCOME_UNKNOWN`); never `failed` (X-5) | AQ-3 (evidence-based), X-5, D-4 | Normative |
| CC-13 | §4.5 step 3 | The list of rejection reasons was incomplete compared with the `reason_code` table | Points to the table | PC-3 | Editorial |
| CC-14 | §4.5 state table | No state for ambiguous publication (B-12) | `POSSIBLY_PUBLISHED`, handled exactly like `WRITTEN` | G-1 (B-12) | Normative (clarifying) |
| CC-15 | §4.6 `FAILED` versus `REFUSED` rule | Required every pre-change problem to be reported as `rejected`, contradicting CC-12 (no result when no `reason_code` applies) | `rejected` with the applicable `reason_code`, otherwise no result | CC-12, X-5 | Normative |


## 6. ADR-005 V1 disposition addendum

**Status (r7):** proposed by the Architecture Authority in its decision package on r5 (source: `AA_DECISION_PACKAGE_ADR-005_r5_REVIEW_2026-12-11.md`, SHA-256 `7ff8bd6b32f26f7907ccb5706de2ac45447d42d9c904255a70978ba43a9d489f`, Part 3), with the reference corrections AD-1 to AD-3 applied (accepted, r7; §6.2). **Not effective.** It becomes effective only after the steps in its own part 6. Its substance and governance effect are unchanged.

### 6.1 Addendum text — as proposed by the Architecture Authority, with AD-1 to AD-3 applied

> ADR-005 V1 Disposition Addendum — Reduced Executor Contract
> 1. Purpose and scope
> This addendum establishes a reduced Engine SDK contract for KYRON Desktop V1.
> It applies to the V1 executor interface reviewed in the Executor Contract Review (ADR-005) r9, dated 2026-12-11.
> This disposition is limited to V1. It does not replace ADR-005 for future versions or authorize capabilities outside the approved V1 scope.
> 2. V1 interface disposition
> For KYRON Desktop V1, the executor interface may use the reduced contract defined in the reviewed ADR-005 r9 document:
>
> * `metadata`
> * `capabilities`
> * `execute(request)`
> * `shutdown()`
>
> The V1 contract does not require `initialize()`, `get_status()`, or `health_check()`.
> The lifecycle is limited to composition-time construction, use during mission execution, and shutdown during EREN stop.
> 3. V1 architecture constraints
> The V1 executor contract shall preserve the applicable constraints of ADR-011 and the V1 Freeze:
>
> * No UCP-managed lifecycle, continuous engine-state monitoring, discovery, plugins, or automatic retry.
> * Executors shall not call the facade or other executors.
> * Application-specific transport, queue and bridge responsibilities shall remain within `integrations/<app>`.
> * Execution shall occur only on the mission worker.
> * Registration shall occur only through the approved composition function.
> * Destructive capabilities remain prohibited unless separately authorized by the Project Owner.
>
> 4. Required safety and outcome rules
> The executor contract shall retain the normative rules R-1 through R-13 and the timeout, outcome, validation, and evidence requirements in §§4.2–4.8 of the reviewed r9 document.
> In particular:
>
> * `COMPLETED` requires valid application confirmation.
> * `REFUSED` requires evidence that the action was not applied.
> * `FAILED` requires a valid application-side failure result.
> * `OUTCOME_UNKNOWN` shall be used whenever the available evidence cannot establish the outcome.
> * A timeout, failed withdrawal, missing file, or ambiguous publication shall not be treated as proof that the application did or did not execute the command.
> * Partial changes shall remain tri-state: `NO`, `YES`, or `UNKNOWN`.
> * Atomic result writing and two-stage result validation are mandatory.
> * No automatic retry or automatic rollback is permitted in V1.
>
> 5. Package-specific evidence
> The outcome-consistency matrix in §4.8 is normative for the CREATE operation specified for M6.
> Any additional operation or capability shall define its required evidence, allowed outcome combinations, and validation rules in its package specification before that capability is enabled.
> 6. Governance effect
> This addendum is a proposed amendment to ADR-005 for V1 only.
> It becomes effective only after:
>
> 1. Architecture Authority review;
> 2. explicit Project Owner approval;
> 3. authorization to record the amendment; and
> 4. its formal entry in the Architecture Decision Log.
>
> This addendum does not approve the ADR-002 addendum, grant G1 or G2, authorize M6 implementation, approve any destructive capability, or authorize commits, merges, or pushes.
> All other requirements of ADR-005 remain in effect unless explicitly modified by this addendum.

### 6.2 Reference corrections applied (AD-1 to AD-3, accepted r7; PC-13)

| # | Location in §6.1 | AA text (source) | Applied text | Reason |
|---|---|---|---|---|
| AD-1 | Part 1, second sentence | "reviewed in the Executor Contract Review (ADR-005) r5, dated 2026-12-11" | "reviewed in the Executor Contract Review (ADR-005) r9, dated 2026-12-11" | r5 lacked the TC-1 to TC-3 content; r9 is the revision under final review |
| AD-2 | Part 2, first sentence | "defined in the reviewed ADR-005 r5 document" | "defined in the reviewed ADR-005 r9 document" | r5 lacked the TC-1 to TC-3 content; r9 is the revision under final review |
| AD-3 | Part 4, first sentence | "§§4.2–4.8 of the reviewed r5 document" | "§§4.2–4.8 of the reviewed r9 document" | r5 lacked the TC-1 to TC-3 content; r9 is the revision under final review |

These are the only differences between §6.1 and Part 3 of the source. R-1 to R-13 and §§4.2–4.8 keep their numbering in r9 (§4.9 is a non-normative scope note and is not part of §§4.2–4.8). If the Project Owner approves a revision other than r9, these three references must name that revision. (r9) Under this rule, the references now name r9.

## 7. What happens after review (proposal)

1. Done: the Architecture Authority reviewed:
   - r2 (APPROVE WITH CHANGES; addendum ADOPT WITH CHANGES; C-1 to C-4);
   - r3 (APPROVE WITH FURTHER CHANGES; F-1 to F-6);
   - r4 (APPROVE WITH CHANGES; G-1 to G-2);
   - r5 (APPROVE WITH CHANGES; G-1 and G-2 accepted as resolved; AQ-1 to AQ-10 decided; addendum text proposed; TC-1 to TC-4 required).

   On r6: PC-1 to PC-14, AD-1 to AD-3 and the 1 s grace period were accepted (r7 consolidation instruction).
2. Done: final Architecture Authority review of r7 (one blocker: timing guarantee) and review of r8 (remaining blocker: start-time wording). **Next: targeted Architecture Authority review of r9** — the admission-check wording (§4.5 T-1 to T-5) and the scope note (§4.9). **No Project Owner approval is recorded until that review is complete.**
3. Project Owner decides: approve, approve with changes, or reject. Proposed wording:
   > "After Architecture Authority review (outcomes of 2026-12-11 on r2 to r6) and its reviews of r7, r8 and r9, I approve the V1 executor contract in the Executor Contract Review (ADR-005) r9 dated 2026-12-11, SHA-256 `<hash of r9>`. It is corrected for C-1 to C-4, F-1 to F-6, G-1 to G-2 and TC-1 to TC-4, with technical clarifications PC-1 to PC-14, consistency corrections CC-5 to CC-15, the 1 s withdrawal grace period and the timing guarantees T-1 to T-5, and it incorporates the Architecture Authority's decisions on AQ-1 to AQ-10. I also approve the ADR-005 V1 Disposition Addendum — Reduced Executor Contract as proposed by the Architecture Authority with reference corrections AD-1 to AD-3 (r9 §6.1; source SHA-256 `7ff8bd6b32f26f7907ccb5706de2ac45447d42d9c904255a70978ba43a9d489f`). This approval does not approve the ADR-002 addendum, does not grant G1 or G2, does not decide B-1 or the other M6 items H-2 to H-8, and does not authorize implementation, commits, merges or pushes."
4. Recording the addendum in the Decision Log is a governance-document change that needs its own authorization; Claude does not make it unless asked.
5. Then the M6 decisions H-2 to H-8 (B-1 path, operations, launching, negation guard, confirmation, queue location, queued-cancel fix) and the remaining gates (ADR-002 — per AQ-6 a prerequisite for production routing through the V1 registry —, ADR-001 V1 disposition, G1/G2 or experimental bypass, phase order, Functionality Register entries).
6. (r7) **Implementation prerequisites.** These are not open ADR-005 decisions. They must be checked before any M6 implementation, which this review does not authorize:
   - IP-1: `ID.session_uid` is available in every supported Blender version (§4.7);
   - IP-2: one Ctrl+Z removes exactly the command's changes when the undo step is pushed as §4.6 item 2 states;
   - IP-3: the admission checks T-1 to T-5 (15 s wait, 17 s cutoff, ≤ 30 s ceiling, 5 s shutdown wait, 1 s grace) are demonstrated (AQ-4). This includes a simulated blocking file-system call; the test checks admission decisions and evidence handling, not exact start times.

   If IP-1 or IP-2 cannot be met, the affected clause (§4.7 identity; §4.6 item 2 with PC-3) must be revised and reviewed before implementation.

## 8. Verification notes

- r9 changes, relative to r8 (full list in `ADR-005_r8_to_r9_CHANGELOG.md`):
  - the header;
  - §4.3: R-1, R-11;
  - §4.5: D-3; T-1 to T-5 and "What is not guaranteed" restated as admission checks; the shutdown bullet; the bounds summary;
  - §4.7: rule 5;
  - new §4.9: scope note (non-normative);
  - §5: the outcome record, the grace sentence, the CC-5 row;
  - §6: the revision references r8 → r9 (AD rule) and the §4.9 note;
  - §7: steps 2 and 3, IP-3;
  - §8: this list.

  Everything else is unchanged from r8.
- r8 changes, relative to r7 (full list in `ADR-005_r7_to_r8_CHANGELOG.md`): one targeted timing correction.
  - the header;
  - §4.2: the `action_timeout` comment;
  - §4.3: R-1, R-11, R-13 ("deadline" → "cutoff" for late results);
  - §4.5: D-3 (retries stop at the cutoff); r7's "bound arithmetic" and the first "Other points" bullet are replaced by the timing guarantees T-1 to T-5 and "What is not guaranteed"; the shutdown bullet; the bounds summary;
  - §4.7: rule 5, V-8, the COMPLETED sentence, one "not confirmation" item;
  - §5: the outcome record, the grace sentence, the CC-5 row;
  - §6: the revision references r7 → r8 (AD rule);
  - §7: steps 2 and 3, IP-3;
  - §8: this list.

  Everything else is unchanged from r7.
- r7 changes, relative to r6 (full list in `ADR-005_r6_to_r7_FINAL_CHANGELOG.md`):
  - the header (status, acceptance record, revision note);
  - §4.2: the `action_timeout` comment;
  - §4.3: R-1, R-8, R-11;
  - §4.4: one reference;
  - §4.5: step 3, the state table, the terminology note, D-3 (1 s accepted), bound arithmetic, late results, shutdown, bounds summary — **G-1 text, D-1, D-2, D-4 to D-6, withdrawal and expiry rules are unchanged**;
  - §4.6: `REFUSED` row, two messages, the `FAILED` versus `REFUSED` rule (CC-15), the "Reducing partial changes" heading, items 1, 2 and 4;
  - §4.7: "accepted" markers, rule 0b, identity, `applied`, the lists heading;
  - §4.8: "accepted" markers and one sentence — **rows A-1 to A-5, X-1 to X-5, B-1 to B-12, the field table values and the evidence rules are unchanged**;
  - §5: the outcome record, a note on AQ-4, §5.2 (accepted), new §5.3;
  - §6: AD-1 to AD-3 applied;
  - §7: steps, approval wording, implementation prerequisites;
  - §8: this list.

  Everything else is unchanged from r6.
- r6 changes, relative to r5 (full list in `ADR-005_r5_to_r6_CHANGELOG.md`):
  - the header (status, r5 outcome record, revision note);
  - §2: the addendum reference;
  - §4.1: S-1, S-4, S-8, S-10;
  - §4.2: four comments (no interface change);
  - §4.3: R-1, R-2, R-3 and R-5 gain the AQ-4, AQ-7, AQ-5/AQ-10 and addendum text;
  - §4.5: margin wording, the late-result paragraph (AQ-8), one shutdown bullet and the bounds summary — **D-1 to D-6, the withdrawal, the grace period, expiry and publication rules are unchanged**;
  - §4.6: the `UNKNOWN` row of the partial table and the "Reducing partial changes" heading;
  - §4.7: add-on rules 0b and 0c; `postconditions` scope and `new_data`; the three code fields; the new `reason_code`, `error_code` and `unknown_reason` tables; V-1 and V-6; the AQ-10 paragraph;
  - §4.8: the introduction gains one sentence; the evidence definitions are replaced by the exhaustive CREATE parameters, field table and evidence rules — **rows A-1 to A-5, X-1 to X-5 and B-1 to B-12 are unchanged**;
  - §5: rewritten — the outcome record, G-1/G-2 preservation, §5.1 verbatim AQ decisions, §5.2 proposed clarifications;
  - §6: rewritten — the AA's addendum text verbatim (§6.1), proposed reference corrections (§6.2);
  - §7: steps and approval wording;
  - §8: this list.

  Everything else is unchanged from r5.
- r5 changes, relative to r4:
  - the header (status, r4 outcome record G-1 and G-2, revision note);
  - §4.3 R-12: B-12 added to the list of rows;
  - §4.5: step 1 gains the publication rule; the "nothing was changed" sentence lists the only valid proofs and states that absence of a file is never proof — **the deadline procedure D-1 to D-6, the withdrawal, the grace period and the bounds are unchanged**;
  - §4.6: the `NO` row of the partial table and the `FAILED`/`NO` message (G-2);
  - §4.7: add-on rule 0a (claim only exact `<id>.json`, never `*.tmp`);
  - §4.6: the `OUTCOME_UNKNOWN` row also cites B-12;
  - §4.8: E-F0 note (G-2); row B-3 rewritten (proof by KYRON's own publication record, no folder check); new row B-12 (ambiguous publication → handled as published); one sentence added to the consequences;
  - §5: r4 outcome recorded; the placeholders are unchanged;
  - §6: unchanged (placeholder);
  - §7: approval wording and steps updated;
  - §8: this list.

  Everything else is unchanged from r4.
- r4 changes, relative to r3:
  - the header (status, r3 outcome record F-1 to F-6, revision note);
  - §4.2: the `partial` comment points to §4.8;
  - §4.3: R-8, R-12 and R-13 rewritten;
  - §4.4: one bullet on exceptions and disallowed results;
  - §4.5: step 5, the result-state rows and D-1, D-4, D-5 wording aligned to R-13 — **the withdrawal safeguards, the deadline procedure order, the grace period and the bounds are unchanged** (F-6);
  - §4.6: note that §4.8 governs; the outcome table, partial-evidence column, rules and the FAILED/REFUSED bullet point to §4.8;
  - §4.7: at most one result per command; `phase` boundary at the first scene-changing call; `postconditions`, `reason_code`, `error_code`, `unknown_reason` fields; two-stage validation table V-1 to V-8; the "not confirmation" item;
  - new §4.8: the outcome-consistency matrix (A-1 to A-5, X-1 to X-5, evidence E-C, E-R, E-F0, E-F1, E-FU, rows B-1 to B-11);
  - §5: AA outcome record; the r2 draft-position column removed and replaced by placeholders for the AA answers;
  - §6: the superseded r2 addendum draft removed; placeholder only;
  - §7: steps and approval wording updated;
  - §8: this list.

  Unchanged from r3: §0–§4.1, §4.2 except one comment, R-1 to R-7 and R-9 to R-11, the §4.5 safeguards.
- r3 changes, relative to r2:
  - the header (status, AA outcome, revision note);
  - §4.2: `PartialChanges` replaces `partial: bool`; `applied` added;
  - §4.3: R-4 gains the withdrawal exception (consistency with §4.5 D-2), R-12 rewritten, R-13 added;
  - §4.4: the partial-changes bullet;
  - §4.5: steps 4–5, the state table, the deadline procedure D-1 to D-6, the shutdown bullet and the bounds summary;
  - §4.6: the table and rules, and item 4;
  - §4.7: atomic writing, result fields, validation V-1 to V-8, and the "not confirmation" list;
  - §5: the AA outcome record; the table heading now says "r2 draft position";
  - §6: AA outcome record, a placeholder for the AA's revised text, and the r2 draft marked superseded;
  - §7: steps renumbered; approval wording now cites r3;
  - §8: this list.

  §0–§4.1 and §4.3 rules R-1 to R-3 and R-5 to R-11 are unchanged.
- r2 changes only the header, §4.2 (`partial`), §4.3 (R-12), §4.4 (one bullet), new §4.5–§4.7, §5 (AQ-8 to AQ-10), §6 (addendum references r2, R-12 and the §4.5 boundary) and §7 (r2 reference); nothing else differs from r1.
- All hashes above were computed on 2026-12-11 from the files named. The S-KYR-1 snapshot copy was read directly (no Git command was run in the snapshot).
- Nothing in `KYRON_UNIFIED` was changed to prepare this review; the working tree is the M5-accepted state (801 tests passing, validator 0 findings, provenance 0 findings with 130 entries).
