# ADR-011 Addendum C — V1 Scope Completion: Voice, Language Understanding, Notifications, Power, and V2 Deferrals

> **PENDING PROJECT OWNER APPROVAL — NOT EFFECTIVE.** After approval this text stays as it is; the Project Owner's approval record, not this banner, establishes that it is in effect. **Approval would approve scope and architecture only. It authorizes no implementation.**

**Related decision:** ADR-011 — Unified KYRON Platform, Revision 2.4 (`docs/architecture/adr/ADR-011-Unified-KYRON-Platform.md`, SHA-256 `8452bb6760fa5ad3ff9459d5bf0cb256e1a7dbf9a59f252ddee84e63282b8d97`). **The original text of ADR-011 remains unchanged.**
**Read together with:** Addendum A (`fd0df794da4afc2078043a0ee0d336a9a52827a7ebc2e0aa2a65646684691101`), Addendum B (`fb6b39c4e94e033ad05387ed34111f95489fae24052853ae37623eca33a13bcb`) and A-4 R6 (`39ab284a25a6a0bee82e43609d505cc78e10255d542ba1b7c266725f830c1111`).
**Revision:** 0.4, corrected draft for the Project Owner's review (2026-12-19). Earlier revisions are kept: 0.1 in `superseded_r1\`, 0.2 in `submitted_r2\`, 0.3 in `reviewed_r3\`.
**Drafted by:** Claude (A-6), for the Project Owner.
**Architecture Authority impact review:** **APPROVED WITH REQUIRED CORRECTIONS** (as relayed, 2026-12-19; `AA_RULING_RECORD_V1_SCOPE_AND_ADDENDUM_C_2026-12-19.md`). The corrections are applied. The Authority's later clarifications on Q-A8, Q3 (b), Q-A3 and §3.6 (as relayed in summary, 2026-12-19; same record, §5) are applied in this revision.
**Kind of change:** amendment to an approved ADR and change to V1 scope (Constitution §4).

---

## 0. Status, approval condition and effective date

1. This addendum takes effect only when the Project Owner explicitly approves **this exact file by its SHA-256** and the approval is recorded with an entry in the Architecture Decision Log. The effective date is the date of that approval. Until then A-4 R6 and ADR-011 apply as they stand.
2. The Authority's ruling is an architecture review. **It is not Project Owner approval.**
3. Each provision is marked by its source:
   - **[O]** Project Owner scope decision (`OWNER_DECISION_RECORD_V1_SCOPE_2026-12-19_DRAFT.md`);
   - **[AA]** Architecture Authority ruling, with the question number; **[AA-C]** the Authority's clarification of 2026-12-19;
   - **[R]** A-6's reading or consequence, to be accepted with this text.

## 1. Scope decisions [O]

| A-4 R6 §3 | In V1 | Not in V1 |
|---|---|---|
| Row 14 Voice | Push-to-talk speech input and speech output, processed on this computer only | **V2:** wake word; continuous listening; advanced voice conversation; advanced voice-assistant features; voice-based volume control |
| Rows 3 and 6 Language understanding | Supported requests understood despite common spelling errors and informal wording; follow-ups use recent context; KYRON asks when unsure | – |
| Row 2 Desktop Foundation | The existing theme and approved visual elements, unchanged | **V2:** additional animations; an expanded icon set |
| Row 13 Desktop Experience | Desktop notifications | – |
| Row 9 Blender | Object creation with its present colours and materials, unchanged | **V2:** move, rotate and scale existing objects; edit their materials |
| Row 16 Power commands | Shut down; sleep | **V2:** restart; lock. **Outside V1:** hibernate; sign out |
| Rows 13 and 16 File search | The existing Home panel search, read-only, unchanged | **Outside V1, no V2 commitment:** typed or spoken file discovery; advanced file intelligence |

**Understanding is not capability.** Language understanding adds no application capability. If KYRON understands a request but cannot do it, it says so clearly and runs nothing.

## 2. Clauses superseded after approval

Only these clauses, and only as far as stated. Everything else in ADR-011, Addenda A and B, and A-4 R6 is preserved.

