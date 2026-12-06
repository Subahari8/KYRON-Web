# A-4 — V1 Engineering Freeze 1.4.0 Amendment Proposal (KYRON_UNIFIED)

**Status:** PROPOSED — NOT IN EFFECT. Decision proposal A-4 of the KYRON Unified Reconstruction Blueprint (Revision 2.1). Requires Architecture Authority (ChatGPT) review and explicit Project Owner approval (Constitution §4). It takes effect only when approved and recorded in `KYRON_UNIFIED/docs/governance/` during Phase 0, with the Project Owner's commit approval.
**Prepared:** 2026-12-05 by Claude. Scratchpad only. No snapshot, repository or source file was created or changed.
**Revision:** 6 — one wording correction after the Architecture Authority's latest review (2026-12-05): the closing sentence of the Q-A4-8 row in §6 now distinguishes the Project Owner's decision, which has been made, from its formal effect, which is conditional on V1 Freeze 1.4.0 being approved and recorded. No decision content, scope, gate or rule changed. Revision 5 is preserved unchanged as `A-4_V1_FREEZE_1.4.0_AMENDMENT_PROPOSAL_2026-12-05_R5.md` (49,311 bytes, SHA-256 `28d5d4b60b7ce763371f5fca2d37251356f962041d4882c36a6698141fb52910`), with its own revision line listing the earlier revisions.
**Labels:** **[V]** verified in the approved source baseline · **[P]** proposal · **[D]** Project Owner decision required

---

## 1. Basis

| Source | Identity **[V]** |
|---|---|
| V1 Engineering Freeze 1.3.0 | KYRON `main` `f875bed`, `docs/Engineering/11_V1_FREEZE.md`, Git blob `edc897f5…`, SHA-256 `8fedbff1bc3eb7063859975379abf77d45dd0a453d82b099d70bc24784502a77` |
| Constitution 1.0.0 | KYRON `main` `f875bed`, `docs/Constitution/KYRON_CONSTITUTION.md` (§2–§7) |
| Architecture Decision Log 1.4.0 (ED-003, ED-011, ED-012) | KYRON `main` `f875bed` |
| Definition of Done 1.1.0 | KYRON `main` `f875bed` |
| ADR-011 Revision 2.4 (unified architecture; corrections AA-01 to AA-08 and AA-14, X-2, X-4; power-command responsibility split in D3/D11) | Scratchpad; **PROPOSED, not yet approved** |
| Blueprint Revision 2.1 | Scratchpad |

**Approval order [D] (AA-11).** This amendment relies on ADR-011 (A-3), on governance adoption (A-5) — §4.2 and §4.5 rely on the Review Checklist v1.1.0, the Definition of Done 1.1.0 and the Definition of Ready as adopted under A-5 — and on the implementing-agent designation (A-6), which §4.1 and §4.7 rely on. The order is: **(1) A-3 (ADR-011); (2) A-5 and A-6; (3) A-4.** They may be approved together only in one recorded Project Owner decision that approves A-3, A-5 and A-6 explicitly and states that A-4 rests on them. If any of A-3, A-5 or A-6 is not approved, this amendment has no effect. The ADR-002 addendum (ADR-011 Q-2, AA-07) is a separate decision; it is **not** a precondition for approving this amendment, but it is a precondition for G2 of the first package that implements request routing (§4.5).

**Blueprint alignment required before Phase 0 authorization (X-4).** The Blueprint (Revision 2.1, rows 2.1a–2.1d) still contains wording that predates the corrections of the Architecture Authority review: phase-level authorization (§4A.6, "Implement code only after explicit authorization of the relevant phase"; §8 C, "Each phase's start authorization"; history row 2.1), "ADR-002 clarified, not deleted" and "ADR-002 clarification" (§4 reassessment table; §8 A-3), and "Review in the new ADR" for ADR-005 (§4 reassessment table) without the timing rule; and, for power commands, "Desktop owns the action and confirmation; EREN only requests it" (§3.1 mapping row for ErenAI `Engines/system_engine.py`), which contradicts the responsibility split of ADR-011 D3/D11. Before the Project Owner authorizes Phase 0, the Blueprint must be revised and approved so that it states: package-level G1/G2 authorization, with no phase authorization authorizing any package (A-4 §4.5); the ADR-002 disposition as a formal amendment pending its own addendum (ADR-011 Q-2); the ADR-005 review before approval of the first executor-contract specification (ADR-011 Q-4); and the power-command split of ADR-011 D3/D11 (the desktop provides the user interface, the confirmation and the lifecycle integration; `eren/engines/system.py` executes the system command). That revision is a separate documentation step for the Project Owner's approval; it is not made by this revision.

**Provenance:** in `KYRON_UNIFIED`, version 1.3.0 is first copied byte-identical (hash above) into `docs/governance/` as part of the adopted baseline (A-5); version 1.4.0 is then recorded as an amendment of that copy, so the full history remains traceable.

---

## 2. Summary of changes from 1.3.0

