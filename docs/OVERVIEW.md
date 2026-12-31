# How KYRON Web is built

| Folder | Task |
|---|---|
| `webui` | Start and stop, the local server on 127.0.0.1, sign-in, and the page in `webui/static` |
| `eren/conversation` | Understands sentences with fixed rules, without an AI model |
| `eren/core` | EREN's parts (`web_*.py`); `web_facade.py` is the entry, `web_choices.py` the engine for options |
| `eren/engines` | The work itself: files, windows, programs, recording |
| `eren/ai` | Questions to the local models |
| `integrations` | Windows, Ollama, OBS, voice, Blender, Godot |
| `shared` | Settings and storing data safely |
| `desktop`, `main.py` | The older desktop version |
| `tests`, `tools` | Tests, and the check of the architecture rules |
| `docs` | Decisions, origins and older plans |

## From a click to an answer

1. The page sends the number of the option to the local server.
2. The server passes it to `web_facade.py`.
3. The options engine checks that the option is still valid. An old one does nothing.
4. The part that offered it does the work, or asks for a Confirm.
5. The answer and the new options go back to the page.

A language model never starts a command by itself. It can suggest commands from a fixed list, and the user clicks one.

Run the checks with `python tools/architecture_validator.py` and `python -m pytest`.