| # | Clause | After approval | Source |
|---|---|---|---|
| S-1 | A-4 R6 §3 row 14: "Wake word, speech-to-text, text-to-speech, volume" | Push-to-talk speech-to-text, and text-to-speech. Wake word and volume deferred to V2 | [O] |
| S-2 | A-4 R6 §3 row 14 "Speech services pending decision B-11"; §3 clarification "Voice speech services"; ADR-011 D7, "pending decision B-11" | B-11 is settled: online speech services are excluded from V1. The engine stays open | [O], [AA] Q5 |
| S-3 | A-4 R6 §3 row 2: "icons, animations" | The elements that exist today | [O] |
| S-4 | A-4 R6 §3 row 9: "create / move / rotate / scale / material basics" | Create, with material basics at creation | [O] |
| S-5 | A-4 R6 §3 rows 3 and 6 | Read with §3 of this addendum | [O], [AA] Q2, Q3 |
| S-6 | ADR-011 D3 and D11: "(shutdown, restart, sleep)" | Shutdown and sleep | [O], [AA] Q7 |
| S-7 | ADR-011 D4, row `eren`: "voice" | Speech recognition, recognized-text processing and the voice worker. Microphone capture and audio playback belong to `desktop`. **Clarification, not a change:** Qt stays confined to `desktop`; `eren` never imports Qt | [AA] Q4 |
| S-8 | ADR-011 D6, row Voice: "EREN engine as a provider" | The ErenAI voice engine is not carried over, because it uses the unapproved online services. KYRON's speech-provider interface stays, for recognition | [O], [R] |
| S-9 | ADR-011 D15, row Qt main thread: "Never runs EREN reasoning, AI calls, voice, …" | Still true for speech recognition. Starting and stopping capture and playback through Qt's non-blocking facilities is allowed | [AA] Q4, [R] |
| S-10 | ADR-011 D15, row Voice worker: "Microphone listening, wake word, speech-to-text, text-to-speech" | Speech recognition of finished push-to-talk recordings. Recognized text still goes to the facade exactly like typed text | [AA] Q4 |
| S-11 | ADR-011 D15 rule 8 (a): "listening uses a bounded timeout" and "speech output is stopped" | The desktop stops capture, discards the audio and stops speech output; the facade's stop operation then stops the voice worker within its bound. The order (b) to (d) is unchanged | [AA] Q4, [R] |
| S-12 | ADR-011 D12, row "Find a file" requests from conversation | Not in V1; `eren/engines/files.py` is not built | [O], [AA] Q10 K-5 |
| S-13 | ADR-011 D10: "file search and opening a found file in its default application"; D11: "opening a file in its default application" | File search from the Home panel only. Opening a found file is not in V1 | [O], [R] |
| S-14 | ADR-011 D13, "Implementation order, not scope": "voice" | The V1 voice scope of §1 | [O] |

## 3. Language understanding inside the existing Brain

### 3.1 Architecture [AA Q2]

1. The extension is made inside the existing Brain. **No Semantic Engine**, no second router, no unnecessary dependency.
2. The path stays `Facade → Brain → Plan → Mission Manager → Executor Registry → Executor → Application Adapter`. The Blender queue and bridge stay separate.
3. Routing stays deterministic. **The AI model never selects, authorizes, confirms or starts an action.** Brain first, chat only after `NOT_UNDERSTOOD` (AA-2, AA-M1, AA-W1) stays.
4. The Brain decides what was meant. The executor registry decides whether KYRON can do it.

### 3.2 Three outcomes [AA Q3 a, b]

| Outcome | When | What KYRON does |
|---|---|---|
| **CERTAIN** | Exactly one known request matches | Low-risk, supported request: it proceeds and says what it understood. Consequential request: §3.3. Understood but unsupported: a clear explanation; nothing runs |
| **UNCERTAIN** | Several plausible matches, a weak match, or a missing part | One short question. **Nothing runs** until it is answered |
| **NO MATCH** | Nothing fits | Today's behaviour: chat or refusal |

### 3.3 Confirmation rules [AA Q3 b, Q-A7]

1. A corrected request to stop, close, shut down, sleep or do anything else consequential always needs explicit confirmation.
2. Destructive operations never rely on automatic correction.
3. Power commands cannot be reached through an unconfirmed correction, and always keep their own confirmation (§6).
4. Negation takes precedence over correction.
5. **[AA-C]** Exactly worded commands keep their existing behaviour: an exact "stop recording" runs as approved in OBS-001. The confirmation in point 1 applies to consequential requests understood **through correction**.

