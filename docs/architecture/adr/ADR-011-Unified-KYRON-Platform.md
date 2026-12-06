# ADR-011 (Draft, Revision 2.4) — Unified KYRON Platform with EREN as Internal Engine

**Status of this draft:** PROPOSED — NOT IN EFFECT. Decision proposal **A-3** of the KYRON Unified Reconstruction Blueprint (Revision 2.1). Requires review by the Architecture Authority (ChatGPT; Constitution §3) and explicit approval by the Project Owner (Constitution §4, §7). It takes effect only when approved and recorded in the `KYRON_UNIFIED` Architecture Decision Log.
**Prepared:** 2026-12-05 by Claude, at the Project Owner's request. Scratchpad only; no repository, snapshot or source file was created or changed.
**Revision:** 2.4 — one clarification after the Architecture Authority's latest review (2026-12-05): the D3/D11 responsibility split for power commands. Revision 2.3 is preserved unchanged as `ADR-011_DRAFT_UNIFIED_KYRON_ARCHITECTURE_2026-12-05_R2.3.md` (43,488 bytes, SHA-256 `22629bb17d80bababeea93dcb0d9bb1a8e58dda2e8b29e578e97b40fcba9a345`); Revision 2.2 as `…_R2.2.md` (SHA-256 `02cce790f8247c096b6df46f775592d3c9b69aebdb371ad16b48fb6260271755`); Revision 2.1 as `ADR-011_DRAFT_UNIFIED_KYRON_ARCHITECTURE_2026-12-05.md` (SHA-256 `c966b5365009748d43af2c3ac4f8c292cd922d58ecc8d594946d97515359964f`); Revision 2 as `ADR-011_DRAFT_r2.md`; Revision 1 as `ADR-011_DRAFT_r1.md`. Revision 2.2 addressed findings AA-01 to AA-08 and AA-14; Revision 2.3 addressed X-2 and X-4. No Project Owner decision, V1 scope area, package ID or governance authority is changed; the rules D15, D16, the D10 request rule and the D11 placement rule remain proposals **[P]**, and the classification of power commands as missions remains pending Owner decision AA-04.
**Number:** ADR-011 is proposed (ADR-009 is the latest recorded ADR; ADR-010 was a draft that this ADR withdraws). The Architecture Authority confirms the number. **[D]**
**Labels:** **[V]** verified in the source repositories · **[I]** inferred · **[D]** decision still required

**Recorded context:** the Project Owner approved **A-2 (source baselines and snapshot location)** on 2026-12-05: KYRON code at `rt001/implementation` `7485b60`; KYRON governance at `main` `f875bed`; ErenAI `3509a41` plus its working tree captured as snapshot S-ERN-1; KYRON's untracked documents captured as snapshot S-KYR-1; snapshots under `C:\Users\Admin\Documents\KYRON_UNIFIED_SOURCES\` with manifests stored separately in `_manifests\`. (Snapshots are not yet created; creating them is Phase 0 step 0.2.)

---

## ADR-011

### Title

Unified KYRON Platform with EREN as an Internal AI Engine, Reconstructed in `KYRON_UNIFIED`

### Status

Proposed

### Date

2026-12-05

### Context

1. **Two separate codebases.** KYRON Desktop (`C:\Users\Admin\Documents\Desktop  KYRON\KYRON`) and ErenAI (`C:\Users\Admin\Documents\Eren-Ai`) are separate Git repositories with no integration in code. **[V]**
2. **KYRON's own architecture already places EREN inside it.** The Architecture Bible chapters `01_SYSTEM_OVERVIEW.md` §5 and `02_ARCHITECTURE.md` Layer 3 describe KYRON Desktop → EREN Runtime → UCP → Execution Engines → Queue/Bridge → External Applications; `05_AI_DEVELOPER_GUIDE.md`: "EREN is the AI Assistant. KYRON is the platform." (untracked, original checkout) **[V]**
3. **Overlap backed by code.** Both repositories implement Ollama access, memory, voice, mission/task handling, file discovery and Blender command queuing, in incompatible forms. KYRON's versions are typed and tested; ErenAI's are richer in behaviour but untested, use module-level state and hard-coded paths. **[V]**
4. **Unique capabilities.** KYRON: application lifecycle (RT-001, approved and tested), design system, workspaces, notifications, governance. ErenAI: Brain (language understanding), conversation, planning object model, OCR/vision, OBS and recording control, Windows control, wake word. **[V]**
5. **ErenAI state.** Mostly uncommitted (407 working-tree entries); two repairs applied; one deferred planning break (R-1.4); a hard-coded OBS credential in tracked history; no automated tests. **[V]**
6. **Earlier direction.** ADR-010 (Revisions 1–3, scratchpad drafts, never approved) proposed EREN as a separate runtime and process. The Project Owner has since directed a unified platform (2026-12-05).
7. **Constraints.** The original repositories stay untouched; KYRON's current repository structure is frozen (ED-003, V1 Freeze); RT-001 approvals are bound to the original worktree (Gate 7); V1 is a personal-use desktop application.

### Decision

**D1 — One application, one repository.** KYRON is the single application and platform. EREN is an internal, modular engine inside it, not a separately deployed application or process. The unified codebase is reconstructed in a **new repository `KYRON_UNIFIED`** at `C:\Users\Admin\Documents\KYRON_UNIFIED`.

