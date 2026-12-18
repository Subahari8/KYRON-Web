# Project Owner Decision Record — SY-003 G1 (2026-12-17)

**Recorded by:** Claude, at the Project Owner's instruction. Claude records; it does not decide.

## 1. Project Owner's decision (verbatim; sections 1 to 4 of the message)

~~~~text
# KYRON DESKTOP V1 — M14 OWNER DECISION
## SY-003: SYSTEM TRAY AND LAUNCH AT LOGIN

I approve the revised M14 decisions D1–D9 with the following selections.

### 1. Owner decisions

| Decision | Approved selection |
|---|---|
| D1 | One package, SY-003, implemented in two stages with normal governance gates |
| D2 | Clicking X hides KYRON to the system tray. It does not terminate the application |
| D3 | Launch at login is off by default for fresh installations. Enabled for the Owner's PC through the Start with Windows control |
| D4 | KYRON starts visibly at Windows login and provides EREN's startup briefing |
| D5 | Windows per-user startup registration |
| D6 | Only one KYRON instance may run. A second launch restores the existing instance |
| D7 | Tray menu: Open KYRON, Start with Windows, Exit KYRON |
| D8 | Ask for confirmation before exiting when a mission is active |
| D9 | Option (a): fixed, immediate acknowledgement of the Owner's daily plans without loading an AI model |

### 2. EREN daily workflow

The approved intended workflow is:

**Windows Startup**
- KYRON starts automatically when enabled.
- KYRON opens visibly.
- EREN provides the startup briefing:

"Good morning. KYRON is ready. What are your plans for today?"

**Daily plan acknowledgement**
- EREN acknowledges the Owner's first response to the briefing.
- It does not execute applications or missions merely because the Owner describes future plans.
- Approved response:

"Understood. I'll be ready when you need me. Nothing was started."

- Direct commands such as "Open Blender now" must continue to work normally.

**Rest Mode**
- "You can rest" hides KYRON to the system tray.
- KYRON remains running.
- No additional background work is introduced.
- Existing missions continue according to their current lifecycle rules.

**Resume Mode**
- Clicking the tray icon restores the existing KYRON window and conversation.
- Future wake-word restoration is deferred to the Voice module and its B-11 decision.

**Exit**
- Exit KYRON uses the existing controlled shutdown sequence.
- Active missions require confirmation.
- Windows shutdown and sign-out must not be blocked.

### 3. G1 authorization

I explicitly grant G1 for:

**Package ID:** SY-003  
**Module:** M14 — System Tray and Launch at Login.

I authorize:

1. Assigning SY-003 under the applicable package numbering rules.
2. Recording the approved Owner decisions D1–D9.
3. Preparing and recording the G1 decision record.
4. Updating Package Index Revision 8 with the SY-003 assignment.
5. Recording the G1 date and exact approval scope.
6. Preparing the package for Architecture Authority review.

### 4. Boundaries

This G1 authorization does NOT:

- Approve specification v0.1.1.
- Grant G2.
- Authorize source-code implementation.
- Authorize changes to unrelated modules.
- Authorize commits, merges, pushes, tags or releases.
- Authorize voice or wake-word implementation.
- Authorize cloud services or additional background services.

The Architecture Authority must review the proposed architecture extensions and scope questions before specification approval.
~~~~

## 2. Basis

| Item | Reference |
|---|---|
| Gate rule | A-4 R6 §4.5 (G1, specification authorization) |
| Request | `M14_INITIATION_PACKAGE_SY-003_r2_2026-12-17.md` §3 and §10 (SHA-256 `ddb5fe7207c51e1ace307989999f284f6b2c008c66d12600e60184c0f62c3387`) |
| Daily workflow | `OWNER_WORKFLOW_STATEMENT_2026-12-17.md` (SHA-256 `923028eb0d49c7792d4cae997c68fc26daff83056fa79d8d40f6381556d3f650`) |
| Package number | SY-001 and SY-002 appear in S-KYR-1 `docs/Engineering/09_DEPENDENCY_MATRIX.md`; SY-003 is the next number not used by any document (A-4 R6 §4.2) |
| Readiness | Source snapshots verified (0 findings, 1,397 files); validator 0; 1,677 tests passed at `4eb9aa3`; no new dependency; no open B-decision for this package |
| Specification (**not approved by G1**) | `SY-003_SPECIFICATION_DRAFT_v0.1.1.md`, SHA-256 `9dae2f50615d236f8f3557f978e7cb845f4ac4e406066f73940bf9426aa9637f` |

## 3. Effect

- **Package ID SY-003 is assigned** to "System Tray and Launch at Login" (V1 area 16), M14, and **G1 is granted**, 2026-12-17.
- **Owner decisions M14-D1 to M14-D9 are accepted** as worded in §1. D3 enables launch at login for the Owner's PC through the Owner's own use of "Start with Windows"; nothing has been enabled now.
- **Package Index Revision 8** (`docs/governance/PACKAGE_INDEX_R8.md`, SHA-256 `a2d2444e7b224b35a6b9e528cfabd2009105342d76aca31b1f564abf14ec97df`) is recorded on the Owner's authorization 4 and is in effect. It is the proposal `PACKAGE_INDEX_PROPOSED_REVISION_8_SY-003_r2.md` (SHA-256 `d1adecf6dc954d14d41e8f001656aef06012050395c1a2880057343628978088`) with only the G1 date filled in; its banner stays as proposed. **Revision 7** (`531de5d7bb8269d11b280ce4cc0b6c8861ace0b1a219dd8db3863583a951edf0`) is preserved unchanged. The earlier Revision 8 proposals for VI-001 remain not adopted.
- **Next:** the Architecture Authority's specification review (AA-T1 to AA-T9), then the Owner's specification approval, then G2.

**Not authorized:** specification approval, G2, implementation, test code, changes to unrelated modules, voice or wake word, cloud or background services, commit, merge, push, tag, release.
