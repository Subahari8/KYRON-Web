"""What EREN says aloud (Web VO2; Owner decisions VO-12 and VO-13): fixed rules, no AI model.

Others in the room can hear it. So file names, window titles, names of games, lists, program code and addresses are never spoken.
Names are not looked for, because that is never certain: for work that can name something, only EREN's own fixed sentences are
spoken, and everything else becomes a neutral sentence. A new answer with a name in it is therefore silent by itself.
"""

from __future__ import annotations

import re
from types import ModuleType

from eren.core import (web_apps, web_downloads, web_facade, web_files, web_interrupted, web_modes, web_notifications, web_power,
                       web_sound, web_steps, web_typing, web_windows)
from eren.core.contracts import CHAT_RESULT_KIND, ErenResult, ResultStatus

MOST_SENTENCES = 3  # of the AI model
LONGEST = 220  # characters at once, so that the voice begins soon
REST, LIST, CODE = "The rest is on the page.", "You see the list on the page.", "You see the code on the page."
QUESTION = "I have a question for you. You see it on the page."
DONE, NOT_DONE = "Done. You see more on the page.", "That did not work. The page tells you why."

_MAY_NAME = frozenset({"file", "window", "downloads", "steps", "power"})  # their answers can hold names, titles or a list
_GAMES = ("game", "games", "add game", "remove game", "question: game")
_SILENT = ("stop", "nothing to stop", "hush")  # who says stop wants silence
_END = re.compile(r"(?<=[.!?])[\"')\u201d]*\s+(?=\S)")
_BLOCK = re.compile(r"```.*?(?:```|\Z)|^(?: {4}|\t).*$", re.DOTALL | re.MULTILINE)
_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_ADDRESS = re.compile(r"(?:\b[a-z][a-z0-9+.-]*://|\bwww\.)\S+", re.IGNORECASE)
_PATH = re.compile(r"\b[A-Z]:\\[^\s,;\"]*|\\\\[^\s,;\"]+", re.IGNORECASE)
_ITEM = re.compile(r"^\s*(?:[-*\u2022]|\d{1,2}[.)])\s+", re.MULTILINE)
_SIGNS = re.compile(r"[*_#`~|<>{}\[\]\\]+")


def aloud(result: ErenResult) -> tuple[str, ...]:
    """Return the sentences to say for ``result``, or none."""
    if result.reason in _SILENT or not result.message.strip():
        return ()
    if result.kind == CHAT_RESULT_KIND:
        return _of_the_model(result.message)
    if result.kind in _MAY_NAME or result.reason in _GAMES:
        return _fixed(result)
    lines = [line for line in result.message.splitlines() if line.strip()]
    if result.kind == "mode":
        return sentences_of(" ".join(lines))
    said = [part for part in _sentences(_plain(lines[0])) if not part.startswith("Device:") and not part.endswith(":")]
    return _short(" ".join(said)) + ((LIST,) if len(lines) > 1 else ())


def sentences_of(text: str) -> tuple[str, ...]:
    """Return the sentences of one of EREN's own texts, without marks, addresses and places of files."""
    return _short(_plain(text))


def _of_the_model(text: str) -> tuple[str, ...]:
    code = _BLOCK.search(text) is not None
    said = _sentences(_plain(_ITEM.sub("", _BLOCK.sub("\n", text))))
    short = [piece for sentence in said[:MOST_SENTENCES] for piece in _pieces(sentence)]
    return (*short, *((CODE,) if code else ()), *((REST,) if len(said) > MOST_SENTENCES else ()))


def _fixed(result: ErenResult) -> tuple[str, ...]:
    """Return only sentences that EREN always says word for word, and a neutral one for the rest."""
    lines = [line for line in result.message.splitlines() if line.strip()]
    said = [sentence for line in lines for sentence in _sentences(line)]
    known = [_plain(sentence) for sentence in said if sentence in _KNOWN]
    if len(known) == len(said):
        return _short(" ".join(known))
    if result.reason.startswith("question"):
        return (QUESTION,)
    if len(lines) > 2:
        return (LIST,)
    return (DONE if result.status is ResultStatus.COMPLETED else NOT_DONE,)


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


def _constants(*modules: ModuleType) -> frozenset[str]:
    """Return every sentence of the fixed texts of ``modules``: capital names whose text has no place for a name."""
    texts = [value for module in modules for name, value in vars(module).items()
             if name.isupper() and not name.startswith("_") and isinstance(value, str) and "{" not in value]
    return frozenset(sentence for text in texts for sentence in _sentences(text))


_KNOWN = _constants(web_apps, web_downloads, web_facade, web_files, web_interrupted, web_modes, web_notifications, web_power, web_sound,
                    web_steps, web_typing, web_windows)