**D2 — Reconstruction, not copy.** Each target module is designed from the source modules that share its responsibility and is recorded as **reuse, rewrite, combine, split or exclude**, with a provenance record (repository, commit, source path, SHA-256, destination, action, explanation, tests). Existing functionality is not removed silently: anything not carried over is listed and needs the Project Owner's approval.

**D3 — Top-level layout.**

```
KYRON_UNIFIED/
├── main.py
├── desktop/        system/ (RT-001 lifecycle, notifications, tray, startup, power-command UI and confirmation), ui/, workspaces/, mission_manager/
├── eren/           core/, brain/, ai/, conversation/, memory/, voice/, vision/, planning/, execution/, engines/
├── integrations/   blender/, obs/, godot/, video_editing/
├── shared/         configuration/, contracts/, storage/
├── assets/  config/  tests/  tools/  docs/
```

Lowercase package names (consistent with all existing KYRON packages) are part of decision A-7; this ADR fixes the layering, not the spelling.

**Power commands — responsibility split.** `desktop/system` provides the power-command user interface, the user's confirmation and the integration with RT-001's application lifecycle; it does not execute the operating-system command. `eren/engines/system.py` executes the system command (shutdown, restart, sleep), and only after that confirmation (D11). Whether a power command is handled as a mission is pending Owner decision AA-04 (D10).

**D4 — Layer boundaries (enforced by the architecture validator).**

| Layer | Owns | May depend on |
|---|---|---|
| `desktop` | Presentation, workspaces, mission UI, application lifecycle, user-facing system management, governance | `eren` (through one facade), `shared` |
| `eren` | Reasoning, conversation, planning, memory, voice, vision, AI providers, mission execution, engine executors | `integrations` (through transports), `shared`; never `desktop` or Qt |
| `integrations` | Communication with, and code running inside, external applications | `shared` only |
| `shared` | Configuration, cross-layer contracts, storage | standard library |

The threading rule (D15) and the logging rule (D16) apply to every layer.

**D5 — EREN is reached through one facade.** The desktop talks to EREN through a single injected facade (think → plan → execute, conversation, voice, status). EREN is composed by RT-001's `ApplicationContext`. It is **not** added as an RT-001 Runtime member without a separate approved decision (NA-5). Facade calls never block the Qt main thread: work that takes time is handed to an EREN worker and its result is delivered through the observer interface (D15, AA-01).

**D6 — Retention of overlapping capabilities.**

