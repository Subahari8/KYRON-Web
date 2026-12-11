# Provenance Record — M6 Blender Integration: CREATE through the command queue (no package ID assigned)

Module group record (V1 Freeze 1.4.0 rule 11). Every source file below has an entry in `docs/provenance/provenance_manifest.json`, which `tools/provenance_check.py` verifies.

| Field | Value |
|---|---|
| Package | Module 6 (Blueprint working plan, M6), limited to Blender CREATE on Blender 5.1.x. **No package ID, specification, G1 or G2 exists.** |
| Authorization | The Project Owner approved the M6 Owner Decision Package (2026-12-11), recorded word for word in `KYRON_Review\M6_Blender_Preparation_2026-12-11\PO_M6_DECISION_2026-12-11.md`. The decisions: <ul><li>OD-1 A: one file per command;</li><li>OD-2: Path B (Path A excluded);</li><li>OD-3: CREATE only;</li><li>OD-4: no launching or closing of Blender;</li><li>OD-5: negation guard;</li><li>OD-6: queued-cancel fix;</li><li>OD-7: Blender 5.1.x;</li><li>OD-8: the experimental bypass is extended to M6, strictly for uncommitted personal-use development and hands-on testing, with the temporary phase-order departure accepted;</li><li>OD-9: Functionality Register dispositions;</li><li>OD-10: the interim rule, a successful withdrawal is reported as `OUTCOME_UNKNOWN`;</li><li>OD-11: the hands-on test.</li></ul> **Not production routing** (ADR-005 r9 AQ-6: the ADR-002 addendum is pending); not formal G1/G2 |
| Architecture | Queue Client → command queue (`%LOCALAPPDATA%\KYRON\blender\{inbox,processing,outbox,withdrawn}`) → Bridge Server → Adapter → Executors → Blender API, as the Project Owner set it. The executor contract is ADR-005 r9 (in effect; Decision Log 1.8.0) |
| Repository identities | `ErenAI` snapshot **S-ERN-1** (`KYRON_UNIFIED_SOURCES\ErenAI_2026-12-05`). The BlenderBridge exists only in the snapshot, not in commit `3509a41`. Files were read directly; no Git command was run in the snapshot |
| Destination baseline | `KYRON_UNIFIED` `main` at `5b1221b` plus the uncommitted M1–M5 working tree |
| Implementing agent | Claude (A-6) |

## Sources and destinations

Source SHA-256 is the snapshot file's SHA-256, equal to the S-ERN-1 manifest value.

