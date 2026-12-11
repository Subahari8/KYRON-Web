# Provenance Record — M2 Desktop UI Core (no package ID assigned)

Module group record (V1 Freeze 1.4.0 rule 11). Every source file below has an entry in `docs/provenance/provenance_manifest.json`, which `tools/provenance_check.py` verifies.

| Field | Value |
|---|---|
| Package | Module 2 "Desktop UI Core" (Blueprint working plan, M2). **No package ID, specification, G1 or G2 exists.** |
| Authorization | The Project Owner explicitly authorized M2 implementation as a controlled development experiment that bypasses the formal approval cycle for M2 only (Owner instruction to Claude, 2026-12-10). It excludes M3 and later work, an EREN backend, commits, merges, pushes and governance-document changes. It is not a G1 or G2 record. |
| Repository identity | `KYRON` — commit read through `docs/provenance/sources.json` (read-only) |
| Original commit | `7485b607a0c315fc56c07dc70f9ff0b402d45af0` |
| Destination baseline | `KYRON_UNIFIED` `main` at `5b1221b` plus the uncommitted M1 (RT-004) working tree |
| Implementing agent | Claude (A-6) |

## Sources and destinations

Source SHA-256 = SHA-256 of the `7485b60` blob, computed at implementation.

| Row | Source path | Source SHA-256 | Destination file | Action |
|---|---|---|---|---|
| 1 | `assets/icons/eren/eren_core_emblem.svg` | `f8213448f9858a0d7b238f2230dbf65878f0c54409c81dce9a417bf86e15076a` | `assets/icons/eren/eren_core_emblem.svg` | Reuse (byte-identical; C2PA stamp preserved; matches the source asset register) |
| 2 | `core/constants/design_tokens.py` | `935e0c0947a0026d3285bb1b17cb2410a0372b6a4ff78f448dec16cb3b3ebe68` | `desktop/ui/theme_tokens.py` | Rewrite |
| 3 | `ui/themes/stylesheet.py` | `70ba7e95540f57f2408f9cf1abb41d7d487e9cddd827949f5295e711a4e8a8de` | `desktop/ui/stylesheet.py` | Rewrite |
| 4 | `ui/widgets/sidebar.py` | `ba24d508a9dd617f297162a211b10b5cb0e758c01bb473518e5adf470e637bef` | `desktop/ui/navigation.py` | Combine |
| 5 | `ui/widgets/sidebar_item.py` | `b5b5adc23438b706b15f49f3e8bf509c3f0d0a2f61e52a7028dac9fc92a74eb4` | `desktop/ui/navigation.py` | Combine |
| 6 | `ui/widgets/eren_core.py` | `0c1c5e37348493aa4cd975e6919e82c91dd0f175c5e18ad54171c43fde1d3511` | `desktop/ui/ai_core.py` | Combine |
| 7 | `ui/icons/icon_manager.py` | `bbdaa3ec6c76cedc9dd2676f97903af57812f66aa48221fecac5da7d577c8fef` | `desktop/ui/ai_core.py` | Combine |
| 8 | `ui/widgets/unified_input.py` | `8d03003d9ff5a7eeb4511788f46042f69a34fe43fc292798414ceb237d4a8277` | `desktop/ui/unified_input.py` | Rewrite |
| 9 | `core/constants/workspace_names.py` | `28db18298bc9bda2b2d43d71b5bd22aee32a326b13a30ea9a2be433e73f3a563` | `desktop/workspaces/names.py` | Rewrite |
| 10 | `workspace/placeholder_workspace.py` | `1d7971302a82bcc19e367bc1c514d718d5435d84728936c1e0e3f062702cfc58` | `desktop/workspaces/placeholder.py` | Rewrite |

