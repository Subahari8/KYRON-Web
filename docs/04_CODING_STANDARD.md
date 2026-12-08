# KYRON_UNIFIED — Coding Standard

> **REVISED DRAFT — PENDING ARCHITECTURE AUTHORITY RE-REVIEW AND PROJECT OWNER APPROVAL**
>
> This document is not finalised, frozen, approved or binding. It does not satisfy the
> readiness item "Coding standards finalized" until the Project Owner approves it with a
> recorded version and SHA-256. It does not authorise UIK-001 implementation.
> It does not grant G1 or G2. It does not authorise any commit, merge or push.

## Document control

| Field | Value |
|---|---|
| Document | `docs/04_CODING_STANDARD.md` |
| Version | 0.3.5 (draft, revised) |
| Status | REVISED DRAFT — PENDING ARCHITECTURE AUTHORITY RE-REVIEW AND PROJECT OWNER APPROVAL |
| Prepared | 2026-12-07 (0.3.5 revision); 0.3.4 and 0.3.3 prepared 2026-12-07 and 2026-12-06 |
| Baseline | `KYRON_UNIFIED` HEAD `839095ae6968edb98b9924abf56b2712593d6e5c` |
| Supersedes in `KYRON_UNIFIED` | None (the file was absent on this baseline) |
| Structural base | External Draft 0.1.0, `0297eddea91cf57337820ae02ea0c179afec03f3edf388f28eab02434a6c9c8c` (not approved) |
| Revision basis | Draft 0.3.3 (`a81657a85f8f5cbeef51b44778e4aa226f2c02aee4cbd72190115eae70038ffa`), Draft 0.3.4 (`860bd5275d39529a3e6f1a05a8d8881fc866adf7b930316c290df2d1068e3709`) and the AA re-review report dated 2026-12-07 (decision: RETURN FOR REVISION, findings F-01 to F-10) |
| Architecture Authority review | 0.3.4 reviewed 2026-12-07 — RETURN FOR REVISION (F-01 to F-10). This 0.3.5 revision is pending re-review; the review does not approve the standard. |
| Project Owner approval | Not given |
| Implementation status | No package is authorised. `UIK-001` is a working label only |

---

## 0. How to read this draft

Every rule row carries a source tag. **Nothing in this draft is a new decision.** A
**[Draft disposition: CS-n]** is a recommendation for Architecture Authority review and Project
Owner approval, not a decision. Where a rule is restated, the cited source governs if the
wording differs. Where no authoritative decision exists, the topic is listed in §12 and no rule
is assumed.

| Tag | Meaning |
|---|---|
| **[Binding: source]** | Restates a rule in an approved source on this baseline. |
| **[Proposed: source]** | Taken from a draft with no approval record. Not binding until reviewed and approved. |
| **[Observed: repository]** | A factual property of this repository (configuration, file, installed tool). Not a rule until approved. |
| **[Draft disposition: CS-n]** | A disposition recommended in this draft for the named CS item. Not binding until Architecture Authority review and Project Owner approval. |
| **[Deferred: CS-n / D-n]** | No rule is adopted now. The item is recorded in §12.3 with its scope, reason, closure condition and target. Not binding. |
| **[Open CS-n]** | No authoritative decision exists. **Not used in 0.3.5:** every item has a proposed disposition in §12.2 or a deferred record in §12.3. Retained for traceability. |

---

## 1. Scope and status

### 1.1 Purpose

This document defines the coding rules for `KYRON_UNIFIED` implementation packages from
Phase 2 onward, once approved. It collects rules that already exist in approved sources,
records the repository conventions that are already in force, and identifies the topics
that still require a decision.

### 1.2 Requirement to finalise

**[Binding: A-4 §4.5 (V1 Freeze 1.4.0), lines 150 and 153; ED-011 as re-scoped by A-5 §1]**

- A finalised coding standard is a **G2 readiness item from Phase 2 onward**.
- Before Phase 2, Phase 0 and Phase 1 use the skeleton conventions (A-7, ADR-011 L55) and,
  for RT-001's relocation, RT-001's approved KPS non-functional requirements.
- The 1.3.0 interim rule (ED-011, RT-001 only) is **replaced for `KYRON_UNIFIED`** by the
  line above. It is not a precedent for any other package.

**Effective-status note — five distinct status questions.** These are recorded separately and
must not be conflated:

- **Governance adoption recorded.** `docs/governance/records/PHASE0_STEP_0.4_APPROVAL_RECORD_2026-12-06.md`
  lines 21–25 record ADR-011 Revision 2.4, V1 Engineering Freeze 1.4.0 (A-4 R6) as ED-013,
  governance adoption (A-5) as ED-014, and A-6 as ED-015, and state that they are "Recorded,
  and therefore in effect" (the record cites "Constitution §7.4"; the Constitution's operative
  rule is §7 item 4). Where this standard tags A-4 as binding, the tag rests on ED-013.
- **Architecture Authority review.** ED-014 records its own status as "Approved by the Project
  Owner: conditionally on 2026-12-05; condition (Architecture Authority review) reported closed
  and confirmed on 2026-12-06". The Architecture Authority's review text is not held in this
  repository; this standard relies on ED-014's recorded status, not on a review it has seen.
- **Owner approval.** The Owner's conditional approval of A-5 (2026-12-05) and the confirmation
  of the condition (2026-12-06) are recorded in ED-014. `A-5_ADOPTION_RECONCILIATION_R4.md`
  itself still carries a "PROPOSED" banner and lists pending items because the file is kept
  byte-identical; ED-014 and the Phase 0.4 approval record govern over that banner. The Phase 0.4
  baseline plan is corroborating evidence, not the approval instrument.
- **Remaining conditions and Phase 0 authorization.** Adoption recorded through ED-014 does not
  by itself close every A-5 §4/§5 item (for example, the ADR-001 and ADR-002 addenda remain
  pending) and does not authorize Phase 0. Phase 0 authorization is a separate Project Owner
  decision (A-5 §5, item 6) and is not granted by ED-014 or by this standard.
- **ADR-011 file banner and `[P]` labels.** `ADR-011-Unified-KYRON-Platform.md` still carries
  "PROPOSED — NOT IN EFFECT" (lines 3 and 21) and `[P]` annotations on D10, D11, D15 and D16.
  Those are pre-approval markers. The ADR's own convention (line 270) defines "Proposed now" as
  resolved by the ADR's text and effective only if the Project Owner approves ADR-011; the Owner
  did so (decision A-3), and the Phase 0.4 approval record (lines 21–26) records ADR-011
  Revision 2.4 as "Recorded, and therefore in effect". The Decision Log 1.7.0 ADR-011 entry also
  records the Owner approval and states that it takes effect when the entry is recorded. The file
  is kept byte-identical, so its banner and `[P]` labels remain in the text; the recorded
  approval, not the file banner, supplies the operative status. On that evidence the recorded
  approval makes the recorded ADR-011 decisions effective; this standard relies on D10, D11, D15
  and D16, and not on any item requiring separate approval or remaining deferred, including the
  open power-command mission classification (AA-04). See §13.2.

**Definition of "finalized" not yet fixed.** A-4 §4.5 line 150 requires a finalized
standard but does not define the term. This draft does not apply a definition; §12.1 states
a proposed finalization policy, submitted for approval and not applied here.

### 1.3 Phase boundary

**[Binding: A-4 §4.5, §4.6; A-5 §1 row ED-011]**

- Phase 0 Step 0.4 is complete, as recorded in the Phase 0.4 approval record. Completion of
  Step 0.4 does **not** by itself grant Phase 0 authorization; Phase 0 authorization remains a
  separate Project Owner decision (A-5 §5, item 6) and is not granted by this standard.
- Phase 1 is governed by its own approvals. RT-001 was relocated in Phase 1 under RT-001's KPS
  non-functional requirements. This standard does **not** retroactively re-open, re-review or
  restyle RT-001.
- This standard applies to packages whose G2 is granted from Phase 2 onward, including the
  proposed `UIK-001` and the planned RT-004. Naming `UIK-001` here identifies the proposed
  first area-2 package; it does not authorize it.

### 1.4 Prior documents and their status

| Document | Location | Bytes | SHA-256 | Approval record on this baseline |
|---|---|---|---|---|
| Draft 0.1.0 (structural base) | `C:\Users\Admin\Documents\Desktop  KYRON\KYRON-main-integration-20261204\docs\04_CODING_STANDARD.md` | 21,410 | `0297eddea91cf57337820ae02ea0c179afec03f3edf388f28eab02434a6c9c8c` | None |
| Historical 1.0 "LOCKED" (reference only) | `C:\Users\Admin\Documents\KYRON_UNIFIED_SOURCES\KYRON_untracked_2026-12-05\docs\04_CODING_STANDARD.md` | 5,372 | `ab057f099c62830e32abbd6ba52e495180a85a368cb1cdbb9760157a802ad70b` | None |

Draft 0.1.0 was written against the original checkout, not against this repository. Its
paths, version references and layer model are re-based in this revision. The historical
1.0 document is **not** used as a structural base: its "LOCKED" status has no approval
record, its bullet glyphs are corrupted, and it predates ADR-011's layer rules. It is retained
as reference only; this draft does not formally retire it, because retirement is a separate
governance action (CS-2a / D-8).

`docs/02_ENGINEERING_RULES.md` is absent on this baseline and is not a cited binding source.
This draft records that absence as Not Applicable (CS-2b); it does not defer or adopt the absent
file.

### 1.5 Precedence

**[Binding: Constitution §2 L24–31]**

Constitution §2 ranks its sources in this order: (1) the Constitution; (2) approved ADRs (as
amended by approved addenda) and approved decision records, within their stated scope; (3)
engineering governance documents — V1 Engineering Freeze, Definition of Done, Review Checklist,
KPS template, Codex prompt template and Architecture Decision Log; (4) package specifications
and package records. Constitution §2's rank-3 list does not name the Coding Standard. This
standard treats itself, once approved, as an engineering governance document at rank 3 under
Constitution §4's governance-document approval path; that classification is an interpretation
submitted for the Project Owner's confirmation at approval, not a settled restatement of §2.
Where a lower-ranked document conflicts with a higher-ranked one, the higher-ranked document
governs and the conflict is reported for correction (Constitution §2 L31). A package
specification may add stricter package-specific requirements that do not conflict, but it may
not override the Constitution, an approved ADR or decision record, V1 Freeze 1.4.0 or this
standard. This standard does not amend architecture, scope or package IDs. **[Binding: A-4 §4.3]**

### 1.6 What this draft does not do

It does not authorise implementation, grant G1 or G2, approve `UIK-001`, modify application
source, or approve its own final contents.

---

## 2. Language, runtime and toolchain

