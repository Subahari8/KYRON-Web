# Provenance Record — Local AI Runtime Management (package AI-011)

| Field | Value |
|---|---|
| Package | AI-011 "Local AI Runtime Management". **G1** granted 2026-12-18 and specification **v0.1.5** (SHA-256 `94fc448123dc9ecd8b06ba1d51d765ffba1872c7e7dcadcc2db229baa32396fd`) approved (`docs/governance/records/OWNER_APPROVAL_RECORD_AI-011_STAGE2_G1_SPEC_2026-12-18.md`); **G2** granted 2026-12-18 (`docs/governance/records/OWNER_DECISION_RECORD_AI-011_G2_2026-12-18.md`) after the Architecture Authority's readiness confirmation (`AA_RULING_RECORD_AI-011_G2_READINESS_2026-12-18.md`); probe re-run on Ollama 0.40.24 ruled immaterial (`AA_RULING_RECORD_AI-011_P-2_RERUN_2026-12-18.md`) |
| Scope | Owner decisions D-1 to D-5 and O-1 to O-7: KYRON starts Ollama when it is absent (owned, in a Windows job object), loads and keeps the `chat` model loaded, uses an Ollama started outside KYRON without preloading, stops all runtime work while the window is hidden during preparation, unloads the model at exit, and shows a truthful status |
| Architecture | ADR-011 D3, D4, D5, D11, D15, D16; ADR-011 Addendum B Revision 0.6 (§4.1 adapter placement, step (e) of the one facade clean-up); ED-025 |
| Repository identity | None. No source snapshot is used |
| Destination baseline | `KYRON_UNIFIED` `experimental/m1-m6` at `ec02e1512a400fe534a8922df30e473d8b4301ea` |
| Implementing agent | Claude (A-6) |

## Sources and destinations

No ErenAI or other source file was read, copied or adapted. All code is new, written against specification v0.1.5 and the probe results (`AI-011_PROBE_REPORT_P1-P6_2026-12-18.md`, `AI-011_PROBE_RERUN_0.40.24_2026-12-18.md`). No entry is added to `provenance_manifest.json`.

| Destination | Action |
|---|---|
| `integrations/ollama/__init__.py`, `integrations/ollama/server.py` | New (owned `ollama.exe serve` in a kill-on-close job object) |
| `eren/ai/runtime.py` | New (the one runtime worker, its queue and states) |
| `eren/ai/ollama_provider.py` | Extended (raw-socket client, runtime API, optional `keep_alive` on chat) |
| `eren/ai/service.py`, `eren/core/facade.py` | Extended (runtime gate for `chat`, composition, step (e), visibility and status pass-through) |
| `desktop/ui/eren_bridge.py`, `desktop/ui/main_window.py`, `desktop/ui/window_manager.py` | Extended (status signal to the detail line; window visibility to EREN) |
| `tools/architecture_validator.py` | `integrations/ollama` added to the checked packages |

## Dependencies

None added. Standard library only (`socket`, `threading`, `queue`, `ctypes`, `subprocess`); PyQt6 as before.

## Notes

- Ollama's HTTP API is used as documented by Ollama and as observed in the probes (`/api/version`, `/api/tags`, `/api/ps`, `/api/generate` with `keep_alive`). No Ollama code is included.
- The Windows calls (`CreateJobObjectW`, `SetInformationJobObject`, `AssignProcessToJobObject`, `IsProcessInJob`, `QueryInformationJobObject`, `TerminateJobObject`, `WSAIoctl` with `SIO_TCP_INITIAL_RTO`) are made through `ctypes` from their documented signatures.
