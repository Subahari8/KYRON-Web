# Provenance Record — BL-002 Blender Add-on Type-Hint Correction

| Field | Value |
|---|---|
| Package | **BL-002**, V1 area 9. G1 and G2 granted by the Project Owner, 2026-12-19; specification v0.1.1 (SHA-256 `b4e4e55238f0ec66a3f7cb3bf4de6a88469b414f5c03f86c554ca77d47dc9c80`) approved the same day |
| Purpose | Meet the Project Owner's condition on M6: complete the type hints of ten functions in the Blender add-on (Definition of Done §3) |
| Destination baseline | `KYRON_UNIFIED` `experimental/m1-m6` at `f5fc7e0` |
| Implementing agent | Claude (A-6) |

## Sources and destinations

None. No source file is reused, so `provenance_manifest.json` does not change. The add-on's own sources stay recorded in `M6-BLENDER-INTEGRATION.md`.

## What changed

- `integrations/blender/addon/kyron_bridge/adapter.py`: hints on `snapshot`, `push_undo`, `_undo_step`, `handle` and `_after_changes`.
- `integrations/blender/addon/kyron_bridge/bridge_server.py`: hints on `process_one`.
- `integrations/blender/addon/kyron_bridge/executors/create.py`: hints on `Creator.__init__`, `Creator._call`, `Creator._mesh` and `Creator._material`.
- Each of the three files imports `Any` from the standard library's `typing`. `bpy` and `bmesh` exist only inside Blender, so no precise type is available.
- `tests/integrations/test_blender_addon.py`: `typing` is an allowed import, and `test_bl002_functions_have_complete_type_hints` checks the ten functions.

## What did not change

Function bodies, messages, undo, outcomes, the command contract (version "2"), dependencies and every other file. The add-on still imports nothing from KYRON.
