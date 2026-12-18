# ADR-011 Addendum B — Local AI Runtime Management in V1

> **PROPOSED — PENDING ARCHITECTURE AUTHORITY RE-REVIEW AND PROJECT OWNER APPROVAL — NOT EFFECTIVE.** After approval this text stays as it is; the Project Owner's approval record, not this banner, establishes that it is in effect. Revising this draft does not make it effective.

**Related Decision:** ADR-011 — Unified KYRON Platform, Revision 2.4 (`ADR-011-Unified-KYRON-Platform.md`, SHA-256 `8452bb6760fa5ad3ff9459d5bf0cb256e1a7dbf9a59f252ddee84e63282b8d97`), as amended by Addendum A (Revision 1.0, `fd0df794…`, in effect since 2026-12-17). **ADR-011 and Addendum A remain unchanged.**
**Revision:** 0.6 (draft). Earlier revisions are preserved in `KYRON_Review\Local_AI_Runtime_Manager_2026-12-18\`:
- Revision 0.1 (`66a27ee0…`) in `superseded_r1\`;
- Revision 0.2 (`4334ed20…`) in `superseded_r2\`;
- Revision 0.3 (`eb3c4425be2d8bec…`) in `superseded_r3\`;
- Revision 0.4 (`09e3ead93c803632…`) in `superseded_r4\`;
- Revision 0.5 (`26459dd6158e1cd4…`) in `superseded_r5\`.

Revision 0.5 removed from the open questions those the Authority had already resolved. **Revision 0.6 records the Authority's consolidated ruling of 2026-12-18 and applies its one required correction (Q-C4: raw-socket client, close instead of shutdown, §4.2).** No other design change.

**Authority status — consolidated ruling of 2026-12-18 (as relayed by the Project Owner; ruling text not supplied): "APPROVED WITH REQUIRED CORRECTIONS — ARCHITECTURE PROPOSAL ACCEPTED IN PRINCIPLE."** Q-C4 approved with required corrections; Q-C5, Q-C6, Q-C7 approved; E-1 resolved (§5.5). Earlier: the re-review of Revision 0.3 and specification v0.1.2 (as relayed) was "APPROVED WITH REQUIRED CORRECTIONS — ARCHITECTURE PROPOSAL STAGE ONLY. AI-011 IS NOT G1-READY". The remaining blocker is **RC-08**: an Ollama started by KYRON, kept alive while KYRON is hidden, may still initialize, load the model or finish an accepted operation. The Authority did not accept that this satisfies SY-003 AC-7.

**RC-08 is resolved at the architecture level by the Authority's ruling** (Q-C5, Q-C6 and Q-C7 approved; the Owner approved Q-16 and Q-17 as O-1 and O-2; probes P-1 to P-6 run). The implementation must still demonstrate it (tests T-23 to T-31; manual steps M-14, M-16, M-17).
**Scope:** amendment to an approved ADR and change to V1 scope (Constitution §4).
**Effective:** only on the Project Owner's explicit approval of this exact file, recorded with Decision Log entry ED-025.
**Owner decisions:** `docs/governance/records/OWNER_DECISION_RECORD_LOCAL_AI_RUNTIME_2026-12-18.md` (D-1 to D-5; `7b3725f4…`; not modified).

---

## 1. Context

AI-010 built the local Ollama provider under M9-D4 ("KYRON must not launch Ollama automatically"). The Owner decided on 2026-12-18:

| # | Decision |
|---|---|
| D-1 | KYRON starts Ollama when absent and owns the process it starts |
| D-2 | The Owner removes Ollama's own Startup shortcut |
| D-3 | The general-conversation model stays loaded throughout the session, including Rest Mode |
| D-4 | Unload on KYRON exit, owned or external |
| D-5 | At most 90 s of waiting for availability |

SY-003 AC-7 (approved, unchanged): "while hidden, KYRON does no graphics, network or AI work of its own, and its processor use stays near zero."

## 2. Decision

1. **V1 area 7 is extended** by local AI runtime management:
   - start a local Ollama server when none answers, and own only that process tree;
   - load the general-conversation model **only while KYRON's window is shown**;
   - keep it loaded once loaded;
   - unload it on every normal exit;
   - report status truthfully.
2. **Excluded:**
   - downloading or deleting models; cloud; loading the code or vision model automatically; scheduling; monitoring;
   - **any work by KYRON, or by an Ollama process KYRON owns, toward preparing the model while KYRON is hidden** (§5);
   - automatic restart after later unavailability (Q-8);
   - ending any process KYRON did not start.
3. Separate package, proposed ID AI-011, assigned at G1. AI-010 is not reopened.

## 3. Provisions superseded after approval

Only these passages, and only as stated.

| Source | Passage | After approval |
|---|---|---|
| M9-D4 | "KYRON must not launch Ollama automatically." | Superseded within the approved scope. "KYRON must refuse with a clear message if Ollama is unavailable" stays |
| AI-010 v0.1.1 §1 | "Launching, stopping or managing Ollama" out of scope | Applies to AI-010 only; "downloading models" stays excluded |
| AI-010 v0.1.1 FR-AI-12 | "KYRON **never launches** Ollama" | Superseded within the approved scope |
| A-4 R6 §3 row 7 | "V1 implements" | Read with §2.1. **E-1 / Q-1 (Authority, 2026-12-18): Addendum B alone is sufficient; no A-4 R6 or V1 Freeze amendment is required** (§5.5) |

**Not superseded:** no SY-003 provision. AC-7 and FR-ST-11 are preserved (§5).

## 4. Architecture provisions (proposed)

### 4.1 Placement

| Part | Location |
|---|---|
| Starting, terminating and owning `ollama.exe serve` (job object) | `integrations/ollama/` (new; imports `shared` only) |
| HTTP (identification, presence, load, keep-alive change, unload, `/api/ps`) for runtime requests: a **minimal standard-library HTTP/1.1 client over a raw socket owned by the runtime** (Q-C4 correction) | `eren/ai/ollama_provider.py` |
| Runtime state, ownership, visibility gate, worker | `eren/ai/runtime.py` (new) |
| Visibility signal | `desktop/ui/window_manager.py` (SY-003-delivered file; one call added by AI-011 after SY-003's closure) |
| Validator package list | `tools/architecture_validator.py` gains `integrations/ollama` (Q-4: accepted in principle, §5.5) |
| Status | Existing bridge and detail line |

### 4.2 The AI runtime worker (D15 addition)

**One** standard-library daemon thread with **one** queue (no framework). Q-3 (this dedicated worker as an addition to D15) was **approved in principle** for the worker as proposed in Revision 0.3, with PREPARE, RESUME, RECHECK and SHUTDOWN. The jobs added in Revision 0.4 are not covered by that approval: **HIDE** falls under Q-C5 and **KEEP** under Q-C7 (§5.5). Besides the mission worker, it is the only thread that calls `integrations`, and only `integrations/ollama`. It never runs on the Qt main thread.

| Job | Queued by | Does |
|---|---|---|
| PREPARE | `start()`, once | Identification → (absent: start owned server, wait) → owned: model check, load, confirm → READY; external: model check → AVAILABLE (§5.3) |
| HIDE | `set_window_visible(False)` while preparation is in progress (coalesced) | Owned server not yet READY → **terminate the owned process tree** (job); record DEFERRED |
| RESUME | `set_window_visible(True)` while DEFERRED (coalesced) | Identification again → (absent: start a new owned server, if the previous one was ended by HIDE) → continue |
| RECHECK | A chat in a failure state, or `report_unavailable()` (coalesced; visible only) | If the owned process ended: close the job. Identification; model check. Owned loading only if the owned process is alive. **Never starts Ollama** |
| KEEP | After a chat completed the first load on an external server (§5.3) | One keep-alive request `-1`; deferred if hidden |
| SHUTDOWN | Stop step (e), once | Unload; terminate the job if owned |

Created once under a lock, it is never recreated and idles on its queue with no timer or polling. Chats stay on the request worker, read a snapshot, never wait for the runtime worker, and only *enqueue* RECHECK or KEEP. Model requests are serialized by the provider's lock (D15 rule 6).

**The visibility call** (`set_window_visible`, Qt main thread) returns at once; under Q-C4 (approved with the non-blocking constraint and, on 2026-12-18, with required corrections) everything it does on the Qt main thread must be **non-blocking**. When hiding, it:
1. closes the gate;
2. **closes the raw socket** (`socket.close()`) of any runtime HTTP request in flight. The runtime owns that socket directly: no `makefile()`, `http.client` or `urllib` in the runtime path. The worker's blocked read ends with `OSError`, treated as *abandoned*. This does **not** cancel Ollama's internal operation (owned preparation is ended by termination, §5.2). Evidence: probe P-5 (`shutdown()`: **0/20, FAILED**, kept on record) and P-5b (`close()`: 20/20, ≤ 0.46 ms, accepted by the Authority);
3. queues HIDE.

When showing, it opens the gate and queues RESUME if DEFERRED.

### 4.3 Operating-system facility

- A **Windows job object** with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` and no breakaway, through `ctypes` (Q-12).
- **Termination** is `TerminateJobObject` on KYRON's own job, followed by waiting on the started process's handle for at most 2 s, then closing the job handle. On a failed assignment, KYRON terminates through the started process's own handle.
- The model runner (`llama-server.exe`) is created by `ollama.exe serve` only when a model is requested, after assignment, so it is in the job.
- An external Ollama is never assigned to any job and is never terminated.
- Nothing is ever ended by name, `taskkill`, a shell or `os._exit`.

