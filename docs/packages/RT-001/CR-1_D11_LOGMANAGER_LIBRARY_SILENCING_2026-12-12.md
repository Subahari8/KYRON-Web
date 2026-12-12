# RT-001 Change Record CR-1 — Silencing the `obsws_python` library logger in `LogManager.configure()` (DRAFT revision 2, 2026-12-12)

**Status:** **DRAFT revision 2 — NOT APPROVED, NOT RECORDED.** Revision 1 (`90fd0ed02d73d5a8bb527af391e1f5c8defbba43069b0bd0521d1107acc86cce`) is preserved unchanged. Revision 2 adds §5a, verifying the five conditions stated in the Project Owner's instruction of 2026-12-12 ("Address the Authority's B-1 and B-2 conditions. Ensure that: …"), and §6a, the provenance correction. **The Authority's own B-1 text has still not been relayed**, so the conditions verified here are those stated by the Owner; if the Authority's text differs, this record is revised.

**Proposed location after approval:** `docs/packages/RT-001/CR-1_D11_LOGMANAGER_LIBRARY_SILENCING_<date>.md`, plus one row in `docs/packages/RT-001/10_CHANGELOG.md`.

**Blocked on:**
1. confirmation that the conditions in §5a are the Authority's B-1 conditions (its text NOT RELAYED);
2. the Project Owner's approval;
3. the Project Owner's authorization to add this record, the changelog row (§7) and the provenance annotation (§6a) to the repository.

**History preserved:**
- RT-001's specification v1.7.0, its G1/G2 records and its earlier changelog rows are **not changed**;
- this record **adds** a change after them;
- it does **not** rewrite the A-4 R6 §3 row 1 statement that RT-001 was "relocated unchanged", which stays true of the relocation itself.

## 1. Identification

| Field | Value |
|---|---|
| Package | RT-001 Runtime Foundation (relocated under A-4 R6 §3 row 1; G1/G2 of 2026-12-06, Decision Log ED-017/ED-018) |
| Change | CR-1: the third-party library logger `obsws_python` set to `CRITICAL` in `LogManager.configure()` |
| Driven by | Package **OBS-001** (M8), Owner decision **M8-D11 (a)** (`PO_M8_DECISION_D11_2026-12-11.md`) |
| Authority | **B-1:** "D11 logging change approved with conditions." (conditions NOT RELAYED). **B-2:** "A separate RT-001 change record is required." (`AA_DECISIONS_M8_B1-B8_RELAYED_2026-12-12.md`) |
| Implemented in | Working tree of `experimental/m1-m6` (base `0f6bfcc`), **uncommitted** |

## 2. Exact source

| File | Base `0f6bfcc` SHA-256 | Reviewed (working tree) SHA-256 |
|---|---|---|
| `desktop/system/log_manager.py` | `d24138eeb19c37bc51ad84cfcd6d63889f1b74714f071c545d6c96c14254dc77` | `2da80d269a18a6f51d59d6267114e4c455b703dab6be5cd54959cad7bc257bb6` |
| `tests/desktop/system/test_log_manager.py` | (base version) | `2eb74ea710900ec42280f1d15101f05648f5e5409a831d412543bfee72129912` |

**The complete source change** (+7 lines, 0 removed):

```python
# after LOG_FORMAT:
# Third-party loggers silenced at configuration (M8, Owner decision M8-D11 (a)):
# obsws-python logs its connection parameters, including the OBS password, at
# INFO, and request payloads at DEBUG and ERROR (ADR-011 D16: logs never contain
# secrets). KYRON's own loggers are not affected.
SILENCED_LIBRARY_LOGGERS = ("obsws_python",)

# in LogManager.configure(), after self._logger.setLevel(DEFAULT_LOG_LEVEL):
        for name in SILENCED_LIBRARY_LOGGERS:
            logging.getLogger(name).setLevel(logging.CRITICAL)
```

## 3. Rationale