| Rule | Source |
|---|---|
| Code is Python 3.12.10 compatible. | **[Binding: A-4 §4.2 L109; A-7 (Decision Log ED-016 L837)]**; **[Observed: `.venv` reports 3.12.10]** |
| PyQt6 is the approved GUI toolkit. | **[Binding: ADR-011 D6 L83; A-4 §4.2 L109; A-7 (Decision Log ED-016 L837)]** |
| pytest is the approved test framework. | **[Binding: A-4 §4.2 L109; A-7 (Decision Log ED-016 L837)]** |
| The repository declares `PyQt6>=6.7,<7` and `pytest>=8,<9` as compatibility ranges. | **[Observed: `requirements.txt` L1; `requirements-dev.txt` L2; CS-3b Resolved by Verified Observation]** — these ranges are repository configuration that record the tested-compatible range; they are not a fixed dependency policy. A change to a range is a repository configuration change, not a new dependency, and no approved source fixes a separate procedure for it; a material change to a dependency constraint nonetheless remains a material decision under Constitution §4 L64, L66 and needs the Owner's explicit approval before it takes effect. A compatibility rationale for a range is a draft expectation (CS-3b), not a binding requirement. |
| pytest configuration: `minversion = "8.0"`, `testpaths = ["tests"]`, `pythonpath = ["."]`. | **[Observed: `pyproject.toml`]** |
| No new third-party dependency is added by a package without a recorded need. | **[Binding: A-4 §4.2 L109]** — this line restates the V1 Freeze wording only. It does not fix who records the need or require the approved specification to name the dependency; those are review practice, not part of the cited binding line. Adding or removing a third-party dependency is a material decision under Constitution §4 L64, L66 and requires the Owner's explicit approval before it takes effect. |
| Adding a formatter, linter or type checker is a dependency decision, not a coding rule this draft may create. | **[Deferred: CS-4 / D-4; CS-6 / D-5]** |

---

## 3. Naming, layout and formatting

### 3.1 Naming

| Rule | Source |
|---|---|
| Python package directories are lowercase; this is decision A-7. | **[Binding: A-7 (Decision Log ED-016 L837); ADR-011 L55]** |
| Classes: `PascalCase`. Functions, methods and variables: `snake_case`. Constants: `UPPER_CASE`. Private members: leading underscore. | **[Deferred: CS-11 / D-12]** — conventional identifier casing recommended for adoption; A-7 does not establish identifier casing, so no rule is adopted in 0.3.5 and this remains non-binding until AA review and Owner approval |
| The review checks that naming conventions are followed. | **[Binding: Review Checklist §4]** — a review criterion, not the source of the conventions |
| Internal naming inside an approved scope may be decided by the Architecture Authority; the decision takes effect when recorded and remains subject to the Project Owner's final approval authority, which may confirm, amend or override it. Public interface names are fixed by the approved specification. | **[Binding: Constitution §4 L54, L64, L66]** |

### 3.2 File layout

| Rule | Source |
|---|---|
| Order: module docstring, `from __future__ import annotations`, standard-library imports, third-party imports, KYRON imports, constants, classes, functions, guarded entry point. | **[Proposed: Draft 0.1.0 §3.2; observed in RT-001 modules]** |
| One module has one responsibility; one class has one responsibility. | **[Proposed: Draft 0.1.0 §3.2]** |

### 3.3 Formatting and hygiene

| Rule | Source |
|---|---|
| No TODO comments, no dead code, no commented-out code, no debug output, no temporary files. | **[Binding: Definition of Done §3, §6; Review Checklist §4]** |
| FIXME comment markers (policy question). | **[Deferred: CS-16 / D-2]** — no rule is adopted in 0.3.5. The Definition of Done names TODO only (DoD §3 L84); the Review Checklist names TODO only (§4 L124); no approved source prohibits FIXME. Whether FIXME is prohibited, permitted with a tracking reference, or left to review is recorded as a policy decision in §12.3, D-2. |
| Code is formatted consistently. | **[Binding: Definition of Done §3]; [Deferred: CS-4 / D-4]** — no formatter is configured; applied by review judgment. This draft recommends no mandatory formatter or linter for V1 |
| No formatter, linter, line-length or quote-style rule is configured in this repository. None is created here. | **[Observed: no `ruff.toml`, `setup.cfg`, `tox.ini`, `.editorconfig`]**; **[Deferred: CS-4 / D-4]** — `mypy.ini` is absent; the type-checker question is addressed in §4 (CS-6) |

### 3.4 Line endings and encoding

| Rule | Source |
|---|---|
| Git stores and checks out every tracked file byte for byte; recorded SHA-256 hashes therefore match in every clone. | **[Binding: Phase 0.3 record L3 (Owner approval of E-1(a)) and L38; Phase 0.3 plan E-1(a); `.gitattributes` `* -text`]** |
| The system Git setting `core.autocrlf=true` does not apply to this repository because `* -text` is active. | **[Observed: Phase 0.3 record L38; `git config --show-origin`]** |
| No end-of-line normalisation is applied to tracked files. | **[Binding: same]** |
| No approved project policy fixes a character encoding for documentation or non-Python files. Python 3 source files default to UTF-8 under the language (PEP 3120), which is a language property, not a project decision. UTF-8 is observed for the files created in Phase 0.3; it is not thereby a project-wide rule. | **[Observed: Phase 0.3 record L20; Python 3 language default (PEP 3120)]; [Deferred: CS-5 / D-1]** |

The line-ending rule is resolved by citation and verified observation. Character encoding is not
resolved at project level: no approved source fixes an encoding for documentation and non-Python
files, and the Python 3 UTF-8 source default (PEP 3120) is a language property rather than a
project policy. The encoding question is recorded as Deferred D-1 in §12.3. No additional
encoding rule is adopted by this draft.

---

## 4. Type annotations

| Rule | Source |
|---|---|
| Type hints are complete. | **[Binding: Definition of Done §3]** — the binding wording is exactly "Type hints complete". **[Deferred: CS-6 / D-5]** — the proposed scope "public callables and module-level data" is an interpretation, not part of DoD §3; it is applied by review judgment, and no checker is configured. |
| `from __future__ import annotations` is used; `TYPE_CHECKING` guards import-only cycles. | **[Proposed: Draft 0.1.0 §4; observed in RT-001 modules]** |
| `Any` is used only with a stated reason. | **[Proposed: Draft 0.1.0 §4]** |
| No static type checker is installed or configured (`mypy.ini` is absent and `pyproject.toml` has no checker section); none is required by this draft. | **[Observed: `mypy.ini` absent; no checker configuration]; [Deferred: CS-6 / D-5]** — type hints remain expected under Definition of Done §3, applied by review judgment |

---

## 5. Imports and module boundaries

| Rule | Source |
|---|---|
| Layer direction: `desktop → eren → integrations → shared`. | **[Binding: ADR-011 D4 L59-68; A-4 §4.2 L109]** |
| `desktop` may import `eren` only through the facade (`eren.core`); the exact facade module is narrowed by the first ER package specification (validator line 41, provisional). It may import `shared`; never `integrations`. | **[Binding: ADR-011 D4; validator V-2]** |
| `eren` never imports `desktop` and never imports Qt. | **[Binding: ADR-011 D4; validator V-3]** |
| `integrations` imports `shared` only; never `desktop` or `eren`. | **[Binding: ADR-011 D4; validator V-4]** |
| `shared` imports only the standard library and `shared` itself. | **[Binding: ADR-011 D4; validator V-5]** |
| `bpy`, `bmesh` and `mathutils` are imported only inside the Blender add-on directory. | **[Binding: ED-006; validator V-6, line 43]** |
| No circular dependencies. | **[Binding: Definition of Done §2]** |
| Import order: standard library, third-party, KYRON; absolute imports; no wildcard imports. | **[Proposed: Draft 0.1.0 §5]** |

---

## 6. Architecture and dependency rules

| Rule | Source |
|---|---|
| Dependency injection is mandatory; no subsystem instantiates unrelated services directly. | **[Binding: ED-002; A-4 §4.4]** |
| The repository layout is frozen as ADR-011 D3; ED-003 is superseded for `KYRON_UNIFIED`. | **[Binding: A-4 §4.3; A-5 §1 row ED-003]** |
| One package per implementation cycle; each package needs an approved specification before G2. | **[Binding: A-4 §4.5; V1 Freeze rules 1–2]** |
| No architecture change without an ADR. | **[Binding: V1 Freeze rule 6; Constitution §4 L61]** |
| Dependencies are satisfied before implementation. | **[Binding: V1 Freeze rule 10; Definition of Ready]** |
| No UCP, event bus, registry framework, plugin system or cloud service in V1 unless a V1 feature demonstrably needs one and the Project Owner approves. | **[Binding: ADR-011 D7 L85]** |
| Mission state is owned by `eren/execution`; `desktop/mission_manager` holds presentation only. | **[Binding: ADR-011 D10]** |
| Executors live in `eren/engines`; adapters live in `integrations`; the two are not merged. | **[Binding: ADR-011 D11]** |
| Reference source is reworked, never migrated wholesale, and every module carries a provenance record. | **[Binding: ADR-011 D2 L41; A-4 §4.8 rule 11 L213]** |
| The desktop design system (tokens, theme, stylesheet, icons, animations) is owned by `desktop/ui`. | **[Binding: A-4 §3 area 2 L51, L56; ADR-011 D3 (layout); D6 (UI retention)]** — ownership is architectural; A-4 §3 line 51 states that architectural support does not authorize implementation, which remains gated by the package's G1/G2 and approved specification |
| Detailed QSS and UI-structure conventions belong in a separate design-system document owned by `desktop/ui`, not in this standard. | **[Deferred: CS-9 / D-3]** — this standard keeps only the architectural ownership rule; the design-system document is not created or approved by this draft |

**D15 threading — canonical source.** ADR-011 D15 (lines 188–207) is the canonical threading
model. This standard does not restate or extend it; packages comply with D15 as written.
Whether a compliance checklist item is added here is recorded as Deferred D-9 in §12.3
(scope, reason, closure and target); no new threading rule is imposed. The binding force of D15
and D16 rests on ADR-011 Revision 2.4 as recorded by the Phase 0.4 approval record; the ADR
file's draft banner and `[P]` annotations are addressed in §1.2 and §13.2.

**Validator scope.** `tools/architecture_validator.py` enforces V-2–V-7, including the layer
direction and the secret-literal rule. Its docstring (line 16) states that it does not check
dynamic imports, D11's finer adapter rules, D15/D16, or `main.py`; those remain review-based.
See §8 and Deferred D-10.

---

## 7. Errors and logging

### 7.1 Error handling

| Rule | Source |
|---|---|
| Errors are never silently ignored; no bare `except`. | **[Proposed: Draft 0.1.0 §7.1]; [Deferred: CS-10 / D-11]** |
| Each exception type lives in the module that owns the failure, not in a generic error package. | **[Proposed: generalised from RT-001 FR-024, `01_REQUIREMENTS.md` L33]; [Deferred: CS-10 / D-11]** |
| No class shadows a Python built-in exception. | **[Proposed: generalised from RT-001 decision E-1]; [Deferred: CS-10 / D-11]** |
| No project-wide exception hierarchy is imposed. A package may define local exception types under the rules above; shared types require a recorded decision. | **[Deferred: CS-10 / D-11]** — this draft does not create a global hierarchy |

### 7.2 Logging