### 4.4 Executable and locality

- Default path only (`%LOCALAPPDATA%\Programs\Ollama\ollama.exe`, Q-7).
- Arguments `[<exe>, "serve"]`; no shell; no console window.
- A non-local `OLLAMA_HOST` → no start (Q-10).
- Local `base_url` only.

### 4.5 Time limits

| Limit | Value | Covers |
|---|---|---|
| Availability (D-5) | **90 s of visible time per wait** | From the start of a wait (PREPARE, or a RESUME that starts a new owned server) to the first identification. Paused while hidden; 2 s per request, capped at the time left |
| Loading | **60 s per attempt** | Model check → confirmation. After availability |
| Termination on hide | **at most 2 s** for the owned process to exit after `TerminateJobObject`, on the worker | Never on the Qt main thread |
| Shutdown cleanup | **3 s** | Step (e) |

Readiness can take about 150 s of visible time per attempt and is not guaranteed within 90 s. Nothing blocks the Qt main thread, the window, the tray, the briefing or the mission worker.

## 5. RC-08 — preserving AC-7 (proposed design)

### 5.1 Options evaluated

| Option | Summary | Finding |
|---|---|---|
| **A** Terminate the owned server during hidden preparation | On hide before READY, terminate KYRON's owned process tree through its job; start again on show | **Selected for owned servers.** Termination is enforced by Windows; it does not rely on Ollama honouring a closed connection |
| **B** Defer process start-up | Never start while hidden | Already part of the design, but **not sufficient alone**: a server started while visible can still be initializing or loading when KYRON is then hidden |
| **C1** Suspend the owned process tree | Freeze its threads; resume on show | **Rejected:** relies on an undocumented call (`NtSuspendProcess`) or job freezing; suspending during GPU work risks driver timeouts; memory stays held while frozen |
| **C2** Send an unload to an external server when hiding | Undo KYRON's load request at the hide | **Not adopted:** it is itself network and AI work while hidden. Any use of it needs an Authority ruling |
| **E1** No KYRON-initiated load on an **external** server | KYRON only identifies the external server and checks the model; the model loads on the user's first message (user work) | **Adopted for external servers**: Owner decision Q-17 approved (O-2); Authority Q-C7 approved |
| **E2** Preload on external servers, and accept that Ollama may finish a load requested before a hide | — | Conflicts with AC-7. **Not adopted** |