| Source path (S-ERN-1) | Source SHA-256 | Destination | Action |
|---|---|---|---|
| `Engines/BlenderBridge/Executors/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | — | Exclude |
| `Engines/BlenderBridge/Executors/camera_executor.py` | `b2fc62ac6aae2584772513082595eb17df84b9f33dc0cdd783a90769d49a5a7e` | — | Exclude |
| `Engines/BlenderBridge/Executors/create_executor.py` | `c044f40e0c3f2c0c5392f422705068200ba5e5402ebc3dc8a9e891abfc1caddf` | `integrations/blender/addon/kyron_bridge/executors/create.py` | Combine |
| `Engines/BlenderBridge/Executors/delete_executor.py` | `af358a7ff0fe4abe9811f73a91a18d18df93c3c437ed8800336bcff38f86f6ac` | — | Exclude |
| `Engines/BlenderBridge/Executors/duplicate_executor.py` | `b1724785bd38611cef297ebb1029afd0112924bcc4a790b94c385fe1bb51d74f` | — | Exclude |
| `Engines/BlenderBridge/Executors/hide_executor.py` | `be54049c1893da0d5a2d455c0db2febe20bf0b483c711231c6043f251f5c2616` | — | Exclude |
| `Engines/BlenderBridge/Executors/light_executor.py` | `8b96ea35468bc3415a19a909120a38cd79c6e7aebc9ac6130a70084023cea3ab` | — | Exclude |
| `Engines/BlenderBridge/Executors/material_executor.py` | `d2724149586d4945d1b185643c50b8dc7688dfe133cf8b926895c5792c45f91c` | `integrations/blender/addon/kyron_bridge/executors/create.py` | Combine |
| `Engines/BlenderBridge/Executors/modifier_executor.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | — | Exclude |
| `Engines/BlenderBridge/Executors/move_executor.py` | `de56540a71311cbfff9400fec58495bee3dd352203ba182358faa6af45d813df` | — | Exclude |
| `Engines/BlenderBridge/Executors/rotate_executor.py` | `c61cb9cea2660d8ebc4d62428cd2455bb73602d3d00651d8959e7d2e4b8346c1` | — | Exclude |
| `Engines/BlenderBridge/Executors/scale_executor.py` | `e67e979ece54c9cfc79a326be2693ada16bf345739a5c014f9297f49ed05a58a` | — | Exclude |
| `Engines/BlenderBridge/Executors/select_executor.py` | `be56bb2777b21ece714e849f876236a81bfd845c13e89ec3458626dd56576c8a` | — | Exclude |
| `Engines/BlenderBridge/Executors/unhide_executor.py` | `20c50dc1221651ed77ec3e7dc7935277e1a68c5ff6e897cf63831db418fa6fe7` | — | Exclude |
| `Engines/BlenderBridge/Utils/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | — | Exclude |
| `Engines/BlenderBridge/Utils/material_loader.py` | `ae737142b2b021ed2b84ee961f569d415b95161104216d30e1342e12f094c6bb` | — | Exclude |
| `Engines/BlenderBridge/Utils/naming.py` | `fec99cce452169ebfe0a2a19ed10bbffdd3e217ed00dd273e359c458968e7dc2` | — | Exclude |
| `Engines/BlenderBridge/Utils/object_finder.py` | `5ae83f8c0c6eb79e498406c90bf69ca4b92e8b186274f5dbe0ac487c30c0479b` | — | Exclude |
| `Engines/BlenderBridge/Utils/selection.py` | `823574497cc62e92471ec65bd26eec13c13a3a83186bf7c5dd741785aafbef1a` | — | Exclude |
| `Engines/BlenderBridge/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | — | Exclude |
| `Engines/BlenderBridge/blender_adapter.py` | `35a70c5c02f76d5ce85faf2b3178bf3b1dc9e46b4bb7ac65450f90c68c25bd81` | `eren/engines/blender.py` | Rewrite |
| `Engines/BlenderBridge/bridge_client.py` | `195dab0867a86a3fe86631f35fefe94930c587623f5679eb84f9f57d5a771943` | — | Exclude |
| `Engines/BlenderBridge/bridge_server.py` | `6bab33681b679b956360dac35c3c7d8cdf68864ce2d631f6418f56b4371aa7a4` | `integrations/blender/addon/kyron_bridge/bridge_server.py`, `integrations/blender/addon/kyron_bridge/__init__.py` | Rewrite |
| `Engines/BlenderBridge/command_executor.py` | `667c3e8e55d067c956f7901b05f0730f985909ddd3d8878e7aa773360b9fdca2` | `integrations/blender/addon/kyron_bridge/adapter.py` | Rewrite |
| `Engines/BlenderBridge/message_protocol.py` | `73ff6cce5dd9acdd1442e151ec0ee789375ce68888486d622cf20a96b697157d` | `shared/contracts/blender.py`, `integrations/blender/addon/kyron_bridge/contract.py` | Rewrite |
| `Engines/BlenderBridge/queue_client.py` | `42e00046598dcdc60135c657a46f7e17ad7c624efcfff8b861eb2efb7a28dea0` | `integrations/blender/queue_client.py` | Rewrite |
| `Engines/BlenderBridge/transform_executor.py` | `455673272182b400015cfd6a64309f9c8688b26103ec3b73425364b4e129594e` | — | Exclude |

## What changed in the rework

