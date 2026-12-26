"""Understand requests about what EREN has learned (Web E1): fixed rules, no model.

* "When I say 'stream time', open OBS and open Brave": the user teaches a sentence.
* "What have you learned?", "show your experience", "what do you know about OBS?".
* "Forget the words 'stream time'".

Nothing here judges whether a command may be learned; that is ``eren.core.web_experience``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from eren.conversation.coding import is_coding_request
from eren.conversation.control import _TO_EREN
from eren.conversation.windows import _whole

MOST_SAID = 80  # characters of a sentence that can be learned
LEAST_SAID = 3
_START = r"(?:from now on,? |(?:please )?(?:learn|remember)(?: this| that)?[:,]? )?(?:when|whenever|if|every time) i say:? "
_FILLER = r"[ ,:]*(?:(?:then|please|you should|you must|do this|do)[ ,:]+)*"
_QUOTED = re.compile(rf"{_START}(?:\"(?P<a>[^\"]+)\"|\u201c(?P<b>[^\u201d]+)\u201d|'(?P<c>.+?)'(?=[ ,:])|\u2018(?P<d>.+?)\u2019(?=[ ,:]))"
                     rf"{_FILLER}(?P<does>\S.*)", re.IGNORECASE)
_PLAIN = re.compile(rf"{_START}(?P<rest>\S.*)", re.IGNORECASE)
_SPLIT_FILLER = re.compile(_FILLER, re.IGNORECASE)
_LIST = _whole(r"what (?:have|did) you learn(?:ed|t)?(?: so far| from me)?|(?:show|list|open|tell)(?: me)? (?:your |the |my |eren'?s )?"
               r"(?:experiences?|experience cards|flash ?cards|what you (?:have )?learn(?:ed|t))|what is your experience")
_ABOUT = _whole(r"what (?:have|did) you learn(?:ed|t)? (?:about|with|for) (?P<a>.+?)|what do you know about (?P<b>.+?)|"
                r"(?:show|list)(?: me)? (?:your |the )?experiences? (?:about|with|for) (?P<c>.+?)")
_FORGET = _whole(r"(?:forget|unlearn|delete|remove) (?:the |my |these )?(?:(?:learned |own )?(?:words|sentence|phrase|command))[ :]+(?P<said>.+?)")
_NOT_IN_WORDS = re.compile(r"[.,!?;:\"\u201c\u201d]+")
_POLITE = re.compile(r"^(?:please|now) | (?:please|now)$")
_VERBS = frozenset(("open close start launch fire boot run bring show hide get play put switch turn set go begin kill mute prepare load "
                    "pull take continue activate enable disable").split())
_TALK = re.compile(r"\b(?:how|what|why|when|who|which|where|about)\b", re.IGNORECASE)
MOST_COMMAND_WORDS = 8


@dataclass(frozen=True)
class ExperienceWish:
    """An understood request. ``what``: ``teach`` (``said`` and ``does``, or only ``rest`` if the sentence was not marked), ``list``,
    ``about`` (``said`` is what) or ``forget``."""

    what: str
    said: str = ""
    does: str = ""
    rest: str = ""
    must: bool = True  # whether it is surely meant for EREN's experience


def plain(text: str) -> str:
    """Return ``text`` as it is compared: without capitals, punctuation, "EREN" and "please"."""
    words = " ".join(_NOT_IN_WORDS.sub(" ", _TO_EREN.sub("", text.replace("\u2019", "'"), count=1)).casefold().split())
    return _POLITE.sub("", _POLITE.sub("", words)).strip()


def understand(text: str) -> ExperienceWish | None:
    """Return the request that ``text`` is, or ``None``."""
    sentence = _TO_EREN.sub("", " ".join(text.split()), count=1).strip()
    if match := _QUOTED.fullmatch(sentence):
        return ExperienceWish("teach", match["a"] or match["b"] or match["c"] or match["d"], match["does"])
    if match := _PLAIN.fullmatch(sentence):
        return ExperienceWish("teach", rest=match["rest"])
    sentence = sentence.replace("\u2019", "'").strip(" .!?")
    if _LIST.fullmatch(sentence):
        return ExperienceWish("list")
    if match := _ABOUT.fullmatch(sentence):
        return ExperienceWish("about", match["a"] or match["b"] or match["c"], must=match["b"] is None)
    if match := _FORGET.fullmatch(sentence):
        return ExperienceWish("forget", match["said"].strip("\"'\u201c\u201d\u2018\u2019 "))
    return None


def divisions(rest: str) -> tuple[tuple[str, str], ...]:
    """Return every way to divide "stream time open OBS" into the sentence and what it stands for, the shortest sentence first."""
    words = rest.split()
    return tuple((" ".join(words[:at]), _SPLIT_FILLER.sub("", " ".join(words[at:]), count=1)) for at in range(1, len(words)))


def sounds_like_a_command(text: str) -> bool:
    """Whether ``text``, which EREN did not understand, was probably meant as a command and not as conversation."""
    words = plain(text).split()
    return (1 < len(words) <= MOST_COMMAND_WORDS and words[0] in _VERBS and "?" not in text and _TALK.search(text) is None
            and LEAST_SAID <= len(plain(text)) <= MOST_SAID and not is_coding_request(text))
