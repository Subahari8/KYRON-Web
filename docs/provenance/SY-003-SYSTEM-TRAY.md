# Provenance Record — M14 System Tray and Launch at Login (package SY-003)

| Field | Value |
|---|---|
| Package | M14, V1 area 16 "System Tray and Launch at Login" (A-4 R6 §3 row 16). Package ID **SY-003**, **G1** granted 2026-12-17; specification **SY-003 v0.1.2** (SHA-256 `351a45e567a7283297217622a0cac815fe3acbdd624dad0046213cafe05f4785`) and MP-1 contract clarification (SHA-256 `00534e407f45157bf593d87ea752681e47844496979110d2608d94fc214b7830`) approved by the Project Owner 2026-12-17; **G2** granted 2026-12-17 (`docs/governance/records/OWNER_DECISION_RECORD_SY-003_G2_2026-12-17.md`) |
| Scope | Owner decisions M14-D1 to M14-D9: tray icon with Open KYRON / Start with Windows / Exit KYRON; closing the window hides it (one-time explanation); launch at login per user, default off; one KYRON at a time; visible start with a fixed-text briefing, plan statements acknowledged without starting anything, "you can rest" hides the window |
| Architecture | ADR-011 D3 (`desktop/system` owns tray and start-up), D4, D5, D10, D11; ADR-011 Addendum A; Architecture Authority AA-T1 to AA-T9 |
| Repository identity | `ErenAI` snapshot **S-ERN-1** (`KYRON_UNIFIED_SOURCES\ErenAI_2026-12-05`); files read directly |
| Destination baseline | `KYRON_UNIFIED` `experimental/m1-m6` at `4eb9aa3` |
| Implementing agent | Claude (A-6) |

## Sources and destinations

| Source path (S-ERN-1) | Source SHA-256 | Destination | Action |
|---|---|---|---|
| `Managers/tray_engine.py` | `0264bc66a4f6404c737c7051728eb9a1438c499aca5f95cf9182b02b2ef4defb` | `desktop/system/tray.py` | Rewrite |
| `Managers/startup_manager.py` | `3008aefd13b16005e7d6eef90938535c2174982eb88966f42e87189ae63de038` | `desktop/system/launch_at_login.py` | Rewrite |

Source SHA-256 is the snapshot file's SHA-256, equal to the S-ERN-1 manifest value.

## What changed in the rework

- **Tray library:** `pystray` and PIL (a second event loop on its own thread) became Qt's `QSystemTrayIcon` on the main thread; no new dependency.
- **Menu:** "Show Console" / "Hide Console" / "Exit" became Open KYRON / Start with Windows / Exit KYRON. The status title ("Status: Listening") is not carried forward (no voice in V1, B-11).
- **Exit:** `os._exit(0)` (no clean-up) became the normal Qt quit, so the existing shutdown path stops EREN's workers; a running mission asks first.
- **Start-up entry:** a `Eren.lnk` shortcut in the Startup folder made through `winshell` and `win32com`, pointing at `startup_manager.py` itself, became one per-user value `KYRON` under HKCU `…\CurrentVersion\Run` that starts `pythonw.exe main.py --at-login`, read and written with the standard `winreg` module only. Windows' own switch-off in Task Manager (`StartupApproved\Run`) is read and respected, never changed.
- **Errors and logging:** `print(e)` became named loggers that record only the change or the error type; no paths (D16).
- **Not carried forward:** the voice phrases "enable startup", "disable startup", "startup status" in `eren.py` (register R-35, replaced by the tray entry "Start with Windows"); `Managers/console_manager.py` (no console in the desktop app).
- **New, without a source:** `desktop/system/single_instance.py` (lock file and a local channel limited to the current Windows user) and `eren/conversation/daily.py` (fixed briefing and answer texts) have no ErenAI source and are not listed in the manifest.
