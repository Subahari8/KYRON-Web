# Provenance Record — M11 Premiere Launch: start Premiere with the configured project (package PR-003)

| Field | Value |
|---|---|
| Package | M11, V1 area 12 "Premiere Integration" (A-4 R6 §3 row 12; Q-A4-3). Package ID **PR-003**, **G1** granted 2026-12-12; specification **PR-003 v0.1.1** (SHA-256 `6a952286809a97b78caf62b9b136ce26aad3b0fe0bb80c12186a2d6746567652`) approved by the Project Owner 2026-12-12; **G2** granted 2026-12-12 (`docs/governance/records/OWNER_DECISION_RECORD_PR-003_G2_2026-12-12.md`) |
| Scope | Owner decisions M11-D1 to M11-D7: OPEN only (Premiere with the one configured `.prproj`, or alone); configuration `%LOCALAPPDATA%\KYRON\premiere.json`, created on first use with the detected program; the M7 launch-outcome rule, which reports only what was observed of the started process (AA-P3); target words "premiere", "premiere pro", "adobe premiere" |
| Architecture | ADR-011 D3 (`integrations/video_editing`, Q-6), D10 (missions), D11; ADR-001 V1 addendum r3 (Premiere launcher as adapter exception, AA-3); ADR-005 contract r11; Architecture Authority AA-P1 to AA-P5 |
| Repository identity | `ErenAI` snapshot **S-ERN-1** (`KYRON_UNIFIED_SOURCES\ErenAI_2026-12-05`); files read directly |
| Destination baseline | `KYRON_UNIFIED` `experimental/m1-m6` at `336801e` |
| Implementing agent | Claude (A-6) |

## Sources and destinations

| Source path (S-ERN-1) | Source SHA-256 | Destination | Action |
|---|---|---|---|
| `Engines/VideoEditingBridge/Utils/premiere_launcher.py` | `e9011bcbad7bfd7f959edcbdc4d2b45d3abbb53d3cbfb5db45b82e939a754d56` | `integrations/video_editing/premiere_launcher.py` | Rewrite |
| `Engines/VideoEditingBridge/Executors/open_project_executor.py` | `0884b2bea29273bfffa2eb4e5213a72542557adb097e9ed3e034757091140f8d` | `eren/engines/premiere.py` | Rewrite |
| `Engines/VideoEditingBridge/Executors/create_project_executor.py` | `4c04df665ec9cee2309d75f0c6ab0ae32fa818bb77bd5cbbb25ced88b46eddb0` | — | Exclude (created no project; project creation is V2, register R-08) |

Source SHA-256 is the snapshot file's SHA-256, equal to the S-ERN-1 manifest value.

## What changed in the rework

- **Program path:** the hard-coded `…\Adobe Premiere Pro 2025\Adobe Premiere Pro.exe` became the per-user `premiere.json`, created once on first use with the newest detected `Adobe Premiere Pro <year>` program; an existing file is never changed.
- **Project:** the source checked that a project path existed and then only launched Premiere ("Project ready to open"); now the configured `.prproj` is passed on Premiere's command line (verified on Premiere Pro 2026, V-1).
- **Launch:** a detached process from an argument list (never a shell); a check of about 2 s reports only what the started process did, never that the project loaded (AA-P3). KYRON never closes Premiere.
- **Logging:** named loggers with outcome kinds and exit codes only; no `print`; no paths (D16).
- **Not carried forward:** the VideoEditingBridge (bridge server, command processor, timeline, sequence, export and the other executors) — V2 (register R-08); DaVinci Resolve code — not carried forward.
