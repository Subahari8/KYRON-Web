"""Understand a request about open windows (Web M5-B1): fixed rules, no model.

The **whole** sentence must be such a request. What it names is only text here; whether a window belongs to it is looked
up later, and "minimise the risk" or "close the discussion" then stays conversation.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum

from eren.brain.phrases import match_phrase
from eren.conversation.apps import named

_BEFORE = (r"(?:(?:hey|hi|hello|ok|okay)[ ,]+)?(?:eren[ ,:]+)?(?:(?:please|now)[ ,]+)?"
           r"(?:(?:can|could|will|would) you |i (?:want|need) (?:you )?to |i(?:'d| would) like (?:you )?to )?(?:please )?")
_AFTER = r"(?:[ ,]+(?:please|now|for me|eren|sir|again))*"


def _whole(pattern: str) -> re.Pattern[str]:
    return re.compile(f"{_BEFORE}(?:{pattern}){_AFTER}", re.IGNORECASE)


_OF = r"(?: (?:in|of|from|for) (?P<of>.+?))?"
_LIST = _whole(r"(?:show|list|display|tell|give)(?: me)?(?: (?:all|the|my|a list of|open|current|currently open))* windows"
               + _OF + r"(?: (?:that are )?open)?")
_LIST_NAMED = _whole(r"(?:show|list|display)(?: me)?(?: (?:all|the|my|open))* (?P<of>.+?) windows")
_LIST_WHAT = _whole(r"(?:what|which)(?: open)? windows (?:are|do i have)(?: there)?(?: open)?" + _OF)
_LIST_OPEN = _whole(r"open windows" + _OF)
_ACTIVE = _whole(r"(?:what|which) (?:window|app|application|program) (?:am i|was i|are we) (?:using|working (?:with|in))|"
                 r"(?:what|which)(?: one)? is (?:the |my )?(?:active|current|previous|last)(?: open)? window|"
                 r"(?:what|which) window is (?:active|in front)")
_BACK = _whole(r"(?:go|switch|take me|bring me) back to (?:my |the )?(?:previous|last|other) window|switch back|"
               r"(?:go|switch) to (?:my |the )?(?:previous|last) window")
_DO = {
    "minimise": _whole(r"minimi[sz]e (?P<what>.+?)"),
    "maximise": _whole(r"maximi[sz]e (?P<what>.+?)"),
    "restore": _whole(r"restore (?P<what>.+?)"),
    "switch": _whole(r"(?:switch|go|change) (?:back )?to (?P<what>.+?)|bring (?P<what2>.+?) (?:back )?to (?:the )?(?:front|"
                     r"foreground)|focus (?:on )?(?P<what3>.+?)"),
    "close": _whole(r"close (?P<what>.+?)"),
}
_THIS = re.compile(r"(?:this|the current|the active|my current|my active|the previous|my previous|the last|my last) window|"
                   r"the window (?:that )?i (?:was|am) (?:using|working (?:with|in))|the window i used", re.IGNORECASE)
_ALL = re.compile(r"(?:all|every|both)(?: (?:of )?(?:the |my |open )*(?:windows?|.+ windows))?|everything|all of them|"
                  r"(?:all|my|the|open|other)(?: (?:the|my|open|other))* windows", re.IGNORECASE)
_ARTICLE = re.compile(r"^(?:the|my|a|an)\s+", re.IGNORECASE)
_WINDOW = re.compile(r"\s+windows?$", re.IGNORECASE)
_WORDS = ("first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth")
_NUMBER = re.compile(rf"(?:the )?(?:(?:window |number |no\.? ?|window number )?(?P<number>[1-9][0-9]?)|(?P<word>{'|'.join(_WORDS)}))"
                     r"(?: one| window)?", re.IGNORECASE)
_JOINED = re.compile(r"\s*(?:,|\band\b|\bthen\b)\s*", re.IGNORECASE)


class Target(Enum):
    """How the user says which window is meant."""

    NAMED = "named"  # by ``text``
    THIS = "this"  # the one used before KYRON
    NUMBER = "number"  # of the list that EREN showed last
    ALL = "all"
    SEVERAL = "several"  # two things in one sentence


@dataclass(frozen=True)
class WindowWish:
    """An understood request. ``what`` is ``list``, ``active`` or one of the five actions."""

    what: str
    target: Target = Target.NAMED
    text: str = ""  # the words of the user without "window"; empty in a list: all windows
    number: int = 0
    says_window: bool = False  # the sentence itself speaks of a window


def number_in(text: str) -> int:
    """Return the number that ``text`` is ("2", "number 2", "the second one"), or 0."""
    match = _NUMBER.fullmatch(text.strip(" .!?"))
    if match is None:
        return 0
    return int(match["number"]) if match["number"] else _WORDS.index(match["word"].lower()) + 1


def understand(text: str) -> WindowWish | None:
    """Return the request about windows that ``text`` is, or ``None``."""
    sentence = " ".join(text.split()).strip(" .!?")
    if _ACTIVE.fullmatch(sentence):
        return WindowWish("active", Target.THIS, says_window=True)
    if _BACK.fullmatch(sentence):
        return WindowWish("switch", Target.THIS, says_window=True)
    for pattern in (_LIST, _LIST_WHAT, _LIST_OPEN, _LIST_NAMED):
        if match := pattern.fullmatch(sentence):
            wanted = _clean(match.groupdict().get("of") or "")
            if pattern is _LIST_NAMED and not named(wanted):
                continue
            return WindowWish("list", Target.NAMED, wanted, says_window=True)
    if match_phrase(sentence) is not None:  # "switch to the gameplay scene" belongs to OBS
        return None
    for what, pattern in _DO.items():
        if match := pattern.fullmatch(sentence):
            return _with_target(what, next(words for words in match.groups() if words))
    return None


def _with_target(what: str, words: str) -> WindowWish:
    if _THIS.fullmatch(words):
        return WindowWish(what, Target.THIS, says_window=True)
    if _ALL.fullmatch(words):
        return WindowWish(what, Target.ALL, says_window="window" in words.lower())
    if number := number_in(words):
        return WindowWish(what, Target.NUMBER, number=number, says_window="window" in words.lower())
    first, *rest = _JOINED.split(words, maxsplit=1)
    if rest and named(_clean(first)):
        return WindowWish(what, Target.SEVERAL)
    return WindowWish(what, Target.NAMED, _clean(words), says_window=_WINDOW.search(words) is not None)


def _clean(words: str) -> str:
    return _WINDOW.sub("", _ARTICLE.sub("", words.strip(" .!?\"'")))