| Section (1.3.0) | 1.3.0 says **[V]** | 1.4.0 proposes **[P]** |
|---|---|---|
| Document Information | Status "Pending Implementation Engineer Sign-off (Codex, V1-wide)"; Primary Implementation: Codex | Status "Approved for KYRON_UNIFIED reconstruction" on approval; Primary Implementation: Claude (A-6); Final Independent Auditor: Codex, after reconstruction (Project Owner decision, §4.7A) |
| Purpose | Locks architecture, process, structure, workflow and scope for KYRON Desktop V1 | Same, applied to the `KYRON_UNIFIED` repository under ADR-011 |
| Engineering Freeze Declaration | Repository Structure, Package System, Milestones frozen; Coding Standards not finalized | Repository Structure frozen **as defined by ADR-011 D3**; **Milestones replaced by the reconstruction phases** and package IDs set by rule (Project Owner decision Q-A4-7 (Option A, 2026-12-05); §4.2); Coding Standards: required before Phase 2 (B-9) |
| Scope Freeze | 16 included areas; 7 excluded | **15 areas remain** with explicit V1 implementation boundaries (§3); **Learning (adaptive learning system) moves to the V2 Backlog** by explicit Project Owner decision Q-A4-4 (a recorded scope change); **two capabilities are added** to existing areas by explicit Project Owner decision Q-A4-5 (on-request screen analysis; web commands — recorded scope additions); the 1.3.0 excluded list is kept, with the adaptive learning system and OCR added, and with three defined clarifications (plugin system, cloud services, multi-user/remote access — Project Owner decision Q-A4-8 (Option A, 2026-12-05)) |
| Repository Freeze | Top-level folders, package layout, layer responsibilities, naming, package IDs need an ADR to change | Same rule, now referring to the ADR-011 layout and layer boundaries (D4) |
| Architecture Freeze | DI, layered architecture, package-based development, one package per cycle, review and test before merge | Same, plus: ADR-011 layer boundaries enforced by the validator; reconstruction with provenance |
| Development Workflow / Implementation Mode | "Codex Implementation"; "Codex Implementation Mode" | "Reconstruction Mode" (§4.6): package-level authorizations G1 (specification) and G2 (implementation) by the Project Owner (§4.5); reviews on full evidence; Owner-approved commits, merges, pushes, remote creation and releases; Codex audit as a separate later gate |
| Responsibilities | Project Owner, ChatGPT (Architecture Authority), Codex (implementation) | Project Owner and Architecture Authority unchanged; Claude (implementation, per A-6); Codex (independent auditor) |
| Engineering Rules 1–10 | As listed | Kept; rules 11–13 added (provenance, no silent removal, architectural support ≠ authorization) |
| Exception Process | Stop and propose an ADR for architecture, restructuring, dependency, milestone or package changes | Unchanged |
| Engineering Readiness Checklist | Per package; validator on OD-1 baseline; KPS approved; DoR; coding standards (RT-001 interim rule) | Per reconstruction package, split into readiness for G1 and for G2; validator = the new `KYRON_UNIFIED` validator on the recorded baseline commit; RT-001 interim rule replaced (§4.5) |
| Approval / ED-012 block | Codex V1-wide sign-off pending; RT-001-only exception; merge requires Codex sign-off | For `KYRON_UNIFIED`, the Codex V1-wide sign-off requirement is **replaced** — explicitly, by the Project Owner's decision — by Project Owner approval of every commit, merge and push and by Codex's **final** independent audit after reconstruction (§4.7A) |
| Related Documents | Old repository paths | `KYRON_UNIFIED/docs/governance/…` paths |

---

## 3. V1 capability profile (Scope Freeze, proposed text)

**Rule:** the included areas of 1.3.0 are unchanged **except area 15, Learning**, which the Project Owner moved to the V2 Backlog (Q-A4-4, 2026-12-05) as an explicit, recorded scope change under Engineering Rule 7, **and** two capabilities added to areas 6 and 8 by the Project Owner's decision Q-A4-5 (2026-12-05), also recorded scope changes. For each, 1.4.0 states what V1 implements. Architectural support (a folder, an interface, a layer rule) **does not authorize implementation**; anything not in "V1 implements" needs a separate Project Owner decision.

