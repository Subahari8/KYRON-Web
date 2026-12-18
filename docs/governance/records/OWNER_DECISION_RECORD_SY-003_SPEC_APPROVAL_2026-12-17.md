# Project Owner Decision Record — SY-003 Specification Approval (2026-12-17)

**Recorded by:** Claude, at the Project Owner's instruction. Claude records; it does not decide.

## 1. Project Owner's approval (verbatim)

```text
I approve SY-003 System Tray and Launch at Login specification v0.1.2, SHA-256:

351a45e567a7283297217622a0cac815fe3acbdd624dad0046213cafe05f4785

I also approve the MP-1 contract clarification, SHA-256:

00534e407f45157bf593d87ea752681e47844496979110d2608d94fc214b7830

I approve the specified wording of functionality-register row R-35.

This approval fixes the SY-003 package specification and scope. It does not grant G2 or authorize implementation.

Record my approval and prepare the G2 readiness package for Architecture Authority confirmation. Do not modify the approved specification without authorization. Do not commit, merge or push.
```

## 2. What is approved (hashes verified immediately before recording)

| Item | File in `KYRON_Review\M14_System_Tray_2026-12-17\` | SHA-256 |
|---|---|---|
| Specification **v0.1.2** | `SY-003_SPECIFICATION_DRAFT_v0.1.2.md` | `351a45e567a7283297217622a0cac815fe3acbdd624dad0046213cafe05f4785` |
| MP-1 contract clarification | `MP-1_CONTRACT_CLARIFICATION_SY-003_2026-12-17.md` | `00534e407f45157bf593d87ea752681e47844496979110d2608d94fc214b7830` |
| Register row R-35 | Specification §7.1, below | included above |

> | R-35 | Voice phrases for Windows start-up: "enable startup", "disable startup", "startup status" | ErenAI `eren.py` (command branches calling `enable_startup`, `disable_startup`, `startup_enabled`) | Not carried forward (replaced by the tray menu entry "Start with Windows") | M14-D7; SY-003 FR-ST-02, FR-ST-07; A-4 R6 §3 row 16 |

| Related | Reference |
|---|---|
| Request | `SPECIFICATION_APPROVAL_REQUEST_SY-003_2026-12-17.md` (`646308394a09686f1a0394f646c014e3bda820cf9d5928126824b6f329c51b65`) |
| Architecture Authority | APPROVED WITH REQUIRED CORRECTIONS; nine decisions and six corrections, applied in v0.1.2: `AA_RULING_RECORD_SY-003_2026-12-17.md` (`a6adf874b1228573644ee0ea3b167c5606d5ff2a635d42f52d8554b64836b274`) |
| G1 | `OWNER_DECISION_RECORD_SY-003_G1_2026-12-17.md` (`3e08c113dc93a0b921c318501a6baa016664c54b722b7b4bc30eb424c8782bef`) |

The approved files keep their "NOT APPROVED" and "NOT IN EFFECT" status lines unedited; **this record establishes the approval**, as for EX-004.

## 3. Effect

The specification fixes SY-003's scope (A-4 R6 §4.5), with the limitations in its §8. The MP-1 clarification and row R-35 are approved texts; they are placed in the repository with the implementation, after G2.

**Not authorized:** G2, implementation, test code, commit, merge, push, tag, release, package closure.