### 5.2 Owned server (Option A + B)

| Hidden during | KYRON's process | The owned Ollama | When shown again |
|---|---|---|---|
| Identification (no process yet) | Request abandoned; nothing started | — | RESUME: identification; start if absent |
| STARTING | Request abandoned; HIDE terminates the job | **Terminated** (`ollama.exe serve`) | RESUME: new start, new 90 s wait |
| LOADING | Load request abandoned; HIDE terminates the job | **Terminated** (`ollama.exe serve` and `llama-server.exe`); the driver frees the video memory | RESUME: new start, new wait, new load |
| After READY | Nothing | Stays alive and idle; the model is held (`keep_alive: -1`, D-3). It does no preparation work. Idle processor use measured by P-2: 0.13 to 0.27 s of CPU per 60 s (runner); ruled compatible with AC-7 by the Authority (Q-C6) | Nothing to do |

**Race handling, all serialized on the one worker:**
- A hide during `Popen` takes effect after the job is assigned and before any request.
- A show during HIDE queues RESUME, which runs after the termination has finished.
- A user-started external server that appears while KYRON is hidden is found by RESUME: KYRON uses it and does not start one.
- A port not yet free after termination → FAILED_START (bounded); verified by probe P-1.

**Ownership:** at most one owned process at a time. A new start happens only at PREPARE, or at a RESUME that replaces a process KYRON itself terminated because of a hide. **Never after READY** (Q-8).

