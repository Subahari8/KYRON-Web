# Project Owner Decision Record — AI-011 Decisions O-1 to O-7 (2026-12-18)

**Recorded by:** Claude (A-6), at the Project Owner's instruction. Claude records; it does not decide.
**Date:** 2026-12-18.
**Decision packet:** `KYRON_Review\Local_AI_Runtime_Manager_2026-12-18\AI-011_DECISION_AND_APPROVAL_PACKET_2026-12-18.md` (SHA-256 `07edfc01015eb1255ad278c0246450943c9c7a2872525b153c4808d904334a88`).
**Related record (not modified):** `OWNER_DECISION_RECORD_LOCAL_AI_RUNTIME_2026-12-18.md` (SHA-256 `7b3725f406876b98a9565622d928cafc4933b579fea621e6304ab5134418d631`).

## 1. Project Owner's decision (verbatim)

~~~~text
I approve the following decisions:
O-1 — Q-16: APPROVED.
O-2 — Q-17: APPROVED.
O-3 — Q-8: APPROVED.
O-4 — Q-11: RETURN FOR ONE CORRECTION.
The status messages must display the currently configured general-conversation model dynamically. Do not hardcode llama3.2:3b into status messages if the model is configurable. Preserve the remaining proposed wording.
O-5 — N-4: APPROVED.
I approve the D-4 clarification revision 2 as worded. Record it as a new Owner decision without modifying the original decision record.
O-7 — PROBE PERMISSION GRANTED.
I authorize P-1 to P-6 using the separate probe Ollama on 127.0.0.1:11500.
Conditions:

* Do not contact, terminate, modify or reconfigure my existing Ollama on port 11434.
* Do not modify KYRON code.
* Do not modify my existing Ollama Startup shortcut or models.
* Use the specified Windows Job Object isolation.
* Stop and report if isolation cannot be guaranteed.
* Report actual measurements, failures and limitations.
* No implementation, staging, committing, merging or pushing.

This permission covers investigation only.
O-6 is not approved at this time.
After correcting O-4, return the final decision record and execute the authorized probes.
~~~~

## 2. Decisions as recorded

| Item | Decision | Approved wording (from the packet §2) |
|---|---|---|
| **O-1 (Q-16)** | **APPROVED** | "I approve that KYRON may start Ollama again when its window is shown, solely to replace an Ollama that KYRON itself started and then terminated because KYRON was hidden before the model was ready. KYRON never starts a replacement after the model was ready, and never runs more than one Ollama of its own at a time." |
| **O-2 (Q-17)** | **APPROVED** | "I approve that, when an Ollama started outside KYRON is already running, KYRON does not load the model at start-up. The model loads with my first message and then stays loaded for the rest of the session. KYRON never ends an Ollama it did not start." |
| **O-3 (Q-8)** | **APPROVED** | "I approve that, if Ollama stops after the model was ready, KYRON tells me and does not restart it automatically." |
| **O-4 (Q-11)** | **RETURNED FOR ONE CORRECTION; not approved** | Corrected wording in §3, **pending the Owner's approval** |
| **O-5 (N-4)** | **APPROVED** | The D-4 clarification revision 2, recorded in §4 as a new Owner decision |
| **O-6** (Package Index R8) | **Not approved at this time** | R8 stays recorded but not explicitly approved; R7 stays the last explicitly approved revision |
| **O-7** (probes) | **PERMISSION GRANTED, investigation only, with the conditions in §1** | P-1 to P-6 on a separate probe Ollama at 127.0.0.1:11500, in a Windows job object |

O-1, O-2 and O-3 take effect as Owner decisions for the AI-011 specification. They do not change the wording of D-1 to D-5. **They do not grant G1, G2 or implementation, and they do not make Addendum B or Decision Log 1.12.0 effective.**

## 3. O-4 — corrected wording (pending approval)

**The correction:** every status and chat text shows **the general-conversation (`chat`) model currently configured in AI-010's `ai.json`**, read when the text is produced. No model name is fixed in any text. In the table, `<model>` stands for that configured name; with today's configuration it reads `llama3.2:3b`. All other wording is unchanged from the packet.

| State | Text |
|---|---|
| Checking | "EREN's AI: checking for Ollama…" |
| Starting | "EREN's AI: starting Ollama…" |
| Loading | "EREN's AI: loading <model>…" |
| Ready (KYRON's Ollama) | "EREN's AI: ready (<model>)" |
| Available (external) | "EREN's AI: ready (<model> loads with your first message, using an Ollama started outside KYRON)" |
| Ready (external) | "EREN's AI: ready (<model>, using an Ollama started outside KYRON)" |
| Not installed | "EREN's AI is not available: Ollama was not found in its default location." |
| Non-local setting | "EREN's AI did not start Ollama, because Ollama is set to accept connections from other computers." |
| Port taken | "EREN's AI is not available: another program is using Ollama's port." |
| Start failed | "EREN's AI could not start Ollama." |
| Not responding | "EREN's AI is not available: Ollama did not respond in time." |
| Model missing | "EREN's AI is not available: the model <model> is not installed. Install it with: ollama pull <model>" |
| Load failed | "EREN's AI could not load <model>." |
| Load timeout | "EREN's AI could not load <model> within 60 seconds." |
| Stopped later | "EREN's AI is not available: Ollama has stopped. KYRON does not restart it." |
| Chat during preparation | "EREN's AI is still starting. Please try again in a moment." |

**Note for the specification:** v0.1.4 §2.6 already uses `<model>`, but no longer states what `<model>` means (v0.1.2 did). The consolidated correction adds that definition, and a test that a changed `ai.json` model name appears in the texts.

**Proposed approval wording:** "I approve the status and chat texts of the AI-011 decision record O-1 to O-7, §3, with `<model>` shown as the currently configured general-conversation model."

## 4. O-5 — D-4 clarification (new Owner decision, approved 2026-12-18)

Approved as worded in `PROPOSED_OWNER_CLARIFICATION_D-4_2026-12-18.md` revision 2 (SHA-256 `b59f62ec76124c5a1985216ef4b7ca8c34f67147591fe1bda3fe034c4732ea30`), §1. Text, verbatim:

> **D-4 (clarified):** On every normal, orderly exit of KYRON (Exit KYRON, Windows ending the session, or a start-up failure after EREN started), KYRON asks Ollama to unload the configured general-conversation model, whether KYRON started the Ollama server or it was already running. KYRON reports the unload as done only when Ollama confirms it.
>
> A server that KYRON started is always ended when KYRON ends, in every case including a crash, which frees the model's memory.
>
> On a server that KYRON did not start, KYRON cannot unload the model:
> - when KYRON is ended abnormally (crash or forced end);
> - when Ollama does not respond within the 3-second shutdown cleanup;
> - when the first message's model load is still in progress at exit. In that case the model was requested with a 5-minute expiry, so Ollama unloads it by itself within 5 minutes if it completes the load.

The original decision D-4 ("Unload the model when KYRON exits.") and its record are **not modified**. This clarification is read together with them.

## 5. Not granted by this record

G1 or G2; approval of the specification, Addendum B, Decision Log 1.12.0, Package Index R8 or R9; implementation; any change to KYRON code, the Owner's Ollama, its shortcut or its models; staging, commit, merge, push, tag, release or closure.