| # | Area (1.3.0) | V1 implements **[P]** | Deferred or open **[D]** | Source basis **[V]** |
|---|---|---|---|---|
| 1 | Runtime | RT-001 application lifecycle, relocated unchanged (`desktop/system/`) | — | KYRON `7485b60` |
| 2 | Desktop Foundation | Design system, themes, icons, animations | — | KYRON UIK-02a/02b |
| 3 | Intelligence Infrastructure | **Project Owner decision Q-A4-1 (Option A, 2026-12-05):** (1) the Brain and its knowledge data; (2) the EREN facade as the single entry point; (3) routing through the executor registry; (4) per-engine capability data and validation; (5) a small synchronous, error-isolated observer interface on the facade for status and mission updates to desktop listeners. Callbacks run on EREN worker threads and reach widgets only through a Qt signal bridge in `desktop` (ADR-011 D15, AA-01). **Open item (AA-17):** placement of the observer interface (`shared/contracts` or the facade only) and the status-update message type — Architecture Authority as reviewer; settled before the specification of the facade/observer package is approved (before Phase 3) | Event System and Capability Platform (the untracked M2 milestone content; EV-001 and CP-001 drafts) are **not implemented in V1** unless a later decision demonstrates a need; the drafts remain unapproved reference | ErenAI `Engines/Brain/*`, `Knowledge/`, Blender capability loader/validator; KYRON executor registry and listener pattern; ADR-011 D5, D7 |
| 4 | Mission Platform | One Mission Manager (ADR-011 D10): create, queue, run sequentially, pause/cancel between actions, safe shutdown, failure recording, small history. Missions versus direct requests as defined in ADR-011 D10 (AA-04): actions on host applications (Blender, OBS, Godot, Premiere, including launches) are missions; conversation, memory, file search, web commands, screen analysis and status are direct requests that may proceed while a mission is active. **Power commands as missions — proposed Owner decision (AA-04), not decided:** ADR-011 D10 proposes **[P]** that power commands, after the user's confirmation (area 16), are handled as missions; this classification takes effect only if the Project Owner approves it | Retry, scheduling, parallel missions, resume after restart | KYRON mission service; ErenAI planning model (B-2) |
| 5 | Memory | User memory (remember / recall / forget) and session context (ADR-011 D14) | Project memory, knowledge base, visual memory, automatic capture, cross-session conversation history, semantic search | ErenAI `Services/memory.py`; KYRON stub |
| 6 | Conversation | Text chat with EREN, follow-up questions. **Project Owner decision Q-A4-5 (Option A, 2026-12-05), a recorded scope addition:** screen analysis **only on the user's explicit request** — capture the primary screen to a temporary file in the per-user data folder, analyse it with the configured local vision model, **delete the file after the answer and on every failure path; delete any capture left by a crash at the next start, before EREN accepts requests** (AA-14; memory-only capture, with no file at all, if the package specification shows it works reliably); never stored as memory; no background or periodic capture; no cloud call | Cross-session history (with memory); visual memory; the unused ErenAI explain/fix/hybrid screen functions and the VS Code area crop (not carried forward) | ErenAI `Managers/conversation_*`, `eren.py` screen triggers, `Engines/screen_capture.py`, `ai_engine.py` `analyze_screen`; KYRON `workspace/chat` |
| 7 | AI Platform | **Project Owner decision Q-A4-2 (Option A, 2026-12-05):** provider abstraction (ADR-003) with the **local Ollama provider only**, extended with per-task model selection from configuration (chat, code, vision) and image input for the local vision model (condition resolved by Q-A4-5: vision kept, used only for on-request screen analysis, area 6); EREN prompts as skills | Cloud providers (NVIDIA, OpenAI, Gemini, others): **deferred** — not implemented in V1, not removed from ADR-003; adding one later needs a separate Project Owner decision on API keys, cost and privacy | KYRON `ollama_provider.py`; ErenAI `ai_engine.py` (models `qwen2.5-coder:7b`, `qwen2.5vl:7b`, `llama3.2:3b`) |
| 8 | Execution Engine | Sequential executor registry routing actions to `eren/engines`. **Project Owner decision Q-A4-5 (Option A, 2026-12-05), a recorded scope addition:** web commands — open a site from a configured list; search Google or YouTube with the search text URL-encoded; standard library only (`eren/engines/web.py`); one implementation replaces both ErenAI web engines | Parallel or priority execution | KYRON `services/execution/*`; ErenAI `Engines/web_engine_next.py`, `web_engine.py` |
| 9 | Blender Integration | One command format, one Blender-side bridge; create / move / rotate / scale / material basics | Which path (B-1); further operations | KYRON queue command; ErenAI BlenderBridge |
| 10 | Godot Integration | **Project Owner decision Q-A4-3 (Option A, 2026-12-05):** open and run a configured Godot project; Godot executable and project paths from configuration | **Deferred to V2:** scene/node automation, the editor plugin, project creation and advanced bridge capabilities | ErenAI `Engines/development_engine.py` (`open_game_project`, `run_game_project`); GodotBridge and plugin as V2 reference |
| 11 | OBS Integration | Connect, start/stop recording, scene switch, recording-session naming; password from configuration | Further OBS features | ErenAI OBS engine/bridge, RecordingSession |
| 12 | Premiere Integration | **Project Owner decision Q-A4-3 (Option A, 2026-12-05):** launch Premiere and open a configured project folder; executable and folder paths from configuration. **Premiere is the V1 video-editing target** | **Deferred to V2:** timeline, sequence, export and internal editor automation. The DaVinci Resolve experiment is **not carried forward** (functionality register) | ErenAI `Engines/VideoEditingBridge/Utils/premiere_launcher.py`, `Executors/create_project_executor.py`, `open_project_executor.py` (the bridge targets Premiere; Resolve code is an unwired experiment — corrected 2026-12-05) |
| 13 | Desktop Experience | Shell, sidebar, workspaces (home, chat, mission view; others as placeholders), notifications, file-search UI | Content for create/develop/learn/record/system workspaces | KYRON `ui/`, `workspace/` |
| 14 | Voice | Wake word, speech-to-text, text-to-speech, volume, behind KYRON's speech-provider interface. **Speech services pending decision B-11 (Q-A4-8):** the online services used by ErenAI today — Microsoft Edge online text-to-speech (`edge_tts`) and Google speech recognition (`recognize_google`) — are **not approved**; nothing is removed; B-11 is decided before Phase 6 | Additional voices/languages | ErenAI `Engines/voice.py`; KYRON voice service |
| 15 | Learning | **Moved to the V2 Backlog — Project Owner decision Q-A4-4 (Option A, 2026-12-05), an explicit V1 scope change.** Nothing implemented in V1. The **Learn workspace** stays a placeholder screen under area 13 (Desktop Experience). V1 memory (area 5) is explicit remember / recall / forget and bounded session context only, and **must not be described as an adaptive learning system** | V2: adaptive learning engine, recommendations, personalized profiles, workflow optimization (and productivity insights, as listed in the untracked V2 Backlog) | No implementation in either repository **[V]**; untracked V2 Backlog and Product Backlog (AI-008 → V2) already place it in V2 |
| 16 | System Services | Configuration, logging, tray, launch at login, power commands with confirmation, read-only file search and indexing | File move/copy/download processing/cloud backup (B-6) | KYRON config, file intelligence; ErenAI tray, startup, system engine |

