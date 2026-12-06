# Provenance Record — {{MODULE_GROUP}}

Template for one module group (Blueprint Revision 2.2 §0.2; V1 Freeze 1.4.0 rule 11). Copy to `docs/provenance/<group>.md`. Every source file listed here also has an entry in `docs/provenance/provenance_manifest.json` (format: `MANIFEST_FORMAT.md`), which `tools/provenance_check.py` verifies.

| Field | Value |
|---|---|
| Package | {{PACKAGE_ID}} (G1 / G2 references) |
| Repository identity | `KYRON` or `ErenAI`, with the repository path |
| Original commit | KYRON: `7485b607…` (code) or `f875bed1…` (governance). ErenAI: `3509a41d…` plus the working tree as captured in snapshot S-ERN-1. KYRON uncommitted state: snapshot S-KYR-1 |
| Implementing agent | {{IMPLEMENTATION_AGENT}} |

## Sources and destinations

| Source path | Source SHA-256 | Destination file(s) | Action |
|---|---|---|---|
| | | | Reuse / Rewrite / Combine / Split / Exclude |

## Explanation

What changed and why, and **every behaviour intentionally not carried over**. Each behaviour not carried over is also entered in `docs/governance/FUNCTIONALITY_REGISTER.md` (rule 12).

## Tests

| Test file | Command | Result (from an executed run) |
|---|---|---|
| | | |