### 3.4 What correction may touch [AA Q3 d]

1. One deterministic correction step may run before the existing matchers, **only for explicitly authorized command vocabulary and package behaviours**.
2. Text understood today gives today's result.
3. Never rewritten: search text, names, remembered facts, other user content, ordinary conversation.
4. Ordinary questions, such as "how do I open a door", must not become commands.
5. Every existing phrase list has regression coverage.

### 3.5 Closed packages [AA Q3 c; precedent Q-B3]

1. The Owner's own examples reach closed packages: "open premire" (PR-003) and "start recoding" (OBS-001).
2. A new language-understanding package identifies **every** closed-package behaviour it extends. For each it documents: the original package, the original requirement, the existing behaviour, the proposed behaviour, the regression tests, and the approval and acceptance evidence.
3. **Unlisted behaviour may not be modified.**
4. Closed records and closure status stay unchanged.

### 3.6 Context [O, AA-C]

1. Short-term context is kept **throughout an active interaction**, over several messages. It does not end after one message.
2. **Safe expiry.** Context ends when the interaction ends, and always when KYRON closes. Expired context is never used. The specification defines when an interaction ends and the expiry limit.
3. **Ambiguity.** If a follow-up could refer to more than one thing, or the context no longer clearly fits, KYRON asks. It does not guess, and nothing runs.

**Safeguards [R]:**

- Context is held in memory only, is bounded, and is never written to disk or logs.
- It never supplies a missing part of a power command.
- It never counts as a confirmation. A confirmation answers one specific question, and silence never counts as yes.

## 4. Local voice

### 4.1 Responsibilities: option V-1 [AA Q4]

| `desktop` | `eren` |
|---|---|
| Microphone capture | Speech recognition |
| Push-to-talk user interface | Recognized-text processing |
| Audio playback | Existing Brain routing |
| Speech output through the approved desktop facilities | Voice worker lifecycle |

1. `eren` does not import Qt. Recognition never blocks the Qt main thread.
2. **[R]** A finished recording passes from `desktop` to `eren` through the one facade (ADR-011 D5), in memory, as a plain audio value without Qt types. Speech output uses the answer text the desktop already receives.

### 4.2 Hold-to-talk [AA Q4]

1. The user presses and holds the visible microphone control; releasing it stops the recording.
2. A clear indicator shows that recording is active. A Cancel control is provided.
3. KYRON does not listen while the control is inactive, at start-up or in the background.
4. Wake word and continuous listening are excluded.

### 4.3 Privacy [AA Q5 a]

1. Local processing only; no network transmission.
2. Audio stays in memory and is discarded after recognition, on cancellation and on failure.
3. No audio content in logs; no persistent recordings. Under ADR-011 D16, recognized text is not logged either.

### 4.4 Engine and model [AA Q5 b, c]

1. **No engine or dependency is approved.**
2. Candidates may be tested only after separate, explicit Owner authorization. A test does not approve an engine.
3. A model is installed manually, following a document that gives its fixed version, source, licence and SHA-256. There are no run-time downloads and no automatic cloud access.
4. CPU processing is preferred. The effect on games, OBS recording and the local AI is measured before production approval.

## 5. Desktop notifications [AA Q6]

1. Owner: `desktop/system`. Channel: the existing tray notification mechanism.
2. Events, and no others:

| Event | Condition |
|---|---|
| N-1 Mission failed or interrupted | Always |
| N-2 Mission completed | Only while the KYRON window is hidden or inactive |

3. Content: mission title and outcome. Never conversation text, memory contents or sensitive file paths.
4. No polling, repeating timer, sound system, notification history or settings interface.
5. The one-time tray explanation (SY-003 FR-ST-03a) stays separate and unchanged.

## 6. Shut down and sleep

### 6.1 Responsibilities [AA Q7]

- `desktop/system`: user interface, confirmation, countdown, cancellation, lifecycle coordination.
- `eren/engines/system.py`: the approved operating-system command, after confirmation. Power commands stay missions (AA-04).

### 6.2 Mandatory safeguards [O, AA Q7]

Yes/No confirmation; a visible five-second countdown with Cancel; refusal while another mission is active or queued; a recheck immediately before execution; no forced closing of other applications; refusal of sleep while EREN's AI is preparing; no change to the closed AI-011.

### 6.3 Rulings Q-A1 to Q-A8

