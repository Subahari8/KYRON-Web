# Provenance Record — M3 EREN Core / Facade (no package ID assigned)

Module group record (V1 Freeze 1.4.0 rule 11). Every source file below has an entry in `docs/provenance/provenance_manifest.json`, which `tools/provenance_check.py` verifies.

| Field | Value |
|---|---|
| Package | Module 3 "EREN Core / Facade" (Blueprint working plan, M3). **No package ID, specification, G1 or G2 exists.** |
| Authorization | The Project Owner authorized M3 implementation as a controlled development experiment that bypasses the formal approval cycle for M3 only (Owner instruction to Claude, 2026-12-10). It excludes voice, vision, AI/chat provider integration, memory, missions, the execution queue, integrations, M4 and later work, commits, merges, pushes and governance-document changes. It is not a G1 or G2 record. |
| Repository identity | `ErenAI` — commit read through `docs/provenance/sources.json` (`KYRON_UNIFIED_SOURCES/ErenAI_2026-12-05`, read-only) |
| Original commit | `3509a41dfe7874fb3d045192ed797df45c000f57` |
| Destination baseline | `KYRON_UNIFIED` `main` at `5b1221b` plus the uncommitted M1 (RT-004) and M2 working tree |
| Implementing agent | Claude (A-6) |

## Sources and destinations

Source SHA-256 = SHA-256 of the `3509a41` blob, computed at implementation.

| Source path | Source SHA-256 | Destination | Action |
|---|---|---|---|
| `Knowledge/brain_commands.json` | `955a775ee0fb8ad0ff409003129694ff505214645068ce336ca604a4b6e73b59` | `eren/brain/knowledge/brain_commands.json` | Reuse in M3; **rewrite since M7** (RUN action, Owner decision M7-D2; see `M7-GODOT-INTEGRATION.md`) |
| `Knowledge/language.json` | `bccb382a342f4f7ad6898cc639ae890e7ddc12aea8838f0d1ca6d690cb2b0058` | `eren/brain/knowledge/language.json` | Reuse |
| `Knowledge/engines.json` | `59f7658cb91d8fa2b4774c43f8446b0d802d99f6c3dd46ab291a5687f37208ba` | `eren/brain/knowledge/engines.json` | Reuse |
| `Knowledge/objects.json` | `2b0374eac6d15124b1541cd630b7d05fdcf5dfd8246d7020f09b990eb116ca63` | `eren/brain/knowledge/objects.json` | Reuse |
| `Knowledge/colors.json` | `9c80cb4e7008d715254b38ebfc1f9831faf0db2c3a3ba77085e726c0a67ba9f7` | `eren/brain/knowledge/colors.json` | Reuse |
| `Knowledge/materials.json` | `7580bc87904abefcc7da5e775a27743b78b31e327a2ac37ab063e0770395cbab` | `eren/brain/knowledge/materials.json` | Reuse |
| `Knowledge/modifiers.json` | `3ccbf106d8173b747733e73cc865a4e0b36e5d2a68cf85220cdff1d0e2c3955e` | `eren/brain/knowledge/modifiers.json` | Reuse |
| `Knowledge/directions.json` | `0dfb106fd290b88e728604e7f0727115ea0b84bf602883cd1426b4117f0d5e7f` | `eren/brain/knowledge/directions.json` | Reuse |
| `Knowledge/units.json` | `d6fad30486dfd93964aa6c7d3e20afbb26a47edb618a777aa347ded4d8a37044` | `eren/brain/knowledge/units.json` | Reuse |
| `Knowledge/file_types.json` | `c84697ad0a4d146d6c7115613b49e77e30df32e909d1bc18bdf46c29f0da91a7` | `eren/brain/knowledge/file_types.json` | Reuse |
| `Knowledge/project_types.json` | `2b819898d25e6c48491d49568ad2dbaffdce40ff2c71510446c6bd0932970667` | `eren/brain/knowledge/project_types.json` | Reuse |
| `Knowledge/numbers.json` | `b5e1585075e53dd7c62721d8c0f5e37e01b3aefe0f2bdf38e5c284db3e266653` | `eren/brain/knowledge/numbers.json` | Reuse |
| `Engines/Brain/tokenizer.py` | `c63e3c392c87de290235b3fe0175487b0c0d1b906f482ff9704924a90d638945` | `eren/brain/text.py` | Combine |
| `Engines/Brain/normalizer.py` | `00db579e801bc61de54aa19bbd5498e5ea13ad9a7dbcbc37f0b2db18406c7584` | `eren/brain/text.py` | Combine |
| `Engines/Brain/classifier.py` | `b569d00787649dde09861113740d32ae157df3cf15ddc7cf1c73bd45d34d5ebf` | `eren/brain/extraction.py` | Combine |
| `Engines/Brain/entity_extractor.py` | `bca6e4f913101084d583180495f46e1343c456c859ec100966c81e1439db5fdc` | `eren/brain/extraction.py` | Combine |
| `Engines/Brain/engine_extractor.py` | `de6ab2c127ab3468f32e0a8c87a64027fd9c45b3f9307714cd62bfced1cec96f` | `eren/brain/extraction.py` | Combine |
| `Engines/Brain/object_extractor.py` | `c02f9912400b1430de15695093cfe2e56db92205a95bb4cba3a511ac48856622` | `eren/brain/extraction.py` | Combine |
| `Engines/Brain/quantity_extractor.py` | `a6164df95164ac2ec738059212a24d1f2b6a3276497c354e43785be1ca487c2c` | `eren/brain/extraction.py` | Combine |
| `Engines/Brain/color_extractor.py` | `12ce5d6e18b054b44c39f1c84f4a83d091be47a12507f2242ae1005abe4e195b` | `eren/brain/extraction.py` | Combine |
| `Engines/Brain/material_extractor.py` | `97c09ec3d8547027ebdf41f43bca034e88c03faed0cb4cda9ffd1b1b3433db3f` | `eren/brain/extraction.py` | Combine |
| `Engines/Brain/modifier_extractor.py` | `80fe2441f84b728057b9acce84e3e1f9aaac0e8ec71218f7ec98ffb9a9a2d612` | `eren/brain/extraction.py` | Combine |
| `Engines/Brain/direction_extractor.py` | `07fffbd5d96e19343644392dea81dbc4a02f23e03bfc18bc5dd67a0f18719d4e` | `eren/brain/extraction.py` | Combine |
| `Engines/Brain/unit_extractor.py` | `22eb63d578a4de4a5bda84fe609e07660dabde571ca330c7fabe81ec74d23b8e` | `eren/brain/extraction.py` | Combine |
| `Engines/Brain/file_type_extractor.py` | `8e546f233c1aafd4feb87378e6842e94e200c048b519c266208d4d8f2fb4f47c` | `eren/brain/extraction.py` | Combine |
| `Engines/Brain/project_type_extractor.py` | `87f8715a8d5bf391e25501987cc3c12cd511184f8fce4d0255137c18a8355e08` | `eren/brain/extraction.py` | Combine |
| `Engines/Brain/semantic_engine.py` | `cf291fc01aed5eaa529a30943fcf132dd01e0a2ae8d9f5e3ff24996eac2717f6` | `eren/brain/thought.py` | Rewrite |
| `Engines/Brain/thought_validator.py` | `bc6d6b4de3b17f8069f9a4696209ae14d090959e360ce3f9196993928c92c758` | `eren/brain/validation.py` | Rewrite |
| `Engines/Brain/brain_engine.py` | `2c243c9c80b03ffc416302ed0108c845b0945587815686d2564769e3ae93731d` | `eren/brain/brain.py` | Rewrite |
| `Managers/knowledge_manager.py` | `05152bd85760b6278826a74da92b854e6f911f8913d420b53be6c9e0e3fb6aa0` | `eren/brain/knowledge.py` | Rewrite |
| `Engines/Brain/confidence.py` | `6ae269e0e7e74bd28fe9ac7a5f741fbbd61d61f66ab43b0b6db4636f43e35b12` | — | Exclude |
| `Engines/Brain/validator.py` | `b8a509a4ab4ecfa6e53eda435c46c6c0bfefc817cdc856b3efbaa00c43a8c8d4` | — | Exclude |

