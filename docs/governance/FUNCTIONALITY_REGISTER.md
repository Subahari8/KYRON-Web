# KYRON_UNIFIED — Functionality Register (first record)

> **DRAFT — NOT EFFECTIVE.** Prepared 2026-12-06 in Phase 0 step 0.4b for Architecture Authority review and Project Owner approval. A-4 Revision 6 rule 12: no existing functionality is removed silently; each entry needs Project Owner approval. This first record lists source capabilities **already decided** as deferred, not carried forward, or excluded. Later entries are added per package or decision record, and checked in the Documentation review (AA-16).

**Sources:**
- ErenAI paths are in snapshot S-ERN-1 (`KYRON_UNIFIED_SOURCES\ErenAI_2026-12-05\`), and KYRON paths in S-KYR-1. Each path was checked against the snapshot manifests on 2026-12-06.
- Decision references: A-4 R6 = `docs/governance/amendments/A-4_V1_FREEZE_1.4.0_AMENDMENT_R6.md`; ADR-011 = `docs/architecture/adr/ADR-011-Unified-KYRON-Platform.md`.

**Disposition values:** *Deferred to V2* · *Not carried forward* · *Excluded* · *Not approved (pending decision)* · *Open (pending decision)*

| # | Capability (behaviour) | Source | Disposition | Decision reference |
|---|---|---|---|---|
| R-01 | Adaptive learning system (learning engine, recommendations, personalized profiles, workflow optimization) | No implementation in either repository | Deferred to V2 | Q-A4-4; A-4 R6 §3 row 15; ADR-011 D13 |
| R-02 | OCR of screen text (Tesseract) | ErenAI `Engines/ocr_engine.py` | Deferred to V2 | Q-A4-5; A-4 R6 §3 |
| R-03 | Unused screen and code functions: explain/fix/hybrid analysis | ErenAI `Engines/ai_engine.py` (functions without callers, e.g. `explain_visible_code`, `explain_visible_error`, `fix_screen_error`, `generate_code_fix`, `hybrid_debug_analysis`) | Not carried forward (prompts may be reused as skills) | Q-A4-5; A-4 R6 §3 row 6 |
| R-04 | VS Code editor-area crop | ErenAI `Engines/screen_capture.py` `capture_code_area` | Not carried forward | Q-A4-5 |
| R-05 | Console window hide/show | ErenAI `Managers/console_manager.py` | Not carried forward (superseded by the PyQt6 window and tray) | Q-A4-5; A-4 R6 §3 |
| R-06 | Developer consoles (manual bridge menus) | ErenAI `Developer/developer_console.py`, `Developer/Engines/*` | Excluded from the product; V2 reference with the bridge work | Q-A4-5 |
| R-07 | Godot editor automation: project creation, scenes, nodes, editor plugin, advanced bridge | ErenAI `Engines/GodotBridge/` (incl. `Plugin/`, `Executors/create_project_executor.py`) | Deferred to V2 (V1: open and run a configured project only) | Q-A4-3; A-4 R6 §3 row 10 |
| R-08 | Premiere automation: timeline, sequence, export, in-editor | ErenAI `Engines/VideoEditingBridge/` (e.g. `bridge_server.py`) | Deferred to V2 (V1: launch and open a configured folder) | Q-A4-3; A-4 R6 §3 row 12 |
| R-09 | DaVinci Resolve experiment | ErenAI `Engines/VideoEditingBridge/Adapters/resolve_connection.py`, `resolve_locator.py` | Not carried forward | Q-A4-3 |
| R-10 | Event system and capability platform (draft packages EV-001, CP-001) | KYRON original checkout, untracked `core/events/`, `core/capabilities/` | Not implemented in V1; V2 reference | Q-A4-1; A-4 R6 §3 row 3 |
| R-11 | Project memory | ErenAI `Planning/project_memory.py` | Deferred (needs a separate Project Owner approval) | ADR-011 D14 |
| R-12 | Visual memory (stored screen analyses) | ErenAI `Services/memory.py` `save_visual_memory`, `load_visual_memory` | Deferred | ADR-011 D14; A-4 R6 §3 row 5 |
| R-13 | Automatic "should remember" capture | ErenAI `Services/memory.py` `should_remember` | Deferred | ADR-011 D14 |
| R-14 | Persisted conversation history across sessions | ErenAI `Services/memory.py` `save_conversation_memory` | Deferred | ADR-011 D14 |
| R-15 | File modification: move/copy, latest-download processing, cloud backup | ErenAI `Engines/file_engine.py` `move_or_copy_item`, `process_latest_download`, `backup_to_cloud` | Open (pending decision B-6); not in V1 unless approved | ADR-011 D12; Blueprint §8 B-6 |
| R-16 | Online speech services (Microsoft Edge online TTS, Google speech recognition) | ErenAI `Engines/voice.py` (`edge_tts`, `recognize_google`) | Not approved (pending decision B-11); nothing removed from V1 Voice | Q-A4-8; A-4 R6 §3 row 14 |
| R-17 | Cloud AI providers (NVIDIA, OpenAI, Gemini, others) | (as listed in A-4 R6 §3 row 7) | Deferred; each needs a separate Project Owner decision | Q-A4-2 |

**Not listed:** behaviour absorbed into V1 designs rather than removed — for example ErenAI's task queue and dispatcher, absorbed into the single Mission Manager (ADR-011 D10). It is recorded in the provenance records of the package that reconstructs it.