| Q | Ruling applied |
|---|---|
| Q-A1 | Confirmation and countdown are in `desktop/system`. The mission is created only after both are complete. Cancelling prevents its creation |
| Q-A2 | Shell-free Windows calls through `ctypes` in `eren/engines/system.py`: non-forced shutdown, explicit sleep. No shell, force flags, `os.system`, `os._exit` or `subprocess`. Any privilege needed is documented and tested |
| Q-A3 | Refusal checks at the request, at the end of the countdown, and in the executor immediately before the call. One outstanding power request at a time. **[AA-C]** The executor refuses only when **another** mission is active or queued; the power command is itself the active mission |
| Q-A4 | One bounded countdown, only during confirmation, stopped at once on cancellation or completion. No recurring activity. SY-003 stays closed and unchanged |
| **Q-A5** | **Conditionally approved, not implementation-ready.** See §6.4 |
| Q-A6 | The facade's `ai_status()` may be read to refuse sleep. The automatic-sleep interaction is documented as a known limitation |
| Q-A7 | A dedicated Brain target that does not collide with `SYSTEM`. The specification defines the exact phrases and the negative cases |
| Q-A8 | Coding Standard 0.3.5: approval record verified and committed. **[AA-C]** Functionality Register: approved and adopted, see §8 |

### 6.4 Q-A5: the shutdown sequence and probe P-E

1. Direction approved in principle: KYRON requests a non-forced shutdown while it keeps running, and takes part in Windows' session end. If Windows proceeds, KYRON runs its orderly shutdown. If another application cancels, KYRON stays running.
2. **Probe P-E must be completed and its evidence reviewed before this design enters a specification for approval.**
3. The probe needs the Project Owner's separate authorization, and the Project Owner triggers the shutdown.
4. The prepare-first design may not replace it without another Authority review.

## 7. Conflicts K-1 to K-6 [AA Q10]

| # | Disposition |
|---|---|
| K-1 | Language understanding is explicitly retained in V1 (Engineering Rule 8 does not move it to V2) |
| K-2 | Qt stays in `desktop` only (§4) |
| K-3 | Power execution follows the D3 and D11 split (§6) |
| K-4 | Closed-package extensions need explicit package-level governance (§3.5) |
| K-5 | Home panel file search only |
| K-6 | No Semantic Engine |

## 8. Related matters decided separately

- **M1 to M7.** The consolidated retrospective review is approved in principle only. It needs a separate Owner decision on a separate A-4 amendment (`A-4_AMENDMENT_M1-M7_RETROSPECTIVE_REVIEW_DRAFT.md`). Approving this addendum does not approve it.
- **Functionality Register [AA-C].** `docs/governance/FUNCTIONALITY_REGISTER.md` (SHA-256 `72f4587a5d881b5801fc57851786a8af75390e92d37db619cb2bd726f65bd8e6`) is approved and adopted through the Owner's records in `docs/governance/records/`:
  - first record, R-01 to R-17: `PHASE0_STEP_0.4_APPROVAL_RECORD_2026-12-06.md`;
  - Option B r2, adding R-27 to R-33: `OWNER_APPROVAL_RECORD_M8_OBS-001_GOVERNANCE_2026-12-12.md`;
  - row R-35: `OWNER_DECISION_RECORD_SY-003_SPEC_APPROVAL_2026-12-17.md`;
  - row R-34: `OWNER_APPROVAL_RECORD_VI-001_V2_DEFERRAL_2026-12-17.md`.

  The draft banner inside the file does not change this. Rows R-18 to R-26 were never adopted. **New rows for the capabilities in §1 are proposals and need their own Owner approval.**

## 9. Consequences and alternatives

- ADR-011, Addenda A and B, and A-4 R6 are not edited. Closed packages are not reopened.
- Voice follows successful integration of language understanding [AA, Part VI].
- Not chosen: an AI model that interprets commands; a separate Semantic Engine; audio libraries inside `eren`; Windows dictation, which needs an online service.

## 10. Not authorized by this addendum

Architecture approval is not implementation authorization. Each workstream needs its own G1, approved specification, G2 and explicit Project Owner implementation authorization. This addendum grants none of them. It also does not authorize PC probes, speech engines, dependencies, V2 scope, register or A-4 changes, commits, merges, pushes, tags or releases.