- **Password-logging risk addressed:**
  - `obsws-python` 1.8.1 (dependency approved by M8-D2) logs `Connecting with parameters: … password='…'` at **INFO** on every connection (`obsws_python/baseclient.py` line 33);
  - it logs request and response payloads at DEBUG (lines 127, 139) and error text at ERROR/EXCEPTION (lines 44, 47, 137; `reqs.py` 27, 59);
  - KYRON's `LogManager` writes INFO to the console and to `%LOCALAPPDATA%\KYRON\logs`;
  - **unchanged, the OBS password would be written to KYRON's logs** (shown with a dummy value on 2026-12-11).
- **Why `LogManager`:**
  - ADR-011 D16 and Coding Standard 0.3.5 §7.2 (Binding) say: "Never add or remove handlers, change levels or formatters … outside `LogManager`";
  - `integrations/obs` therefore cannot change the library's level itself, and `LogManager` is the only conforming place;
  - the alternatives (`main.py`; a standard-library OBS client; OBS stays refused) were presented and rejected by the Owner (M8-D11).

## 4. Behaviour before and after

| Aspect | Before (`0f6bfcc`) | After |
|---|---|---|
| `obsws_python` logger tree (`baseclient`, `reqs`, `events`) | Inherits the root level (INFO): password line, payloads and errors reach console and file | Level `CRITICAL`: nothing the library emits (it emits nothing at CRITICAL) reaches any destination |
| KYRON's own loggers, handlers, format, rotation (10 MB × 5), retention (30 days), destinations | — | **Unchanged** |
| LM-1 to LM-5 (`11_COMPOSITION_CONTRACTS.md`) | Met | **Still met.** The contract does not address third-party logger levels; the two-stage setup, single shutdown and destinations are untouched |
| `apply_settings()` level from configuration | Applies to KYRON's logger | Unchanged; it does **not** re-enable the library (tested) |
| OBS client guard (`integrations/obs/client.py` `library_logging_is_safe()`) | Would refuse every OBS connection (fail-closed) | Passes; the guard is kept as defence in depth |

**Accepted loss of diagnostics:** the library's own ERROR and EXCEPTION messages are also suppressed. OBS failures remain visible through KYRON's executor outcomes and messages (refused, failed, outcome unknown, with OBS error codes), but the library's internal error text is no longer logged. The trade-off is intended, because that text can include request payloads. **Whether the Authority's B-1 conditions change this threshold is unknown (NOT RELAYED).**

## 5. Tests and verification evidence

