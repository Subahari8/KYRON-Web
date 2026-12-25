"""Decide whether a request is a coding task (KYRON Web M4).

Fixed rules, no model: the same words always lead to the same model, and nothing is loaded just to decide. A clear
sign of code is enough by itself. A word that is also used in daily life ("class", "script", "bug") counts only
together with another one or with a request to make or repair something. A short question about the answer before
("make it shorter", "why?") belongs to the same task as that answer.
"""

from __future__ import annotations

import re

_CLEAR = re.compile(
    r"```|\b(?:python|javascript|typescript|html|css|sql|json|yaml|regex|regular expression|powershell|bash|pytest|numpy|"
    r"pandas|django|flask|gdscript|traceback|stack trace|syntax error|unit tests?|source code|refactor\w*|"
    r"debugg\w*|compiler?s?|recursi\w+|pseudo ?code|programming|coding)\b|\bc\+\+|\bc#|\bdef \w+\(|\w+\(\)|"
    r"\b\w+\.(?:py|js|ts|html|css|json|ps1|sql|gd|cpp|cs)\b", re.IGNORECASE)
_MAYBE = re.compile(
    r"\b(?:function|class|method|variable|array|loop|script|program|algorithm|bug|exception|error|api|library|"
    r"module|java|rust|git|commit|database|query|terminal|command line)\b", re.IGNORECASE)
_WORK = re.compile(r"\b(?:write|create|make|build|fix|repair|debug|implement|optimi[sz]e|rewrite|test|explain)\b", re.IGNORECASE)
_CODE = re.compile(r"\bcodes?\b", re.IGNORECASE)  # after the everyday ones have been taken out
_DAILY = re.compile(r"\b(?:post(?:al)?|zip|dress|qr|bar|pin|access|area|country|discount) ?codes?\b", re.IGNORECASE)

_ABOUT_IT = re.compile(r"\b(?:it|its|that|this|these|those|them|again|instead|also|shorter|longer|simpler|faster)\b|"
                       r"^(?:why|how|and|but|now|with|without)\b", re.IGNORECASE)
_FOLLOW_UP_WORDS = 8


def is_follow_up(text: str) -> bool:
    """Whether ``text`` is a short question about the answer before it."""
    small_talk = re.search(r"\byou\b", text, re.IGNORECASE)
    return len(text.split()) <= _FOLLOW_UP_WORDS and bool(_ABOUT_IT.search(text.strip())) and small_talk is None


def is_coding_request(text: str) -> bool:
    """Whether ``text`` is a task for the coding model."""
    if _CLEAR.search(text):
        return True
    rest = _DAILY.sub(" ", text)
    if _CODE.search(rest):
        return True
    words = {match.group().casefold() for match in _MAYBE.finditer(rest)}
    return len(words) >= 2 or bool(words and _WORK.search(text))
