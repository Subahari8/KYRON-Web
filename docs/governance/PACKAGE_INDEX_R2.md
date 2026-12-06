# KYRON_UNIFIED — Package Index

> **DRAFT REVISION 2 — NOT EFFECTIVE (GR-3).** Prepared 2026-12-06 under the Project Owner's RT-001 G1 decision (`docs/governance/records/OWNER_DECISION_RECORD_RT-001_G1_2026-12-06.md`, GR-1) for Architecture Authority review and Project Owner approval. The approved Package Index (`PACKAGE_INDEX.md`, SHA-256 `da0532e5c243cb943a3ae1b33dfdd8ee78660cbdbec18b01973deac349740399`, approved 2026-12-06 per the step 0.4 approval record; called Revision 1 here) is not edited. This revision is Revision 1 unchanged, except: this banner; the Version and Basis rows; the §3 RT-001 row and a note on the deferred startup package; the §4 Phase 1 and Phase 2 rows; and the new §5 Revision history. It assigns **no new package ID**: the deferred package's ID is assigned at its own G1 (§3).

| Field | Value |
|---|---|
| Document | Package Index (`KYRON_UNIFIED`) |
| Version | Revision 2 (DRAFT). Revision 1 = `PACKAGE_INDEX.md`, approved 2026-12-06 (step 0.4) |
| Basis | V1 Freeze 1.4.0 = 1.3.0 as amended by `docs/governance/amendments/A-4_V1_FREEZE_1.4.0_AMENDMENT_R6.md` (§3, §4.2); Blueprint Revision 2.2 §7, as corrected for RT-001 by the Owner decision record of 2026-12-06 (GR-1) and Blueprint Revision 2.3 |
| Replaces | Nothing in this repository. The original repository's `02_PACKAGE_INDEX.md` and milestone draft are not adopted (Q-A4-7) |

---

## 1. Package rules (A-4 R6 §4.2)

- **One package, one implementation cycle.** Each package has one specification, one provenance plan, one set of reviews, and two Project Owner authorizations: **G1** (specification) and **G2** (implementation) (A-4 §4.5).
- **A phase organizes packages; it never authorizes any package.**
- **ID format:** `<PREFIX>-<NNN>`, three digits. New packages take the next number not used by any document. **IDs of unapproved drafts are never reused** (§3).
- **Changes to IDs or prefixes** need an approved ADR (A-4 §4.3).

## 2. Prefixes

| Prefix | V1 area (A-4 §3) | Scope |
|---|---|---|
| KG | — | Governance and Phase 0 |
| RT | 1 Runtime | RT-001 lifecycle |
| UIK | 2 Desktop Foundation | Design system, themes, icons, animations (AA-09) |
| ER | 3 Intelligence Infrastructure | EREN core: facade, Brain, routing |
| MS | 4 Mission Platform | Mission Manager |
| MM | 5 Memory | User memory, session context |
| CV | 6 Conversation | Chat, follow-up questions |
| VI | 6 / 7 | Vision: on-request screen analysis |
| AI | 7 AI Platform | Provider abstraction, local Ollama |
| EX | 8 Execution Engine | Executor registry, web commands |
| BL | 9 Blender Integration | |
| GD | 10 Godot Integration | Launch support |
| OBS | 11 OBS Integration | |
| PR | 12 Premiere Integration | Launch support |
| UI | 13 Desktop Experience | Shell, workspaces, notifications |
| VO | 14 Voice | (B-11 before voice packages) |
| SY | 16 System Services | Configuration, logging set-up, tray, launch at login, power commands |
| FI | 16 System Services (file part) | File indexing, search, "find a file", file-search UI (ADR-011 D12) |

**Not used in V1:** EV, CP (V2 reference, Q-A4-1); LR (Learning moved to V2, Q-A4-4); RL (release is Phase 9 plus the Codex audit).

## 3. Package IDs carried over or retired

