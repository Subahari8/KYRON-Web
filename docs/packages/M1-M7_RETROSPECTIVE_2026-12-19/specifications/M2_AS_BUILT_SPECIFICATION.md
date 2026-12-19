# M2 Desktop UI Core — As-built Specification

> **RETROSPECTIVE — FOR REVIEW UNDER A-4 §4.5A. NOT APPROVED.** Written on 2026-12-19, after the implementation. It describes what was built and adds no requirement. Requirement labels are references inside this document, not package IDs.

| Field | Value |
|---|---|
| Package identity | Not assigned |
| As-built commit | `4fdf0a7253d51a46b7c2efa1f38d0f7d53c87177` |
| Version | 1.0, as-built, 2026-12-19 |
| Prepared by | Claude (A-6), from the committed source and tests |


## 1. Purpose and scope
The desktop shell: navigation, workspaces, theme, text input and a read-only settings view. Area 2 and part of area 13. It contains no backend, network, process or thread code.

## 2. Requirements as built
| Ref | Behaviour as built | Implementation | Test evidence in the commit |
|---|---|---|---|
| M2-01 | A sidebar with seven workspaces (Home, Create, Develop, Record, Learn, Projects, System) and Settings; exactly one is selected | `desktop/ui/navigation.py`, `desktop/workspaces/names.py` | `test_destinations_are_the_seven_workspaces_and_settings`, `test_only_one_destination_is_checked` |
| M2-02 | Only Home has content. The others are placeholders that say they are not available yet | `desktop/workspaces/home.py`, `desktop/workspaces/placeholder.py` | `test_future_workspaces_are_placeholders`, `test_home_shows_no_invented_dashboard` |
| M2-03 | One text field and a Send button on every page; blank text is rejected; Enter sends and Escape clears | `desktop/ui/unified_input.py` | `test_empty_input_is_rejected_and_nothing_is_emitted`, `test_enter_key_submits`, `test_escape_clears_text_and_message` |
| M2-04 | The static EREN emblem with a name and status line; no animation; a missing emblem shows an error text | `desktop/ui/ai_core.py` | `test_bundled_emblem_is_the_approved_file`, `test_missing_emblem_shows_the_error_state` |
| M2-05 | Colours and sizes come only from the approved KYRON Dark values | `desktop/ui/theme_tokens.py`, `desktop/ui/stylesheet.py` | `test_token_matches_the_approved_value`, `test_stylesheet_uses_only_the_supplied_tokens` |
| M2-06 | Settings shows current values and changes nothing | `desktop/ui/settings_panel.py` | `test_has_no_editable_controls`, `test_does_not_change_the_settings_file` |
| M2-07 | The window cannot shrink below 900 × 600 | `desktop/ui/main_window.py` (an M1 file, rewritten by M2) | `test_window_cannot_shrink_below_the_minimum` |

## 3. Excluded
Workspace content other than Home; editable settings; animations and further icons (deferred to V2 by Addendum C).

## 4. Limitations
The exact M2 state accepted first is not in Git: 5 of its files were changed by M3 to M5 before the first commit.
