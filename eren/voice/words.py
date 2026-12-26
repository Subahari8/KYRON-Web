"""Spoken numbers as digits, because EREN's commands know only digits: "open two" becomes "open 2" (Web VO1).

A sentence that EREN understands as it is stays as it is, and so does one that is no command either way.
"""

from __future__ import annotations

import re

from eren.conversation.control import divide
from eren.core.web_steps import judge

_ONES = {word: number for number, word in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen "
    "nineteen".split())}
_TENS = {word: 10 * number for number, word in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
_NUMBER = re.compile(rf"\b(?:(?:one |a )?hundred|(?P<tens>{'|'.join(_TENS)})(?:[ -](?P<one>{'|'.join(list(_ONES)[1:10])}))?|"
                     rf"(?P<small>{'|'.join(_ONES)}))\b", re.IGNORECASE)


def with_digits(text: str) -> str:
    """Return ``text`` with digits for number words, if only that makes it a command of EREN."""
    if _is_command(text):
        return text
    changed = _NUMBER.sub(_digits, text)
    return changed if changed != text and _is_command(changed) else text


def _digits(match: re.Match[str]) -> str:
    if match["small"]:
        return str(_ONES[match["small"].lower()])
    if match["tens"]:
        return str(_TENS[match["tens"].lower()] + (_ONES[match["one"].lower()] if match["one"] else 0))
    return "100"


def _is_command(text: str) -> bool:
    def known(step: str) -> bool:
        return judge(step) in ("yes", "last")
    if known(text):
        return True
    steps, unknown = divide(text, known)
    return len(steps) > 1 and not unknown
