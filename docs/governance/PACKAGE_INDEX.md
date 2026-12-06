# KYRON_UNIFIED — Package Index

> **DRAFT — NOT EFFECTIVE.** Prepared 2026-12-06 in Phase 0 step 0.4b for Architecture Authority review and Project Owner approval. It records the package rules already decided (A-4 Revision 6 §4.2, Q-A4-7, AA-09) and assigns **no new package ID**.

| Field | Value |
|---|---|
| Document | Package Index (`KYRON_UNIFIED`) |
| Version | [assigned on approval] |
| Basis | V1 Freeze 1.4.0 = 1.3.0 as amended by `docs/governance/amendments/A-4_V1_FREEZE_1.4.0_AMENDMENT_R6.md` (§3, §4.2); Blueprint Revision 2.2 §7 |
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
| **RT-001** | Carried over. Relocation by reuse (A-8), through G1 and G2 in Phase 1. Original records in `docs/packages/RT-001/` (historical) |
| **UIK-02a**, **UIK-02b** | Carried over as historical IDs; not renumbered. New area-2 packages start at UIK-001 (AA-09) |
| EV-001, CP-001, MS-001, MM-001, K001-01, PKG-001 | **Retired:** IDs of unapproved drafts, never reused for new content |

No other package exists yet. New IDs are assigned when each package receives G1.

## 4. Phase traceability (phase → V1 areas → former milestone)

Phases follow Blueprint Revision 2.2 §7 (Blender stays in Phase 7). Former milestones are taken from the untracked milestone draft M0–M11 (not adopted; in snapshot S-KYR-1) and matched **by area name**; the mapping is for traceability only.

| Phase | Content (Blueprint §7) | V1 areas | Former milestone(s) |
|---|---|---|---|
| 0 Foundation | Governance baseline, skeleton, tooling, validator, provenance | — | M0 Engineering Governance |
| 1 Platform core | RT-001 relocation; `shared/configuration` | 1, 16 (configuration) | M1 Foundation; M9 System Services |
| 2 Desktop shell | `desktop/ui`, workspaces, notifications, tray, mission UI shell | 2, 13, 16 (tray) | M1 Foundation (design system); M7 Desktop Experience; M9 |
| 3 EREN understanding | `eren/brain`, `eren/conversation`, facade | 3, 6 | M2 Intelligence Infrastructure; M4 Memory & Conversation |
| 4 AI, memory, chat | `eren/ai`, `eren/memory`; chat workspace | 5, 6, 7 | M4; M5 AI Platform |
| 5 Missions | `eren/planning`, `eren/execution`, mission manager | 4, 8 | M3 Mission Platform; M5 (execution) |
| 6 Voice & vision | `eren/voice`, `eren/vision`, image input | 14, 6, 7 | M8 Voice & Learning (voice only; Learning moved to V2) |
| 7 Blender | `integrations/blender`, `eren/engines/blender` | 9 | M6 Engine SDKs |
| 8 OBS & system | OBS, web, files, system, Godot and Premiere launch | 8, 10, 11, 12, 16 | M6 Engine SDKs; M7 (file intelligence); M9 System Services |
| 9 Hardening & audit handoff | Whole system | all | M10 Release Candidate; M11 KYRON Desktop V1 |
