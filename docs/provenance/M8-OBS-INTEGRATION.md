# Provenance Record — M8 OBS Recording Integration (package OBS-001)

| Field | Value |
|---|---|
| Package | Module 8 (working module plan), V1 area 11 "OBS Integration" (A-4 R6 §3 row 11). Package ID **OBS-001** assigned and **G1** granted by the Project Owner (M8-D1 (b), 2026-12-11). Specification `KYRON_Review\M8_OBS_Integration_2026-12-11\OBS-001_SPECIFICATION_DRAFT.md` (v0.1.0, **not approved**); **no G2** |
| Scope | Connect to a running OBS; start/stop recording with a named session (OBS records to its own configured folder, Owner decision M8-D12); scene switch; session naming; password from configuration. **Not in scope:** OBS launch or close (M8-D5); clip marking, file renaming, scene/source listing, the KYRON Camera, Windows Camera file organization (M8-D8 to D10; register R-27 to R-33) |
| Authorization | Project Owner decisions M8-D1 to M8-D10 (`KYRON_Review\M8_OBS_Integration_2026-12-11\PO_M8_DECISIONS_2026-12-11.md`) and the explicit authorization of Phase D experimental implementation, including the download of `obsws-python` 1.8.1 and `websocket-client` 1.9.2 (2026-12-11). Not G2, not production routing, not merge |
| Architecture | ADR-011 D10/D11 and AA-05: EREN facade → Mission Manager → executor registry → `eren/engines/obs.py` (executor; session rules in `eren/engines/obs_session.py`) → `integrations/obs/client.py` (obs-websocket 5 through `obsws-python`; password from `integrations/obs/credentials.py`) → OBS Studio. OBS is never launched, closed or killed. The OBS-client adapter exception to ADR-001 Q-2 is accepted in principle by the Architecture Authority (AA-3), pending the Project Owner's approval and recording |
| Dependency | `obsws-python` 1.8.1 (GPL-3.0-only) and `websocket-client` 1.9.2 (Apache-2.0), installed with `pip --require-hashes` (SHA-256 `dbdba02b…af6c`, `e1a67383…50ce`); `requirements.txt`: `obsws-python>=1.8,<2` |
| Repository identity | `ErenAI` snapshot **S-ERN-1** (`KYRON_UNIFIED_SOURCES\ErenAI_2026-12-05`). The Project Owner's `OBSBridge.zip` and `Eren-Ai\Engines\obs_engine.py` were verified byte-identical to it. Files read directly; no Git command was run in the snapshot |
| Destination baseline | `KYRON_UNIFIED` `experimental/m1-m6` at `0f6bfcc` |
| Implementing agent | Claude (A-6) |

## Sources and destinations

The 19 manifest entries with record `docs/provenance/M8-OBS-INTEGRATION.md` list each source's SHA-256 (equal to the S-ERN-1 manifest).

