# Provenance Record — M12 Web Commands: open listed sites and search Google or YouTube (package EX-004)

| Field | Value |
|---|---|
| Package | M12, V1 area 8 (A-4 R6 §3 row 8; Q-A4-5). Package ID **EX-004**, **G1** granted 2026-12-17; specification **EX-004 v0.1.1** (SHA-256 `5d9ec93929f1b906a255aec4bb27e0646dd9e1820dfaccf27da026b8c0439100`) approved by the Project Owner 2026-12-17; **G2** granted 2026-12-17 (`docs/governance/records/OWNER_DECISION_RECORD_EX-004_G2_2026-12-17.md`) |
| Scope | Owner decisions M12-D1 to M12-D7: open a site from `%LOCALAPPDATA%\KYRON\web.json` (created once with six sites), and search Google or YouTube, in the default browser; typed addresses refused |
| Architecture | ADR-011 D9, D10 (direct request, not a mission), D11 (`eren/engines/web.py`, `webbrowser`), D15, D16; ADR-002 V1 addendum r4; Architecture Authority AA-W1 to AA-W5 |
| Repository identity | `ErenAI` snapshot **S-ERN-1** (`KYRON_UNIFIED_SOURCES\ErenAI_2026-12-05`); files read directly |
| Destination baseline | `KYRON_UNIFIED` `experimental/m1-m6` at `27a8c84` |
| Implementing agent | Claude (A-6) |

## Sources and destinations

| Source path (S-ERN-1) | Source SHA-256 | Destination | Action |
|---|---|---|---|
| `Engines/web_engine_next.py` | `b649da0595427857a28c1c815bb4f45ebc4647af70223ad9f69addcfae50b8c0` | `eren/engines/web.py` | Combine |
| `Engines/web_engine.py` | `3380a10256922011819cbe7ed1fb12235b8d70cf2470e96392ac1ad7b8c1b2d5` | `eren/engines/web.py` | Combine |

Source SHA-256 is the snapshot file's SHA-256, equal to the S-ERN-1 manifest value.

## What changed in the rework

- **Sites:** the six addresses of `web_engine_next.py` became the first content of the per-user `web.json`; an existing file is never changed.
- **Recognition:** the source opened a site for any sentence containing "youtube" or "google"; now only a complete supported form matches, after application commands (AA-W1).
- **Search:** the source did not encode the search text; now it is URL-encoded and added to a fixed address.
- **Address check (new):** only `https` addresses with a normal public-style domain name reach the browser (AA-W4).
- **Answers:** KYRON reports that it asked the browser, never that a page opened (AA-W5).
- **Logging:** request type and outcome only; the source printed the search text (D16).
