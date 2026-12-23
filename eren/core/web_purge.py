"""Take forgotten data out of old recovery files, also out of damaged ones (KYRON Web M1 step 5).

A damaged file is a text with complete entries and unreadable remains. The forgotten entry is cut out. If
the remains hold a trace of it, they are given up as well: then a good file with all other complete entries
is returned, and unfinished parts of other entries are lost. Without a trace the remains stay, byte for byte.

This finds readable traces, not every conceivable one: what the damage has made unrecognisable stays.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from difflib import SequenceMatcher

from eren.files import folders
from eren.memory import user_memory

_TEXT = rb'"(?:[^"\\\r\n]|\\.)*"'
_FACT = re.compile(rb'\{\s*"key"\s*:\s*' + _TEXT + rb'\s*,\s*"value"\s*:\s*' + _TEXT + rb"\s*\}")
_STRING = re.compile(_TEXT)
_FRAME = re.compile(rb'"(?:key|value|facts|folders|format|format_version|content|forget|new)"|kyron-[a-z-]+')
_ESCAPE = re.compile(r"\\u([0-9a-fA-F]{4})")
_SAME = 1.5  # of 2: how alike key and value together must be, in a damaged file with changed letters


def clean_memory(content: bytes, items: list[dict[str, str]]) -> bytes | None:
    """Return a memory file's ``content`` without the facts in ``items`` (``key`` and perhaps ``value``)."""
    keys = {item["key"] for item in items}
    values = {item["value"] for item in items if "value" in item}
    data = _parsed(content)
    if user_memory.is_store(content) and isinstance(data, dict):
        kept = [fact for fact in data["facts"] if fact["key"] not in keys]
        return content if len(kept) == len(data["facts"]) else _facts(kept)

    found = [(match, _parsed(match.group())) for match in _FACT.finditer(content)]
    facts = [(match, fact) for match, fact in found if _is_fact(fact)]
    values |= {fact["value"] for _, fact in facts if fact["key"] in keys}

    def forgotten(fact: dict[str, str]) -> bool:
        return fact["key"] in keys or any(
            _alike(fact["key"], key) + _alike(fact["value"], value) >= _SAME for key in keys for value in values)

    needles = [(key, max(8, len(key) * 3 // 4)) for key in keys] + [(value, 4) for value in values]
    if _has_trace(_without(content, (match for match, _ in facts)), needles):
        return _facts([fact for _, fact in facts if not forgotten(fact)])
    return _cut(content, [match for match, fact in facts if forgotten(fact)])


def clean_folders(content: bytes, items: list[dict[str, str]]) -> bytes | None:
    """Return a folder list's ``content`` without the folders in ``items`` (``folder``)."""
    gone = {item["folder"] for item in items}
    data = _parsed(content)
    if isinstance(data, dict) and isinstance(data.get("folders"), list) and all(
            isinstance(entry, str) for entry in data["folders"]):
        kept = [folder for folder in data["folders"] if folder not in gone]
        return content if len(kept) == len(data["folders"]) else _folders(kept)

    found = [(match, _parsed(match.group())) for match in _STRING.finditer(content)]
    listed = [(match, text) for match, text in found if isinstance(text, str) and "\\" in text]
    needles = [(folder, len(folder)) for folder in gone]
    needles += [(folder.rstrip("\\").split("\\")[-1], 4) for folder in gone]
    if _has_trace(_without(content, (match for match, _ in listed)), needles):
        return _folders([text for _, text in listed if text not in gone])
    return _cut(content, [match for match, text in listed if text in gone])


def _alike(one: str, other: str) -> float:
    return SequenceMatcher(None, one.casefold(), other.casefold(), autojunk=False).ratio()


def _parsed(content: bytes) -> object:
    try:
        return json.loads(content.decode("utf-8"))
    except (ValueError, RecursionError):
        return None


def _is_fact(entry: object) -> bool:
    return (isinstance(entry, dict) and set(entry) == {"key", "value"}
            and all(isinstance(value, str) for value in entry.values()))


def _facts(kept: list[dict[str, str]]) -> bytes | None:
    return user_memory.store_content([user_memory.Fact(f["key"], f["value"]) for f in kept]) if kept else None


def _folders(kept: list[str]) -> bytes | None:
    return folders.store_content(tuple(kept)) if kept else None


def _without(content: bytes, matches: Iterable[re.Match[bytes]]) -> bytes:
    pieces, end = [], 0
    for match in matches:
        pieces.append(content[end:match.start()])
        end = match.end()
    return b" ".join([*pieces, content[end:]])


def _cut(content: bytes, matches: list[re.Match[bytes]]) -> bytes:
    for match in reversed(matches):
        content = content[:match.start()] + content[match.end():]
    return content


def _has_trace(remains: bytes, needles: list[tuple[str, int]]) -> bool:
    """Whether ``remains`` hold a readable part of a needle, at least as long as given with it.

    At the ends of the file, where an entry may be cut off, two characters are enough.
    """
    text = _FRAME.sub(b" ", remains.replace(b"\0", b"")).decode("utf-8", "replace")
    text = _ESCAPE.sub(lambda match: chr(int(match[1], 16)), text).replace("\\\\", "\\").casefold().strip()
    for needle, length in needles:
        needle = needle.casefold()
        size = min(len(needle), length)
        if any(needle[start:start + size] in text for start in range(len(needle) - size + 1)):
            return True
        cut = range(2, len(needle) + 1)
        if any(text.startswith(needle[-n:] + '"') or text.endswith('"' + needle[:n]) for n in cut):
            return True
    return False