| Source (S-ERN-1) | Destination | Action |
|---|---|---|
| `Engines/OBSBridge/Connection/` `obs_connection`, `recording_connection`, `recording_stop_connection`, `recording_status_connection`, `scene_connection`, `scene_list_connection`, `current_scene_connection` | `integrations/obs/client.py` | Rewrite |
| `Engines/OBSBridge/Connection/recording_path_connection.py` (setting OBS's recording folder) | — | Exclude (M8-D12: OBS records to its own folder) |
| `Engines/RecordingSession/session_manager.py` | `eren/engines/obs_session.py`, `eren/engines/obs.py` | Rewrite |
| `Engines/RecordingSession/` `series_manager`, `part_manager`, `folder_builder`, `metadata_manager` | `eren/engines/obs_session.py` | Rewrite |
| `Engines/obs_engine.py` | `eren/engines/obs.py`, `eren/engines/obs_session.py` | Rewrite of **`mark_clip` only** (timestamp markers, OBS-001 v0.3, M8-D17 to D22). Not carried forward: the global `clip_marks.txt`, the wall-clock timer and the fixed note; newest-file renaming (R-28); camera renaming and focus (R-29, R-33); the second OBS library |
| `Engines/OBSBridge/Utils/obs_launcher.py`, `Executors/launch_obs_executor.py` | — | Exclude (no launch in V1; R-31) |
| `Engines/OBSBridge/Connection/source_list_connection.py` | — | Exclude (R-30) |
| `Engines/OBSBridge/command_processor.py` (and the queue → bridge → adapter call chain, which was not a queue) | — | Exclude (replaced by the executor registry) |
| `Engines/OBSBridge/Tests/test_locator.py` (imported a module that does not exist) | — | Exclude |

## What changed in the rework

- **Credentials:** the hard-coded password (rotated by the Project Owner) became Windows Credential Manager (`KYRON/OBS-WebSocket`, stored by the Project Owner with `cmdkey`), read with `ctypes` `CredReadW`. No secret literal exists, and it is never logged or shown.
- **Connections:** a new connection per call that was never closed became one connection per action, always closed. Errors that were swallowed into `False`/`None` became typed errors. The `recording_status` defect (always `None`) is gone.
- **Secret-safe logging:** `obsws-python` logs its connection parameters, including the password, at INFO level (verified with a dummy value). The client **refuses to connect** unless the library's loggers are silent up to ERROR; it only reads that state and never changes logging configuration (ADR-011 D16). Silencing the library centrally needs a decision outside OBS-001 (see the M8 closeout).
- **Sessions (M8-D6 as revised by M8-D12):**
  - `<root>\<Series>\Part NNN\` with an `OBS\` folder, sanitized names and exclusive part creation;
  - an atomic `session.json` that is actually updated (ready, recording, saved, unknown, failed, interrupted) and holds the **exact** file OBS returned;
  - **OBS records to its own configured folder; KYRON never reads or changes it** (no `SetRecordDirectory`, no restore);
  - moving the recording into the session ("organize recording", M8-D13 to M8-D16) is **not implemented** until the Architecture Authority decides (M8-D14).
- **Start confirmation (F-1a):** OBS starts its output after it answers `StartRecord` (the first live test showed about 115 ms). The executor polls the status for up to 5 s; without confirmation the outcome is OUTCOME_UNKNOWN, never FAILED.
- **Outcomes** are evidence-based (M8-D7). A stop is "saved" only when the returned file exists with a non-zero, stable size.

## Timestamp markers (OBS-001 v0.3; Owner decisions M8-D17 to M8-D22)

- **Phrases:** "mark this", "mark it", "mark this clip/moment", "mark (the) clip", "add (a) marker", "marker", with an optional note ("as", "for"), "please"/"now", and negation handled. Implemented in `eren/brain/phrases.py`; `eren/brain/validation.py` (action `MARK`).
- **Time:** OBS's own `GetRecordStatus.outputDuration` (ms), verified live on OBS 33.0.3 before use; no wall-clock fallback. Implemented in `integrations/obs/client.py` `record_status()`.
- **Storage:** **only** the recording's `session.json`, as `"markers": [{"id", "timestamp", "milliseconds", "note"}]`, ids sequential per session. Each addition rewrites the file atomically, and a failed write leaves the previous file intact (the temporary file is removed). No `markers.txt` or other store (D20). Implemented in `eren/engines/obs_session.py`.
- **Executor:** `MARK` is refused when OBS is not recording, when there is no KYRON-started session (D21), when OBS reports no time, or when a note is longer than 100 characters; FAILED when the session cannot be saved. Notes are never logged. Implemented in `eren/engines/obs.py`.
- **Legacy comparison:** `mark_clip` used a wall-clock timer, a fixed note "Content moment" and one global `C:\Eren\Journal\clip_marks.txt` for all recordings; it was not wired in the current `eren.py` (imported, never called; undefined globals).

## F-1 fix: recording association (Owner-approved plan, 2026-12-12)

- **Problem (reproduced live):** after a KYRON recording was stopped and a new one started with OBS's own buttons, markers and the stop's file attached to the stale KYRON session.
- **Fix:** at a confirmed start, `session.json` gains `obs_origin` (`now − outputDuration`, ms). A marker or a stop is associated only when OBS's current origin lies within 3.0 s of it; sessions without an origin use their `created` time (−1 s to +9 s). Not associated → the marker is refused; at stop, OBS is still stopped but its file is not linked, and the stale session becomes `interrupted`.
- **Unchanged:** the clock never supplies a timestamp; markers keep OBS's `outputDuration`. No new OBS request (`_stop` and the start wait read the same `GetRecordStatus`).
- **Accepted limitation:** a pause in OBS longer than 3 s looks like a restart. Residual: an OBS-side stop and restart completed within 3 s cannot be told apart.
- **Files:** `eren/engines/obs.py`, `eren/engines/obs_session.py`; tests in `tests/eren/engines/test_obs_markers.py`, `tests/eren/engines/test_obs_executor.py`, `tests/integrations/fake_obs.py`.

## Related changes in M8

- `eren/brain/phrases.py` (new) and `eren/brain/brain.py`: the OBS phrase matcher runs before word matching (M8-D4). A bare "record" takes no name, so the source characterization case "record a clip with the camera" keeps its source meaning. After the first live test: a trailing "now"/"please" and "stop (the) obs recording" are accepted (F-3), and a leading article is removed from names (F-4).
- `eren/brain/thought.py`: an optional `name` field, included in `found()` but **not** in `as_dict()` (the source shape is unchanged).
- `eren/brain/validation.py`: the new actions need a target.
- `eren/planning/plan.py`: titles include the name.
- `eren/core/facade.py`: the OBS executor is registered.
- `desktop/system/log_manager.py` (RT-001): `configure()` sets the third-party logger `obsws_python` to CRITICAL (`SILENCED_LIBRARY_LOGGERS`), so the library's connection message with the password, and its request payloads, never reach KYRON's console or log file. Owner decision **M8-D11 (a)** (2026-12-11), to be confirmed by the Architecture Authority with OBS-001's specification review. KYRON's own loggers are unchanged. Regression tests in `tests/desktop/system/test_log_manager.py`. The client's fail-closed guard stays in place.
- **Boundary tests:** the M1, M2, M3 and EREN boundary tests now allow `integrations/obs` and the OBS client, as M6 and M7 did. The provenance entry count is 158 → 177.