| ID | Status in `KYRON_UNIFIED` |
|---|---|
| **RT-001** | Carried over (name "Runtime Foundation" kept). Relocation by reuse (A-8), through G1 and G2 in Phase 1. **G1 approved 2026-12-06** (specification v1.7.0, SHA-256 `89afd7f0…`; GR-1, ED-017): 12 RT-001 source files and 179 tests, plus `ConfigManager` (5 tests). `startup_manager.py`, `main.py`, their 14 tests and FR-020/FR-021 are deferred to a separate Phase 2 package (below). Original records in `docs/packages/RT-001/` (historical) |
| **UIK-02a**, **UIK-02b** | Carried over as historical IDs; not renumbered. New area-2 packages start at UIK-001 (AA-09) |
| EV-001, CP-001, MS-001, MM-001, K001-01, PKG-001 | **Retired:** IDs of unapproved drafts, never reused for new content |

No other package exists yet. New IDs are assigned when each package receives G1.

**Planned, no ID assigned:** the relocation of RT-001's startup and entry point (`startup_manager.py`, `main.py`, 14 tests, FR-020/FR-021) in Phase 2, after a `desktop/ui` package provides `ThemeManager`, `WindowManager` and `MainWindow`. Working label **RT-004** (RT-002 and RT-003 already appear in an untracked source document and are not reused); the ID is assigned at its G1 (GR-1, D-2).

## 4. Phase traceability (phase → V1 areas → former milestone)

Phases follow Blueprint Revision 2.3 §7 (Blender stays in Phase 7). Former milestones are taken from the untracked milestone draft M0–M11 (not adopted; in snapshot S-KYR-1) and matched **by area name**; the mapping is for traceability only.

| Phase | Content (Blueprint §7) | V1 areas | Former milestone(s) |
|---|---|---|---|
| 0 Foundation | Governance baseline, skeleton, tooling, validator, provenance | — | M0 Engineering Governance |
| 1 Platform core | RT-001 relocation (without startup and entry point, GR-1); `shared/configuration` | 1, 16 (configuration) | M1 Foundation; M9 System Services |
| 2 Desktop shell | `desktop/ui`, workspaces, notifications, tray, mission UI shell; RT-001 startup and entry point (planned package, working label RT-004; GR-1) | 1 (startup, entry point), 2, 13, 16 (tray) | M1 Foundation (design system); M7 Desktop Experience; M9 |
| 3 EREN understanding | `eren/brain`, `eren/conversation`, facade | 3, 6 | M2 Intelligence Infrastructure; M4 Memory & Conversation |
| 4 AI, memory, chat | `eren/ai`, `eren/memory`; chat workspace | 5, 6, 7 | M4; M5 AI Platform |
| 5 Missions | `eren/planning`, `eren/execution`, mission manager | 4, 8 | M3 Mission Platform; M5 (execution) |
| 6 Voice & vision | `eren/voice`, `eren/vision`, image input | 14, 6, 7 | M8 Voice & Learning (voice only; Learning moved to V2) |
| 7 Blender | `integrations/blender`, `eren/engines/blender` | 9 | M6 Engine SDKs |
| 8 OBS & system | OBS, web, files, system, Godot and Premiere launch | 8, 10, 11, 12, 16 | M6 Engine SDKs; M7 (file intelligence); M9 System Services |
| 9 Hardening & audit handoff | Whole system | all | M10 Release Candidate; M11 KYRON Desktop V1 |

---

## 5. Revision history

| Revision | Date | Change |
|---|---|---|
| 2 | [on approval] | DRAFT (GR-3). RT-001 row: G1 approved, reduced scope; planned startup and entry-point package (no ID); Phase 1 and Phase 2 rows. Architecture Authority review: [pending]. Approved by the Project Owner: [pending] |
| 1 | 2026-12-06 | Approved by the Project Owner ("Approve all three", step 0.4 approval record) as `PACKAGE_INDEX.md` |