- **Queue Client:** the shared `Bridge/command_queue.json` inside the repository, read-modified-written by both sides without a lock, became one file per command under `%LOCALAPPDATA%` (ADR-011 D9). Publication is atomic, with the publication record (r9 G-1); a nonce, an expiry and a deadline procedure were added (D-1 to D-6, T-1 to T-5).
- **Bridge Server:** the sources' "pop first, execute, rewrite the list" became: claim by rename (since r11: only after creating the owner marker exclusively); exactly one atomic result per command; never overwrite; no result for an unreadable command.
- **Adapter (`command_executor.py`):** the thirteen-action `if` chain became a one-entry table (CREATE only). Whole-command validation happens before any change. The before-snapshot comes before the first change; one undo step (since r11: after the last change, before the post-check) and the post-check after it; the result is classified into r9 rows.
- **Executors:** `bpy.ops` primitive operators and name-based lookups became data-API creation (`bmesh` primitives, `bpy.data` objects and materials) with identities (`ID.session_uid`).
- **EREN side (`blender_adapter.py`):** the EREN-side "adapter" that wrote to the queue became the r9 executor `eren/engines/blender.py`, which uses the Queue Client.
- **Excluded:** delete, duplicate, hide, unhide, select, camera, light, modifier, move, rotate, scale, transform, bridge client and the Utils helpers. These are deferred or not carried forward (OD-3, OD-9).

## r11 migration (2026-12-11, uncommitted)

| Field | Value |
|---|---|
| Authorization | ADR-005 r11 adopted by the Architecture Authority with CL-1 and CL-2, informational undo-push-failure reporting and contract version "2" (`KYRON_AA_DISPOSITION_M6_2026-12-11.md`, SHA-256 `aea56ad2299b927a071a872723200540af33ef2868d36a8b13fcae7952c07c1b`). Approved by the Project Owner, who authorized implementation under the experimental bypass on `experimental/m1-m6`, uncommitted (instruction to Claude, 2026-12-11). Not G1 or G2; not production routing |
| Baseline | `experimental/m1-m6` at `c2779a5` (926 tests passed) |
| Sources | None new. The changes are KYRON's own; no snapshot file is added, so the manifest is unchanged |

- **CR-1 owner markers (M-1 to M-8):**
  - `integrations/blender/queue_client.py`: D-2/D-3/D-4 and the shutdown withdrawal create `inbox\<id>.owner` exclusively. Ownership is held in this process's memory. A withdrawal counts only with the command still in the inbox (M-3). Stale markers are removed at the next `submit`, command file first (M-5 to M-7).
  - `integrations/blender/addon/kyron_bridge/bridge_server.py`: the claim needs the add-on's own marker from the current session. It never reads or removes a marker.
- **CR-2 undo (CL-1):** `adapter.py` pushes the undo step after the executor in every path with a scene-changing call, before the post-check. A failed push only adds "Undo may not be available for this command." to the message.
- **Outcomes:** `eren/engines/blender.py` maps a withdrawal to `REFUSED`/`NO` (B-5; ends interim rule OD-10), uses the CL-2 message for D-4 and carries the undo notice as information.
- **Contract version "2"** in `shared/contracts/blender.py` and the add-on's `contract.py` (with `UNDO_UNAVAILABLE`, kept identical by the drift test).
- **Tests:** `tests/integrations/test_blender_owner_markers.py` (new; tests 1, 2, 4, 5, 10 to 15, 17 to 19); updated `test_blender_queue_client.py` (tests 3, 16), `test_blender_addon.py` (tests 6, 7), `test_blender_executor.py` and `tests/shared/test_blender_contract.py`. A separate two-process race of 2,000 rounds gave exactly one owner in every round.

## M4 alignment with ADR-005 r9 (same module)

- `eren/execution/registry.py`: `ActionOutcome`, `PartialChanges`, `ActionResult(outcome, message, partial, applied)`, `ExecutorMetadata`, the four-member `Executor` protocol, registry refusal (B-1) and `shutdown_all` (R-11).
- `eren/execution/mission_manager.py`: REFUSED before `execute` (B-1); exception → OUTCOME_UNKNOWN (R-8, B-9); disallowed pair → OUTCOME_UNKNOWN (B-11); executor shutdown after stop (R-11); queued cancel saved immediately (OD-6).
- `eren/execution/models.py` and `history.py`: the action record keeps outcome, partial and applied; older records still load.
- `eren/conversation/handler.py` and `eren/core/facade.py`: the negation guard (OD-5), and the Blender executor registered in the composition function (R-10).