| Rule | Source |
|---|---|
| `eren`, `integrations` and `shared` log through standard-library named loggers: `logging.getLogger(__name__)`. | **[Binding: ADR-011 D16 L209]** — `desktop` is outside this rule and uses RT-001's `LogManager` (D16; D4). |
| Never import RT-001's `LogManager` from `eren`, `integrations` or `shared`. | **[Binding: ADR-011 D16; D4]** |
| Never add or remove handlers, change levels or formatters, or call `logging.basicConfig` outside `LogManager`. | **[Binding: ADR-011 D16]** |
| `LogManager`, composed by `ApplicationContext`, configures handlers once, centrally. | **[Binding: ADR-011 D16 L209]**; ADR-009 L132-149 records the lifecycle trace |
| Logs never contain secrets, conversation text, memory contents or screen images. | **[Binding: ADR-011 D16; D9]** |
| No `print()` in production code. | **[Proposed: Draft 0.1.0 §7.2]** |
| Logger naming, level policy and message format beyond the above remain review judgment unless a package specification fixes them. | **[Deferred: CS-10 / D-11]** |

---

## 8. Testing and validation

| Rule | Source |
|---|---|
| Every package requires testing. | **[Binding: V1 Freeze rule 3]** |
| Unit tests are required; integration tests are required where required by the package specification; edge cases are covered; existing tests still pass; manual verification is completed. | **[Binding: Definition of Done §4; Review Checklist §6]** — the binding wording is "where required". That the package specification determines whether integration tests are required is a draft interpretation for AA confirmation; this draft does not define a separate "layers meet" trigger. |
| Tests live under `tests/` and run with pytest as configured in `pyproject.toml`. | **[Observed: `pyproject.toml`]** |
| Qt tests use the shared offscreen helper `tests/qt_app.py`. | **[Observed: `tests/qt_app.py` sets `QT_QPA_PLATFORM=offscreen`]** |
| No additional Qt test plugin (for example pytest-qt) is required for V1. | **[Deferred: CS-12 / D-6]** — none is configured; the shared offscreen helper is retained |
| The architecture validator passes on the package's recorded baseline commit, with the output recorded. | **[Binding: A-4 §4.5 L147]** — the validator does not check dynamic imports, D11's finer adapter rules, D15/D16, or `main.py` (validator docstring line 16). Those remain review-based. |
| Results are reported only from executed runs. | **[Binding: A-4 §4.6 step 6]**; the Definition of Done §7 lists Test Results as a deliverable |
| No mandatory coverage threshold or coverage tool is adopted for V1; test naming and per-package fixture conventions remain review judgment. | **[Deferred: CS-12 / D-6]** |

---

## 9. Maintainability and documentation

| Rule | Source |
|---|---|
| Public APIs are documented. | **[Binding: Definition of Done §3, §5; Review Checklist §5]** |
| Methods stay focused; no duplicated logic. | **[Binding: Review Checklist §4]** |
| Docstrings describe purpose, parameters, returns and raised exceptions for public classes and functions. | **[Proposed: Draft 0.1.0 §9]; [Deferred: CS-11 / D-12]** |
| Comments explain why, not what. | **[Proposed: Draft 0.1.0 §9]** |
| Docstring formatting style and field layout are left to review judgment; no style (for example Google, NumPy or Sphinx) is mandated. | **[Deferred: CS-11 / D-12]** |
| No measurable performance threshold is adopted for V1; performance is assessed by review judgment per Review Checklist §9. A package specification may set a threshold where a feature requires one. | **[Deferred: CS-13 / D-7]** |

---

## 10. Review and acceptance

| Rule | Source |
|---|---|
| Every package requires review and must satisfy the Definition of Done. | **[Binding: V1 Freeze rules 4–5]** |
| The Architecture Authority performs the Architecture, Documentation, Code and Testing reviews on the evidence package. | **[Binding: A-4 §4.7; Q-A4-9]** |
| Merge only when the Definition of Done passed, no Critical or Major findings remain, and the Owner explicitly authorised the merge. | **[Binding: Definition of Done §10; A-4 §4.7]** |
| A package enters implementation only when the Definition of Ready is met. | **[Binding: Definition of Done, Definition of Ready L179-191]** |
| Review Checklist 1.1.0 is the adopted review process on this baseline: `docs/governance/06_REVIEW_CHECKLIST.md`, 5,926 bytes, SHA-256 `30cb90f229a0325d29495b74054e530913f25ea8065764b5f115d0a00a88335c`. It was approved by the Project Owner on 2026-12-04; A-4 §4.2 L113 adopts it; the Phase 0.1 approval record (item 1) confirms this hash as the authoritative copy; the Phase 0.4 baseline record §2 lists it among the confirmed copies from S-KYR-1. | **[Binding: A-4 §4.2 L113; A-5 §1 row Review Checklist]; [Record: Phase 0.1 approval record item 1; Phase 0.4 baseline record §2; Phase 0.4 baseline plan L32]** |
| The implementing agent reads documentation first, implements only the approved package, and reports files created and modified, integration points and items needing manual review. | **[Proposed: Draft 0.1.0 §10; partly covered by Definition of Done §7]** |

---

## 11. Exceptions and change control

| Rule | Source |
|---|---|
| This standard takes effect only after Architecture Authority review and explicit Owner approval. | **[Binding: Constitution §4 row "Governance documents"; §5]** |
| The approved version and SHA-256 are recorded when the Owner approves the standard. | **[Record: Phase 0.4 approval record §1/§3; A-4 §4.6 step 3]** — a recording practice, not a separate Constitution §4/§5 requirement. |
| Later changes follow the same path before they take effect. | **[Binding: Constitution §4, §5]** |
| A package-specific exception requires explicit Owner approval. | **[Binding: Constitution §4 L62, L66; §5]** — a material decision requires the Owner's explicit approval before it takes effect, and the default approver is the Owner. |
| The exception is recorded in the package's decision record with scope, reason, impact/risk, mitigation and the Owner approval. | **[Deferred: CS-15 / D-13]** — this is a proposed record format; no approved source fixes it, and no broader exception process is created |
| A deviation from an approved specification found during implementation stops the work; a revised specification is reviewed and approved again, and a new G2 is required. | **[Binding: A-4 §4.5 L135]** |
| Within an approved scope, the Architecture Authority may independently decide only internal implementation details, internal naming and non-behavioural refactoring; it must not independently change architecture boundaries, public interfaces, dependencies, security, safety, scope, acceptance criteria, governance or implementation authorization, and its decisions remain subject to the Project Owner's final approval authority. | **[Binding: Constitution §4 L54, L64, L66]** |

---

## 12. CS decisions and dispositions

The CS items are recorded here. A **proposed disposition** is this draft's recommendation for
Architecture Authority re-review and Project Owner approval; it is not final and closes nothing.
§12.2 is the final-disposition register; §12.3 records every deferred item with its scope,
reason, closure condition and target.

| ID | Topic | Proposed disposition in 0.3.5 | Basis and remaining question |
|---|---|---|---|
| CS-1 | RT-001 transition | **Resolved by Citation** | A-4 §4.5 L150/L153 (in effect as ED-013) replaces the interim rule; the standard applies from Phase 2. RT-001 is not re-opened. |
| CS-2a | Historical 1.0 "LOCKED" document | **Deferred (D-8)** | Historical 1.0 "LOCKED" is retained as reference only and is not adopted; formal retirement is a separate governance action, recorded as Deferred D-8. |
| CS-2b | Absent `docs/02_ENGINEERING_RULES.md`; authority of Draft 0.1.0 | **Not Applicable** | The engineering-rules file is absent on this baseline and is not a cited source. Draft 0.1.0 has no approval record and is used only as a structural base (§1.4, §14). Neither supplies a rule, so no disposition of a rule is required; this is a verified repository and provenance fact. |
| CS-3a | Toolkit selection (Python 3.12.10, PyQt6, pytest) | **Resolved by Citation** | A-4 §4.2 L109 (engineering freeze), A-7 (ED-016 L837). |
| CS-3b | Dependency ranges (`PyQt6>=6.7,<7`, `pytest>=8,<9`) | **Resolved by Verified Observation** | The ranges are repository configuration in `requirements.txt` L1 and `requirements-dev.txt` L2; they record the tested-compatible range and are not a fixed dependency policy. A range change is a configuration change; a compatibility rationale is a draft expectation, not a binding requirement. |
| CS-4 | Formatting tools | **Deferred (D-4)** | No mandatory new formatter or linter is introduced for V1. "Code formatted consistently" remains review judgment (DoD §3). Line length, quote style and any future formatter are recorded in D-4; adding a tool is a dependency decision. |
| CS-5 | Encoding and line endings | **Line endings: Resolved by Citation; Encoding: Deferred (D-1)** | `.gitattributes` `* -text`, approved as Phase 0.3 plan E-1(a) and recorded at Phase 0.3 record L38, makes Git store and check out every tracked file byte for byte. The system setting `core.autocrlf=true` no longer applies to this repository. No approved project policy fixes an encoding for documentation or non-Python files; Python 3 source files default to UTF-8 as a language property (PEP 3120); UTF-8 is observed for the Phase 0.3 files. See D-1. |
| CS-6 | Type checking | **Type hints: Binding; Checker/strictness: Deferred (D-5)** | The binding rule is DoD §3 "Type hints complete". The scope "public callables and module-level data" is a draft interpretation (CS-6), not part of DoD §3. No static type checker is installed or required; checker selection and strictness are recorded in D-5. |
| CS-7 | Reference reuse | **Resolved by Citation** | ADR-011 D2 L41 and A-4 §4.8 rule 11 L213 (both in effect) apply project-wide: reuse, rewrite, combine, split or exclude, with provenance. |
| CS-8 | Layer model | **Resolved by Citation** | ADR-011 D4 L59-68 (in effect) defines four layers; validator V-2–V-7 enforce the layer and secret rules. The validator does not check D11's finer adapter rules, D15/D16 or `main.py` (validator L16); those remain review-based (D-10). |
| CS-9 | UI and QSS rules | **Ownership: Binding; Detailed UI conventions: Deferred (D-3)** | A-4 §3 area 2 and ADR-011 D3 (layout) establish `desktop/ui` ownership; D6 records the UI retention basis. Detailed QSS and UI-structure conventions belong in a separate design-system document, recorded in D-3; it is not created or approved by this draft. |
| CS-10 | Errors and logging conventions | **D16 logging: Binding; Non-D16 error rules: Deferred (D-11)** | ADR-011 D16 is binding. The error-handling rules in §7.1 are proposals from Draft 0.1.0 and RT-001; no project-wide exception hierarchy is imposed. Their adoption is recorded in D-11. |
| CS-11 | Naming and docstrings | **Lowercase package names: Binding; Identifier casing/docstrings: Deferred (D-12)** | Lowercase package names are Binding via A-7 (ED-016 L837). Conventional identifier casing and docstring content rules are recommendations from Draft 0.1.0, recorded in D-12. Docstring formatting style is review judgment. |
| CS-12 | Testing conventions | **Observed pytest configuration: Resolved by Verified Observation; Plugin/coverage: Deferred (D-6)** | pytest with the `pyproject.toml` configuration, the offscreen helper `tests/qt_app.py` and "results only from executed runs" are binding or observed. No pytest-qt plugin and no coverage threshold are required; recorded in D-6. |
| CS-13 | Performance | **Deferred (D-7)** | Review judgment applies to V1 performance; no measurable threshold is adopted. A package specification may set a threshold where a feature requires one; recorded in D-7. |
| CS-14 | Review Checklist location | **Resolved by Citation** | Review Checklist 1.1.0 is at `docs/governance/06_REVIEW_CHECKLIST.md`, SHA-256 `30cb90f229a0325d29495b74054e530913f25ea8065764b5f115d0a00a88335c`; it was approved by the Owner on 2026-12-04; A-4 §4.2 L113 adopts it; the Phase 0.1 approval record item 1 confirms this hash as the authoritative copy; the Phase 0.4 baseline record §2 lists it among the confirmed S-KYR-1 copies. No unresolved evidence remains. |
| CS-15 | Exception procedure | **Owner approval requirement: Binding; Record format: Deferred (D-13)** | Constitution §4 requires explicit Owner approval of a material exception. The five-part record format (scope, reason, impact/risk, mitigation, approval) is a draft format from this standard, recorded in D-13; no broader exception process is created. |
| CS-16 | Comment markers (FIXME) | **Deferred (D-2)** | DoD §3 L84 and Review Checklist §4 L124 name TODO only; no approved source prohibits FIXME. The policy question is recorded in D-2 with scope, reason, closure and target. No FIXME rule is adopted in 0.3.5. |

