# Project Owner Decision Record — SY-004 Owner Confirmations S-1 to S-4 (2026-12-18)

**Recorded by:** Claude (A-6), at the Project Owner's instruction. No signature or time is recorded because none was given; the existing KYRON records use the same form.
**Date of the decisions:** 2026-12-18.
**Source:** the Project Owner's instruction "SY-004 — Project Owner Approval Recording and G2 Readiness Preparation", §4.
**Points decided:** specification v0.1.0 §21.2 (SHA-256 `bad888ff…6adb`), as required by the Authority ruling (`AA_RULING_RECORD_SY-004_SPECIFICATION_v0.1.0_2026-12-18.md`).

## Decisions (verbatim)

~~~~text
S-1 — Exact wording
Approve the exact summary and briefing wording specified in §11.1 of Technical Specification v0.1.0.
Do not rewrite or improve the approved wording.

S-2 — Mission title selection
Approve the earliest three failed/interrupted mission titles chronologically by attribution time.

S-3 — Retention coverage indicator
Approve the `(at least)` marker when the retained history cannot establish complete daily counts.

S-4 — Display location
Approve using the existing generic feedback line.
No desktop UI modification is authorized.
~~~~

## What is now fixed for implementation

| S | Fixed by | Content |
|---|---|---|
| S-1 | Specification §11.1, word for word | Briefing frame `"{greeting}. KYRON is ready. {sentence} What are your plans for today?"`. Sentences: `Yesterday: {c} completed, {f} failed, {i} interrupted, {x} cancelled.` (+ `Failed or interrupted: "{t1}", …`), `Yesterday (at least): …`, `Yesterday: no missions recorded.`, `Yesterday's mission summary is unavailable.` Request texts: the same with `Today` / `Today (at least)`, plus `No missions recorded.` and `Today's mission summary is unavailable.` |
| S-2 | §11.2 | The earliest three, by `started_at` or else `created_at`; ties by mission id |
| S-3 | §8, §11.1 | `(at least)` after the day label, whenever the coverage rule can't establish completeness, also for zero counts |
| S-4 | §11.4 | The existing generic feedback line (`desktop/ui/main_window.py` line 210). **No desktop UI change** |