**New files (no source entry):** `desktop/ui/settings_panel.py`, `desktop/workspaces/home.py` (the source Home was the M5-scope File Intelligence dashboard; nothing of it is carried), the M2 tests (`tests/desktop/ui/test_navigation.py`, `test_ai_core.py`, `test_unified_input.py`, `test_settings_panel.py`, `test_theme_application.py`, `test_desktop_shell.py`, `tests/desktop/workspaces/__init__.py`, `test_workspaces.py`, `tests/desktop/test_desktop_ui_core_boundaries.py`) and this record.

**Modified M1 files:** `desktop/ui/main_window.py` (placeholder → desktop shell; its RT-004 entry for `ui/windows/main_window.py` is unchanged), `desktop/ui/window_manager.py` (passes theme and configuration to the shell), `desktop/ui/theme_manager.py` (exposes `tokens` and `mode`), and the M1 tests `tests/desktop/ui/test_main_window.py` and `tests/desktop/test_boot_foundation_boundaries.py` (assertions that existed only to keep M2 surfaces out of M1). `tests/tools/test_provenance_check.py` line 175: `39` → `49` (DV-1 §4 item 4).

## Explanation

- **Design tokens (row 2).** Retained, unchanged: the approved surface, border and accent colours, the measured text colours, the focus ring, the warning and error labels, the measured secondary-button hover fill and border, the approved radii 4/8/12, the font families with their proposed Windows 11 fallbacks, and the type-scale sizes 24/20/16/14/12. Not carried: `TokenInfo` source/confidence metadata, the other state colours, spacing scale, line heights and weights table, emblem sizes, every reference-only token (gradients, hero stops, glow, shadows, layers, motion) and the unresolved tokens. **No colour value was invented.** Inferred (not specified by a token): layout spacings 4–32 px (all on the approved spacing scale), sidebar width 200 px, emblem size 128 px, minimum window 900 × 600.
- **Stylesheet (row 3).** Retained: one generated stylesheet built only from injected tokens, selected by dynamic properties. Not carried: the `ThemeManager.design` dependency, surface variants chip/tile/sidebar, button state table and font-stack helper.
- **Navigation (rows 4–5).** Retained: a vertical sidebar of checkable workspace buttons with one active item. Changed: full-name text labels instead of single letters (no approved icon set is bundled), Projects added, Settings added at the bottom, a Qt signal instead of the `WorkspaceService` listener. Not carried: `WorkspaceService`, legacy navigation, hard-coded colours.
- **AI Core (rows 6–7).** Retained: the centred EREN visual with name and state, and the icon manager's technique of tinting the SVG by replacing `currentColor`. Changed: the approved emblem replaces the drawn circle; state text is "Idle"; a load failure shows an error note. Not carried: hard-coded colours, the "Awaiting Mission" text, the icon cache, icon variants and the Lucide icon set. No animation, glow or state rings (reference-only in the source).
- **Unified input (row 8).** Retained: a single-line field with a Send button. Added: Enter submits, Escape clears, empty-input hint, focus state, and an explicit "EREN is not available yet, so nothing was run" response. Nothing is connected to the `submitted` signal.
- **Workspace names (row 9).** Retained: the ordered constants. Added: `Projects` (Master Context §F.1). Not carried: the `WorkspaceNames` class and module aliases.
- **Placeholder (row 10).** Retained: a centred title page. Added: one line stating the workspace is not available yet.
- **Not carried at all:** `ui/containers/workspace_host.py`, `core/managers/navigation_manager.py`, `workspace_manager.py`, `services/application/workspace_service.py` (a `QStackedWidget` in the shell suffices), the header and status bar widgets, the mission panel, search widgets, chat workspace and the six source workspace classes. These are later V1 modules, not removals; no Functionality Register entry is required.
- **Settings surface.** Read-only by design: `ConfigManager` has no single-value update API, and `save()` would rewrite the shipped `config/settings/settings.json`. No settings persistence was added.

## Tests

Recorded in the M2 implementation report of 2026-12-10 (executed runs only).
