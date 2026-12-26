"""What EREN says aloud (Web VO2; Owner decision VO-26): what is necessary of an answer. The page shows all of it.

Fixed rules, no AI model:

* A question is always read.
* Of a list, the first three names and how many more there are; without place, date, size and the ending of a file.
* Left out: "Step 1", the name of the sound device, that the sound is *not* muted, and hints about what one could say.
* Of an answer of the AI model, the first five sentences; of a long text of EREN's own, the first eight.
* Program code, web addresses and places of files are never read.

Whoever is in the room can hear names, so the voice is off at first, silent in Gaming Mode, and ends at once with "stop".
"""

from __future__ import annotations

import re

from eren.core.contracts import ErenResult

MOST_NAMES = 3  # of a list
MOST_OF_MODEL, MOST_SENTENCES = 5, 8
LONGEST_NAME = 60
LONGEST = 220  # characters at once, so that the voice begins soon
CODE = "You see the code on the page."

_SILENT = ("stop", "nothing to stop", "hush")  # who says stop wants silence
_END = re.compile(r"(?<=[.!?])[\"')\u201d]*\s+(?=\S)")
_BLOCK = re.compile(r"```.*?(?:```|\Z)|^(?: {4}|\t)(?!\s*(?:[-*\u2022]|\d{1,3}[.)])\s)[^\n]*$", re.DOTALL | re.MULTILINE)
_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_ADDRESS = re.compile(r"(?:\b[a-z][a-z0-9+.-]*://|\bwww\.)\S+", re.IGNORECASE)
_PATH = re.compile(r"\b[A-Z]:\\[^\s,;\"]*|\\\\[^\s,;\"]+", re.IGNORECASE)
_BULLET = re.compile(r"^\s*[-*\u2022]\s+", re.MULTILINE)
_NUMBER = re.compile(r"^\s*(\d{1,3})[.)]\s+", re.MULTILINE)  # "1. letter" would become two sentences
_ENTRY = re.compile(r"^\s*\d{1,3}[.)]\s+(?P<name>\S.*)$")  # a line of a list
_BESIDE = re.compile(r"\s*\([^()]*\)")  # "(E workspace\\Images, 2026-12-26 09:27, 44.3 KB)"
_ENDING = re.compile(r"\.[A-Za-z][A-Za-z0-9]{1,4}$")
_STEP = re.compile(r"^Step \d+: ")
_NEEDLESS = re.compile(r"Device: .*|The system is not muted\.|\(?After that: .*|Say for example .*|You find it in Learn, .*|Please answer yes or no\.|"
                       r"Tell me \"that worked\" .*|(?:Verified|Outdated|Not verified yet|Not tried yet)\.|Worked \d+ of \d+ times?\.")
_SIGNS = re.compile(r"[*_#`~|<>{}\[\]\\]+")


def aloud(result: ErenResult) -> tuple[str, ...]:
    """Return the sentences to say for ``result``, or none."""
    if result.reason in _SILENT or not result.message.strip():
        return ()
    if result.kind == "chat":
        text = _BLOCK.sub(f"\n{CODE}\n", result.message)
        said = _sentences(_plain(_NUMBER.sub("", _BULLET.sub("", text))))
        spoken, most = [one for one in said if one != CODE], MOST_OF_MODEL
        end = [CODE] if CODE in said else []
    else:
        every = _sentences(_plain(_without_lists(result.message)))
        spoken = [one for one in every if not _NEEDLESS.fullmatch(one)] or every[:1]
        most, end = MOST_SENTENCES, []
    chosen = [one for at, one in enumerate(spoken) if at < most or (one.endswith("?") and result.kind != "chat")]
    return tuple(piece for one in (*chosen, *end) for piece in _pieces(one))


def _without_lists(text: str) -> str:
    """Return ``text`` with every list as one short sentence, and without the numbers of steps."""
    lines: list[str] = []
    names: list[str] = []
    for line in [*text.splitlines(), ""]:
        line = _STEP.sub("", line)
        if entry := _ENTRY.match(line):
            names.append(entry["name"])
            continue
        if (names or (lines and lines[-1].endswith(":"))) and line.strip() and line.rstrip()[-1] not in ".!?:":  # a list without numbers
            names.append(line)
            continue
        if names:
            short = [name for one in names if (name := _name(one))][:MOST_NAMES]
            more = len(names) - len(short)
            told = ", ".join(short) + (f" and {more} more" if more and short else f"{more} entries" if more else "") + "."
            lines.append(f"{lines.pop()} {told}" if lines and lines[-1].endswith(":") else told)
            names = []
        lines.append(line)
    return "\n".join(lines)


def _name(entry: str) -> str:
    """Return what is said of one entry, or an empty text for a name that only a computer has made."""
    name = _ENDING.sub("", _BESIDE.sub("", entry).strip(" .")).replace("_", " ").replace("-", " ")
    return "" if len(re.findall(r"\d", name)) >= 8 else " ".join(name.split())[:LONGEST_NAME]


def sentences_of(text: str) -> tuple[str, ...]:
    """Return the sentences of one of EREN's own texts, without marks, addresses and places of files."""
    return _short(_plain(text))


def _short(text: str) -> tuple[str, ...]:
    return tuple(piece for sentence in _sentences(text) for piece in _pieces(sentence))


def _sentences(text: str) -> list[str]:
    return [sentence for line in text.splitlines() for part in _END.split(line) if (sentence := part.strip())]


def _pieces(sentence: str) -> list[str]:
    """Divide a very long sentence at a comma or a space."""
    pieces = []
    while len(sentence) > LONGEST:
        at = max(sentence.rfind(", ", 60, LONGEST) + 1, 0) or sentence.rfind(" ", 60, LONGEST)
        at = at if at > 0 else LONGEST
        pieces.append(sentence[:at].strip())
        sentence = sentence[at:].strip()
    return [*pieces, sentence] if any(sign.isalnum() for sign in sentence) else pieces


def _plain(text: str) -> str:
    """Leave out what is made for the eye: marks, addresses and places of files."""
    text = _LINK.sub(r"\1", text).replace("E:\\Downloads", "your downloads folder")
    text = _PATH.sub("a folder", _ADDRESS.sub("an address", text))
    return "\n".join(" ".join(_SIGNS.sub(" ", line).split()) for line in text.splitlines())
