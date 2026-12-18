# Project Owner Decision Record — Local AI Runtime Manager: Decisions D-1 to D-5 (2026-12-18)

**Recorded by:** Claude (A-6), at the Project Owner's instruction. Claude records; it does not decide.
**Date of the Owner's explicit approval:** 2026-12-18.
**Source proposal:** Report B, "Local AI Runtime Manager: Proposal (Workstream B)", dated 2026-12-18, `KYRON_Review\Startup_and_AI_Runtime_2026-12-18\REPORT_B_LOCAL_AI_RUNTIME_MANAGER_PROPOSAL_2026-12-18.md` (SHA-256 `10887f3fc55d8962c8b2faed3b00a1c1c4cd95cdde96819656e007f7364efdf5`), §8.

## 1. Project Owner's decision (verbatim, section 1 of the message)

~~~~text
## 1. Owner Decision

The Project Owner has explicitly approved the following five decisions based on Report B dated 2026-12-18.

| Decision | Approved choice |
|---|---|
| D-1 | Option 2 – KYRON starts Ollama when unavailable and owns the process it starts. |
| D-2 | Remove Ollama's independent Windows Startup shortcut to establish one process owner. |
| D-3 | Keep `llama3.2:3b` loaded throughout the KYRON session, including Rest Mode. |
| D-4 | Unload the model when KYRON exits. |
| D-5 | Maximum 90-second bounded wait for Ollama availability. |

The default model remains configurable.

Current model configuration:
- General conversation: `llama3.2:3b`
- Coding: `qwen2.5-coder:7b`
- Vision: `qwen2.5vl:7b`

Only the default general-conversation model loads automatically.

No additional models are downloaded automatically.
~~~~

## 2. Decisions as recorded

| # | Decision | Meaning, as stated in Report B |
|---|---|---|
| **D-1** | **Option 2:** KYRON starts Ollama when it is unavailable, and owns the process it starts | Report B §3, Option 2: if no Ollama server answers, KYRON starts `ollama.exe serve` itself, owns that process and its children, and on exit ends only what it started. An Ollama server that was already running is never ended |
| **D-2** | Remove Ollama's independent Windows Startup shortcut, to establish one process owner | `Ollama.lnk` in the user's Startup folder. **The Project Owner removes it, not Claude.** The specification provides an Owner-operated procedure and a check before acceptance |
| **D-3** | Keep `llama3.2:3b` loaded throughout the KYRON session, including Rest Mode | `keep_alive: -1` for the general-conversation model while KYRON runs. About 2.5 GB of video memory stays in use (Report B §2) |
| **D-4** | Unload the model when KYRON exits | On every way of ending KYRON |
| **D-5** | Maximum 90-second bounded wait for Ollama availability | The start-up wait for the Ollama server is bounded at 90 s |

**Also stated by the Owner:**
- The default model remains configurable.
- Models: general conversation `llama3.2:3b`, coding `qwen2.5-coder:7b`, vision `qwen2.5vl:7b`. These are AI-010's existing defaults.
- Only the default general-conversation model loads automatically.
- No model is downloaded automatically.

## 3. Affected existing decisions and specifications

| Document | Passage | Effect of these decisions |
|---|---|---|
| **M9-D4** (`KYRON_Review\M9_AI_Platform_2026-12-12\PO_M9_DECISIONS_D1-D6_2026-12-12.md`, SHA-256 `39cbb00a27dc6232b407c92611f0b200cfc4e6ec2c179ad1d79d46540a9e7dbf`) | "Ollama must already be running. KYRON must refuse with a clear message if Ollama is unavailable. KYRON must not launch Ollama automatically." | **Superseded only within the explicitly approved scope** (§4) |
| **AI-010** specification v0.1.1 (`e820b75a315b87e2d6319b55e7232b19cf9aa9b7ae2d45a5cfe53e09eccd2c12`), package **closed** 2026-12-12 | §1 (out of scope: "Launching, stopping or managing Ollama; downloading models"); FR-AI-12 ("KYRON **never launches** Ollama") | AI-010 is **not reopened** and its documents are not edited. The superseded passages are read with the new decision once it takes effect. "Downloading models" stays excluded |
| **A-4 R6 §3 row 7** and V1 Freeze 1.4.0 | "V1 implements": local Ollama provider, per-task models | Adds Ollama runtime management to V1 area 7. This is a change to V1 scope (Constitution §4) |
| **ADR-011** Revision 2.4 | D3 (layout), D11 (adapters), D15 (threads and stop path) | Affected; see the proposed ADR-011 Addendum B |
| **SY-003** specification v0.1.2 (`351a45e5…`), in manual acceptance testing | §8 limitation "KYRON does not start Ollama"; FR-ST-11; AC-7 | **Not changed.** Its relationship to the new package is put to the Architecture Authority |
| ADR-003 (Provider Abstraction) | Provider Manager and adapters | No change proposed |

## 4. Supersession of M9-D4 (scope-limited)

1. M9-D4 is superseded **only** as far as it prevents KYRON from starting the local Ollama server. This applies only under the conditions of D-1, D-2 and D-5, and only through the package that implements them.
2. **Not superseded:** KYRON still refuses with a clear message whenever Ollama or the model is unavailable, including after a failed start. KYRON still never downloads a model (Owner: "No additional models are downloaded automatically").
3. **Effective date of the supersession:** when the change to V1 scope takes effect. Under Constitution §4 that is through an ADR: the proposed **ADR-011 Addendum B** and Decision Log entry **ED-025**, after the Architecture Authority's impact review and the Project Owner's explicit approval of those exact files. Until then, M9-D4 and AI-010 FR-AI-12 remain in force as written.
4. **Historical records are preserved.** The M9 decision file, the AI-010 specifications, AI-010's records and the M9 closure record are not edited. This record links to them; they do not link back.

## 5. What this approval does not grant

This record recognises the five decisions only. It does **not** grant:
- G1 or G2 for any package, or assign a package ID (the proposed ID is assigned only at G1, A-4 R6 §4.5);
- approval of a specification, an ADR addendum, a Decision Log version or a Package Index revision;
- implementation or any change to runtime code;
- any change to the Ollama Startup shortcut, Ollama's installation, or SY-003;
- commit, staging, merge, push, tag, release or closure.

## 6. Architecture Authority corrections (as relayed)

In the same message, the Project Owner relayed ten mandatory Architecture Authority corrections (message §6, items 1 to 10). The instruction was "Do not treat the preliminary Authority ruling as final approval of the specification." The Authority's own ruling text was not supplied. Claude has not written or simulated a ruling. The corrections are addressed in the specification draft and the governance impact report of 2026-12-18.

## 7. Records prepared from this decision

All of these are proposals, not effective:
- `KYRON_Review\Local_AI_Runtime_Manager_2026-12-18\`: governance impact report, specification draft, traceability matrix, review checklist, Authority questions and G1 readiness assessment;
- `docs/architecture/adr/ADR-011_Addendum_B_Local_AI_Runtime_Management.md`;
- `docs/governance/08_ARCHITECTURE_DECISION_LOG_1.12.0.md` (ED-025);
- `docs/governance/PACKAGE_INDEX_R9.md`.
