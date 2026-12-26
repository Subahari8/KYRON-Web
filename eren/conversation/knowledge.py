"""Understand requests about EREN's own space, the references and the Shared Workspace (Web K2): fixed rules, no model.

The **whole** sentence must be such a request. A collection is only one of the fixed names; everything else the user says is
compared with names and descriptions and never becomes a path.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from eren.conversation.windows import _whole, number_in
from eren.files.knowledge import COLLECTIONS

PLAIN = "no reference"
_NAMES: dict[str, str] = {
    **dict.fromkeys(("gameplay", "game play", "gaming", "game", "games"), "Gameplay"),
    **dict.fromkeys(("self content", "self-content", "selfcontent", "self", "own content"), "Self content"),
}
assert set(_NAMES.values()) == set(COLLECTIONS)
_PLAIN = frozenset(("no reference", "not a reference", "none", "none of them", "images", "videos", "pictures", "documents", "resources", "normal", "my images", "my videos"))
_ONE = "(?:" + "|".join(sorted(map(re.escape, _NAMES), key=len, reverse=True)) + ")"
_MY = r"(?:(?:all|the|my|me|your) )*"
_SHARED = r"(?:shared (?:workspace|folder|space|files?)|files? (?:in|from) (?:the |my )?shared (?:workspace|folder|space))"
_N = r"(?:(?:file|reference|number) )?(?P<number>[1-9][0-9]?|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth)(?: one)?"

_TAKE = _whole(rf"(?:take(?: over| in)?|import|collect|get|fetch|copy|process) {_MY}(?:new )?{_SHARED}(?: over| in)?|"
               rf"(?:organi[sz]e|sort) {_MY}{_SHARED}")
_WAITING = _whole(rf"(?:show|list|check|see)(?: me)? {_MY}(?:new )?{_SHARED}|what(?: is|'?s) (?:new )?in (?:the |my )?shared (?:workspace|folder|space)")
_SHOW = _whole(rf"(?:show|open|list|see)(?: me)? {_MY}(?:(?P<one>{_ONE}) )?(?:references?|collections?)|"
               rf"(?:show|open)(?: me)? {_MY}references (?:for|in|of) (?P<other>{_ONE})")
_GALAXY = _whole(r"(?:show|open)(?: me)? (?:the |my )?(?:knowledge )?galaxy")
_FIND = _whole(rf"(?:find|search(?: for)?|look for|show)(?: me)? {_MY}(?:(?P<one>{_ONE}) )?references? (?:about|with|for|like|on|that (?:have|show|use)) (?P<words>.+)|"
               rf"(?:find|search(?: for)?|look for) (?P<words2>.+?) in {_MY}references|search {_MY}references for (?P<words3>.+)")
_DESCRIBE = _whole(rf"(?:describe|tag|note|label) {_N} (?:as|with|:)\s*(?P<words>.+)|(?:describe|tag|note|label) {_N.replace('number>', 'number2>')}: *(?P<words2>.+)")
_MOVE = _whole(rf"(?:move|put) {_N} (?:in)?to {_MY}(?P<place>.+?)(?: references?| collection| folder)?")
_RENAME = _whole(rf"rename {_N} (?:to |as )?(?P<name>.+)|(?:call|name) {_N.replace('number>', 'number2>')} (?:to|as) (?P<name2>.+)")
_REMOVE = _whole(rf"(?:remove|delete|throw away) {_N}(?: from {_MY}references)?")
_REMOVED = _whole(rf"(?:show|list|open)(?: me)? {_MY}(?:removed|deleted) files|what (?:did you|have you) removed?")
_BACK = _whole(rf"(?:bring|put|give) {_N} back|(?:bring|put) back {_N.replace('number>', 'number2>')}|restore (?:file|reference) (?P<number3>[1-9][0-9]?)")
_UNDO = _whole(r"undo(?: (?:that|it|this))?")


@dataclass(frozen=True)
class KnowledgeWish:
    """An understood request.

    ``what``: ``take``, ``waiting``, ``show``, ``galaxy``, ``find``, ``describe``, ``move``, ``rename``, ``remove``, ``removed``, ``back`` or
    ``undo``.
    """

    what: str
    number: int = 0
    place: str = ""  # a collection or ``PLAIN``
    words: str = ""


def collection_in(text: str) -> str:
    """Return the collection that ``text`` names, ``PLAIN``, or an empty text."""
    words = re.sub(r"^(?:in(?:to)?|to|the|my|all|put it in(?:to)?) ", "", " ".join(text.lower().split()).strip(" .!?"))
    words = re.sub(r" (?:references?|collection|folder)$", "", words)
    return _NAMES.get(words) or (PLAIN if words in _PLAIN else "")


def understand(text: str) -> KnowledgeWish | None:
    """Return the request that ``text`` is, or ``None``."""
    sentence = " ".join(text.split()).strip(" .!?")
    for what, pattern in (("take", _TAKE), ("waiting", _WAITING), ("galaxy", _GALAXY), ("undo", _UNDO), ("removed", _REMOVED)):
        if pattern.fullmatch(sentence):
            return KnowledgeWish(what)
    if match := _SHOW.fullmatch(sentence):
        return KnowledgeWish("show", place=_NAMES.get((match["one"] or match["other"] or "").lower(), ""))
    if match := _FIND.fullmatch(sentence):
        return KnowledgeWish("find", place=_NAMES.get((match["one"] or "").lower(), ""), words=match["words"] or match["words2"] or match["words3"])
    if match := _DESCRIBE.fullmatch(sentence):
        return KnowledgeWish("describe", number_in(match["number"] or match["number2"]), words=match["words"] or match["words2"])
    if (match := _MOVE.fullmatch(sentence)) and (place := collection_in(match["place"])):
        return KnowledgeWish("move", number_in(match["number"]), place)
    if match := _BACK.fullmatch(sentence):
        return KnowledgeWish("back", number_in(match["number"] or match["number2"] or match["number3"]))
    if match := _RENAME.fullmatch(sentence):
        return KnowledgeWish("rename", number_in(match["number"] or match["number2"]), words=match["name"] or match["name2"])
    if match := _REMOVE.fullmatch(sentence):
        return KnowledgeWish("remove", number_in(match["number"]))
    return None
