"""Words around EREN's options (Web IX-2, IX-4, IX-7): back, cancel and confirm, and the name in a sentence that nobody understood. Fixed rules, no model."""

from __future__ import annotations

import re
from dataclasses import dataclass

from eren.conversation.control import _TO_EREN

_WORDS = {"back": r"(?:go )?back|(?:the )?(?:options|choices) before", "cancel": r"cancel|close (?:this|the options)", "confirm": r"confirm(?:ed)?|i confirm"}
_FILLER = re.compile(r"(?:please|now|ok|okay|and|can you|could you|will you|would you|let'?s|let us|i want to|i would like to|i'd like to|start|begin|new|another|a|an|the|my|our|some|make|create|do|to)\b[ ,:]*", re.IGNORECASE)
_INTENTS = (("record", re.compile(r"(?:record(?:ing)?|film|capture)\b[ ,:]*", re.IGNORECASE)), ("edit", re.compile(r"edit(?:ing)?\b[ ,:]*", re.IGNORECASE)),
            ("plan", re.compile(r"plan(?:ning)?\b[ ,:]*", re.IGNORECASE)), ("project", re.compile(r"project\b[ ,:]*", re.IGNORECASE)), ("code", re.compile(r"(?:code|coding|program(?:me)?)\b[ ,:]*", re.IGNORECASE)))
_THING = re.compile(r"(?:videos?|clip|screen|gameplay|for|of|about|in|into|with)\b[ ,:]*", re.IGNORECASE)
_CALLED = re.compile(r"(?:titled?|called|named?)\b[ ,:]*(?:(?:is|as)\b[ ,:]*)?", re.IGNORECASE)
LONGEST_NAME, MOST_WORDS = 60, 7


@dataclass(frozen=True)
class OwnWords:
    """What a sentence is about (``record``, ``edit``, ``plan``, ``project``, ``code``), and the name in it, as it was written."""

    about: frozenset[str] = frozenset()
    name: str = ""


def choice_word(text: str) -> str:
    """Return ``back``, ``cancel`` or ``confirm`` if ``text`` says only that, or an empty text."""
    plain = " ".join(_TO_EREN.sub("", text.strip(), count=1).split()).strip(" .!")
    return next((what for what, words in _WORDS.items() if re.fullmatch(words, plain, re.IGNORECASE)), "")


def own_words(text: str) -> OwnWords:
    """Return what ``text`` is about and the name in it: "New record plan Test 1" is about a recording and a plan, for "Test 1"."""
    rest = " ".join(_TO_EREN.sub("", text.replace("\u2019", "'").strip(), count=1).split()).strip(" .!")
    if not rest or "?" in rest or len(rest) > 200:
        return OwnWords()
    about: set[str] = set()
    while rest:
        if about and (called := _CALLED.match(rest)):
            rest = rest[called.end():]  # from here on it is the name, whatever its words are
            break
        found = next(((what, match) for what, words in _INTENTS if (match := words.match(rest))), None)
        match = found[1] if found is not None else _FILLER.match(rest) or (_THING.match(rest) if about else None)
        if match is None:
            break
        if found is not None:
            about.add(found[0])
        rest = rest[match.end():]
    name = rest.strip(" \"'.,:;-")
    return OwnWords(frozenset(about), name if about and 0 < len(name) <= LONGEST_NAME and len(name.split()) <= MOST_WORDS else "")


def loses_the_name(said: str, command: str) -> bool:
    """Whether doing ``command`` for ``said`` would forget the name in it: "record snake game 2" is not only "start recording"."""
    name = own_words(said).name
    return bool(name) and name.casefold() not in command.casefold()