**Existing source capabilities not covered above (functionality register, Engineering Rule 12) — Project Owner decision Q-A4-5 (Option A, 2026-12-05):** screen analysis **included** (area 6, on request only); web commands **included** (area 8); OCR (ErenAI `ocr_engine.py`, Tesseract prerequisite) **deferred to V2**; console hide/show (`Managers/console_manager.py`) **excluded — not carried forward**, superseded by the PyQt6 window and tray (area 16); developer consoles (`Developer/`, untracked) **excluded from the product**, kept as V2 reference material with the deferred Godot and Blender bridge work (V1 manual checks belong in each package's test plan).

**Excluded (V2 Backlog):** from 1.3.0, unchanged — Plugin Marketplace, Cloud Synchronization, Mobile Applications, Team Collaboration, Assistant Marketplace, Enterprise Features, Web Dashboard. **Added by Q-A4-4:** Adaptive learning system (learning engine, recommendations, personalized profiles, workflow optimization), moved from V1 area 15. **Added by Q-A4-5:** OCR (Tesseract-based screen text extraction), deferred; revisit if the vision model proves inadequate for reading text.

**Clarifications to the excluded list — Project Owner decision Q-A4-8 (Option A, 2026-12-05):**

- **Plugin system — excluded (V2 Backlog):** any mechanism that loads extensions not shipped with KYRON — plugin SDK, third-party or community plugins, plugin panels, plugin-based executors, plugin management. **Not covered:** host-application add-ons that are part of an approved integration (the Blender add-on) and EREN skills shipped with the application.
- **Cloud services — excluded unless separately approved by name:** KYRON and EREN send no data to, and depend on no, online service. Each exception needs its own Project Owner decision recording the service, the data sent and the reason. **Not covered:** opening a website in the user's own browser (web commands) and services on the same computer (Ollama; OBS WebSocket at `localhost`). Already decided under this rule: cloud AI providers deferred (Q-A4-2); cloud backup not in V1 (B-6). **No exception is approved:** Microsoft Edge online text-to-speech and Google speech recognition remain **unapproved pending B-11**.
- **Multi-user and remote access — excluded (V2 Backlog):** one Windows user on one computer; data in that user's per-user folder; KYRON opens no network port for incoming connections; no remote control, remote execution or remote project access; connections go only to local services.
- **Voice speech services — decision B-11, before Phase 6:** online services as used today (with their privacy effect: audio heard while waiting for the wake word is sent for recognition), an offline alternative, or a configuration choice. Until decided, V1 Voice stays an included area and EREN's speech code is built behind the speech-provider interface so either answer fits.

---

## 4. Proposed text for the changed sections

### 4.1 Document Information

| Field | Value |
|---|---|
| Document | V1 Engineering Freeze |
| Version | 1.4.0 |
| Status | PROPOSED — NOT IN EFFECT (on approval: "Approved for the KYRON_UNIFIED reconstruction") |
| Repository | `KYRON_UNIFIED` (`C:\Users\Admin\Documents\KYRON_UNIFIED`) |
| Freeze Type | Architecture & Scope Freeze |
| Owner | Project Owner |
| Architecture Authority | ChatGPT |
| Final Approval | Project Owner (Constitution) |
| Primary Implementation | Claude (Claude Code), subject to designation A-6 |
| Final Independent Auditor | Codex — one final audit after reconstruction is complete (Project Owner decision, 2026-12-05) |

### 4.2 Engineering Freeze Declaration

| Area | Status |
|---|---|
| Architecture | Frozen — ADR-011 (layers D3/D4) plus the approved ADRs as adopted under A-5: ADR-001 to ADR-006 and ADR-009 with its Addenda A and B (Constitution §8). **X-1:** the source baseline contains **no ADR-007 and no ADR-008** — neither on `main` `f875bed` nor in the original checkout's `docs/Architecture_Bible/ADR/` **[V]**. Revision 3's range "ADR-001–009" was inaccurate; no adoption status is stated or implied for the numbers 007 and 008 |
| Repository Structure | Frozen — ADR-011 D3 |
| Package System | Frozen — **Project Owner decision Q-A4-7 (Option A, 2026-12-05):** a phase contains one or more packages; the package stays the unit of one implementation cycle (one specification, one provenance plan, one set of reviews, and its own two Project Owner authorizations, G1 and G2, §4.5–§4.6); a phase is complete when all its packages are. **A phase organizes packages; authorizing, starting or completing a phase never authorizes any package (AA-18).** **Package IDs:** `<PREFIX>-<NNN>`, one prefix per V1 area — existing prefixes kept (KG, RT, UI, MS, MM, CV, AI, EX, BL, GD, OBS, PR, VO, FI, SY), `ER` (EREN core: facade, Brain, routing) and `VI` (vision) added; EV, CP, LR, RL not used in V1. **Area 2 (Desktop Foundation) — AA-09, proposed for the Project Owner's confirmation:** the existing prefix `UIK` is designated; new area-2 packages are numbered `UIK-<NNN>` (the first is UIK-001), while UIK-02a and UIK-02b keep their historical IDs. **FI and SY boundary (AA-09):** FI covers file intelligence — indexing, search, "find a file" requests and the file-search UI (ADR-011 D12), although listed under area 16; SY covers the other area-16 services — configuration, the logging set-up, tray, launch at login and power commands (the desktop's power-command user interface, confirmation and lifecycle integration, and the execution of the system command by `eren/engines/system.py`; ADR-011 D3/D11). UI covers area 13 (Desktop Experience). **Carried over unchanged:** RT-001 (relocated under Blueprint §4A.2, ID and records kept), UIK-02a and UIK-02b (historical records, not renumbered). IDs of unapproved drafts (EV-001, CP-001, MS-001, MM-001, K001-01, PKG-001) are **never reused** for new content; new packages take the next number not used by any document (e.g. MM-002). The `KYRON_UNIFIED` Package Index is a new document under `docs/governance/` (Phase 0, with the Project Owner's commit approval) listing carried-over IDs, retired draft IDs and the phase traceability table; the stale reconciled index is not carried over |
| Dependency Rules | Frozen — `desktop → eren → integrations → shared`; Python 3.12.10, PyQt6, pytest; no new dependency without a recorded need |
| Milestones | **Replaced by the reconstruction phases 0–9 (Blueprint §7, aligned with Q-A4-1 to Q-A4-5) — Project Owner decision Q-A4-7 (Option A, 2026-12-05)**, an explicit change to the 1.3.0 Engineering Freeze Declaration. The untracked milestone draft (`03_MILESTONES.md`, M0–M11) is not adopted; it stays reference material in snapshot S-KYR-1. Traceability: the Package Index maps each phase to its V1 areas (§3) and the former milestone |
| Coding Standards | Not finalized — must be finalized before Phase 2 (B-9); Phase 0 and Phase 1 follow the skeleton conventions (A-7) and RT-001's existing rules |
| Engineering Workflow | Frozen — §4.6 |
| Review Process | Frozen — Review Checklist v1.1.0 (adopted from snapshot S-KYR-1 under A-5; effective only once A-5 is approved, §1 approval order) |
| Definition of Done | Frozen — 1.1.0, as adopted under A-5 (§1 approval order) |

### 4.3 Repository Freeze

The `KYRON_UNIFIED` top-level folders, package layout and layer responsibilities defined by ADR-011 D3/D4, the naming conventions (A-7) and package IDs may not change without an approved ADR.

### 4.4 Architecture Freeze

Mandatory: dependency injection; the ADR-011 layer boundaries, enforced by the architecture validator; package-based development; one package per implementation cycle; review before merge; test before merge; reconstruction with a provenance record for every module.

### 4.5 Package authorization gates and readiness (AA-10, AA-18)

Every reconstruction package passes **two separate** Project Owner authorizations. Authorization is **per package**: no phase authorization, phase start or phase completion authorizes any package. Phase 0, which records this amendment, is authorized by the Project Owner step by step under the Blueprint (§7.1); it contains no application package, and its authorization authorizes no package.

| Step | Who | What it permits | What it does not permit |
|---|---|---|---|
| **G1 — specification authorization** | Project Owner, explicitly, naming the package ID | Claude reads the approved sources (read-only) and prepares the package specification, provenance plan and test plan | Implementation code, test code, any repository change other than the specification documents, commits, merges, pushes |
| Specification review | Architecture Authority (ChatGPT) | Review of the specification (architecture and documentation) | — |
| Specification approval | Project Owner, explicitly, recording the approved specification version and its SHA-256 | Fixes the package's scope | Implementation |
| **G2 — implementation authorization** | Project Owner, explicitly and separately, naming the package ID and the approved specification version, after the Architecture Authority's gate verification (Constitution §4) | Claude implements and tests that package, within the approved specification only | Work outside the approved specification; commits, merges, pushes, remote creation, releases (each needs its own approval, §4.7) |

A deviation from the approved specification found during implementation stops the work. A revised specification is reviewed and approved again, and a new G2 is required before work continues.

**Readiness for G1:**

- [ ] Package ID assigned under §4.2 and listed in the Package Index.
- [ ] Source snapshots verified — manifests verified before the package starts; any mismatch stops the work (Blueprint §0.3).
- [ ] Decisions the specification depends on identified (for example Blueprint §8 B-decisions).

**Readiness for G2:**

- [ ] Architecture decisions documented — ADR-011 and the adopted ADR set. For a package that defines the executor contract or registry, the ADR-005 review was completed before its specification was approved (ADR-011 Q-4). For a package that implements request routing, the ADR-002 addendum is approved and recorded (ADR-011 Q-2).
- [ ] Package specification reviewed by the Architecture Authority and approved by the Project Owner (version and SHA-256 recorded; Constitution §4).
- [ ] Repository validated — the `KYRON_UNIFIED` architecture validator passes on the package's recorded baseline commit; output recorded in the package record.
- [ ] Source snapshots verified again.
- [ ] Definition of Ready met.
- [ ] Coding standards — finalized standard from Phase 2 onward; before that, the skeleton conventions (A-7) and, for RT-001's relocation, RT-001's approved KPS non-functional requirements.
- [ ] Prerequisite decisions decided (for example B-11 before voice packages).

The 1.3.0 interim coding-standard rule (ED-011, RT-001 only) is replaced by the line above for `KYRON_UNIFIED`.

### 4.6 Development workflow — Reconstruction Mode

1. **G1:** the Project Owner authorizes specification preparation for one package (§4.5).
2. Claude reads the approved sources (read-only) and writes the package specification, provenance plan and test plan.
3. The Architecture Authority reviews the specification; the Project Owner approves it (version and SHA-256 recorded).
4. **G2:** after the Architecture Authority's gate verification, the Project Owner separately authorizes implementation of that package.
5. Claude implements in `KYRON_UNIFIED` only, within the approved specification, with tests (characterization tests first for untested sources).
6. Full suite, validator, boundary check, secret scan and provenance check are run; results are reported only from executed runs.
7. **Review package (AA-15):** the full diff; the exact test commands; the executed test logs; the validator outputs; and the boundary-check, secret-scan and provenance-check outputs. The Architecture Authority (ChatGPT) performs the per-package Architecture, Documentation, **Code and Testing** reviews (Q-A4-9) on this evidence. The Project Owner may run the suite and the validator independently before approving a merge.
8. The Project Owner explicitly approves each commit, merge, push, remote creation and release (§4.7).
9. Documentation, the functionality register (§4.8 rule 12) and the audit log are updated.
10. After the whole reconstruction is complete, Codex performs the final independent audit (§4.7A). Codex is not a step in any phase or package.

### 4.7 Responsibilities and interim merge policy

- **Project Owner:** vision, priorities, final approvals, the package authorizations G1 and G2 and specification approvals (§4.5), Phase 0 authorization, and every commit, merge, push, remote creation and release.
- **Architecture Authority (ChatGPT):** architecture, ADRs, package specification review, and the per-package Definition of Done §9 reviews during reconstruction — Architecture, Documentation, **Code and Testing** (Q-A4-9) — and quality validation.
- **Claude (implementation, per A-6):** may inspect approved sources, prepare a package specification only after G1, implement only after G2 and within the approved specification, **write and run the tests** and validations, and prepare changes and review packages; may **not** commit, merge, push, create remotes or release without explicit Project Owner approval, and may not perform any operation listed under "Destructive and history-rewriting operations" below without that approval.
- **Codex (final independent auditor):** performs one final audit after the reconstruction is complete. Codex has **no authority over the unification process**, is **not** a phase-by-phase approval gate, and does **not** authorize commits, merges or pushes. Its findings are reviewed by the Project Owner and the Architecture Authority.

**Merge policy (AA-12)** (throughout the reconstruction and after the final audit): every commit, merge, push, remote creation and release requires the Project Owner's explicit authorization for that action; passing tests, Architecture Authority reviews or Codex's audit never authorize any of them by themselves.

**Destructive and history-rewriting operations (AA-13).** Without the Project Owner's explicit approval of the specific action, Claude does not perform: `git reset` in any mode; `git rebase`; any force operation (force push, forced checkout, forced branch move or overwrite); deletion of branches, tags or worktrees; `git clean`; `git stash drop` or `git stash clear`; `git checkout` or `git restore` that discards uncommitted changes; amending or rewriting an existing commit; or any deletion, overwrite or move of files outside the files the authorized package changes, and any deletion of content that cannot be recovered from Git. Before such an approved operation, Claude states exactly what it changes or removes.

**Review evidence and residual risk (AA-15).** ChatGPT has no repository access in this workflow; its Code and Testing reviews rest on the evidence package of §4.6 step 7, which the implementing agent prepares. The Project Owner may independently run the suite and the validator before approving any merge. The first whole-repository review by a party other than the implementing agent and ChatGPT is Codex's final audit (§4.7A), so defects that span packages may be found late. This residual risk follows from the Project Owner's decisions Q-A4-6 and Q-A4-9 and is recorded here; it is reduced, not removed, by the evidence requirement, the Project Owner's independent runs and the manual checks per phase.

**Replacement of the 1.3.0 Codex requirements:** see §4.7A.

### 4.7A Replacement of the 1.3.0 Codex sign-off requirement (Project Owner decision, 2026-12-05)

**Decision recorded (Project Owner):** Codex is the final independent auditor for `KYRON_UNIFIED`; Codex has no authority over the unification process; Codex is not a phase-by-phase approval gate; Claude is the primary implementing agent; ChatGPT is the Architecture Authority; the Project Owner retains final approval authority; Codex performs the final audit after reconstruction is complete; its findings are reviewed by the Project Owner and ChatGPT; Codex does not authorize commits, merges or pushes.

**What it replaces.** Each 1.3.0 requirement is listed, so nothing is removed silently:

| 1.3.0 requirement **[V]** (`f875bed`, `docs/Engineering/11_V1_FREEZE.md`) | Treatment in 1.4.0 for `KYRON_UNIFIED` **[P]** |
|---|---|
| Status: "Pending Implementation Engineer Sign-off (Codex, V1-wide)" (line 12) | Replaced: 1.4.0 is approved by the Project Owner after Architecture Authority review; no Codex sign-off is required for this document |
| "Primary Implementation: Codex" (line 18) | Replaced: Claude (A-6) |
| Workflow step "Codex Implementation" (line 129) and "Codex Implementation Mode … Implement with Codex" (lines 231–237) | Replaced by Reconstruction Mode (§4.6) |
| Responsibilities "Codex: package implementation, test implementation, documentation updates, implementation reports" (line 171) | Replaced: those responsibilities belong to Claude; Codex's responsibility is the final independent audit |
| Approval table: "Implementation Engineer — Codex — Pending" (line 258) | Replaced by the §4.9 table (Codex: final auditor, not an approver of this document) |
| "Codex — V1-wide sign-off of this document: Pending. This document is not approved as a whole until Codex signs off." (line 263) | Replaced: approval by the Project Owner after Architecture Authority review |
| "RT-001 may be merged only after Codex's V1-wide sign-off, the Definition of Done §9 reviews (… Code and Testing by Codex) …" (line 267) | Replaced: merges need the Project Owner's explicit approval; Codex audits the relocated RT-001 as part of the final audit. Per-package **Code and Testing** reviews are performed by ChatGPT (Project Owner decision Q-A4-9) on the evidence package of §4.6 step 7 (AA-15); Codex performs only the final audit |
| ED-012 (RT-001-only alternate Implementation Engineer; Codex return procedure, line 268) | Superseded for `KYRON_UNIFIED` by the A-6 designation; ED-012 remains the record of the original repository |

**What it does not change.** The 1.3.0 text in the original repository is not edited (the original stays untouched); the requirement remains on record there. The replacement applies only to `KYRON_UNIFIED`, takes effect only when 1.4.0 is approved and recorded, and is stated in the 1.4.0 change log.

**Final audit, as a process:**

1. Starts after the Project Owner declares the reconstruction complete.
2. Scope: the whole `KYRON_UNIFIED` repository — code, tests, provenance records, governance records and the development audit log.
3. Findings go to the Project Owner and the Architecture Authority for review.
4. Any corrective work is authorized by the Project Owner like any other work; Codex's findings do not authorize changes, commits, merges or pushes.

### 4.8 Engineering Rules

Rules 1–10 of 1.3.0 are kept unchanged. Added:

11. Every reconstructed module has a provenance record (repository, commit, source path, SHA-256, destination, action, explanation, tests).
12. No existing functionality is removed silently: the functionality register lists, **at capability level** — source repository, path and behaviour; disposition (included, deferred to V2, or not carried forward); and the deciding reference — every source behaviour not carried over into V1, not only the V1 areas of §3. The register is updated in the same package, or for a scope decision in the same decision record, that defers or excludes the capability, and the update is checked in the Documentation review (AA-16). Each entry needs Project Owner approval.
13. Architectural support (folders, interfaces, layer rules) does not authorize implementation; implementation needs the package-level G2 authorization (§4.5). A phase authorization never authorizes implementation (AA-18).

Rule 7 ("No scope changes after freeze approval") continues to apply: §3 changes no included area except area 15 (Learning), moved to V2 by the Project Owner's explicit decision Q-A4-4, to be recorded in ADR-011 and this amendment; the two capability additions of Q-A4-5 (screen analysis in area 6, web commands in area 8) are likewise explicit, recorded scope changes; any further deferral of an area out of V1 is a scope change requiring an ADR and Project Owner approval. Each scope change, and each source capability it defers or does not carry forward, is entered in the functionality register under rule 12 (AA-16); the capabilities already decided under Q-A4-3, Q-A4-4, Q-A4-5 and Q-A4-8 (§3, including the functionality-register note) are entered when the register is first recorded.

### 4.9 Approval (proposed table)

| Role | Name | Status |
|---|---|---|
| Project Owner | Project Owner | Pending |
| Architecture Authority | ChatGPT | Pending review |
| Implementation | Claude (Claude Code) | Pending designation (A-6) |
| Final Independent Auditor | Codex | Final audit after reconstruction; not an approver of this document (§4.7A) |

### 4.10 Change log entry (proposed)

| Version | Date | Description |
|---|---|---|
| 1.4.0 | [date of approval] | KYRON_UNIFIED reconstruction (ADR-011): repository structure and layers per ADR-011; V1 capability profile per area with explicit implementation boundaries; Reconstruction Mode; Claude as implementing agent (A-6); Codex as final independent auditor after reconstruction, replacing the 1.3.0 Codex V1-wide sign-off requirement for `KYRON_UNIFIED` (Project Owner decision; §4.7A); merge policy (every commit, merge and push approved by the Project Owner); rules 11–13; readiness checklist adapted. Included areas unchanged except Learning, moved to the V2 Backlog by explicit Project Owner decision Q-A4-4 (scope change, also recorded in ADR-011); on-request screen analysis (area 6) and web commands (area 8) added by explicit Project Owner decision Q-A4-5 (scope additions); OCR deferred; console control and developer consoles not carried forward; excluded list extended accordingly. Milestones replaced by the reconstruction phases and package-ID rule set by explicit Project Owner decision Q-A4-7. Excluded list clarified (plugin system, cloud services unless approved by name, multi-user/remote access) by Project Owner decision Q-A4-8; voice speech services left to decision B-11. Revision 3 (Architecture Authority review corrections AA-01 and AA-09 to AA-18): package-level gates G1 and G2; approval order of A-3, A-5, A-6 and A-4; commit, merge, push, remote and release wording aligned; destructive-operation rule; review evidence and residual audit risk; capability-level functionality register; observer open item assigned; area-2 prefix designation (for the Project Owner's confirmation); screen-capture cleanup on failure paths. Revision 4 (second review): power-command mission classification marked as a proposed Owner decision; ADR reference corrected (no ADR-007 or ADR-008 in the baseline); Blueprint alignment required before Phase 0 authorization. Revision 5: aligned with ADR-011 Revision 2.4 (power-command responsibility split). Architecture Authority review: [result]. Approved by the Project Owner ([date]). |

---

## 5. Conflicts identified

| ID | Conflict | Why it matters |
|---|---|---|
| C-1 | **Rule 7 vs deferrals.** Deferring Godot, Premiere or Learning out of V1 would be a scope change | Godot and Premiere: **resolved by the Project Owner's decision Q-A4-3** — both stay in V1 with minimal launch boundaries; only their advanced automation is deferred to V2 (recorded, not silent). Learning: **resolved by the Project Owner's decision Q-A4-4** — moved to V2 as an explicit, recorded scope change |
| C-2 | **Codex sign-off gate.** 1.3.0 requires Codex's V1-wide sign-off before merges | **Resolved by the Project Owner's decision** (2026-12-05): replaced for `KYRON_UNIFIED` by §4.7A; the requirement stays on record in the original repository |
| C-3 | **"Intelligence Infrastructure" vs ADR-011 D7** (the untracked M2 milestone defines the area as Event System + Capability Platform) | **Resolved by the Project Owner's decision Q-A4-1 (Option A)**: the area stays in V1 and is defined by the five elements in §3 row 3; it is a definition of an included area, not a removal |
| C-4 | **ADR-003 provider list vs local-only V1** | **Resolved by the Project Owner's decision Q-A4-2 (Option A)**: ADR-003's abstraction is implemented with one local adapter; cloud adapters deferred, ADR-003 unchanged |
| C-5 | **Milestones and Package Index.** 1.3.0 freezes milestones; two package-numbering schemes exist **[V]** | **Resolved by the Project Owner's decision Q-A4-7 (Option A)**: phases replace milestones (§4.2); area-prefix IDs; RT-001, UIK-02a, UIK-02b kept; documented draft IDs never reused |
| C-6 | **ADR-011, A-5 and A-6 not yet approved.** This amendment depends on them | Approval order in §1 (AA-11): A-3, then A-5 and A-6, then A-4 — or together under the conditions stated there |
| C-7 | **1.3.0 is itself not fully approved** (Codex sign-off pending) **[V]** | 1.4.0 is approved by the Project Owner after Architecture Authority review; the pending Codex sign-off of 1.3.0 is closed out for `KYRON_UNIFIED` by §4.7A |
| C-8 | **Cloud-services exclusion vs V1 voice.** ErenAI's voice uses Microsoft Edge online TTS and Google speech recognition **[V]** | **Handled by the Project Owner's decision Q-A4-8 (Option A)**: neither service is approved; decision B-11 (before Phase 6) settles online, offline or configurable speech; Voice stays an included area |
| C-9 | **ADR-002 amendment pending** (ADR-011 Q-2, AA-07): not adopting the UCP in V1 amends approved ADR-002 | Not a precondition for approving A-4; the ADR-002 addendum must be approved and recorded before G2 of the first package that implements request routing (§4.5) |

## 6. Owner decisions required

| ID | Decision |
|---|---|
| Q-A4-1 | **Decided by the Project Owner (2026-12-05): Option A (minimal).** V1 Intelligence Infrastructure = Brain + knowledge data, EREN facade, executor-registry routing, per-engine capability checks, and a small observer interface on the facade; no event bus or capability registry in V1; EV-001/CP-001 remain unapproved reference drafts. Takes effect when 1.4.0 is approved and recorded. **Open item (AA-17):** whether the observer interface lives in `shared/contracts` or on the facade only, and the status-update message type — reviewer: the Architecture Authority; deadline: settled before the specification of the facade/observer package is approved (before Phase 3). Callbacks run on EREN worker threads and reach the desktop only through a Qt signal bridge (ADR-011 D15, AA-01) |
| Q-A4-2 | **Decided by the Project Owner (2026-12-05): Option A (local Ollama only).** Per-task model selection; image input — condition resolved by Q-A4-5 (vision kept, on-request screen analysis only); cloud providers deferred, each needing a separate decision. Run-time prerequisite: Ollama and the configured models installed locally (documented, not bundled). Takes effect when 1.4.0 is approved and recorded |
| Q-A4-3 | **Decided by the Project Owner (2026-12-05): Option A (minimal launch support).** Godot: open and run a configured project. Premiere: launch it and open a configured project folder. Paths from configuration. Premiere is the V1 video-editing target; the Resolve experiment is not carried forward. Scene/node automation, the editor plugin, advanced bridge capabilities, and timeline/sequence/export/internal Premiere automation are deferred to V2. Both areas stay in V1; architectural support does not authorize advanced implementation. Takes effect when 1.4.0 is approved and recorded |
| Q-A4-4 | **Decided by the Project Owner (2026-12-05): Option A.** (1) Adaptive learning, recommendations, personalized profiles and workflow optimization move to the V2 Backlog; (2) explicit V1 scope change, recorded in ADR-011 and V1 Freeze 1.4.0; (3) the Learn workspace remains a placeholder in V1; (4) V1 memory remains explicit user-requested remember/recall/forget plus bounded session context; (5) V1 memory must not be described as an adaptive learning system. Takes effect when 1.4.0 (and ADR-011) are approved and recorded |
| Q-A4-5 | **Decided by the Project Owner (2026-12-05): Option A (minimal).** (1) Screen analysis included in V1 (area 6): only on explicit request; temporary capture in the per-user data folder, deleted after the answer; local vision model from configuration; never stored as memory; unused explain/fix functions and the VS Code crop not carried forward. (2) OCR deferred to V2. (3) Web commands included (area 8): configured sites, Google/YouTube search with URL-encoding, standard library, one implementation. (4) Console hide/show excluded (superseded by PyQt6 window and tray). (5) Developer consoles excluded from the product; V2 reference with the bridge work. (6) Resolves the Q-A4-2 image-input condition. Placement of the screen grab (`eren/vision/` or an `integrations` adapter) settled under A-7. Takes effect when 1.4.0 is approved and recorded. **Revision 3 (AA-14), for the Project Owner's confirmation:** the capture is also deleted on every failure path, a capture left by a crash is deleted at the next start, and memory-only capture is used if the package specification shows it works reliably — this strengthens the decided privacy rule and changes nothing else |
| Q-A4-6 | **Decided by the Project Owner (2026-12-05):** Codex is the final independent auditor after reconstruction, with no authority over the process, no phase gate and no commit/merge/push authority; this replaces the 1.3.0 Codex V1-wide sign-off for `KYRON_UNIFIED` (§4.7A). Takes effect when 1.4.0 is approved and recorded, after Architecture Authority review |
| Q-A4-9 | **Decided by the Project Owner (2026-12-05):** during reconstruction, ChatGPT performs the per-package Code and Testing reviews (together with the Architecture and Documentation reviews); Claude implements and runs the tests; the Project Owner approves merges; Codex performs only the final independent audit. Takes effect when 1.4.0 is approved and recorded |
| Q-A4-7 | **Decided by the Project Owner (2026-12-05): Option A.** (1) Phases 0–9 replace milestones; milestone draft not adopted; (2) traceability table phase → V1 area → former milestone in the Package Index; (3) a phase holds one or more packages, the package stays the unit of one implementation cycle; (4) IDs `<PREFIX>-<NNN>`, existing prefixes kept, `ER` and `VI` added, EV/CP/LR/RL unused in V1; (5) RT-001, UIK-02a, UIK-02b keep their IDs; (6) IDs of unapproved drafts never reused, next free number for new packages; (7) new Package Index under `docs/governance/` in Phase 0; (8) later ID or prefix changes need an approved ADR. Blueprint §7.2 aligned in the same step. Takes effect when 1.4.0 is approved and recorded. **Revision 3 (AA-09), for the Project Owner's confirmation:** `UIK` designated as the area-2 (Desktop Foundation) prefix, new packages `UIK-<NNN>`; FI/SY boundary stated (§4.2) |
| Q-A4-8 | **Decided by the Project Owner (2026-12-05): Option A.** (1) Plugin system excluded (defined; Blender add-on and shipped EREN skills not covered); (2) cloud services excluded unless separately approved by name (own browser and same-computer services not covered); (3) multi-user and remote access excluded (one user, one computer, no incoming port, no remote control or execution); (4) Microsoft Edge online TTS and Google speech recognition **not approved**, pending decision B-11 before Phase 6; nothing removed from V1 Voice. The Project Owner has made this decision; it is recorded in this amendment, which is still proposed. Its formal effect is conditional: it takes effect only when V1 Freeze 1.4.0 is approved and recorded, which has not yet happened. Nothing implemented |
| — | Approval of A-4 itself, after A-3 (ADR-011), A-5 and A-6, or together with them under §1 (AA-11) |

This proposal changes nothing on approval of other decisions, creates nothing, and authorizes no implementation.
