"""Understand requests about downloads (Web M5-E1): fixed rules, no model.

EREN cannot start a download (Owner decision DL-5); a request for one is understood only to say so.
"""

from __future__ import annotations

from eren.conversation.windows import _whole

_ALL = r"(?:(?:all|the|my|new|finished) )*downloads?(?: folder)?"
_ORGANISE = _whole(rf"(?:organi[sz]e|sort|tidy(?: up)?|clean up|move|file)(?: out)? {_ALL}|(?:sort|tidy) (?:my|the) downloads? (?:out|up)")
_SHOW = _whole(rf"(?:show|list|check|see|open)(?: me)? {_ALL}|(?:my )?downloads|what (?:did i download|have i downloaded)|"
               r"(?:is|are) (?:my|the) downloads? (?:finished|ready|done|complete)|where (?:is|are) my downloads?|find my downloads")
_UNDO = _whole(r"undo(?: (?:that|it|this|the (?:last )?move|the sorting|sorting|organi[sz]ing))?|(?:put|move) (?:them|it|the files) back")
_START = _whole(r"download(?: this| the file| from)?:? (?:\S+://\S+|www\.\S+)|download (?!manager|speed|folder|failed|finished|links?\b|times?\b)(?:the |a |an )?[\w.+-]+(?: [\w.+-]+){0,3}")


def understand(text: str) -> str | None:
    """Return ``show``, ``organise``, ``undo``, or ``start`` (which is not possible), or ``None`` for anything else."""
    sentence = " ".join(text.split()).strip(" .!?")
    for what, pattern in (("organise", _ORGANISE), ("show", _SHOW), ("undo", _UNDO), ("start", _START)):
        if pattern.fullmatch(sentence):
            return what
    return None
