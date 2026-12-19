# Owner Approval Record — Functionality Register Rows R-25 and R-26 (2026-12-19)

**Recorded by:** Claude (A-6). Not placed in the repository.

## 1. Project Owner's approval

| | Text |
|---|---|
| Question | "Do you approve register rows R-25 and R-26 exactly as proposed, so M7 can be put forward for closure?" |
| Answer (verbatim, 2026-12-19) | **"Approve both rows"** |

## 2. Approved rows (exact)

| R-25 | Saving and running arbitrary Blender Python scripts (`save_blender_script`, `run_blender_script`) | ErenAI `Engines/development_engine.py` (S-ERN-1) | Not carried forward (conflicts with the executor contract's fixed-command, data-API-only rules) | M7-D5 |
| R-26 | Creating `C:\Eren\…` and Google Drive workspace folders (`setup_eren_workspace`) | ErenAI `Engines/development_engine.py` (S-ERN-1) | Not carried forward (ADR-011 D9: runtime data under `%LOCALAPPDATA%\KYRON`; cloud deferred) | M7-D5 |

Both confirm the Owner's decision M7-D5 of 2026-12-11.

## 3. Register with the two rows

| File | SHA-256 |
|---|---|
| Present register, `docs/governance/FUNCTIONALITY_REGISTER.md` (unchanged) | `72f4587a5d881b5801fc57851786a8af75390e92d37db619cb2bd726f65bd8e6` |
| Prepared register, `FUNCTIONALITY_REGISTER_WITH_R-25_R-26_PROPOSED.md`: the present register plus these two rows after R-17, nothing else | `ce9407dbb87e947371c1dece9b0aa6a4a43279f00df5fbf30375a1790903b99e` |

**Placement in the repository: [pending the Owner's authorization].** The rows are approved; the register in the repository does not contain them yet.

## 4. Limits

This does not approve R-18 to R-24, close M7, or authorize placement, a commit, merge or push.
