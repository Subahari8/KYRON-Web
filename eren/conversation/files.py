"""Understand a request to find or open files (Web M5-B3): fixed rules, no model.

The **whole** sentence must be such a request. "Find a recipe for pancakes" stays conversation. A short "find budget"
may be one: it is looked up, and if nothing has that name, the sentence stays conversation too.

A name of the user is only compared with the names that are found; it never becomes a path.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from eren.conversation.windows import _whole, number_in

_PICTURES = frozenset({".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".svg"})
_VIDEOS = frozenset({".mp4", ".mkv", ".mov", ".avi", ".webm"})
_SOUNDS = frozenset({".mp3", ".wav", ".flac", ".m4a", ".ogg"})
_WORD, _EXCEL, _SLIDES = (
    frozenset({".docx", ".doc"}), frozenset({".xlsx", ".xls"}), frozenset({".pptx", ".ppt"}))
_ENDINGS = ("pdf txt md csv png jpg jpeg gif bmp webp svg mp3 wav flac m4a ogg mp4 mkv mov avi webm osp blend zip rar 7z docx "
            "doc xlsx xls pptx ppt html htm json xml yaml log ini py js ts css bat cmd ps1 exe msi iso docm xlsm").split()
_KINDS: dict[str, frozenset[str]] = {  # these need the word "files" behind them
    **dict.fromkeys(("picture", "image", "photo"), _PICTURES), "video": _VIDEOS,
    **dict.fromkeys(("audio", "sound", "music"), _SOUNDS),
    "word": _WORD, "excel": _EXCEL, "powerpoint": _SLIDES,
    "text": frozenset({".txt", ".md"}), "blender": frozenset({".blend"}), "openshot": frozenset({".osp"}),
    "python": frozenset({".py"}), "web": frozenset({".html", ".htm"}),
    **{ending: frozenset({f".{ending}"}) for ending in _ENDINGS},
}
_KINDS["jpg"] = _KINDS["jpeg"] = frozenset({".jpg", ".jpeg"})
_ALONE = {"pdfs": _KINDS["pdf"], "videos": _VIDEOS, "pictures": _PICTURES, "images": _PICTURES, "photos": _PICTURES,
          "songs": _SOUNDS, "spreadsheets": _EXCEL | {".csv"}, "presentations": _SLIDES,
          "documents": _WORD | {".pdf", ".txt", ".md"}}

_PLACE = (r"(?: (?:in|on|from|inside) (?:the |my |both |all )?(?:(?P<drive>[ce])(?: drive|:)? )?workspaces?(?: (?P<drive2>[ce]))?"
          r"(?: folder)?)?")
_FIND = r"(?:find|search for|look for|locate|show|list|where (?:is|are))(?: me)?"
_MY = r"(?: (?:all|any|the|my|of))*"
_KIND = "(?P<kind>" + "|".join(sorted(map(re.escape, _KINDS), key=len, reverse=True)) + ")"
_NOUN = "(?P<noun>" + "|".join(_ALONE) + ")"
_SORT = f"(?:(?:{_KIND} )?files|{_NOUN})"
_NAME = r"[\"']?(?P<name>[^\"'\\/:*?<>|]+?)[\"']?"
_ENDING = r"[\"']?(?P<name>[^\"'\\/:*?<>|]+\.(?:" + "|".join(_ENDINGS) + r"))[\"']?"

_RECENT = _whole(rf"(?:(?:{_FIND}|what are){_MY} )?(?:most )?(?:recent|latest|newest|last)(?:ly changed)? {_SORT}{_PLACE}")
_BY_KIND = _whole(rf"{_FIND}{_MY} {_SORT}(?: (?:named|called|with the name|with the word) {_NAME})?{_PLACE}")
_BY_NAME = (
    _whole(rf"{_FIND}{_MY}(?: an?)? (?P<thing>files?|folders?|documents?) (?:named |called |with the name |with the word )?"
           rf"{_NAME}{_PLACE}"),
    _whole(rf"{_FIND}{_MY} {_NAME} (?P<thing>files?|folders?|documents?){_PLACE}"),
)
_WITH_ENDING = _whole(rf"{_FIND}{_MY}(?: file)? {_ENDING}{_PLACE}")
_PERHAPS = _whole(rf"(?:find|search for|look for|locate){_MY} {_NAME}{_PLACE}")

_SHOW = r"(?:open|view|show)(?: me)?"
_NUMBERED = _whole(rf"{_SHOW} (?P<number>.+?)")
_FOLDER_OF = _whole(rf"{_SHOW} (?:the )?(?:folder|location|place) (?:of|for|with) (?P<number>.+?)")
_WORKSPACE = _whole(rf"{_SHOW} (?:the |my )?(?:(?P<drive>[ce])(?: drive|:)? )?workspace(?: folder)?(?: (?P<drive2>[ce]))?")
_OPEN_NAME = (
    _whole(rf"{_SHOW} (?:the |my )?(?P<thing>file|folder|document) (?:named |called )?{_NAME}{_PLACE}"),
    _whole(rf"{_SHOW} (?:the |my )?{_NAME} (?P<thing>file|folder|document){_PLACE}"),
)
_OPEN_ENDING = _whole(rf"(?:{_SHOW}|play)(?: the| my)? {_ENDING}{_PLACE}")
_FILE_WORD = re.compile(r"^(?:the )?file (?=\S)|(?<=\S) file$", re.IGNORECASE)
_TALK = re.compile(  # words that a name of a file hardly has, but a sentence does
    r"\b(?:a|an|the|of|to|for|how|what|why|who|which|that|with|about|me|you|your|is|are|and|or|in|on|from|not|google|online|"
    r"internet|web|window|windows|bug|error|way|someone|something|anything)\b", re.IGNORECASE)


@dataclass(frozen=True)
class FileWish:
    """An understood request.

    ``what``: ``find``, ``perhaps`` (only if something has that name), ``recent``, ``open`` (by name), ``number`` (of the
    last list), ``folder of`` (that number) or ``workspace``.
    """

    what: str
    name: str = ""
    extensions: frozenset[str] = frozenset()
    workspace: str = ""  # "C", "E" or empty
    folders: bool = True
    files: bool = True
    number: int = 0
    says_file: bool = False


def understand(text: str) -> FileWish | None:
    """Return the request about files that ``text`` is, or ``None``."""
    sentence = " ".join(text.split()).strip(" .!?")
    return _to_open(sentence) or _to_find(sentence)


def _to_open(sentence: str) -> FileWish | None:
    if match := _WORKSPACE.fullmatch(sentence):
        return FileWish("workspace", workspace=_drive(match))
    for what, pattern in (("folder of", _FOLDER_OF), ("number", _NUMBERED)):
        if match := pattern.fullmatch(sentence):
            words = _FILE_WORD.sub("", match["number"])
            if number := number_in(words):
                if "window" in words.lower():
                    return None
                return FileWish(what, number=number, says_file=what == "folder of" or words != match["number"])
    if match := _OPEN_ENDING.fullmatch(sentence):
        return FileWish("open", match["name"], workspace=_drive(match), folders=False)
    for pattern in _OPEN_NAME:
        if (match := pattern.fullmatch(sentence)) and _is_name(match["name"]):
            return FileWish("open", match["name"], workspace=_drive(match), **_things(match["thing"]))
    return None


def _to_find(sentence: str) -> FileWish | None:
    for what, pattern in (("recent", _RECENT), ("find", _BY_KIND)):
        if match := pattern.fullmatch(sentence):
            name = match.groupdict().get("name") or ""
            kind, noun = (match["kind"] or "").lower(), (match["noun"] or "").lower()
            return FileWish(what, name, _KINDS.get(kind) or _ALONE.get(noun) or frozenset(), _drive(match), folders=False)
    if match := _WITH_ENDING.fullmatch(sentence):
        return FileWish("perhaps" if _TALK.search(match["name"]) else "find", match["name"], workspace=_drive(match))
    for pattern in _BY_NAME:
        if (match := pattern.fullmatch(sentence)) and _is_name(match["name"]):
            return FileWish("find", match["name"], workspace=_drive(match), **_things(match["thing"]))
    if (match := _PERHAPS.fullmatch(sentence)) and _is_name(match["name"]) and len(match["name"].split()) <= 3:
        return FileWish("perhaps", match["name"], workspace=_drive(match))
    return None


def _drive(match: re.Match[str]) -> str:
    return (match["drive"] or match["drive2"] or "").upper()


def _things(thing: str) -> dict[str, bool]:
    return {"files": False} if thing.lower().startswith("folder") else {"folders": False}


def _is_name(name: str) -> bool:
    return len(name) > 1 and len(name.split()) <= 6 and _TALK.search(name) is None