No item is marked **Open** or **Unresolved**. A **Deferred** item imposes no rule and does not make
the deferred practice mandatory. No CS item is marked closed or approved. Where an item has more
than one disposition, §12.2 records it as subitems (CS-2a/b, CS-3a/b, CS-5a/b, CS-6a/b, CS-9a/b,
CS-10a/b, CS-11a/b, CS-12a/b/c and CS-15a/b). This table groups some of them for overview; §12.2 is
the disposition register.

### 12.1 Finalization policy — proposed, not applied

A-4 §4.5 line 150 requires a "finalized standard" but does not define the term. The following
policy is proposed for AA review and Owner approval; it is **not applied in 0.3.5** and closes
no item.

1. **Final disposition for every item.** Before the standard can be finalized, every CS item
   must have a written final disposition in the §12.2 table. Each entry must record:
   - the item ID and the rule or question;
   - one disposition: **Binding**, **Resolved by Citation**, **Resolved by Verified
     Observation**, **Deferred**, **Rejected** or **Not Applicable**;
   - the exact governing source (document, version, clause or line, and SHA-256 where the
     source is a file) or the independently reproducible repository fact;
   - for **Deferred**, the scope of the deferral, the reason no rule is adopted now, the
     affected phase or package, and the evidence or decision that would close it;
   - for **Rejected** and **Not Applicable**, the reason.
   
   An entry may satisfy the source-hash and deferred-scope elements by explicit cross-reference
   to the named §13 row and the corresponding §12.3 record, provided the cross-reference
   identifies the source and the deferred item unambiguously.
2. **Evidence standard.** A citation must be to an approved source that is in effect on the
   recorded baseline. A verified observation must be reproducible from the repository at that
   baseline. A draft, a plan, a superseded file, or a document whose approval record is absent
   does not satisfy this standard. A repository fact becomes a rule only through the Owner's
   approval in step 4.
3. **Architecture Authority technical disposition.** The AA reviews the evidence and records a
   disposition for each item in §12.2. The AA's disposition is a technical recommendation: it
   does not make a rule binding, does not close the item, and does not grant G1, G2 or
   implementation authorization.
4. **Project Owner approval.** The Project Owner approves the standard as a whole, including
   §12.2 and every disposition, with the version and SHA-256 recorded. This approval is the
   governance-document approval under Constitution §4 (row "Governance documents") and §5; it
   is the only step that makes the standard effective. The Owner may approve, approve with
   changes, or reject, and may confirm, amend or override any AA disposition (Constitution §4
   L54, L66).
5. **Recording.** The approved version, SHA-256 and the §12.2 table are recorded in this
   document's change log and, where the decision is material, in the Architecture Decision Log
   (Constitution §4 row "Governance documents"; §7 item 4). The change-log entry must identify
   the approved SHA-256 and point to §12.2.
6. **Effect of dispositions.** A rule is mandatory only if its final disposition is **Binding**.
   A **Resolved by Citation** item is mandatory only to the extent the cited source is
   mandatory. A **Resolved by Verified Observation** item is mandatory only as approved by the
   Owner in step 4. A **Deferred** item imposes no rule and does not block finalization only if
   its scope, reason and closure condition are recorded and the Owner approves the deferral. A
   **Rejected** item imposes no rule. A **Not Applicable** item imposes no rule.
7. **No item closed before approval.** No CS item is closed, and the standard is not finalized,
   until steps 1–5 are complete and the Owner's approval is recorded. An AA review, a draft
   disposition, a change-log entry, or the appearance of a rule in this draft does not close an
   item or make it binding.
8. **Re-review trigger.** If a cited source is amended, superseded, or found not to be in
   effect, the affected disposition returns to the AA for re-review before the standard is
   relied on.

### 12.2 Final disposition register — proposed, pending AA re-review and Owner approval

Every row is a **proposal** in 0.3.5. No row is a final disposition, no row closes an item, and
the Owner approval reference is pending for every row. Where a governing-source cell names a
source recorded in §13, the SHA-256 in §13 applies by reference; where a deferred-scope cell names
D-n, the full scope, reason, closure condition and target in the §12.3 row for D-n apply by
reference (§12.1 step 1).

| ID | Rule/question | Proposed final disposition | Governing source / verified observation | Deferred scope and closure condition | Owner approval reference |
|---|---|---|---|---|---|
| CS-1 | RT-001 transition | Resolved by Citation | A-4 §4.5 L150, L153 (ED-013); A-5 §1 row ED-011 | — | Pending — not granted |
| CS-2a | Historical 1.0 "LOCKED" | Deferred (D-8) | External historical file only; reference status recorded in §1.4 and §14 | D-8 | Pending — not granted |
| CS-2b | Absent `02_ENGINEERING_RULES.md`; Draft 0.1.0 authority | Not Applicable | File absent at baseline and not cited; Draft 0.1.0 has no approval record and is used only as a structural base (§1.4, §14) | — (reason recorded) | Pending — not granted |
| CS-3a | Python/PyQt6/pytest selection | Resolved by Citation | A-4 §4.2 L109; A-7 (ED-016 L837) | — | Pending — not granted |
| CS-3b | Dependency ranges `PyQt6>=6.7,<7`, `pytest>=8,<9` | Resolved by Verified Observation | `requirements.txt` L1; `requirements-dev.txt` L2; ranges are repository configuration, not fixed policy | — | Pending — not granted |
| CS-4 | Formatter, line length and quote style | Deferred (D-4) | DoD §3; no formatter configuration in the repository | D-4 | Pending — not granted |
| CS-5a | Line endings | Resolved by Citation | Phase 0.3 record L3 (Owner approval of E-1(a)) and L38; Phase 0.3 plan E-1(a); `.gitattributes` `* -text` | — | Pending — not granted |
| CS-5b | Project character encoding for documentation and non-Python files | Deferred (D-1) | No approved project encoding source; Python 3 source default is UTF-8 (PEP 3120); Phase 0.3 record L20 is an observation | D-1 | Pending — not granted |
| CS-6a | Type hints complete | Binding | DoD §3 "Type hints complete" | — | Pending — not granted |
| CS-6b | Static type checker and strictness | Deferred (D-5) | No checker configuration; `mypy.ini` absent | D-5 | Pending — not granted |
| CS-7 | Reference reuse and provenance | Resolved by Citation | ADR-011 D2 L41; A-4 §4.8 rule 11 L213 | — | Pending — not granted |
| CS-8 | Four-layer model and validator enforcement | Resolved by Citation | ADR-011 D4 L59-68; validator V-2–V-7 (L6-11), L16 | — | Pending — not granted |
| CS-9a | `desktop/ui` design-system ownership | Binding | A-4 §3 area 2 L51, L56; ADR-011 D3 (layout); D6 (UI retention) | — | Pending — not granted |
| CS-9b | QSS, theme, icon and UI-structure conventions | Deferred (D-3) | No design-system document created or approved | D-3 | Pending — not granted |
| CS-10a | D16 logging rules | Binding | ADR-011 D16 L209; D4 | — | Pending — not granted |
| CS-10b | Non-D16 error-handling rules | Deferred (D-11) | Draft 0.1.0 §7.1; RT-001 FR-024 L33 (proposed) | D-11 | Pending — not granted |
| CS-11a | Lowercase package names | Binding | A-7 (ED-016 L837); ADR-011 L55 | — | Pending — not granted |
| CS-11b | Identifier casing and docstring content rules | Deferred (D-12) | Draft 0.1.0 §9 (proposed); Review Checklist §4 L121 is a criterion | D-12 | Pending — not granted |
| CS-12a | pytest configuration and offscreen helper | Resolved by Verified Observation | `pyproject.toml`; `tests/qt_app.py` (hashes in §13.3) | — | Pending — not granted |
| CS-12b | Results reported only from executed runs | Binding | A-4 §4.6 step 6; Definition of Done §7 | — | Pending — not granted |
| CS-12c | pytest-qt plugin and coverage threshold | Deferred (D-6) | No plugin or coverage configuration | D-6 | Pending — not granted |
| CS-13 | Performance thresholds | Deferred (D-7) | Review Checklist §9; no threshold adopted | D-7 | Pending — not granted |
| CS-14 | Review Checklist authoritative copy | Resolved by Citation | A-4 §4.2 L113; A-5 §1 row Review Checklist L28; Phase 0.1 approval record item 1 L24; Phase 0.4 baseline record §2; Review Checklist L12 | — | Pending — not granted |
| CS-15a | Explicit Owner approval of a package-specific exception | Binding | Constitution §4 L62, L66; §5 | — | Pending — not granted |
| CS-15b | Five-part exception record format | Deferred (D-13) | This standard's proposed format; no approved source fixes it | D-13 | Pending — not granted |
| CS-16 | FIXME/XXX/HACK comment markers | Deferred (D-2) | DoD §3 L84; Review Checklist §4 L124; no FIXME source | D-2 | Pending — not granted |

### 12.3 Deferred items register

A deferred item imposes no rule. Each item below records the scope, the reason no rule is
adopted now, the closure condition and the target required by §12.1 step 1.

