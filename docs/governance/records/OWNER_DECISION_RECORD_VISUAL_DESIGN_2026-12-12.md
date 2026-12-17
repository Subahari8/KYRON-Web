# Project Owner Decision Record — Visual Design Direction for the Post-V1 Release (2026-12-12)

**Recorded by:** Claude, at the Project Owner's instruction. Claude records; it does not decide.

**Authorization to record (Owner's words, verbatim):**

> "I authorize steps i through iii: i. Create `docs/governance/records/OWNER_DECISION_RECORD_VISUAL_DESIGN_2026-12-12.md`. ii. Create `AA_DECISIONS_VISUAL_DESIGN_r2_2026-12-12.md` in the existing review folder. iii. Draft `docs/governance/08_ARCHITECTURE_DECISION_LOG_1.10.0.md`, based on the effective 1.9.0 log, with the proposed ED-023 entry."

## 1. Status of this decision

| Stage | Status |
|---|---|
| Owner decisions O-1 to O-8, F-1 to F-7, G-2 | **Made** (recorded here) |
| Architecture Authority disposition | **APPROVED FOR FORMAL GOVERNANCE PROCESS** (§4) |
| Formal governance recording | This record (uncommitted); Decision Log 1.10.0 with ED-023 **drafted, pending Authority review and Owner approval** |
| Formal architecture effectiveness | **NOT ESTABLISHED** (until Decision Log 1.10.0 is approved and recorded; Decision Log rule "Architecture changes are not valid until documented here") |
| Implementation authorization | **NOT GRANTED** |
| Release target | **Post-V1**; KYRON Desktop V1 scope unchanged |

## 2. Owner decisions O-1 to O-8 (verbatim)

Source: `Visual Design Owner Decision Record.md` in `Visual KYRON.zip` (ZIP SHA-256 `6186b14ee576f7f3d9f4b05c39d6cd9023103a59a682b24776eb5d4e45421b75`; member SHA-256 `0b0519a26ab1b8953d89877e0449f6ff9d38e15b822cc8a65fc23b9bfd47d653`), the authoritative statement of the Owner's intended decisions (F-1). Sections O-1 to O-8 are reproduced below exactly; **only the line endings differ** (the source uses CRLF, this record LF).

```text
## O-1 — Sidebar Navigation Model

**Decision: Option 2 — Fixed Navigation + Workspace Shortcuts**

The sidebar remains fixed and retains the approved navigation structure, supplemented by workspace shortcuts.

EREN should route users to the appropriate workspace based on command intent.

Examples:
- “Record GTA” → Record
- “Develop KYRON V2” → Develop
- “Plan KYRON V2 features” → Learn
- “Edit video” → Create
- “Show projects” → Projects
- “Check PC performance” → System

EREN should activate the relevant workflow or context when appropriate.

Ambiguous commands should trigger clarification. Navigation alone does not authorize consequential or destructive actions.

---

## O-2 — EREN Input and Conversation Dock

**Decision: Floating Contextual Conversation Dock**

The Conversation Dock is a floating window rather than an embedded workspace component.

- Home retains its own conversation experience.
- Ctrl+K opens the floating dock over the currently active workspace.
- The dock retains the active workspace context.
- Dismissing the dock does not disrupt the workspace.
- EREN may route the user to another workspace based on intent.
- No persistent bottom input pill across all workspaces.
- No separate EREN AI Workspace navigation item.

---

## O-3 — Mission Center Scope

**Decision: Option 3 — Compact Mission Summary Strip Across Workspaces + Full Mission Center on Home**

- All workspaces display a compact Mission Summary Strip.
- Home contains the full Mission Center for detailed mission management.
- Mission visibility should not create unnecessary workspace clutter.

---

## O-4 — Workspace Colour Identity

**Decision: Option 2 — Accent Indicator Across All Seven Workspaces**

- Each workspace receives a subtle, distinct accent colour.
- The unified KYRON neon visual identity is retained.
- Accent colours identify workspace context only.
- Errors, warnings, and operational states use dedicated indicators.

---

## O-5 — Workspace Names and Navigation Labels

**Decision: Option 3 — Hybrid Naming Approach**

- Official workspace names from ADR-004 remain unchanged.
- “Missions” and “Assets” may be used within Mission Manager and Projects cards where appropriate.
- Official workspace renaming requires separate architectural approval.

---

## O-6 — EREN Core Visual Presence Outside Home

**Decision: Option 1 — EREN Core on Home Only**

- The full EREN Core visual appears exclusively on Home.
- Other workspaces do not display the EREN Core.
- EREN remains accessible through the floating Conversation Dock.
- Home remains EREN’s primary visual identity center.

---

## O-7 — EREN AI Workspace Form

**Decision: Option A — Expanded Floating Conversation Dock**

- EREN operates through an expanded floating Conversation Dock.
- The dock is accessible from any workspace.
- It retains the current workspace context.
- EREN can route users to another workspace based on intent.
- No dedicated EREN AI Workspace navigation item.
- No full-screen EREN route.

This decision is consistent with O-2.

---

## O-8 — Top Bar and Status Extras

**Decision: Option 2 — Keep the Approved Top Bar and Status Layout**

- No additional global Messages icon.
- No Current Mission dropdown in the top bar.
- No additional per-workspace global status bars.
- Record metrics remain inside the Record workspace.
- Existing approved top-bar and status layout is preserved.

---
```

The same document's "Consolidated Implementation Direction" and "Governance Note" remain in that file, unchanged.

## 3. Owner decisions F-1 to F-7 and G-2 (verbatim)

F-1 to F-7 (2026-12-12), as quoted in reconciliation record r2 §0.1:

> **F-1:** "Choose the Owner Decision Record as the authoritative source for my intended decisions. The Unified Visual Design Specification must be corrected to match it. The Reconciliation Record should preserve and accurately reflect the Owner Decision Record. This does not automatically establish formal architecture effectiveness."
>
> **F-2:** "Choose **all seven workspaces**: Home, Create, Develop, Record, Learn, Projects, and System. The strip must remain compact and read-only, with no duplicated mission controls."
>
> **F-3:** "Choose **seven distinct, subtle workspace accents** using the existing neon visual identity. New design tokens may be proposed if necessary, but they must undergo Architecture Authority review. Readability and accessibility take priority."
>
> **F-4:** "Choose **no EREN Core, mini-core, or standalone EREN emblem outside Home**. The Conversation Dock must remain visually distinct from EREN Core."
>
> **F-5:** "Choose **Ctrl+K to open the contextual Conversation Dock**. Do not introduce a separate top-bar command field. If Ctrl+K conflicts with an existing approved shortcut, document the conflict and propose a resolution for review rather than silently changing functionality."
>
> **F-6:** "Choose **specify them afresh**. The unavailable UIK-01 Blueprint must not be treated as an approved source. Any proposed layout must be based on verified KYRON_UNIFIED architecture and remain subject to Architecture Authority review."
>
> **F-7:** "Choose **post-V1**. The visual design package is for a future release after KYRON Desktop V1 completion and formal testing. V1 workspace content remains deferred according to the existing freeze. No A-4 amendment or V1 scope expansion is authorized by these decisions."

**G-2 (2026-12-12):**

> "I choose option (a) for G-2. Treat the post-V1 visual design direction as a V2 Backlog item under Engineering Rule 8. Do not create a separate V2 Backlog governance document at this stage. Because no V2 Backlog document currently exists in KYRON_UNIFIED, record this as the intended future routing rather than claiming that a formal backlog entry has already been created. Identify the establishment of the V2 Backlog artifact as a future prerequisite where applicable."

**Effect of G-2:** under Engineering Rule 8 (`docs/governance/11_V1_FREEZE.md`, "New feature requests go to the V2 Backlog"), the post-V1 visual design direction is **intended to be routed to the V2 Backlog**. **No V2 Backlog entry exists yet**, because no V2 Backlog document exists in `KYRON_UNIFIED`. **Establishing the V2 Backlog artifact is a future prerequisite** before this direction is listed there and before any post-V1 package for it is opened.

## 4. Architecture Authority disposition

The Authority's full ruling is recorded exactly as provided in `KYRON_Review\Visual_Design_Review_2026-12-12\AA_DECISIONS_VISUAL_DESIGN_r2_2026-12-12.md` (SHA-256 `85a3e72afbace6eb8d8adccdaf032a08c6de0f4b867c225af453344cbfd2303b`). Disposition (verbatim): "APPROVED FOR FORMAL GOVERNANCE PROCESS." Its conditions, in brief (the ruling governs):

- No ADR amendment and no new ADR; ADR-004, ADR-011, the V1 Freeze, A-4 R6 and Q-A4-4 unchanged (§2).
- O-1: navigation and context selection only; no mission, application operation, consequential or destructive action, or computer-control workflow; routing to be specified in a separate post-V1 package (§3).
- O-4: seven distinct accents accepted as a design proposal; names, values and implementation decided at package level; no token implementation (§4).
- O-8: top bar and status bar specified afresh; C-12 may proceed as a post-V1 proposal, verified against `KYRON_UNIFIED`; no unsupported metrics, controls or features (§5).
- O-2/O-7: `Ctrl+K` opens or closes the Dock when no text-entry field has focus; a focused text field keeps its normal behaviour; validated on the target environment before implementation (§6).
- AI-010 and MM-004 remain closed and unchanged in V1; a post-V1 package must name the behaviour it supersedes and pass G1, specification approval and G2 (§7).
- Post-V1; no A-4 amendment, no V1 scope expansion, no implementation, source change, commit, merge or push; effectiveness not established (§8, §9).

## 5. Documents (hashes verified 2026-12-12 against the actual files)

| Document | SHA-256 |
|---|---|
| `Visual KYRON.zip` (Owner's package; untracked in the repository root; unchanged) | `6186b14ee576f7f3d9f4b05c39d6cd9023103a59a682b24776eb5d4e45421b75` |
| — member `Visual Design Owner Decision Record.md` | `0b0519a26ab1b8953d89877e0449f6ff9d38e15b822cc8a65fc23b9bfd47d653` |
| — member `Visual Design Architecture Reconciliation Record.md` (r1) | `517cd05d6023d11c043797296bda0a501404364cf050dbacb3d243c259af5dbe` |
| — member `KYRON_V1_UNIFIED_VISUAL_DESIGN_SPECIFICATION.md` | `0d5d88892ff3682f8bcc878fbd52156440e4e280d0a7cdcf8fdddb88355da340` |
| `KYRON_Review\Visual_Design_Review_2026-12-12\Visual Design Architecture Reconciliation Record r2.md` | `fa546cf550e2c498f1d4323b09cb2af966ed61b0cf613eb60942a02590def81f` |
| `KYRON_Review\Visual_Design_Review_2026-12-12\Visual Design Package Corrections Sheet.md` | `8cb41a8ae9df9a0d73950f334e9660808fa6475132ab0d2c956262e8de85de0b` |
| `KYRON_Review\Visual_Design_Review_2026-12-12\KYRON_AA_TRANSMITTAL_VISUAL_DESIGN_r2_2026-12-12.zip` | `797d71f7298a1a64b4729eaca979f0cf9afb0fa71841f21af3e895a099260dee` |
| `KYRON_Review\Visual_Design_Review_2026-12-12\AA_DECISIONS_VISUAL_DESIGN_r2_2026-12-12.md` | `85a3e72afbace6eb8d8adccdaf032a08c6de0f4b867c225af453344cbfd2303b` |

The Unified Visual Design Specification and the other package documents are to be corrected to the Owner Decision Record (F-1; corrections sheet); they are not edited by this record.

## 6. Not decided or authorized by this record

Formal architecture effectiveness; approval of Decision Log 1.10.0; any ADR change; any A-4 R6, V1 Freeze or Q-A4-4 change; any V1 scope expansion; any change to AI-010 or MM-004; a V2 Backlog document; a package ID, G1, specification approval or G2; implementation; source or test changes; commit, merge, push, tag or release.