| Capability | Retained basis | Reason |
|---|---|---|
| AI providers | KYRON provider abstraction and Ollama provider; EREN prompts rewritten as skills on it | Tested; ADR-003 |
| Configuration | KYRON `ConfigManager`, extended with EREN settings; secrets only from the environment | Tested; removes hard-coded paths and the credential |
| Missions and execution | One Mission Manager owned by `eren/execution` (D10): KYRON mission lifecycle containing EREN's Plan → Step → Action model, executed sequentially through KYRON's executor registry | Combines tested lifecycle with EREN's planning |
| Voice | KYRON speech-provider interface; EREN engine as a provider | Tested contract, working engine |
| Memory | EREN memory behaviour behind a small interface, stored in the per-user data folder; minimal V1 scope (D14) | KYRON side is a stub |
| File discovery | KYRON file intelligence, ownership split per D12 | Tested, wired |
| Blender | One command format (KYRON's typed command) and one Blender-side bridge; Path A vs Path B decided before Phase 7 (B-1) | Removes three parallel paths |
| UI | KYRON PyQt6 desktop; EREN tray rewritten in PyQt6 | One GUI toolkit |

**D7 — Practical V1.** No UCP, event bus, registry framework, plugin system or cloud service in V1 unless a V1 feature demonstrably needs one and the Project Owner approves it. The terms "plugin system", "cloud service" and "multi-user or remote access" are defined in V1 Freeze 1.4.0 (A-4 §3, Project Owner decision Q-A4-8); no cloud service is approved — the speech services used by ErenAI's voice are pending decision B-11. Missions execute sequentially. Interfaces only where two implementations exist or tests need a fake.

**D8 — Source baselines (A-2, approved).** The original repositories, the ErenAI backup and the Git bundle are read-only references and are never modified. KYRON committed sources are cited by commit (`7485b60` code, `f875bed` governance). ErenAI's working tree and KYRON's untracked documents are cited through snapshots S-ERN-1 and S-KYR-1, whose SHA-256 manifests are stored separately and verified before reconstruction and after Phase 0; any mismatch stops the work for the Project Owner's review.

**D9 — Runtime data.** Logs, memory, file index and queues live in the per-user data folder (`%LOCALAPPDATA%\KYRON\…`, as already approved for logs), never in the repository.

**D10 — Mission Manager ownership (one system, owned by EREN).** **[P]**

There is exactly **one** mission-management system: `eren/execution`. `desktop/mission_manager` is presentation and user commands only and holds **no mission state of its own**.

| Concern | Owner | Rule |
|---|---|---|
| Mission creation | `eren/execution` mission service | Two entry points, one path: (a) EREN creates a mission from a planned request (think → plan → mission); (b) the user creates or re-runs one in the desktop, which calls the EREN facade. Both call the same mission service. |
| Lifecycle and state | `eren/execution` mission service | States from KYRON's tested model: created → queued → running → paused → completed / failed / cancelled. One active mission at a time (KYRON's existing rule). The desktop reads state through the facade and never stores its own copy. |
| Plan | `eren/planning` | A mission holds one Plan of ordered Steps and Actions (EREN object model; selection confirmed under B-2). |
| Action execution | `eren/execution` mission executor | Actions run **sequentially**; each is routed by engine name through one executor registry to an `eren/engines` executor, which returns a typed result. |
| Pause and cancellation (user) | Requested by the user (desktop → facade); applied by the mission executor | Cooperative: checked **between** actions. The action already running is allowed to finish or return safely; it is never killed mid-operation. A cancelled mission ends **cancelled**. |
| Shutdown | `eren/execution`, triggered by a cleanup registered with RT-001's ShutdownManager | Shutdown **requests cooperative cancellation** of the active mission; no new action starts. The current action is allowed to finish or return safely where possible. KYRON **never force-kills Blender, OBS, Godot or any other host application**; integrations only close their own connections and stop sending new commands. |
| Blocked integration during shutdown | `eren/execution` | Shutdown waits for the current action for a **bounded** time (a configuration value; its default is fixed in Phase 5, B-7). If the action has not returned by then, KYRON stops waiting, does **not** claim the mission completed, records the mission as **failed (interrupted)** with the action that was in progress and the note "outcome unknown", logs it, and lets shutdown continue (failures are recorded, not raised, as in ShutdownManager SM-6). Commands already delivered to an application may still run there; the record says so. |
| Error handling | `eren/execution` | A failed action is recorded on the action with its error; the mission ends **failed**; no automatic retry in V1. Errors are logged; the desktop shows them as notifications. |
| Recovery | User-driven | V1 does not resume missions after a restart. Completed, failed and cancelled missions are kept in a small persisted history (per-user data folder). A mission interrupted by shutdown or by a crash is recorded as **failed (interrupted)** — at shutdown when possible, otherwise on next start — never as completed. The user can re-run it. |
| Missions versus direct requests (AA-04) **[P]** | EREN facade (classification); `eren/execution` (missions) | A request becomes a **mission** when it acts on a host application or on the computer: Blender, OBS, Godot and Premiere actions (including launching them) and power commands (executed only after the user's confirmation in the desktop). Every other request is a **direct request**, handled by the facade without a mission: conversation and follow-up questions; memory remember / recall / forget; file search and opening a found file in its default application; opening a website or a web search; on-request screen analysis; status queries. Direct requests run on EREN's request worker (D15), one at a time, and **may proceed while a mission is active**; they never start, pause, cancel or change a mission. Missions keep the one-active-mission rule; a new mission is queued. Direct requests are **not** recorded in mission history; each is logged with its type, start, end and outcome only — never conversation text, memory contents or screen images (D16). Conversation turns are kept only in the session context (D14). |
| Removed duplicates | — | ErenAI's global task queue (`Managers/task_manager.py`), `task_executor.py`, `project_executor.py`, `Core/dispatcher.py`/`engine_registry.py` and the `Core/queue` prototype are absorbed into this design and not reconstructed as separate systems. KYRON's `ui/widgets/mission_panel.py` becomes a view of this single system. |

**Required tests for D10 shutdown and cancellation** (in addition to lifecycle and execution tests; all with fake executors and fake integrations, no real host application):

1. User cancellation between actions ends the mission **cancelled**; the remaining actions are not started.
2. Cancellation while an action is running lets that action finish, then stops.
3. Pause and resume take effect only between actions.
4. Shutdown with an active mission requests cancellation, starts no new action, and lets the current action return.
5. Shutdown with a blocked action stops waiting after the bounded time, records the mission **failed (interrupted)** with "outcome unknown", and lets the shutdown sequence complete.
6. No shutdown path records an interrupted mission as **completed**.
7. Shutdown never calls any process-termination function for a host application (verified with recording fakes).
8. A mission left running by a simulated crash is shown as **failed (interrupted)** on next start.

**D11 — EREN executors versus integration adapters.** **[P]**

| | `eren/engines/<app>` (executor) | `integrations/<app>` (adapter) |
|---|---|---|
| Purpose | *What* to do: turn a planned Action into application commands using EREN knowledge, validation and defaults | *How* to talk to the application: transport, connection, launch, and code that runs inside the application |
| Knows about | Thoughts, Actions, capabilities, materials, naming, recording-series rules | Commands from `shared/contracts`, connection details, the application's API |
| Must not know about | Transport details (files, sockets), application APIs such as `bpy` | Thoughts, plans, missions, conversation, the desktop |
| Imports | `shared`, the matching `integrations/<app>` client interface | `shared` only |
| Tested with | A fake adapter | A fake application (fake `bpy`, fake OBS client) |

Dependency direction: `desktop → eren → integrations → shared`. Results return as typed values; integrations never import `eren`.

**Placement rule (AA-05).** **[P]** `integrations/<app>` holds everything that deals with a **host application** — an external program that KYRON launches, connects to, sends commands to or runs code inside: Blender, OBS, Godot and Premiere, including their launchers and transports. `eren` may call **operating-system facilities that hold no host-application state** directly, through the standard library or an approved library, each wrapped in one small module so that tests can replace it. These are the only such facilities in V1:

- opening a URL in the user's default browser — `eren/engines/web.py` (`webbrowser`);
- reading the file system and opening a file in its default application — `eren/files` (D12);
- capturing the screen for on-request screen analysis — `eren/vision/` (Q-A4-5; the final placement of the screen grab is still settled under A-7, and this rule permits `eren/vision/`);
- power commands (shutdown, restart, sleep) — `eren/engines/system.py` executes the system command, only after the user's confirmation; the desktop provides the user interface, the confirmation and the lifecycle integration and executes no system command itself (D3).

Any other operating-system or application call from `eren` needs a recorded decision of ADR level.

Examples:

- **Blender.** `eren/engines/blender.py` (from KYRON `blender_executor.py` + ErenAI `blender_engine_next.py`, `capability_validator.py`, `object_creator.py`, `material_manager.py`) turns "create a red cube" into `BlenderCommand(action="create", object="cube", material="red")`. `integrations/blender/transport.py` (from KYRON `queue_client.py`/`queue_command.py`) delivers it; `integrations/blender/addon/` (from ErenAI `BlenderBridge/bridge_server.py` and its executors) runs inside Blender and calls `bpy`; `integrations/blender/launcher.py` starts Blender.
- **OBS.** `eren/engines/obs.py` decides "start recording part 3 of series X" and applies the recording-session rules (from ErenAI `RecordingSession/*`); `integrations/obs/client.py` (one OBS WebSocket library, B-5) connects, starts and stops recording, with the password from configuration.
- **Web.** `eren/engines/web.py` opens a URL with the standard library; no integration package is needed. V1 content (Project Owner decision Q-A4-5): sites from a configured list and Google/YouTube search with the search text URL-encoded.

**D12 — File intelligence ownership (resolves Q-8).** **[P]**

| Part | Owner | Source |
|---|---|---|
| Search bar, results list, indexing status, folder selection | `desktop` (home workspace, widgets) | KYRON `ui/widgets/search_bar.py`, `search_results.py`, `status_panel.py`, `workspace/home` |
| Indexing and search service (scan, index, search by name/extension/path, providers) | `eren/files/` — a service, not an application executor | KYRON `services/file_intelligence/*`, `services/application/search_service.py` |
| "Find a file" requests from conversation | `eren/engines/files.py`, calling `eren/files` | ErenAI `Engines/file_engine.py` (`find_file`, `open_latest_file`) behaviour |
| File metadata and search result types | `shared/contracts/files.py` | KYRON `services/file_intelligence/metadata.py` |
| Index persistence (SQLite) | `shared/storage/` | KYRON `storage/database/*` |
| Reading the file system (scanning, metadata) | `eren/files` through the local provider | KYRON `providers/local_provider.py`, `scanner.py` |
| **Modifying** the file system (move, copy, latest-download processing, cloud backup) | **Not in V1** unless approved under B-6; if approved: `eren/files/operations.py`, each operation confirmed by the user in the desktop | ErenAI `Engines/file_engine.py` (`move_or_copy_item`, `process_latest_download`, `backup_to_cloud`) |

The desktop calls file search only through the EREN facade. The index database lives in the per-user data folder; indexed folders come from configuration.

**D13 — V1 scope: architecture support is not implementation authorization.** **[P]**

- The layering in D3/D4 *allows* Godot and video-editing integrations beyond V1's minimal launch support. It does **not** authorize any advanced implementation.
- The V1 Freeze scope list changes only as the Project Owner decided, recorded here and in V1 Freeze 1.4.0 (A-4 §3): **Learning** is moved from V1 to the V2 Backlog (Q-A4-4, bullet below); **on-request screen analysis and web commands** are explicitly added to V1 (Q-A4-5, bullet below). All other included areas stay in V1 with the boundaries of A-4 §3. **Godot and Premiere stay in V1 with minimal launch support (Project Owner decision Q-A4-3, 2026-12-05):** Godot — open and run a configured project; Premiere — launch it and open a configured project folder; executable and project paths from configuration. Premiere is the V1 video-editing target; the DaVinci Resolve experiment is not carried forward. Deferred to V2: Godot scene/node automation, the editor plugin and advanced bridge capabilities; Premiere timeline, sequence, export and internal editor automation.
- **Implementation order, not scope (AA-03).** The authoritative V1 scope is A-4 §3 (V1 Freeze 1.4.0, area by area, with its boundaries); this ADR neither adds to it nor removes from it. The following list states only the implementation priority among those areas, limited to personal-use essentials and to capabilities that already work in the sources: desktop shell and workspaces; chat with EREN; missions; voice; memory (D14); file search; Blender; OBS recording; Godot and Premiere launch support (Q-A4-3); on-request screen analysis and web commands (Q-A4-5); system tray and launch at login; power commands with confirmation.
- Anything outside A-4 §3 needs a separate Project Owner decision. Areas of A-4 §3 that the priority list does not name — for example the Brain and the EREN facade, configuration and logging, the design system, notifications and the executor registry — remain in V1 scope.
- **Learning — explicit V1 scope change (Project Owner decision Q-A4-4, 2026-12-05):** the adaptive learning system (learning engine, recommendations, personalized profiles, workflow optimization) is **moved from V1 to the V2 Backlog**. This is recorded here and in V1 Freeze 1.4.0 (A-4, §3 row 15) as Engineering Rule 7 requires. The **Learn workspace** remains a placeholder screen in V1. V1 memory (D14) is explicit user-requested remember / recall / forget plus bounded session context only, and **must not be described as an adaptive learning system**.
- **Screen analysis, OCR, web, consoles — Project Owner decision Q-A4-5 (Option A, 2026-12-05):** two recorded V1 scope additions, as Engineering Rule 7 requires, also recorded in V1 Freeze 1.4.0 (A-4, §3 rows 6, 7 and 8). **Screen analysis** (`eren/vision/`, image input in the local Ollama provider in `eren/ai/`): only on the user's explicit request; temporary capture in the per-user data folder, deleted after the answer **and on every failure path**; any capture left behind by a crash is deleted at the next start, before EREN accepts requests (AA-14); if the package specification shows that memory-only capture works reliably, no file is written at all; local vision model from configuration; never stored as memory (visual memory stays deferred, D14); no background capture. **Web commands** (`eren/engines/web.py`, D11). **OCR** deferred to V2. **Console hide/show** not carried forward (superseded by the PyQt6 window and tray). **Developer consoles** excluded from the product; V2 reference with the deferred bridge work. Whether the screen grab sits in `eren/vision/` or behind an `integrations` adapter is settled under A-7.

**D14 — Minimal V1 memory scope.** **[P]**

| In V1 | Behaviour | ADR-006 domain |
|---|---|---|
| User memory | Facts and preferences the user explicitly asks EREN to remember; recall by key or phrase; forget on request; persisted as JSON in the per-user data folder | User Memory |
| Session context | Recent conversation turns for the current session, in memory, bounded in size, cleared on exit | Session Cache |

| Deferred (needs a separate Project Owner approval) | Source evidence |
|---|---|
| Project memory | ErenAI `Planning/project_memory.py` |
| Knowledge base | ADR-006 domain; no implementation |
| Visual memory (stored screen analyses) | ErenAI `Services/memory.py` `save_visual_memory`, `load_visual_memory` |
| Automatic "should remember" capture | ErenAI `Services/memory.py` `should_remember` |
| Persisted conversation history across sessions | ErenAI `save_conversation_memory` |
| Semantic or vector search, embeddings | none |

Deferred items are listed in the functionality register, so none is removed silently. Migrating the existing `C:\Eren\Memory\memory.json` remains decision B-3.

**D15 — Threading and concurrency (AA-01).** **[P]**

| Thread | Owner | Runs | Rule |
|---|---|---|---|
| Qt main thread | `desktop` | Widgets, the Qt event loop, RT-001's startup and shutdown sequence | Never runs EREN reasoning, AI calls, voice, file indexing, mission actions or integration calls |
| Request worker | `eren` (facade) | Direct requests (D10); the thinking and planning that create missions | One standard-library thread; requests are processed one at a time, in arrival order |
| Mission worker | `eren/execution` | Missions, sequentially (D10) | One standard-library thread; the only thread that calls `integrations` |
| Voice worker | `eren/voice` | Microphone listening, wake word, speech-to-text, text-to-speech | One standard-library thread; recognized text is submitted to the facade exactly like typed text. The speech services themselves are decision B-11 |

Rules:

1. `eren` uses standard-library threading only (no Qt, D4). Its workers are created by EREN components composed by RT-001's `ApplicationContext` and are started after startup has completed.
2. Facade calls made by the desktop return immediately: they submit work and return an identifier, or return state that is already available. They never wait for AI, voice, the file system or integrations.
3. Observer callbacks (Q-A4-1) are invoked synchronously **on the EREN worker thread** that produced the update, and are error-isolated: an exception in a listener is caught and logged and does not stop the worker. Listeners must return quickly and must not call back into the facade synchronously.
4. The desktop registers one bridge listener (in `desktop`) that turns each callback into a Qt signal delivered to the main thread (queued connection). **Widgets are updated only on the Qt main thread; no listener updates a widget from a worker thread.**
5. Mission state and session context are guarded by locks inside `eren`; the facade gives the desktop immutable snapshots, never live objects.
6. The AI provider serializes its calls (one local model request at a time). A direct request may therefore wait while another request or a mission is using the model; this is an accepted V1 consequence.
7. File indexing runs off the Qt main thread; whether it uses the request worker or one dedicated indexing thread is fixed in the File Intelligence package specification.
8. **Stop path.** EREN registers **one** cleanup with RT-001's ShutdownManager — the facade's stop operation — which acts in this order: (a) stops the voice worker: listening uses a bounded timeout, so the loop sees the stop request within that time, and speech output is stopped; (b) stops accepting requests and lets the current direct request finish within a bounded time; (c) applies the D10 shutdown rule to the active mission; (d) waits for each worker for a bounded time. A worker that has not stopped in time is logged and left as a daemon thread so that the process can exit. Failures are recorded, not raised (as ShutdownManager SM-6). The bounds are configuration values; their defaults are fixed in the package specifications.
9. **Required tests** (with fakes and an offscreen Qt application): no EREN work runs on the Qt main thread; observer updates reach widgets only through the bridge signal; a listener that raises does not stop a worker; the voice worker stops within its bound; the stop order (a)–(d) holds; a blocked worker does not prevent the shutdown sequence from completing.

**D16 — Logging (AA-06).** **[P]** `eren`, `integrations` and `shared` log only through standard-library named loggers (`logging.getLogger(__name__)`). They never import RT-001's LogManager (it lives in `desktop`, D4), never add or remove handlers, never change levels or formatters, and never call `logging.basicConfig`. RT-001's LogManager, composed by `ApplicationContext`, configures the handlers for these loggers centrally, once, writing to the per-user data folder (D9). Logs never contain secrets, conversation text, memory contents or screen images; direct requests are logged by type and outcome only (D10).


### Relationship to existing decisions

| Decision | Treatment |
|---|---|
| ADR-010 (draft, R1–R3) | **Withdrawn** by this ADR: the separate-runtime direction is replaced by D1 |
| ADR-001 Queue-Based Bridge | Applies: `eren/engines` → `integrations/*` → external application |
| ADR-002 UCP Central Router | **Formal amendment required — pending (AA-07).** ADR-002 is an approved ADR (Constitution §8; "Accepted" means Approved, §7.6). It decides that the UCP is "the single routing layer", responsible for engine discovery, capability routing, engine lifecycle, request dispatching and response aggregation. In V1, ADR-011 routes Actions through one executor registry with a small typed command contract in `shared/contracts` and does not implement the UCP (D7). This changes the decision of an approved ADR, so it is treated as an **amendment, not a clarification** (Constitution §4, row "Amendment to an approved ADR"; an uncertain case is treated as material, §4). Under Constitution §4 and §7, the Architecture Authority drafts an ADR-002 addendum with an impact review and the exact text it supersedes; the Project Owner approves, approves with changes or rejects it; it takes effect only when recorded in the Architecture Decision Log; ADR-002's text is not rewritten (§7.5). **Approving ADR-011 does not by itself amend ADR-002.** **[P]** Until the addendum is approved and recorded, no package that implements request routing (the executor registry) receives implementation authorization (G2, A-4 §4.5) |
| ADR-003 Provider Abstraction | Applies, implemented by `eren/ai` |
| ADR-004 Workspace-Oriented Desktop | Applies to `desktop/workspaces` |
| ADR-005 Engine SDK Standard | Applies to `eren/engines` and `integrations`. ADR-005 defines engine lifecycle, metadata, capabilities, status reporting and the execution interface, so its detailed review is completed **before the specification of the first package that defines the executor contract or registry is approved** (expected in Phase 5; earlier if a Phase 3 package defines it) (Q-4, AA-08) **[D]** |
| ADR-006 Memory Architecture | Applies to `eren/memory`; V1 implements the User Memory and Session Cache domains only (D14); Project Memory and Knowledge Base deferred |
| ADR-009, Addenda A and B; RT-001 | Behaviour unchanged; relocated by reuse to `desktop/system/` under a separate relocation decision and authorization (A-8, B-0) |
| ED-003 Frozen Repository Structure; V1 Freeze | Superseded for `KYRON_UNIFIED` by the V1 Freeze 1.4.0 amendment (A-4), which freezes the new layout. **V1 scope changes only as recorded in A-4 §3 (AA-02):** adaptive Learning moved to the V2 Backlog (Q-A4-4); on-request screen analysis and web commands added (Q-A4-5); Godot and Premiere limited to minimal launch support (Q-A4-3) |
| ADR-001 to ADR-006 status | Recorded as Accepted but untracked; brought into `KYRON_UNIFIED` from snapshot S-KYR-1 with the governance baseline (A-5) |

### Alternatives Considered

| Alternative | Assessment |
|---|---|
| **Separate EREN runtime and process with a versioned contract** (ADR-010) | Keeps repositories independent but adds a cross-process contract, supervision and two dependency sets; not chosen by the Project Owner |
| **Migrate ErenAI into the existing KYRON repository with its history** | Preserves history but would import the committed OBS credential and ~190 empty or stub files, and requires restructuring a frozen repository with pending RT-001 governance; rejected |
| **Reorganize the existing KYRON repository in place** | Conflicts with keeping the originals untouched and with RT-001's Gate 7 scope; rejected |
| **Freeze ErenAI and continue KYRON alone** | Leaves EREN's unique capabilities unused and the overlap unresolved; not chosen |
| **New `KYRON_UNIFIED` repository, reconstructed module by module (this ADR)** | Originals untouched; traceable; avoids importing defects; costs reconstruction effort and keeps EREN's line history only in the archived repository and bundle |

### Consequences

Positive

- One application, one codebase, one Python and Qt stack (Python 3.12.10, PyQt6).
- Tested KYRON frameworks combined with EREN's unique capabilities; duplication removed.
- Clear, enforceable layer boundaries.
- Full traceability back to verified sources; originals remain intact as references.
- The exposed credential and the empty or broken ErenAI files are not carried over.

Negative

- Reconstruction effort is larger than copying.
- ErenAI's line-by-line history is not inside `KYRON_UNIFIED` (it remains in the original repository and the bundle).
- RT-001's approved paths change, requiring a relocation decision and authorization.
- EREN behaviour must be captured by new characterization tests, because none exist.
- Governance has to be re-adopted for the new repository (A-5), and Codex's audit comes later.

### Risks

| Risk | Mitigation |
|---|---|
| Behaviour lost during reconstruction (EREN has no tests) | Characterization tests first; functionality register; no silent removal |
| Over-engineering | D7 |
| Frozen window or cross-thread widget access | D15 rules and required tests |
| RT-001 drift | Relocation by reuse; 192 tests carried; mechanical diff against `7485b60` |
| Secrets carried over | Environment-only secrets; secret scan in the validator |
| Windows-only and host-application dependencies (audio, Blender's own Python, OBS). The Tesseract OCR binary is **not** a V1 dependency, because OCR is deferred to V2 (Q-A4-5); it becomes a risk only if OCR is taken up later (X-2) | Fakes in automated tests; manual gates per phase; Blender add-on isolated under `integrations/blender/addon/` |
| Snapshot corruption or drift | Manifests stored separately; verification before and after Phase 0; stop on mismatch |
| Codex absent during implementation | Interim merge policy (every commit, merge and push approved by the Project Owner); audit log for Codex |

### Resolution of Q-1 to Q-8

**Proposed now** = resolved by this ADR's text; it takes effect only if the Project Owner approves ADR-011. **Separate approval** = needs its own Project Owner decision; not approved by approving this ADR.

| ID | Question | Resolution | Status |
|---|---|---|---|
| Q-1 | ADR number | ADR-011 (ADR-009 is the latest recorded ADR; ADR-010 drafts are withdrawn) | Proposed now; accepted in the Architecture Authority's review of Revision 2.1 (2026-12-05); Project Owner approval pending with this ADR |
| Q-2 | Does ADR-002 need a formal addendum? | **Yes.** Not adopting the UCP in V1 changes the decision of approved ADR-002 and is therefore a formal amendment, not a clarification (reasons in "Relationship to existing decisions", AA-07). ADR-002's text is not rewritten (Constitution §7.5) | **Pending — separate decision:** the ADR-002 addendum is drafted by the Architecture Authority and approved or rejected by the Project Owner (Constitution §4, §7); it must be approved and recorded before G2 of the first routing package |
| Q-3 | ADR-006 V1 memory scope | User Memory + Session Cache only (D14); other domains deferred | Proposed now |
| Q-4 | ADR-005 applicability | Applies in principle to `eren/engines` and `integrations` (D11); detailed review completed before the specification of the first package that defines the executor contract or registry is approved (expected in Phase 5) (AA-08) | **Deferred** to that point — not resolved by this ADR |
| Q-5 | Added folders `eren/ai`, `eren/conversation`, `eren/vision`, `eren/files`, `shared/storage` | Proposed in D3, D11, D12 because these responsibilities exist in the sources and do not fit the original list; `eren/vision` has V1 content since Q-A4-5 (on-request screen analysis, D13) | **Separate approval** under A-7 (skeleton conventions) |
| Q-6 | Name of the video-editing integration | `integrations/video_editing/` (neutral name). **Correction (2026-12-05):** the existing ErenAI bridge targets **Premiere**; DaVinci Resolve code is only an unwired experiment. Project Owner decision Q-A4-3: Premiere is the V1 target; the Resolve experiment is not carried forward | Name proposed now; target application decided (Q-A4-3, recorded in A-4) |
| Q-7 | Godot and video editing in V1 | Minimal launch support in V1; editor automation deferred to V2; Premiere is the target (D13) | **Decided by the Project Owner (Q-A4-3, 2026-12-05)**; takes effect with ADR-011 and V1 Freeze 1.4.0 |
| Q-8 | Placement of file intelligence | Resolved by D12 | Proposed now |

### Related Documents

- KYRON Unified Reconstruction Blueprint, Revision 2.1 including history rows 2.1a–2.1d (scratchpad)
- `docs/Constitution/KYRON_CONSTITUTION.md` (§2–§7) — `main` `f875bed`
- `docs/Engineering/11_V1_FREEZE.md` 1.3.0; `08_ARCHITECTURE_DECISION_LOG.md` 1.4.0; `07_DEFINITION_OF_DONE.md` 1.1.0 — `main` `f875bed`
- RT-001 KPS v1.6.2 and Gate 7 record — `main` `f875bed`
- ADR-001 to ADR-006, Architecture Bible chapters (untracked; to be captured in S-KYR-1)
- ADR-010 drafts R1–R3 (scratchpad; withdrawn by this ADR)
- ErenAI discovery audit and recovery plan (scratchpad)

---

## Approval path (not executed)

1. Architecture Authority (ChatGPT) review of this draft.
2. Revision if required.
3. Project Owner approval.
4. Recording in `KYRON_UNIFIED/docs/` (Architecture Decision Log and ADR file) during Phase 0, with the Project Owner's commit approval.

**Blueprint alignment required before Phase 0 authorization (X-4).** The Blueprint (Revision 2.1, rows 2.1a–2.1d) still contains wording that predates the corrections of the Architecture Authority review: phase-level authorization (§4A.6, "Implement code only after explicit authorization of the relevant phase"; §8 C, "Each phase's start authorization"; history row 2.1), "ADR-002 clarified, not deleted" and "ADR-002 clarification" (§4 reassessment table; §8 A-3), and "Review in the new ADR" for ADR-005 (§4 reassessment table) without the timing rule; and, for power commands, "Desktop owns the action and confirmation; EREN only requests it" (§3.1 mapping row for ErenAI `Engines/system_engine.py`), which contradicts the responsibility split of ADR-011 D3/D11. Before the Project Owner authorizes Phase 0, the Blueprint must be revised and approved so that it states: package-level G1/G2 authorization, with no phase authorization authorizing any package (A-4 §4.5); the ADR-002 disposition as a formal amendment pending its own addendum (ADR-011 Q-2); the ADR-005 review before approval of the first executor-contract specification (ADR-011 Q-4); and the power-command split of ADR-011 D3/D11 (the desktop provides the user interface, the confirmation and the lifecycle integration; `eren/engines/system.py` executes the system command). That revision is a separate documentation step for the Project Owner's approval; it is not made by this revision.

Approving this ADR sets architectural direction only. It does not authorize Phase 0, snapshots, any package (G1 or G2), implementation, commits, merges or pushes, and it does not amend ADR-002 (Q-2).

---

## Revision history

| Revision | Date | Change |
|---|---|---|
| 1 | 2026-12-05 | Initial A-3 decision proposal |
| 2 | 2026-12-05 | After Architecture Authority review: D10 mission ownership (single system in `eren/execution`; creation, lifecycle, execution, cancellation, errors, recovery); D11 executors versus integration adapters with examples; D12 file-intelligence ownership (Q-8 resolved); D13 V1 scope (architecture support is not implementation authorization); D14 minimal V1 memory; Q-1 to Q-8 resolution table separating "proposed now" from "separate approval"; D6 and ADR-006 rows cross-referenced. Source baselines, governance and authorization boundaries unchanged |
| 2.1 | 2026-12-05 | D10 only: cooperative cancellation on shutdown; current action allowed to finish or return safely; no force-killing of host applications; bounded wait for a blocked integration with the mission recorded failed (interrupted), never completed; recovery wording aligned; required shutdown and cancellation tests added |
| 2.1a | 2026-12-05 | Factual correction only (Q-6 row): the ErenAI video-editing bridge targets Premiere, not DaVinci Resolve; records the Project Owner's Q-A4-3 decision. No decision changed |
| 2.1b | 2026-12-05 | D13 only: records the Project Owner's Q-A4-4 decision — the adaptive learning system moves from V1 to the V2 Backlog as an explicit scope change; Learn workspace stays a placeholder; V1 memory not described as adaptive learning. No other change |
| 2.1c | 2026-12-05 | D13 and Q-7 aligned with the Project Owner's Q-A4-3 decision (Godot and Premiere minimal launch support in V1; Premiere target; automation deferred to V2). No other change |
| 2.1d | 2026-12-05 | D11 (Web line), D13 and Q-5 aligned with the Project Owner's Q-A4-5 decision (on-request screen analysis and web commands added to V1 as recorded scope additions; OCR deferred to V2; console hide/show and developer consoles not carried forward). No other change |
| 2.1e | 2026-12-05 | D7 only: references the Project Owner's Q-A4-8 definitions (plugin system, cloud service, multi-user/remote access) and records that no cloud service is approved, the voice speech services pending B-11. No other change |
| 2.1f | 2026-12-05 | Documentation cleanup only (no decision changed): title shows Revision 2.1; Revision line refers to rows 2.1a–2.1f; D13 scope bullet reworded to match the recorded decisions (Learning to V2, Q-A4-4; screen analysis and web commands added, Q-A4-5; Godot and Premiere minimal launch support, Q-A4-3); Related documents cite the Blueprint's history rows; line endings normalized to CRLF |
| 2.2 | 2026-12-05 | Corrections for the Architecture Authority's independent review of Revision 2.1: D15 threading and concurrency, observer marshalling and voice stop path (AA-01); ED-003 row states the recorded scope changes (AA-02); D13 makes A-4 §3 the authoritative scope and the priority list an order only (AA-03); D10 missions versus direct requests (AA-04); D11 placement rule for host applications versus operating-system facilities (AA-05); D16 logging (AA-06); ADR-002 non-adoption of the UCP determined to be a formal amendment, addendum pending as a separate decision (AA-07); ADR-005 review moved before the first executor-contract specification (AA-08); screen-capture cleanup on failure paths and after a crash (AA-14). No Project Owner decision, scope area, package ID or governance authority changed |
| 2.3 | 2026-12-05 | After the Architecture Authority's second review: Risks row qualified — the OCR binary is not a V1 dependency because OCR is deferred to V2 (X-2); Approval path states that the Blueprint must be aligned before Phase 0 authorization (phase-authorization wording, ADR-002 and ADR-005 references) (X-4). No other change |
| 2.4 | 2026-12-05 | Clarification only, after the Architecture Authority's latest review: power-command responsibility split stated in D3 (layout line and a short paragraph) and D11 (placement bullet) — the desktop handles the user interface, the confirmation and the RT-001 lifecycle integration; `eren/engines/system.py` executes the system command after confirmation. The Blueprint-alignment note lists the contradicting Blueprint §3.1 row. The AA-04 mission classification stays pending. No other change |