| ID | Item | Scope | Reason for deferral | Closure condition | Target |
|---|---|---|---|---|---|
| D-1 | CS-5b — project character encoding | Encoding of documentation and non-Python tracked files; Python 3 source files already default to UTF-8 (PEP 3120) | No approved source fixes a project encoding; the Phase 0.3 observation is not a general rule; the Python source default is a language property, not a project decision | AA technical decision and Owner approval of this standard (or a package specification) adopting a specific encoding for documentation and non-Python files, or confirming reliance on the Python source default | Before G2 of the first package introducing non-ASCII documentation or non-Python text |
| D-2 | CS-16 — FIXME/XXX/HACK markers | Comment markers in tracked source | No approved source prohibits FIXME; DoD §3 and Review Checklist §4 name TODO only | AA technical decision and Owner approval of this standard, or an approved deferral retaining the recommended rule | Before G2 of the first package |
| D-3 | CS-9 — design-system document | QSS, theme, icon and UI-structure conventions | Belongs in a separate document owned by `desktop/ui`; not created or approved | Approval of the design-system document by its owner and the Project Owner | Before G2 of the first UI package (UIK-001) |
| D-4 | CS-4 — formatter, line length and quote style | Formatting tool and style rules | Adding a tool is a dependency decision; no configuration exists | Owner decision or package specification adopting a tool/style | V2 or when a package requires it |
| D-5 | CS-6 — static type checker and strictness | Checker selection and strictness | Adding a checker is a dependency decision; no checker is configured | Owner decision or package specification | V2 or when a package requires it |
| D-6 | CS-12 — coverage threshold and pytest-qt | Coverage tool/threshold; Qt test plugin | Not required for V1; no configuration exists | Owner decision or package specification | V2 or when a package requires it |
| D-7 | CS-13 — performance thresholds | Measurable performance limits | V1 uses review judgment; no threshold is adopted | Package specification sets a threshold where a feature requires one | Per package |
| D-8 | CS-2a — formal retirement of historical 1.0 "LOCKED" | Status of the external historical 1.0 document | Retirement is a separate governance action; this draft only declines to adopt it | Owner decision recorded in the ADL or a governance record | Before this standard is cited as the sole coding standard, or at the Owner's discretion |
| D-9 | D15/D16 compliance checklist item | Whether to add a checklist item for threading/logging | ADR-011 D15/D16 are canonical and binding, but the validator does not check them | AA technical decision and Owner approval of this standard | Before G2 of the first package touching threading/logging (likely Phase 3/4) |
| D-10 | D11 validator coverage | Whether to extend the validator to D11's finer adapter rules | Validator docstring L16 says D11's finer rules are not checked | AA/technical decision on a review checklist item or validator extension | Before G2 of the first integration package |
| D-11 | CS-10b — non-D16 error-handling rules | No silent errors, no bare `except`, exception locality, no built-in shadowing, no global hierarchy | Rules are proposed from Draft 0.1.0/RT-001; no approved source adopts them | AA technical decision and Owner approval of this standard | Before G2 of the first package that relies on a non-D16 error rule |
| D-12 | CS-11b — identifier casing and docstring content | PascalCase/snake_case/UPPER_CASE, private underscore, docstring content | A-7 fixes lowercase package names only; identifier casing and docstring content are proposed | AA technical decision and Owner approval of this standard | Before G2 of the first package whose public API naming/docstrings are reviewed under this standard |
| D-13 | CS-15b — exception record format | Five-part record: scope, reason, impact/risk, mitigation, explicit approval | Constitution §4 requires Owner approval; it does not fix this record format | AA technical decision and Owner approval of this standard | Before the first package-specific exception is requested |

---

## 13. Sources examined

### 13.1 Governance sources and their recorded status

Status terms used here: **approved and in effect** (an authoritative approval or recording
exists); **retained by A-5; in effect** (A-5 §1 retains the document unchanged, without a
separate approval record being cited); **baseline / amended** (retained as the baseline but
amended by the named instrument); **governance adoption recorded** (adopted through ED-014);
**record** (a record of approvals, not itself a rule); **plan** (an approved execution plan). A
file's own banner may differ from its recorded status where the file is kept byte-identical.

| Source | Path | Bytes | SHA-256 | Recorded status |
|---|---|---|---|---|
| Constitution 1.0.0 | `docs/governance/KYRON_CONSTITUTION.md` | 10,307 | `02bb089c61c68f055fbb9ca8302113f54e66de45e85d221e50615007fce88be4` | **Retained by A-5 §1; in effect** — A-5 §1 retains it unchanged. Its own Document Information records "Approved by the Project Owner (2026-12-04); in effect" (line 8). No separate standalone approval record was located; the label rests on that self-declaration and A-5 §1 retention |
| V1 Freeze 1.3.0 (baseline) | `docs/governance/11_V1_FREEZE.md` | 11,743 | `8fedbff1bc3eb7063859975379abf77d45dd0a453d82b099d70bc24784502a77` | **Baseline; amended by A-4 R6 (ED-013)** — V1 Freeze 1.4.0 is 1.3.0 as amended by A-4 R6. A-4 §4.8 keeps rules 1–10 of 1.3.0 unchanged; the 1.3.0 status banner and the Codex-specific requirements are superseded/replaced |
| V1 Freeze 1.4.0 (A-4 R6) | `docs/governance/amendments/A-4_V1_FREEZE_1.4.0_AMENDMENT_R6.md` | 49,151 | `39ab284a25a6a0bee82e43609d505cc78e10255d542ba1b7c266725f830c1111` | **Approved and in effect** — recorded as ED-013 (Phase 0.4 approval record L21–24) |
| Decision Log 1.7.0 | `docs/governance/08_ARCHITECTURE_DECISION_LOG_1.7.0.md` | 46,057 | `fb6f6d4214a4e342f571148ce0b375bbe7fba2c7896c39fd1b01ed7d2b114295` | **Approved and in effect** — Owner Approval Record 2026-12-06 governs over the file's "DRAFT 1.7.0 - NOT EFFECTIVE" banner; the AA review text is not held in this repository |
| Definition of Done 1.1.0 | `docs/governance/07_DEFINITION_OF_DONE.md` | 4,703 | `b011e99bde36ca89695580af3f97beea7381290f1b225a7419cc0fb959935b2d` | **Approved and in effect** — Owner approval 2026-12-04; retained by A-5 §1 |
| Review Checklist 1.1.0 | `docs/governance/06_REVIEW_CHECKLIST.md` | 5,926 | `30cb90f229a0325d29495b74054e530913f25ea8065764b5f115d0a00a88335c` | **Approved and in effect; authoritative copy confirmed** — Owner approval 2026-12-04; A-4 §4.2 L113 adopts it; the Phase 0.1 approval record (item 1) confirms the hash as the authoritative copy; the Phase 0.4 baseline record §2 lists it among the confirmed S-KYR-1 copies; retained by A-5 §1 |
| Package Index R2 | `docs/governance/PACKAGE_INDEX_R2.md` | 6,648 | `d849c54dfa0672d3f51a57a6966046eb97dd6dc864e6bc99782d030332b0f0be` | **Approved and in effect** — GR-3, Owner Approval Record 2026-12-06; supersedes Revision 1 |
| Phase 0.4 approval record | `docs/governance/records/PHASE0_STEP_0.4_APPROVAL_RECORD_2026-12-06.md` | 3,000 | `14a82353faf753130e40d772c45b88ec9123b2fa68132b469a1741df12ebafb5` | **Record** — records the approvals it states; not itself an approved rule |
| Phase 0.4 governance baseline record | `docs/governance/records/PHASE0_STEP_0.4_GOVERNANCE_BASELINE_RECORD_2026-12-06.md` | 5,208 | `7d6a97d5e06f60f32fc9f8670c3a26de16ff5aa4faf0b5738b8b50e329b1f985` | **Record** — records execution of 0.4a and the 0.4b drafts; §2 lists the Review Checklist among the confirmed S-KYR-1 copies; not itself an approved rule |
| Phase 0.1 approval record | `docs/governance/records/PHASE0_STEP_0.1_APPROVAL_RECORD_2026-12-06.md` | 7,913 | `e897b7ca6f12b7afa38a5c5e3577922c5302d16dfc1a739917d415e8c5d21bfe` | **Record** — records the Owner's authoritative-copy confirmations; not itself a rule |
| Phase 0.3 repository plan | `docs/governance/records/PHASE0_STEP_0.3_REPOSITORY_PLAN_2026-12-06.md` | 5,272 | `6d27e0e9f9d82fa25af193fccfc669d71741322dc96fc49049db75f94be11229` | **Approved plan** — Owner approved 2026-12-06; records decision E-1(a) (`* -text`) |
| Phase 0.3 repository record | `docs/governance/records/PHASE0_STEP_0.3_REPOSITORY_RECORD_2026-12-06.md` | 2,750 | `7de2d9e7431dc3a7133e1764095dea26c0fd0da02083356d0eb90fba38977735` | **Record** — records execution; effective line-ending rule at L38 |
| GR-3 approval record | `docs/governance/records/OWNER_APPROVAL_RECORD_RT-001_GOVERNANCE_RECORDS_2026-12-06.md` | 4,064 | `e164117a6f5e98037f40c3a73e53df91cd89ff7ffc86d41b061319e56db64537` | **Record** — records the GR-2, GR-3 and Blueprint 2.3 approvals; not itself a rule |
| Decision Log 1.7.0 approval record | `docs/governance/records/OWNER_APPROVAL_RECORD_DECISION_LOG_1.7.0_2026-12-06.md` | 1,462 | `8c22a359f56e2d26f8c3027acd3a8de8d066af01f364e80252b232bc2394e571` | **Record** — records "Approve 1.7.0"; governs over the file's DRAFT banner |
| A-5 adoption reconciliation R4 | `docs/governance/adoption/A-5_ADOPTION_RECONCILIATION_R4.md` | 18,380 | `55f71db7eacde74ec760bb0532edb72f87390e71f00f4d20cf10874aa72cb2da` | **Governance adoption recorded via ED-014** — file banner still reads PROPOSED because the file is kept byte-identical |
| Phase 0.4 governance baseline plan | `docs/governance/records/PHASE0_STEP_0.4_GOVERNANCE_BASELINE_PLAN_2026-12-06.md` | 8,802 | `b51e8bcf915ba0bbd91d52d849ca1567b9d1642a9fdf8ec8c30b3705b4ffe851` | **Approved plan** — Owner approved 2026-12-06; execution recorded in the Phase 0.4 baseline record |

A-7 (skeleton conventions) is recorded in Decision Log 1.7.0 line 837 (ED-016). It approves
lowercase package names, the ADR-011 D3 layout, Python 3.12.10, PyQt6, pytest and the
screen-grab placement. It does not establish identifier casing or dependency ranges.

**Decision Log 1.7.0 banner discrepancy.** The file is kept byte-identical, so it still carries
the banner "DRAFT 1.7.0 - NOT EFFECTIVE" and its `[on approval]` and `[pending]` markers. The
Owner Approval Record of 2026-12-06 records the Owner's decision "Approve 1.7.0" and states that
the record governs over those markers. The Architecture Authority's review text is not held in
this repository; the record describes the recommendation as relayed by the Project Owner. This
draft relies on the approval record, not on the file banner.

### 13.2 Architecture and package sources

| Source | Path | Bytes | SHA-256 | Recorded status |
|---|---|---|---|---|
| ADR-011 R2.4 | `docs/architecture/adr/ADR-011-Unified-KYRON-Platform.md` | 45,196 | `8452bb6760fa5ad3ff9459d5bf0cb256e1a7dbf9a59f252ddee84e63282b8d97` | **Approved and in effect as recorded** — Owner decision A-3 (2026-12-05); recorded in the Decision Log 1.7.0 ADR-011 entry and in the Phase 0.4 approval record §2 L21–26 ("Recorded, and therefore in effect"). The file's "PROPOSED — NOT IN EFFECT" banner and `[P]` annotations are pre-approval markers; the ADR's own convention (line 270) defines "Proposed now" as effective only on Owner approval of the ADR. The file is kept byte-identical, so the banner remains; the recorded approval supplies the operative status. The power-command mission classification (AA-04) remains open and is not relied on by this standard |
| ADR-009 | `docs/architecture/adr/ADR-009-Runtime-Application-Lifecycle-Reconciliation.md` | 15,242 | `9488240d46f11dd7b14b1adbbb0b43140d13c8b1dbcc831acc9f6fbd15107c49` | **Recorded ADR; retained by A-5 §1** — cited only for the lifecycle trace; no rule is restated from it as new |
| ADR-004 | `docs/architecture/adr/ADR-004-Workspace-Oriented-Desktop.md` | 721 | `c7fcb9fba7a9afbe712afa96149087048cbb079a6ab500995a258dcc23c9a9a3` | **Recorded ADR; retained by A-5 §1** — cited for workspace orientation only |
| RT-001 requirements | `docs/packages/RT-001/01_REQUIREMENTS.md` | 10,172 | `a25c6da010b17fc51e5db6efaa76e0f8db693ccb037128703063b41ab6a0f610` | **RT-001 record; retained unchanged** — source of the proposed error rules; not a coding standard |

