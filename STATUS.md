# Status

Version 1, frozen in December 2026. No new features are planned here at the moment, and there is no promise of support or repairs.

**Finished:** Home and options in Home, Projects and Record; plans by type; recording with OBS; EREN writing programs; notes, collections and flashcards; experience; downloads; System; Gaming and Editing Mode; spoken answers.

**Not finished:** full options in Develop, Learn, System and Create; sound mixer and scene sources; streaming; most of Create; cloud models; a connection to a video editor. The page marks these with "Coming soon".

**Older parts:** the desktop version (`main.py`, `desktop/`) and the Blender and Godot connections were not developed further.

## Known limits

- Works only in `C:\KYRON_WEB\app`, with fixed folders on the drives E and F.
- Windows only. Built and tested on one PC with Windows 11.
- The voice and the Python for EREN's programs must match known checksums.
- The local model is small and makes mistakes.
- `webui.maintenance backup create` refuses to work once the folder `python` has the permission for EREN's programs.
- `tools/provenance_check.py` needs source folders that are not public. Without them the tool reports findings; the related test then checks only the structure.
- Commit numbers in older documents are those of the private repository. `docs/COMMIT_NUMBERS.tsv` lists the public ones. Only the author's email address was replaced in the history.
