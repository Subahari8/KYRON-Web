# Architecture Authority Ruling — VI-001 Deferral to V2 (2026-12-17)

**Recorded by:** Claude, **as relayed by the Project Owner** on 2026-12-17. No signature, date or timestamp of the Authority was supplied, and none is added. Instructions that the Project Owner gave to Claude in the same message are not part of the ruling and are not quoted here.

**Reviewed package:** `KYRON_AA_TRANSMITTAL_VI-001_DEFERRAL_r2_2026-12-17.zip` (SHA-256 `7b11c0d6d7ac46d2ef535c00813ef352b26e5017fbda9b6a86f7167a3dbb952e`). The relay does not name the files the Authority read.

## 1. Overall ruling

**APPROVED WITH REQUIRED CORRECTIONS.**

## 2. Decisions on the five questions

| Question | Subject | Authority's decision |
|---|---|---|
| AA-S1 | Governance mechanism | **ACCEPTED** |
| AA-S2 | Impact assessment | **ACCEPTED WITH REQUIRED CORRECTION** |
| AA-S3 | A-4 R6 stays unedited | **ACCEPTED** |
| AA-S4 | Texts of Addendum A, ED-024 and R-34 | **ACCEPTED WITH REQUIRED CORRECTION** |
| AA-S5 | Package identification and Package Index | **ACCEPTED WITH REQUIRED CORRECTION** |

Relayed by the Project Owner in a second message on 2026-12-17, with a summary of the required corrections (§3.2). The full reply, with the Authority's reasoning for each question, stays in the Project Owner's ChatGPT conversation, which the recorder cannot open. It is not reproduced or paraphrased here.

## 3. Required corrections (as relayed)

### 3.1 First message

```text
ADR-011 Addendum A

* Replace ambiguous "Deferred or open" wording with "Deferred to V2".
* Clearly distinguish screen analysis and image input from text chat and the local Ollama provider.
* Preserve existing privacy restrictions as future consideration, not V2 implementation approval.
* State that original ADR-011 remains unchanged.
* Identify precisely which provisions the addendum supersedes after approval.
* Do not imply that the unused vision model configuration is an active V1 implementation requirement.

ED-024

* Preserve the Owner decision date separately from the effective date.
* State that the scope change becomes effective only after explicit Owner approval.
* Reference the exact final addendum filename and revision.
* Keep all V2 candidates non-binding.

R-34

* Verify the actual Functionality Register format and numbering.
* Preserve traceability to the applicable original screen-analysis and image-input source capabilities.
* Use "Deferred to V2".
* Do not imply VI-001 was formally assigned, opened or implemented.
* Reference the final ADR addendum and ED-024.

Package Index
Do not adopt proposed Revision 8.
Do not describe VI-001 as officially assigned or formally reserved.
Use this historical description where appropriate:
"Proposed identifier VI-001 — never formally assigned. Retained as a historical reference to the Screen Analysis investigation and its V2 handoff. No G1 was granted and no package was opened."
```

### 3.2 Second message

```text
1. Base the technical deferral on the tested implementation, not all possible vision implementations.
2. Preserve the distinction between tested synthetic workloads and untested real applications.
3. Do not claim the 5,120 MiB threshold guarantees safe operation.
4. Keep A-4 R6 unchanged and explicitly identify affected provisions.
5. Correct the ADR addendum, ED-024 and R-34 as specified in the Authority ruling.
6. Do not officially assign or reserve VI-001. Preserve it only as a historical reference.
7. Do not adopt Package Index Revision 8.
```

## 4. How each correction was applied

| Correction | Applied in |
|---|---|
| **Addendum:** "Deferred to V2" instead of "Deferred or open" | §2, §3 |
| Screen analysis and image input separated from text chat and the local Ollama provider | §2 |
| Privacy restrictions as future consideration only | §5 |
| Original ADR-011 unchanged | Header, §1 |
| Superseded provisions named precisely | §3 |
| Unused vision model setting is not a V1 requirement | §4 |
| **ED-024:** decision date and effective date separate | "Date" |
| Effective only after explicit Owner approval | "Status" |
| Exact addendum file name and revision | "Decision", "Related Documents" |
| V2 candidates non-binding | "Consequences" |
| **R-34:** register format and numbering checked | Five columns; R-33 is the highest row in effect, R-34 is unused |
| Traceability to the source capabilities | "Source" column |
| "Deferred to V2"; no assignment, opening or implementation implied | Disposition column; no package name in the row |
| References to the addendum and ED-024 | "Decision reference" |
| **Package Index:** Revision 8 not adopted; VI-001 neither assigned nor reserved | `PACKAGE_INDEX_IMPACT_NOTE_2026-12-17.md` |

**Corrections of §3.2:**

| # | Where it is met |
|---|---|
| 1 | Addendum A §6 and ED-024 "Context" base the deferral on the measurements of the tested model, `qwen2.5vl:7b`, on the Project Owner's PC. Neither makes a claim about other vision models |
| 2 | Both say that the game was simulated and that real games, OBS and editing programs were not tested |
| 3 | Addendum A, ED-024 and R-34 do not mention the 5,120 MiB limit and promise no safe operation |
| 4 | Addendum A §3 names seven A-4 R6 passages; A-4 R6 is not edited |
| 5 | Table above |
| 6, 7 | `PACKAGE_INDEX_IMPACT_NOTE_2026-12-17.md`; Addendum A §7 |

These corrections were already met, so the three documents for approval did not change.

## 5. Limit

This is the Architecture Authority's impact review. **It is not Project Owner approval.** It grants no G1 or G2 and authorizes no implementation.

## 6. Correction history

**2026-12-17, at the Project Owner's instruction:** the first version (SHA-256 `ddab70be2fee3d7104b36da95a40c3f1aafe36476ab629f62e8a59e74c8c5471`) quoted the Owner's instructions to Claude together with the ruling. They are removed, and the five decisions have their own section.

**2026-12-17, second correction:** the five decisions and the summary of corrections were added when the Project Owner supplied them. Previous version: SHA-256 `186f2e62f53f3900f488d8719c7e58caed3da14f02a730e9b29faba1e3bf29cd`.