**ADR-011 status note.** The file `ADR-011-Unified-KYRON-Platform.md` is kept byte-identical, so
its header still reads "PROPOSED — NOT IN EFFECT" (lines 3 and 21) and its body still carries `[P]`
annotations on D10, D11, D15 and D16. Those annotations describe the revision before approval: the
ADR's resolution-table convention at line 270 defines "Proposed now" as resolved by the ADR's text
and effective "only if the Project Owner approves ADR-011". The Project Owner approved ADR-011
(decision A-3, 2026-12-05) and the Phase 0.4 approval record (lines 21–26) records Revision 2.4 as
"Recorded, and therefore in effect". On that evidence this standard treats D10, D11, D15 and D16
as effective ADR-011 decisions when it tags them **[Binding]**. It does not treat the open
power-command classification (AA-04) as decided, because the standard does not rely on it. §3
(line 33) of the Phase 0.4 approval record is a general practice note about the three approved
files named there (Decision Log 1.5.0, the Package Index and the functionality register) and the
draft markers they carry; it does not itself establish ADR-011's status. ADR-011's operative
status rests on §2 of that record and on the recorded Decision Log 1.7.0 ADR-011 entry.

### 13.3 Repository configuration

| Source | Path | Bytes | SHA-256 |
|---|---|---|---|
| Validator | `tools/architecture_validator.py` | 11,714 | `2bc996366cda2927fa4cd27a52b3d728c028d6b2f79da82339a1ad3a57f2bfb2` |
| pytest configuration | `pyproject.toml` | 122 | `d1b089e0557a1c08a6cb260893bf61746c9cb2faaf48fb5c8b6f12a5f90e1db6` |
| Qt test helper | `tests/qt_app.py` | 428 | `efa6e5ef0c13f8414b176953dc2812dbc772d3fd862a4bada0fe2c3e3378e113` |
| Runtime dependency | `requirements.txt` | 14 | `c0156409aa8b2988054fec7029566c3acd8e521bd53849d0a46157860b910595` |
| Dev dependency | `requirements-dev.txt` | 33 | `b2cf40cfde63ffcd654d233d12aebeb06ea2092d1cbd22aa25c34efacfcfd804` |
| Byte-exact storage | `.gitattributes` | 173 | `ec308a4846615dd91ffce3b0b67d4a6296ac62753a0458992221b4a1775938f0` |

### 13.4 Scope of SHA-256 verification

The SHA-256 values in §13.1–§13.3 are recorded from the files at the stated baseline.
Independent verification for this revision recomputed every hash in §13.1–§13.3, including the
six required source documents (Constitution 1.0.0, ADR-011 Revision 2.4, A-4 Revision 6,
A-5 Reconciliation R4, Definition of Done 1.1.0 and the Phase 0 Step 0.4 Approval Record) and
the Phase 0.1, Phase 0.3 and Phase 0.4 governance records, the GR-3 approval record and the
Decision Log 1.7.0 approval record.
The two external files in §1.4 were re-read for this revision: their bytes and SHA-256 match the
values recorded in §1.4 (21,410 / `0297edde…` and 5,372 / `ab057f09…`). They remain outside this
repository and are not relied on for binding content. Listing a hash is not a claim that the
external documents' content is authoritative, and no claim is made that every governance source,
every file listed here, or the entire repository was independently verified.

---

## 14. Provenance

ADR-011 D2 (L41) and A-4 §4.8 rule 11 (L213) require a provenance record with repository,
commit, source path, SHA-256, destination, action, explanation and tests. For a governance
document, there is no executable test suite; this draft interprets the "tests" field as
"verification" only for governance documents. The verification recorded is the evidence check
actually performed: SHA-256 recomputation, source-status check against the approval record, and
section-by-section reconciliation, with the result. Module provenance records are unchanged:
they retain the "Tests" section required by `docs/provenance/PROVENANCE_RECORD_TEMPLATE.md`, with
executed commands and results. This is a clarification for documentation provenance; it does not
amend ADR-011 or A-4. If the AA does not accept it, the field remains "Tests" and the governance
check is recorded there.

| Repository | Commit / baseline | Source path | Source SHA-256 | Destination | Action | Explanation | Verification |
|---|---|---|---|---|---|---|---|
| Original KYRON checkout | `main` `c991eb1` (as recorded in Draft 0.1.0) | `C:\Users\Admin\Documents\Desktop  KYRON\KYRON-main-integration-20261204\docs\04_CODING_STANDARD.md` (0.1.0) | `0297eddea91cf57337820ae02ea0c179afec03f3edf388f28eab02434a6c9c8c` | `docs/04_CODING_STANDARD.md` | Rework | Structural base; paths, versions and layer model re-based to `KYRON_UNIFIED` | Section-by-section reconciliation in Appendix A |
| Original KYRON checkout | uncommitted | `C:\Users\Admin\Documents\KYRON_UNIFIED_SOURCES\KYRON_untracked_2026-12-05\docs\04_CODING_STANDARD.md` (1.0 "LOCKED") | `ab057f099c62830e32abbd6ba52e495180a85a368cb1cdbb9760157a802ad70b` | — | Reference only | No approval record; corrupted glyphs; predates ADR-011. Not adopted | Not used as a base |
| `KYRON_UNIFIED` | `839095ae6968edb98b9924abf56b2712593d6e5c` | `docs/governance/KYRON_CONSTITUTION.md`; `docs/governance/11_V1_FREEZE.md`; `docs/governance/amendments/A-4_V1_FREEZE_1.4.0_AMENDMENT_R6.md`; `docs/governance/08_ARCHITECTURE_DECISION_LOG_1.7.0.md`; `docs/governance/07_DEFINITION_OF_DONE.md`; `docs/governance/06_REVIEW_CHECKLIST.md`; `docs/governance/PACKAGE_INDEX_R2.md`; `docs/governance/records/PHASE0_STEP_0.4_GOVERNANCE_BASELINE_PLAN_2026-12-06.md` | see §13.1 | This document | Collect | Rules restated with source tags; no new decisions | Every rule tagged; hashes recorded per §13.1; hashes recomputed per §13.4; the two external files were re-read for hash verification only |
| `KYRON_UNIFIED` | `839095ae6968edb98b9924abf56b2712593d6e5c` | `docs/architecture/adr/ADR-011-Unified-KYRON-Platform.md`; `docs/architecture/adr/ADR-009-Runtime-Application-Lifecycle-Reconciliation.md`; `docs/architecture/adr/ADR-004-Workspace-Oriented-Desktop.md`; `docs/packages/RT-001/01_REQUIREMENTS.md` | see §13.2 | This document | Collect | Rules restated with source tags; no new decisions | Every rule tagged; hashes recorded per §13.2; hashes recomputed per §13.4; the two external files were re-read for hash verification only |
| `KYRON_UNIFIED` | `839095ae6968edb98b9924abf56b2712593d6e5c` | `tools/architecture_validator.py`; `pyproject.toml`; `requirements.txt`; `requirements-dev.txt`; `.gitattributes`; `tests/qt_app.py` | see §13.3 | This document | Collect | Repository facts recorded as Observed; no new decisions | Every rule tagged; hashes recorded per §13.3; hashes recomputed per §13.4; the two external files were re-read for hash verification only |
| `KYRON_UNIFIED` | `839095ae6968edb98b9924abf56b2712593d6e5c` | `docs/governance/records/PHASE0_STEP_0.4_APPROVAL_RECORD_2026-12-06.md` | `14a82353faf753130e40d772c45b88ec9123b2fa68132b469a1741df12ebafb5` | This document | Collect | Effective status of A-4 R6 and A-5 | Cited in §1.2 |
| `KYRON_UNIFIED` | `839095ae6968edb98b9924abf56b2712593d6e5c` | `docs/governance/records/PHASE0_STEP_0.4_GOVERNANCE_BASELINE_RECORD_2026-12-06.md` | `7d6a97d5e06f60f32fc9f8670c3a26de16ff5aa4faf0b5738b8b50e329b1f985` | This document | Collect | Review Checklist confirmation and 0.4a/0.4b execution record | Cited in §10, §12.2 CS-14; hash in §13.1 |
| `KYRON_UNIFIED` | `839095ae6968edb98b9924abf56b2712593d6e5c` | `docs/governance/records/PHASE0_STEP_0.1_APPROVAL_RECORD_2026-12-06.md`; `docs/governance/records/PHASE0_STEP_0.3_REPOSITORY_PLAN_2026-12-06.md`; `docs/governance/records/PHASE0_STEP_0.3_REPOSITORY_RECORD_2026-12-06.md`; `docs/governance/records/OWNER_APPROVAL_RECORD_RT-001_GOVERNANCE_RECORDS_2026-12-06.md`; `docs/governance/records/OWNER_APPROVAL_RECORD_DECISION_LOG_1.7.0_2026-12-06.md` | see §13.1 | This document | Collect | Authoritative-copy, line-ending, GR-3 and Decision Log approval evidence | Hash recomputation and source-status check per §13.4 |
| `KYRON_UNIFIED` | `839095ae6968edb98b9924abf56b2712593d6e5c` | `docs/governance/adoption/A-5_ADOPTION_RECONCILIATION_R4.md` | `55f71db7eacde74ec760bb0532edb72f87390e71f00f4d20cf10874aa72cb2da` | This document | Collect | Adoption status of prior rules (ED-003, ED-011, ED-006) | Cited in §1.2, §1.3, §6 |

No wildcard path is used in this table; every `KYRON_UNIFIED` source is named exactly, and
each source hash is listed in the corresponding §13 subsection. Listing a hash is not a claim
of independent verification; see §13.4.

---

## Appendix A — Reconciliation against Draft 0.1.0

| 0.1.0 section | Disposition in 0.3.5 |
|---|---|
| §0 tags | Kept; added **[Observed: repository]** and **[Draft disposition: CS-n]** |
| §1.2 ED-011 requirement | Replaced by A-4 §4.5 as the operative rule |
| §1.3 RT-001 interim rule | Re-scoped as historical; no longer live for `KYRON_UNIFIED` |
| §1.4 prior drafts | Re-based with hashes; `main`-stub claim removed (the file is absent here); historical 1.0 retained as reference only |
| §2 runtime | Version confirmed; pytest citation corrected to `requirements-dev.txt`; dependency ranges treated as repository configuration (CS-3) |
| §3 naming/formatting | Kept; no mandatory formatter or linter (CS-4, Deferred D-4); identifier casing recommended (CS-11, Deferred D-12); line endings resolved by Phase 0.3 E-1(a); encoding deferred (D-1) |
| §4 typing | Kept; no mandatory checker (CS-6); type-hint expectations retained |
| §5 imports | Replaced obsolete layer hints with ADR-011 D4 and validator rules |
| §6 architecture | ED-003 marked superseded; D2, D3, D4, D7, D10, D11 added; QSS conventions moved to a design-system document (CS-9) |
| §7 errors/logging | D16 added as binding; core error rules recommended, no project-wide hierarchy (CS-10) |
| §8 testing | Added offscreen helper observation; pytest/offscreen retained, no mandatory plugin or coverage threshold (CS-12) |
| §9 maintainability | Kept; docstring formatting left to review judgment (CS-11); performance review judgment (CS-13) |
| §10 review | CS-14 resolved by citation: A-4 §4.2 L113, the Phase 0.1 approval record item 1 and the Phase 0.4 baseline record §2 confirm the authoritative copy |
| §11 change control | Added the A-4 §4.5 deviation rule; minimal exception record defined (CS-15) |
| §12 decisions and dispositions | Proposed dispositions recorded for every CS item; §12.1 finalization policy, §12.2 disposition register and §12.3 deferred-items register; no Open or Unresolved item; CS-16 deferred as D-2 |
| §13 sources | Re-based to `KYRON_UNIFIED` with hashes |

