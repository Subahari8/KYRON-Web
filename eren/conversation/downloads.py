"""Understand requests about downloads (Web M5-E1 and M5-E3): fixed rules, no model.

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

_SORT = r"(?:organi[sz]e|sort|tidy(?: up)?)"
_SORTING = r"(?:(?:the|my) )?automatic (?:sorting|organi[sz]ing)(?: (?:of|for) (?:my |the )?downloads)?"
_ON = _whole(rf"(?:always |automatically ){_SORT} {_ALL}|{_SORT}(?: {_ALL})? (?:automatically|by yourself)|(?:turn|switch) on {_SORTING}|"
             rf"(?:turn|switch) {_SORTING} on|(?:start|begin) (?:{_SORTING}|(?:sorting|organi[sz]ing)(?: {_ALL})? automatically)")
_OFF = _whole(rf"(?:stop|end) (?:{_SORTING}|(?:sorting|organi[sz]ing)(?: {_ALL})? (?:automatically|by yourself))|(?:turn|switch) off {_SORTING}|"
              rf"(?:turn|switch) {_SORTING} off|(?:do not|don'?t|never) {_SORT}(?: {_ALL})? (?:automatically|by yourself)(?: any ?more)?")
_IS_ON = _whole(rf"(?:are|is) {_ALL} (?:sorted|organi[sz]ed) automatically|is {_SORTING} (?:on|off)|do you {_SORT}(?: {_ALL})? automatically")
_SORTED = _whole(rf"(?:show (?:me )?)?what (?:did you|have you|you(?: have)?) (?:sort|sorted|organi[sz]ed?|move|moved)|"
                 rf"where (?:did you (?:put|move)|have you (?:put|moved)) (?:it|them|{_ALL})")


def understand(text: str) -> str | None:
    """Return ``show``, ``organise``, ``undo``, ``automatic on``, ``automatic off``, ``automatic``, ``sorted``, or ``start``
    (which is not possible), or ``None`` for anything else."""
    sentence = " ".join(text.split()).strip(" .!?")
    for what, pattern in (("automatic on", _ON), ("automatic off", _OFF), ("automatic", _IS_ON), ("sorted", _SORTED), ("organise", _ORGANISE), ("show", _SHOW), ("undo", _UNDO), ("start", _START)):
        if pattern.fullmatch(sentence):
            return what
    return None