**New files (no source entry):** `eren/conversation/handler.py`, `eren/core/contracts.py`, `eren/core/facade.py`, `desktop/ui/eren_bridge.py`; tests `tests/eren/**` (including `tests/eren/brain/source_brain_golden.json`, the recorded output of the original source Brain), `tests/desktop/ui/test_eren_integration.py`, `tests/desktop/system/test_eren_composition.py`; this record.

**Modified files:** `desktop/system/startup_manager.py`, `desktop/ui/window_manager.py`, `desktop/ui/main_window.py`, `desktop/ui/unified_input.py`, `desktop/ui/ai_core.py`, `desktop/ui/stylesheet.py`, `desktop/workspaces/home.py`; guard tests `tests/desktop/test_boot_foundation_boundaries.py` and `tests/desktop/test_desktop_ui_core_boundaries.py` (narrowed to allow `eren.core` and EREN's one stop cleanup); `tests/tools/test_provenance_check.py` line 175: `49` → `81` (DV-1 §4 item 4).

## Explanation

- **Knowledge (reuse).** The twelve tables the Brain reads, byte-identical. Not carried: the empty (0-byte) source files `applications.json`, `blender.json`, `commands.json`, `godot.json`, `people.json`, `projects.json`, `tools.json`, `websites.json`, and the unused `Knowledge/blender/*`, `Knowledge/Scenes/*`.
- **Pipeline (combine/rewrite).** Behaviour is unchanged and pinned by characterization tests that compare the reconstruction with the output of the original source (`think`, 38 cases, 0 differences). Changed form only: one generic `first_match` replaces twelve copies of the same loop; knowledge is injected instead of loaded at import time; the Thought is a frozen dataclass whose `as_dict()` gives the source shape; validation returns a value instead of a dictionary. Added (not a source behaviour): `BrainResult.actions_found` / `targets_found`, listing every matching category so the conversation seam can refuse ambiguous requests. Not carried: every `__main__` self-test block, `print` output, and the module-level knowledge cache.
- **Source quirks kept, on purpose:** multi-word knowledge entries (`"look for"`, `"obs studio"`, `"task manager"`, `"blender project"`, …) never match; `eren` is an ignore word, so project type `EREN` is unreachable; the first category in file order wins, not the first word; **negation is ignored** (`"don't close blender"` is understood as CLOSE BLENDER).
- **Excluded:** `confidence.py` and `validator.py` are not called by the source pipeline (`brain_engine.think` uses `thought_validator` only); the empty `planner.py` and `reasoner.py` have no content.
- **Not carried at all from ErenAI:** `eren.py` (voice loop, AI, OBS, OCR, tray, consoles), `Core/command_engine.py` and the web/system engines (the source Brain never drove them; execution is a later module), `Core/dispatcher.py`, `engine_registry.py`, `state.py` (absorbed into later designs per ADR-011 D10).

## Tests

Recorded in the M3 implementation report of 2026-12-10 (executed runs only).