| Evidence | Result |
|---|---|
| `tests/desktop/system/test_log_manager.py`: `test_configure_silences_the_obs_library_logger`; `test_settings_level_does_not_re_enable_the_obs_library`; `test_obs_connection_parameters_never_reach_the_log_output` (a real `ReqClient` connection message with a dummy value reaches neither console nor file, while KYRON's own INFO still does); `test_obs_client_guard_passes_once_logging_is_configured`; an autouse fixture restores logger levels | Pass (22 tests in the file) |
| Full suite, clean export (`0f6bfcc` + the 24 M8 files) | 1,186 passed, exit 0 (2026-12-12) |
| `tools/architecture_validator.py` | 0 findings, 0 allowed secret markers |
| Live: after authenticated OBS use on 2026-12-11 and 12-12, the live password (compared in-process, never printed) is absent from `%LOCALAPPDATA%\KYRON\logs` and all KYRON data | Verified |

## 5a. Conditions verified (Owner-stated, 2026-12-12; executed by Claude)

Script: `C:\Users\Admin\AppData\Local\Temp\claude\s\493602862894\scratchpad\cr1_conditions_check.py` (temporary log folder; dummy credential).

| # | Condition (Owner's wording) | Check | Result |
|---|---|---|---|
| C-1 | "OBS library diagnostics are treated exactly within the approved scope" | After `LogManager.configure()`, list every logger whose level changed | **Only `obsws_python`**; its children `baseclient`, `reqs` and `events` are effectively CRITICAL. No other library or KYRON logger changed. **PASS** |
| C-2 | "KYRON executor failures remain surfaced" | Run `ObsExecutor` RECORD_START against a fake OBS that rejects `StartRecord` (code 501), through a configured `LogManager` | Outcome `failed`. User message: "OBS could not start recording (code 501)." The log output contains "OBS RECORD_START: failed.". `eren.engines.obs`, `eren.execution.mission_manager`, `eren.core.facade` and `integrations.obs.client` are all enabled at INFO. **PASS** |
| C-3 | "Credential-related tests remain retained" | Inspect the test files | Retained and passing: `tests/integrations/test_obs_client.py` (credential read and decoding, missing credential refused, typed errors without secret, refusal while the library would log, safe once silenced, no secret literal) and `tests/desktop/system/test_log_manager.py` (4 D11 tests, including a dummy password never reaching the output). **PASS** |
| C-4 | "Required provenance is recorded" | Inspect the provenance records | `docs/provenance/M8-OBS-INTEGRATION.md` (line 66) records the change. **But `docs/provenance/RT-001.md` row 12 still describes `desktop/system/log_manager.py` as "Reuse, byte-identical" to source `d24138eb…`**, which is no longer true, and row 26 (`tests/desktop/system/test_log_manager.py`, "1 E-1") predates the four added tests. `provenance_manifest.json` records only the **source** hash, which is unchanged, so `tools/provenance_check.py` correctly reports 0 findings. **PARTIAL:** the correction is in §6a, pending authorization |
| C-5 | "No unrelated logging behavior is changed" | Diff against `0f6bfcc` | +7 lines, 0 removed, confined to the constant and the loop in `configure()`. LM-1 to LM-5 are untouched (§4). **PASS** |

## 6a. Provenance correction (to be applied only with this record's authorization)

Add to `docs/provenance/RT-001.md`, after its mapping table:

> **Later change (not part of the relocation):** `desktop/system/log_manager.py` (row 12) and `tests/desktop/system/test_log_manager.py` (row 26) were modified after relocation by RT-001 change record CR-1 (M8-D11 (a), package OBS-001): the third-party `obsws_python` logger is set to CRITICAL in `LogManager.configure()`, and four tests were added. Row 12's "byte-identical" describes the relocation only. See `docs/packages/RT-001/CR-1_D11_LOGMANAGER_LIBRARY_SILENCING_<date>.md` and `docs/provenance/M8-OBS-INTEGRATION.md`.

The rows themselves and the manifest's source hashes are **not** rewritten, because they correctly record the relocation.

## 6. Traceability

- **Owner decisions:** M8-D2 (library), M8-D11 (a) (this change); `M8_CLOSEOUT_REPORT.md` §D (defect and options).
- **Package:** OBS-001, spec chain v0.1.0 → v0.3.1 (FR-OBS-02 logging guard).
- **Authority:** B-1, B-2 (`AA_DECISIONS_M8_B1-B8_RELAYED_2026-12-12.md`); review package `AA_REVIEW_PACKAGE_M8_OBS-001_2026-12-12.md` §A.2.
- **Governing texts:** ADR-011 D16; Coding Standard 0.3.5 §7.2; RT-001 FR-014 and LM-1 to LM-5.

## 7. Proposed `10_CHANGELOG.md` row (to be added only on authorization)

`| 1.7.0-CR-1 | [on approval] | Change approved by the Project Owner after Architecture Authority approval with conditions (B-1) | CR-1: `obsws_python` logger tree set to CRITICAL in `LogManager.configure()` (M8-D11 (a), OBS-001); no change to LM-1–LM-5, destinations, format, rotation or retention; record `CR-1_D11_LOGMANAGER_LIBRARY_SILENCING_<date>.md` |`

*(The version label follows ED-017/ED-018's specification v1.7.0. The Project Owner may choose another label.)*

## 8. Approval (NOT GIVEN — to be completed only on the Project Owner's explicit instruction)

- **B-1 conditions met:** the Owner-stated conditions C-1 to C-5 are verified (C-4 pending §6a). **Confirmation that they are the Authority's conditions:** [PENDING]
- **Project Owner approval of CR-1:** [PENDING]
- **Authorization to add this record and the changelog row to `docs/packages/RT-001/`, and the §6a annotation to `docs/provenance/RT-001.md`:** [PENDING]