---

## Appendix B — Disposition of the preliminary Architecture Review (2026-12-06)

| Finding | Disposition in 0.3.2 |
|---|---|
| C-1 finalized definition | §1.2 records that "finalized" is undefined; §12.1 states the proposed closure policy and that it is not applied. No CS item is closed. |
| C-2 A-4 authority chain | §1.2 effective-status note cites the Phase 0.4 approval record lines 21–25; the record is added to §13.1 and §14. |
| M-1 truncated paths | §1.4 and §14 now carry the absolute external source paths. |
| M-2 decision authority | §3.1 and §11 remove "alone" and state the Owner's final approval and override authority (Constitution §4 L54, L64, L66). |
| M-3 Qt test plugin | The observed helper is separated from the plugin question; the plugin question is Deferred D-6 and no requirement is asserted. |
| M-4 design-system scope | §6 adds the A-4 §3 line 51 caveat that architectural ownership does not authorize implementation. |
| M-5 measurability | §3.3 and §4 state that "formatted consistently" and "type hints complete" are applied by review judgment until CS-4 and CS-6 are decided. |
| M-6 D15 threading | §6 retains ADR-011 D15 as the canonical source and imposes no new rule. |
| M-7 A-5 omitted | A-5 and the Phase 0.4 approval record are added to §13.1 and §14. |
| m-1 FIXME | §3.3 separates FIXME from the DoD's TODO rule and records it as Deferred D-2. |
| m-2 bmesh/mathutils | §5 now names `bpy`, `bmesh` and `mathutils` per validator line 43. |
| m-3 test-result wording | §8 cites A-4 §4.6 step 6 ("results are reported only from executed runs") and DoD §7 as the deliverable list. |
| m-4 ADR-009 citation | §7.2 cites ADR-011 D16 L209 for central handler configuration; ADR-009 is cited only for the lifecycle trace. |
| m-5 Constitution §7 citation | §6 cites V1 Freeze rule 6 and Constitution §4 L61. |
| m-6 CS-10 status | §12 notes that §7.1 proposes error-handling rules pending approval. |
| m-7 CS-3 wording | §12 distinguishes A-4's named versions from the observed repository ranges. |
| m-8 checklist confirmation | §10 and §12 cite A-4 §4.2 L113, the Phase 0.1 approval record item 1 and the Phase 0.4 baseline record §2; the baseline plan line 32 is corroborating. |
| m-9 untagged clause | §9 and §12 record performance thresholds as Deferred D-7. |
| m-10 facade provisionality | §5 states that `eren.core` is narrowed by the first ER package specification (validator line 41). |
| i-1 V1 Freeze stale status | §13.1 records that V1 Freeze 1.3.0 is amended by A-4 R6 (ED-013); rules 1–10 remain in effect; the 1.3.0 banner and Codex-specific requirements are superseded/replaced. |
| i-2 validator scope | §6 and §8 note that the validator does not check dynamic imports, D11's finer adapter rules, D15/D16 or `main.py` (validator docstring line 16). |
| i-3 D2 interpretation | §14 flags the "tests" as "verification" reading for Architecture Authority confirmation. |
| i-4 UIK-001 example | §1.3 states that naming `UIK-001` does not authorize it. |

---

## Appendix C — Disposition of the 0.3.1 revision requests (2026-12-06)

| Request | Disposition in 0.3.1 |
|---|---|
| CS-11 naming evidence | A-7 verified in Decision Log 1.7.0 line 837 (ED-016). A-7 approves lowercase package names only; identifier casing remains **Proposed** from Draft 0.1.0. CS-11 updated. |
| CS-3 dependency evidence | Toolkit selection (Python 3.12.10, PyQt6, pytest) is **Binding** via A-4 §4.2 L109 and A-7. The ranges `PyQt6>=6.7,<7` and `pytest>=8,<9` are **Observed** in `requirements.txt` and `requirements-dev.txt`; no fixed dependency-range policy is adopted in this draft. |
| §12.1 closure policy | Separated into three steps: Architecture Authority technical disposition, Project Owner approval of the Coding Standard, and recording of the final decision/version/hash. Still **Proposed**; not applied. Superseded in 0.3.4 by the eight-step policy in §12.1. |
| §14 provenance | Wildcard `docs/governance/*` and `docs/architecture/adr/*` removed. Exact source paths are enumerated in §14 and hashed in §13.1–§13.3; no hash or source record was invented. |
| CS-2 partial status | Replaced vague wording with three precise open questions: disposition of the historical 1.0 document, disposition of the absent `docs/02_ENGINEERING_RULES.md`, and any authority of Draft 0.1.0 beyond the structural base. |
| D15 threading | ADR-011 D15 retained as the canonical source. The duplicate threading detail was removed; the standard now points to D15 and imposes no new rule. The question of a compliance checklist item is recorded as Deferred D-9. |

---

## Appendix D — Disposition of the 0.3.2 revision requests (2026-12-06)

| Request | Disposition in 0.3.2 |
|---|---|
| A-5 governance status | §1.2 now separates four questions: governance adoption recorded through ED-014, Architecture Authority review (recorded as the condition closed/confirmed), Owner approval, and remaining conditions/Phase 0 authorization. ED-014's scope is preserved; the A-5 file's PROPOSED banner is explained as a byte-identical-file artifact. |
| §13.1 status terminology | The heading and a new **Recorded status** column distinguish approved-and-in-effect, baseline/amended, governance adoption recorded, record, and plan. No item is labelled approved or closed without an authoritative source. |
| SHA-256 verification claims | §13.4 was introduced in 0.3.2 to limit the claim; in 0.3.4 every hash in §13.1–§13.3 was recomputed and the statement was updated. The two external files in §1.4 are outside the repository; their hashes were re-read for 0.3.5 and match the recorded values. |
| CS statuses | CS-1, CS-3, CS-5, CS-7, CS-8, CS-11 and CS-14 were reviewed. In 0.3.4, CS-1, CS-3 (toolkit), CS-7, CS-8 and CS-14 are **Resolved by Citation**; CS-5 splits into line endings (resolved) and encoding (Deferred D-1); CS-11 splits into lowercase package names (Binding) and identifier casing/docstrings (Deferred D-12). No CS item is closed or approved. |

---

## Appendix E — Disposition of the 0.3.3 correction requests (2026-12-06)

| Request | Disposition in 0.3.3 |
|---|---|
| F-1 FIXME mapping | §3.3 no longer maps FIXME to CS-4 (formatting tools). FIXME is a separate item, **CS-16 (comment markers)**, now recorded as Deferred D-2; the row states that no cited source prohibits it. |
| F-2 `mypy.ini` observation | `mypy.ini` is removed from the formatter/linter observation in §3.3 and is now recorded in §4 as an absent type-checker configuration under CS-6. |
| F-3 / Q-05 Phase 0 | §1.3 now states that Phase 0 Step 0.4 completion does **not** grant Phase 0 authorization; Phase 0 authorization remains a separate Project Owner decision. |
| F-4 Decision Log banner | §13.1 now states that the Owner Approval Record 2026-12-06 governs over the file's "DRAFT 1.7.0 - NOT EFFECTIVE" banner and that the AA review text is not held in this repository. |
| F-6 Constitution label | The Constitution 1.0.0 status is "Retained by A-5 §1; in effect", and records its own Document Information line 8 ("Approved by the Project Owner (2026-12-04); in effect"), with the caveat that no separate standalone approval record was located. |
| F-7 / Q-19 `tests` → `verification` | §14 now cites ADR-011 D2 L41 and A-4 §4.8 rule 11 L213, limits the reading to governance documents, defines the verification evidence, and states that module records retain the `## Tests` section and that the field remains "tests" if the AA does not accept the reading. |
| Evidence conflict: Constitution §7.4 | The Phase 0.4 approval record cites "Constitution §7.4", but the Constitution has no §7.4 subsection; the operative recording rule is §7 item 4. §1.2 quotes the record's wording and states the operative provision. The Constitution is unchanged. |
| Q-01 finalization | §12.1 now sets the disposition set, the evidence standard, the AA/Owner roles, effect rules, the no-closure rule and the re-review trigger; §12.2 is the disposition register and §12.3 the deferred-items register. The policy is proposed and not applied in 0.3.4; a proposed rule is not mandatory merely because it appears in the draft. |
| CS-2 | Historical 1.0 retained as reference only and not formally retired; absent `docs/02_ENGINEERING_RULES.md` treated as out of scope; Draft 0.1.0 has no authority beyond the structural base. Formal retirement is now Deferred D-8. |
| CS-3 | Dependency ranges treated as repository configuration; range changes or new dependencies require a recorded need under A-4 §4.2 L109. A compatibility rationale is a draft expectation, not a binding requirement. |
| CS-4 | No mandatory new formatter or linter for V1; "formatted consistently" remains review judgment. |
| CS-6 | No mandatory static type checker for V1; type-hint expectations retained and applied by review judgment. |
| CS-9 | Detailed QSS and UI-structure conventions placed in a separate design-system document owned by `desktop/ui`. |
| CS-10 | Core exception rules recommended; no project-wide exception hierarchy imposed. |
| CS-11 | Conventional identifier casing recommended; docstring formatting left to review judgment. |
| CS-12 | Current pytest and offscreen approach retained; no mandatory pytest-qt plugin or coverage threshold. |
| CS-13 | Review judgment retained for V1 performance; package specifications may set thresholds. |
| CS-15 | Minimal exception record defined: scope, reason, impact/risk, mitigation, explicit Owner approval. |
| CS-5 | Line endings are resolved by Phase 0.3 E-1(a), the Phase 0.3 record L38 and `.gitattributes * -text`; source-file character encoding is Deferred D-1. |
| CS-14 | Resolved by citation: A-4 §4.2 L113, A-5 §1, the Phase 0.1 approval record item 1 and the Phase 0.4 baseline record §2 confirm the authoritative copy. |
| CS-16 | Deferred D-2: DoD §3 and Review Checklist §4 name TODO only; no approved source prohibits FIXME. |

---

## Appendix F — Disposition of the AA Review Decision Report (2026-12-07)