### 5.3 External server (E1; Owner O-2, Authority Q-C7)

- KYRON sends only identification and model-presence requests (visible only; abandoned on hide). It sends **no load and no keep-alive request at start**.
- The status becomes **AVAILABLE**: "ready; the model loads with your first message".
- The first chat (user work, request worker) loads the model with `keep_alive: "5m"`. After it succeeds and while visible, KEEP sets `-1`, then READY. A chat already running when the window is hidden is user work: SY-003 lets user work continue, as with missions (FR-ST-11, FR-ST-17). It is not AI-011 preparation.
- If the model is already loaded by someone else, KYRON changes nothing until the first chat.

### 5.4 Remaining questions

**None open for the Authority.** All are ruled (§5.5).

### 5.5 Questions already resolved by the Authority

As relayed by the Project Owner on 2026-12-18: the earlier rulings, and the consolidated ruling of 2026-12-18 ("APPROVED WITH REQUIRED CORRECTIONS — ARCHITECTURE PROPOSAL ACCEPTED IN PRINCIPLE", final for that review). **The ruling texts were not supplied, and no Authority ruling record for AI-011 exists in the repository.** Each item is recorded with the scope stated in the relay, and is not widened.

| # | Question | Ruling as relayed | Scope and conditions kept |
|---|---|---|---|
| Q-C3 | Is the D-4 unload in stop step (e), also when exiting while hidden, part of the shutdown sequence (SY-003 AC-6)? | **Approved** | Applies to stop step (e) only; not to any work while hidden outside shutdown |
| Q-C4 | May the facade call on the Qt main thread abandon an in-flight runtime request? | **Approved with the non-blocking Qt main-thread constraint; then (2026-12-18) approved with required corrections:** "Use a minimal standard-library raw-socket HTTP client for AI-011 runtime requests. Direct socket ownership and non-blocking close are required." | Abandoning is `close()` of a raw socket the runtime owns (§4.2); every action on the Qt main thread is non-blocking (T-26, T-31; evidence P-5b). No HTTP request, process start or termination on the Qt main thread |
| **Q-C5** | Terminating the owned tree when hidden during preparation (abandon ≤ 0.5 ms; termination specified ≤ 2 s, measured ≤ 0.12 s) | **Approved** (2026-12-18) | As specified in §4.2, §5.2; evidence P-1, P-6 |
| **Q-C6** | Idle owned server holding the model after READY while hidden | **Approved** (2026-12-18): "Measured idle CPU usage is compatible with AC-7. Preserve D-3 and AC-7 unchanged." | Measured (P-2): 0.2031 s of CPU in 60 s; repeat 0.125 to 0.2657 s per 60 s, almost all in `llama-server`; KYRON 0.0 s. P-2 **failed the agent's own limit of 0.1 s**, and that record stands; the Authority ruled the measured usage compatible. D-3 and AC-7 unchanged |
| **Q-C7** | External servers: E1 (no preload; the first message loads; never terminated) | **Approved** (2026-12-18); E1 accepted | As specified in §5.3 |
| Q-1 / E-1 | Is Addendum B alone sufficient, or is an A-4 / V1 Freeze amendment also needed? | **Resolved; outcome (E-1, 2026-12-18): Addendum B alone is sufficient; no A-4 R6 or V1 Freeze amendment is required** | A-4 R6 and the V1 Freeze are not edited |
| Q-3 | One dedicated AI runtime worker (D15 addition), stop step (e) | **Approved in principle** | For the worker of Revision 0.3 (PREPARE, RESUME, RECHECK, SHUTDOWN). HIDE is covered by the Q-C5 approval and KEEP by the Q-C7 approval (2026-12-18). The architecture proposal as a whole is accepted in principle |
| Q-4 | Validator package list gains `integrations/ollama`, inside AI-011 | **Accepted in principle** | Approval in principle only; the change itself waits for G2 |
| Q-6 | Does ADR-003 need an addendum? | **No ADR-003 amendment required** | ADR-003 unchanged |

