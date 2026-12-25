"""Understand a request to type into Notepad or to scroll it (Web M5-B2): fixed rules, no model.

The **whole** message must be such a request. What is to be typed is taken exactly as it was written, with its spaces and
lines. "Type ..." means the words behind it. "Write ..." can also ask for a poem, so it needs quotation marks.

Keys, clicks and menus are understood only to say that they are not possible.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from eren.conversation.apps import _OTHERS, named

_BEFORE = (r"\s*(?:(?:hey|hi|hello|ok|okay)[ ,]+)?(?:eren[ ,:]+)?(?:(?:please|now)[ ,]+)?"
           r"(?:(?:can|could|will|would) you |i (?:want|need) you to |i(?:'d| would) like you to )?(?:please )?")
_AFTER = r"(?:[ ,]+(?:please|now|for me|eren))*[ .!?]*"
_NOTEPAD = r"(?:in|into|to|on) (?:a |the |my )?(?:new )?(?:windows )?notepad(?: (?:tab|window))?"
_QUOTED = r"(?:\"(?P<a>.+)\"|'(?P<b>.+)'|\u201c(?P<c>.+)\u201d|\u2018(?P<d>.+)\u2019|\u201e(?P<e>.+)[\u201c\u201d])"


def _whole(pattern: str) -> re.Pattern[str]:
    return re.compile(f"{_BEFORE}(?:{pattern}){_AFTER}", re.IGNORECASE | re.DOTALL)


_TYPE_QUOTED = (_whole(rf"(?:type|write|enter|put)(?: (?:the|this) (?:text|words?))?:? *{_QUOTED} {_NOTEPAD}"),
                _whole(rf"{_NOTEPAD}[ ,]+(?:type|write|enter|put)(?: (?:the|this) (?:text|words?))?:? *{_QUOTED}"))
_TYPE_PLAIN = _whole(rf"type:? (?P<text>.+) {_NOTEPAD}")
_WRITE_PLAIN = _whole(rf"(?:write|enter|put) .+ {_NOTEPAD}|{_NOTEPAD}[ ,]+(?:type|write|enter|put) .+")
_ELSEWHERE = _whole(r"(?:type|enter|scroll (?:up|down)) (?:.+ )?(?:in|into|on) (?P<app>[^\"\n]{1,40}?)")
_QUOTED_ONLY = _whole(rf"type:? {_QUOTED}")
_SECRET = re.compile(r"(?:(?:my|the|a|your)\s+)?(?:\w+\s+){0,2}(?:password|passcode|passphrase|pin(?: code| number)?)", re.IGNORECASE)
_TYPE_SECRET = _whole(rf"(?:type|enter|fill in) (?P<secret>{_SECRET.pattern})(?: (?:in|into|on|for) .+| here)?")
_SCROLL = _whole(rf"scroll (?P<way>up|down)(?: (?:a|one) page)?(?P<there> {_NOTEPAD})?|"
                 rf"{_NOTEPAD}[ ,]+scroll (?P<way2>up|down)(?: (?:a|one) page)?")
_KEY = (r"(?:enter|return|escape|esc|tab|space(?: ?bar)?|backspace|delete|del|insert|home|end|page (?:up|down)|"
        r"(?:up|down|left|right) arrow|arrow (?:up|down|left|right)|f[1-9][0-2]?|(?:ctrl|control|alt|shift|win|windows)"
        r"(?:[ +-]+(?:ctrl|control|alt|shift|win|windows|enter|delete|tab|f[1-9][0-2]?|[a-z0-9]))+)")
_KEYS = _whole(rf"(?:press|hit|push)(?: the)? {_KEY}(?: keys?| button)?(?: {_NOTEPAD})?")
_CLICK = _whole(rf"(?:left |right |double )?click(?: on)?(?: the)? [^\n]{{1,40}}?(?: {_NOTEPAD})?")
_MENU = _whole(rf"open (?:the |a )?(?:\w+ )?menu(?: {_NOTEPAD})?")
_QUESTION = re.compile(r"\?\s*$|\b(?:how|what|why|which)\b", re.IGNORECASE)


@dataclass(frozen=True)
class TypingWish:
    """An understood request.

    ``what``: ``type`` (with the exact ``text``), ``scroll`` (``pages`` 1 or -1), or what is not possible: ``quotes``,
    ``elsewhere``, ``where``, ``secret``, ``control``.
    """

    what: str
    text: str = ""
    pages: int = 0


def understand(text: str) -> TypingWish | None:
    """Return the request that ``text`` is, or ``None``."""
    if match := _TYPE_SECRET.fullmatch(text):
        return TypingWish("secret")
    for pattern in _TYPE_QUOTED:
        if match := pattern.fullmatch(text):
            return _type(next(match[name] for name in "abcde" if match[name] is not None))
    if match := _TYPE_PLAIN.fullmatch(text):
        return _type(match["text"])
    if _WRITE_PLAIN.fullmatch(text):
        return TypingWish("quotes")
    if match := _SCROLL.fullmatch(text):
        if not (match["there"] or match["way2"]):
            return TypingWish("where")
        return TypingWish("scroll", pages=1 if (match["way"] or match["way2"]).lower() == "down" else -1)
    if (match := _ELSEWHERE.fullmatch(text)) and _is_a_program(match["app"]):
        return TypingWish("elsewhere")
    if _QUOTED_ONLY.fullmatch(text):
        return TypingWish("where")
    if not _QUESTION.search(text) and any(pattern.fullmatch(text) for pattern in (_KEYS, _CLICK, _MENU)):
        return TypingWish("control")
    return None


def _type(words: str) -> TypingWish:
    return TypingWish("secret") if _SECRET.fullmatch(words.strip()) else TypingWish("type", words)


def _is_a_program(name: str) -> bool:
    plain = re.sub(r"^(?:the|my|a) ", "", name.strip().lower())
    return bool(named(name)) or plain in _OTHERS