| Correction | Location | Disposition in 0.3.4 |
|---|---|---|
| MC-1 CS-14 authoritative copy | §10, §12, §13.1 | Changed to Resolved by Citation; cites A-4 §4.2 L113, A-5 §1, Phase 0.1 approval record item 1 and Phase 0.4 baseline record §2; "Open CS-14" removed |
| MC-2 CS-5 line endings/encoding | §3.4, §12, §13.3 | Split: line endings resolved by Phase 0.3 E-1(a)/record L38/`.gitattributes`; `core.autocrlf=true` identified as a system setting; encoding Deferred D-1 |
| MC-3 CS-16 FIXME | §3.3, §12, Appendix E | "Open CS-16" replaced by Deferred D-2 with scope, reason, closure and target |
| MC-4 finalization policy | §12.1, §12.2, §12.3 | Replaced with the eight-step policy; added the disposition register and deferred-items register |
| MC-5 A-5 section citation | §13.1, Appendix E F-6 | Retention citations changed from A-5 §2 to A-5 §1 |
| MC-6 provenance interpretation | §14 | Cites ADR-011 D2 L41 and A-4 §4.8 rule 11 L213; limits the reading to governance documents; defines verification; module records retain `## Tests` |
| MC-7 V1 Freeze 1.3.0 status | §13.1 | Changed to "Baseline; amended by A-4 R6 (ED-013); rules 1–10 remain in effect" |
| MC-8 CS-3 citation | §2 | A-4 §4.2 L109 cited only for "recorded need"; compatibility rationale labelled a draft expectation |
| MC-9 CS-6 type hints | §4 | Binding rule restated as DoD §3 "Type hints complete"; public/module-level scope labelled a draft interpretation |
| MC-10 integration tests | §8 | Changed to "where required by the package specification"; the "layers meet" trigger removed |
| MC-11 version/SHA-256 | §11 | Approval requirement cited to Constitution §4/§5; version/SHA-256 recording cited as a record practice |
| MC-12 `mypy.ini` wording | §3.3 | Reworded to "`mypy.ini` is absent; the type-checker question is addressed in §4 (CS-6)" |
| MC-13 validator scope | §6, §8 | Adds D11's finer adapter rules, D15/D16, dynamic imports and `main.py` as review-based |
| MC-14 D15/D16 checklist item | §6 | Recorded as Deferred D-9 with scope, reason, closure and target |
| MC-15 A-5 banner authority | §1.2 | ED-014 and the Phase 0.4 approval record govern; the baseline plan is corroborating |
| MC-16 Constitution label | §13.1, Appendix E F-6 | Records Constitution line 8 and A-5 §1; keeps the "no separate approval record" caveat |
| MC-17 missing approval records | §13.1, §13.4, §14 | Added Phase 0.1, Phase 0.3 (plan and record), GR-3 and Decision Log 1.7.0 approval records |

**Note on "Appendix F-6".** Draft 0.3.3 had no Appendix F. The only "F-6" was the Constitution-label row in Appendix E; that row was corrected. This Appendix F is added in 0.3.4 to record the AA report's corrections.

---

## Appendix G — Disposition of the AA re-review findings F-01 to F-10 (2026-12-07, 0.3.5)

| Finding | Correction in 0.3.5 | Evidence used |
|---|---|---|
| F-01 ADR-011 binding status | Added the ADR-011 file-banner and `[P]` note in §1.2, a binding-force sentence in §6, a recorded-status column and status note in §13.2. The standard now states that ADR-011 R2.4 is in effect as recorded and that the `[P]` annotations are pre-approval markers; the open power-command classification (AA-04) is expressly not relied on. | ADR-011 lines 3, 5, 21, 270; Decision Log 1.7.0 ADR-011 entry; Phase 0.4 approval record §2 L21–26 |
| F-02 Precedence inverted | §1.5 now restates Constitution §2's four-rank order and permits a package specification to add only stricter requirements that do not conflict. | Constitution §2 L24–31; A-4 §4.3 |
| F-03 CS-2/CS-3 dispositions | CS-2 split into CS-2a (Deferred D-8) and CS-2b (Not Applicable, reason recorded); CS-3 split into CS-3a (Resolved by Citation) and CS-3b (Resolved by Verified Observation) in §12 and §12.2. D-8 renumbered to CS-2a. | §1.4; §14; `requirements.txt` L1; `requirements-dev.txt` L2; A-4 §4.2 L109 |
| F-04 Dependency rule | §2 now cites A-4 §4.2 L109 only for "no new dependency without a recorded need". The approved-specification, Owner-recording and range-change elements were removed from the binding line; the material-decision approval is cited to Constitution §4 L64, L66. | A-4 §4.2 L109; Constitution §4 L64, L66 |
| F-05 §12.1/§12.2 mismatch | §12.1 step 1 now expressly permits a §12.2 row to incorporate the §12.3 deferred record and the §13 SHA-256 by explicit cross-reference; §12.2 states the same rule. | §12.1; §12.2; §12.3; §13 |
| F-06 Stale deferred tags | All row-level `[Draft disposition: CS-n]` tags for deferred items were retagged `[Deferred: CS-n / D-n]` in §2, §3.1, §3.3, §4, §6, §7.1, §7.2, §8, §9 and §11. | §0 tag table; §12.2/§12.3 |
| F-07 Logging overbroad | §7.2 now scopes the standard-library named-logger rule to `eren`, `integrations` and `shared`, and states that `desktop` uses RT-001's `LogManager`. | ADR-011 D16 L209; D4 |
| F-08 Evidence register | Added the Phase 0.4 governance baseline record (5,208 bytes, `7d6a97d5…`) to §13.1 and §14, and `tests/qt_app.py` (428 bytes, `efa6e5ef…`) to §13.3 and §14. §13.4 now records that the two external §1.4 files were re-read and match, and that they are not relied on for binding content. | Recomputed hashes and byte counts at baseline `839095ae…` |
| F-09 Encoding rationale | §3.4 and D-1 now distinguish the Python 3 UTF-8 source default (PEP 3120) from a project-wide policy for documentation and non-Python files. | Python 3 language default (PEP 3120); Phase 0.3 record L20 |
| F-10 Citation precision | §6 D7 now says "demonstrably needs one"; §6 and CS-9a cite ADR-011 D3 for layout (D6 only for UI retention); §11 and CS-15a cite Constitution §4 L62, L66 and §5; §8 labels the package-specification test trigger as a draft interpretation. | ADR-011 D3, D6, D7 L85; Constitution §4 L62, L66; §5; DoD §4; Review Checklist §6 |

No CS item is closed, no Owner approval is claimed, and no G1/G2 or implementation authority is claimed by these corrections.

---

## Change log

| Version | Date | Change |
|---|---|---|
| 0.1.0 | 2026-12-05 | Initial draft against the original checkout; collected rules and listed CS-1 to CS-15. |
| 0.2.0 | 2026-12-06 | Re-based to `KYRON_UNIFIED` at `839095ae…`. Applied V1 Freeze 1.4.0 and A-4 §4.5; replaced the layer model with ADR-011 D4; resolved CS-1, CS-3, CS-5, CS-7, CS-8 and CS-14 by citation; added provenance and reconciliation appendices. Still a draft; not approved. |
| 0.3.0 | 2026-12-06 | Evidence-backed documentary corrections following the preliminary Architecture Review: cited the Phase 0.4 approval record for A-4/A-5 effective status; added A-5 and the approval record to §13/§14; replaced truncated source paths; corrected the decision-authority wording; added the design-system implementation caveat; separated observed facts from open questions (Qt plugin, FIXME, D15, measurability); corrected citations; added §12.1 proposed closure policy and Appendix B. No CS item closed; standard not finalized. Status: Draft; pending Architecture Authority review and Project Owner approval. |
| 0.3.1 | 2026-12-06 | Evidence-based corrections requested after 0.3.0: verified A-7 and separated it from identifier casing (CS-11); separated approved toolkit selection from observed dependency ranges (CS-3); clarified the three-step closure policy (still Proposed); replaced §14 wildcards with exact source paths; made CS-2 open questions precise; reduced D15 to a canonical-source reference with no new rule. Added Appendix C. No CS item closed; standard not finalized. Status: Draft; pending Architecture Authority review and Project Owner approval. |
| 0.3.2 | 2026-12-06 | Targeted status corrections: separated governance adoption recorded through ED-014, Architecture Authority review, Owner approval, remaining conditions and Phase 0 authorization (§1.2); added a recorded-status column and revised the heading in §13.1; limited the SHA-256 independent-verification claim to the six required source documents and added §13.4; qualified the CS-1, CS-3, CS-5, CS-7, CS-8, CS-11 and CS-14 statuses. Added Appendix D. No CS item closed; standard not finalized. Status: Draft; pending Architecture Authority review and Project Owner approval. |
| 0.3.3 | 2026-12-06 | Targeted correction cycle following independent review: corrected the FIXME mapping (new CS-16, no longer CS-4) and moved `mypy.ini` to the type-checking section; clarified that Phase 0 Step 0.4 completion does not grant Phase 0 authorization; explained the Decision Log 1.7.0 banner discrepancy and refined the Constitution 1.0.0 status label; labelled the `tests` → `verification` reading as an interpretation, not an ADR amendment; clarified the "Constitution §7.4" citation in the Phase 0.4 record. Rewrote §12.1 finalization policy with permitted dispositions and deferred-item requirements. Recorded draft dispositions for CS-2, CS-3, CS-4, CS-6, CS-9, CS-10, CS-11, CS-12, CS-13 and CS-15; kept CS-5 and CS-14 unresolved; added CS-16. Added Appendix E. No CS item closed; standard not finalized. Status: Draft; pending Architecture Authority review and Project Owner approval. |
| 0.3.4 | 2026-12-07 | Revised in response to the AA Review Decision Report dated 2026-12-07 (RETURN FOR REVISION). Applied MC-1 through MC-17: resolved CS-14 by citation; split CS-5 into line endings (resolved) and encoding (Deferred D-1); converted CS-16 to Deferred D-2; replaced §12.1 with the eight-step policy and added §12.2/§12.3; corrected A-5 citations to §1; corrected the V1 Freeze 1.3.0 status; added A-4 §4.8 rule 11 to the provenance interpretation; corrected binding tags and source citations; added the missing approval-record evidence and validator-scope notes; added Appendix F. No CS item closed; no approval granted. Status: Revised Draft — Pending Architecture Authority Re-Review and Project Owner Approval. |
| 0.3.5 | 2026-12-07 | Corrective revision responding to the AA re-review of 0.3.4 (RETURN FOR REVISION, F-01 to F-10). Reconciled ADR-011's recorded status with its file banner and `[P]` annotations; corrected §1.5 precedence to Constitution §2; split CS-2 into CS-2a/CS-2b and CS-3 into CS-3a/CS-3b; limited the dependency rule to A-4 §4.2 L109's recorded-need wording; aligned §12.1, §12.2 and §12.3 by explicit cross-reference; retagged all deferred rows; scoped the logging rule to `eren`, `integrations` and `shared`; added the Phase 0.4 baseline record and `tests/qt_app.py` to the evidence register and corrected the external-file statement; distinguished Python's UTF-8 source default from a project encoding policy; corrected the D7/D3/exception/test-trigger citations. Added Appendix G. No CS item closed; no approval granted. Status: Revised Draft — Pending Architecture Authority Re-Review and Project Owner Approval. |

**Required approval entry.** The row recording Owner approval must state the version, the date,
"Approved by the Project Owner", the approved SHA-256, "Final dispositions in §12.2", and the
Architecture Decision Log entry (if any).
