# KYRON Web

![KYRON](webui/static/logo.webp)

KYRON is a personal AI workspace for one Windows PC. Its assistant, **EREN**, leads you with options to click: it plans projects, prepares recordings in OBS Studio, writes small programs in a locked area, keeps notes and flashcards, and shows how the PC is doing. The AI models run locally through Ollama.

![Home with EREN's options](docs/pictures/home.png)

## State of the project

**Frozen version 1, published as it is.** It was made for its owner's PC and works only in the folder `C:\KYRON_WEB\app`. Several folders on the drives E and F are fixed in the code. Most people will read it, learn from it or build on it rather than install it at once. See [STATUS.md](STATUS.md).

> **KYRON controls the computer it runs on.** After your answer it can open and close windows, type text, move files in its own folders, start recordings in OBS ready for you, and shut the PC down. Read [SECURITY.md](SECURITY.md) first and try it only on a PC where a mistake does no harm.

## What is inside

| Workspace | What it does |
|---|---|
| Home | EREN's greeting, unfinished work, conversation |
| Projects | Plans by type: coding, recording, editing |
| Record | Works with OBS Studio: marks, preview, names by project |
| Develop | EREN writes and changes small Python programs |
| Learn | Knowledge Galaxy, notes, flashcards, verified experience |
| System | Load, storage, startup programs, network, security |
| Create | Partly drawn only |

## Read more

- [Working manual (PDF)](docs/guides/KYRON_Web_Working_Manual.pdf)
- [Prompt book (PDF)](docs/guides/KYRON_Web_Prompt_Book.pdf): what to say to EREN, and prompts for an AI coding tool
- [Installing](docs/INSTALL.md) and [how it is built](docs/OVERVIEW.md)
- [Contributing](CONTRIBUTING.md), [authors](AUTHORS.md), [third-party parts](THIRD_PARTY_NOTICES.md)

## Licence

The code is under the GNU General Public License, version 3 or later: see [LICENSE](LICENSE). The licence allows commercial use, changes and redistribution under its conditions. It does not cover the name KYRON and its logo: see [TRADEMARK.md](TRADEMARK.md).
