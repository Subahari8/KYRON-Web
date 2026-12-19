# Project Owner Decision Record: SY-004, MT-6 (2026-12-19)

**Recorded by:** Claude (A-6), at the Project Owner's instruction.

**Question put to the Owner:** "Do you accept MT-6 on this evidence, without another run?"
**Owner's answer (verbatim):** "Accept MT-6"

## Requirement (specification v0.1.0, section 20)
MT-6: read the summary in the feedback line after a day with at least one failed mission. Expected: "Readable; at most 3 titles". Covers AC-21 and S-R1.

## Result of the run at 13:01 (script `Invoke-MT6Demo_v3.ps1`, isolated test data)
- **Owner's observation:** expected text with only titles 1, 2 and 3: YES. Easy to read: YES.
- **Automated result: NOT VALID** ("The feedback line is partly hidden or off the screen."). This result is kept as it is and is not changed to PASS.
- Other automated findings: exact text; text 1055 x 16 in a box of 1152 x 16; not clipped; real data unchanged.

## Investigation
Classification B: measurement defect in the test script, no KYRON layout defect found. Only `on_screen` was false. That check also fails when the window is minimized, or when only empty space is off the screen. The script did not record which case applied, so the exact trigger is not known.

## Effect
MT-6 is ACCEPTED by the Project Owner on the evidence above. This is not acceptance of SY-004, and it authorizes no commit, closure or other gate.

Evidence: `manual_test_mt6_2026-12-19/evidence_run_130059/` (copies from the preserved test folder).