## 6. D-4 cases

**Unloading** frees the model's memory and leaves the server running. **Terminating** ends the owned server and frees everything.

| Case | Owned server | External server |
|---|---|---|
| Normal exit, responsive | Unload (confirmed via `/api/ps`), then terminate | **Unload confirmed; server keeps running.** D-4 fulfilled |
| Normal exit during preparation or loading | Abandon; terminate: the model never stays (fulfilled by termination) | No KYRON load exists at start (E1). If a first chat is loading: abandon, then attempt the unload; if Ollama completes the load, the model expires within 5 min (`"5m"`) (**L-2**, probe P-4) |
| Normal exit, unresponsive | Terminate (memory freed) | Unload not confirmed (**L-3**) |
| Crash or forced end | Windows closes the job: owned tree terminated | The model stays loaded (**L-1**); no watchdog or timer is added |

An unload is never claimed unless confirmed.

## 7. Effect on Owner decisions

| Decision | Effect |
|---|---|
| D-1 | Text unchanged. With Option A, KYRON may start Ollama **more than once per session**, but only to replace a process it terminated because of a hide during preparation. This replaces the earlier proposed "one start per session" rule (a specification rule, not an Owner decision) → **Q-16, approved by the Owner as O-1 (2026-12-18)** |
| D-2 | Unchanged |
| D-3 | Unchanged after READY. With E1, on an external server the model is loaded at the first message rather than at start-up, then kept (`-1`) → **Q-17, approved by the Owner as O-2 (2026-12-18)** |
| D-4 | Unchanged; strengthened for owned servers (termination on every exit); L-1 to L-3 for external servers; the clarification (N-4) **approved by the Owner as O-5 (2026-12-18)** |
| D-5 | Unchanged wording; applied to **each** availability wait (90 s of visible time) **[R]** |

## 8. Alternatives considered

As in §5.1, plus:
- runtime jobs on the mission or request worker (would block them);
- a thread per job (duplicate risk);
- a watchdog or timer (not allowed);
- Ollama's own Startup shortcut (two owners).

## 9. Governance sequence

No document becomes effective because Claude has revised it.

| Stage | Steps |
|---|---|
| 1 | RC-08 proposal → Authority review — **done** (consolidated ruling 2026-12-18; correction Q-C4 applied in Rev. 0.6) |
| 2 | **Next:** the Owner approves Addendum B (this revision) and Decision Log 1.12.0; separately, R8 and R9 |
| 3 | G1 reassessed, then granted by the Owner |
| 4 | Specification review; the Owner decides Q-11 (O-4; Q-16, Q-17, Q-8 and N-4 already approved); specification approval |
| 5 | SY-003 accepted and committed; G2 |
| 6 | Implementation (probes P-1 to P-6 already run, 2026-12-18); tests, manual acceptance, closure |

## 10. Consequences

- SY-003 is not changed; AC-7 is preserved by terminating owned preparation work and by never preloading on external servers (Q-16 and Q-17 approved by the Owner; Q-C5, Q-C6 and Q-C7 approved by the Authority).
- Repeated hide and show during preparation repeats start-up and loading costs: about 1 to 3 s of CPU, and a reload each time.
- About 2.5 GB of video memory is held after READY; no safety claim for games, OBS, Premiere or Blender.
- Not edited: ADR-011, Addendum A, A-4 R6, the V1 Freeze, AI-010, SY-003, and the Owner Decision Record.
