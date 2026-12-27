"""Understand what the user says about their notes and collections (Web NO-1 to NO-5). Fixed rules, no model."""

from __future__ import annotations

import re
from dataclasses import dataclass

from eren.conversation.control import _TO_EREN

_BEFORE = r"(?:(?:please|now|ok|okay|and)[ ,]+)*(?:(?:can|could|will|would) you |i (?:want|would like|'d like) to |let'?s )?(?:please )?"
_END = r"(?: (?:now|please|for me))*[ .!?]*"
_NAME = r"[^?!\"\n]{1,80}?"
_THIS = r"(?:(?:this|the|my|that|present|current|open) note|it|this|that)"


def _note(group: str) -> str:
    return rf"(?:(?:the |my )?note (?:called |named )?\"?(?P<{group}>{_NAME})\"?|(?:the |my )(?P<{group}x>{_NAME}) note|{_THIS})"


def _collection(group: str) -> str:
    return rf"(?:(?:the |my |a |an |a new )?collection (?:called |named )?\"?(?P<{group}>{_NAME})\"?|(?:the |my )?(?P<{group}x>{_NAME}) collection)"


_LAST = re.compile(rf"{_BEFORE}(?:(?:write|note|jot|save|keep) (?:that|this|it|your (?:last )?answer|what you (?:said|wrote))(?: (?:down|as a note|in(?:to)? (?:my|a|the) notes?))+|"
                   rf"(?:make|take|write|create) a note (?:of|from|about) (?:that|this|it|your (?:last )?answer))(?: (?:called|named|as) (?P<title>{_NAME}))?{_END}", re.IGNORECASE)
_WRITE = re.compile(rf"{_BEFORE}(?:(?:write|note|jot) (?:this |that |it )?down|(?:make|take|write|create|add|save)(?: me)? (?:a |another )?(?:new |quick )?note|(?:a |new |quick )*note(?: to myself)?|note that)"
                    r"(?: (?:called|named|with the (?:title|name)) \"?(?P<title>[^:\"\n]{1,80})\"?)?(?P<sign>[ ]*[:,\-\u2013\n][ ]*|[ ]+(?:that|saying|about|to)[ ]+|[ ]+)(?P<text>\S.*)", re.IGNORECASE | re.DOTALL)
_NEW = re.compile(rf"{_BEFORE}(?:(?:make|take|write|create|open|start)(?: me)? (?:a |another )?(?:new |empty )*note|new note)(?: (?:called|named) (?P<title>[^?!\":\n]{{1,80}}?))?{_END}", re.IGNORECASE)
_ASK = re.compile(r"(?:(?:what|which things?) (?:did|have|do) i (?:note|noted|write|written|wrote|write down|written down|save|saved|have)(?: down)?(?: in my notes)? (?:about|on|for|regarding)|"
                  r"what do my notes (?:say|tell|know|have)(?: me)? (?:about|on|for)|(?:do i have|is there|are there) (?:a |any |some )?(?:notes?|anything in my notes) (?:about|on|for)|"
                  r"(?:look|check)(?: it up)? in my notes(?: for| about|:)?|(?:according to|from) my notes[,:]?) (?P<about>\S.*)", re.IGNORECASE | re.DOTALL)
_ASK_END = re.compile(r"(?P<about>\S.{3,}?),? (?:according to|based on|from|in) my (?:own )?notes[ ?.!]*", re.IGNORECASE | re.DOTALL)
_FIND = re.compile(rf"{_BEFORE}(?:(?:search|look through) (?:my )?notes (?:for|about)|(?:find|search|show)(?: me)? (?:my |the |all )*notes (?:about|for|with|on)) (?P<about>{_NAME}){_END}", re.IGNORECASE)
_LIST = re.compile(rf"{_BEFORE}(?:show|list|see)(?: me)? (?:all )?(?:of )?(?:my |the )?(?P<kind>notes|collections|removed notes){_END}|(?:what|which) (?P<kind2>notes|collections) (?:do i have|are there){_END}", re.IGNORECASE)
_OPEN = re.compile(rf"{_BEFORE}(?:open|show|read)(?: me)? {_note('a')}{_END}", re.IGNORECASE)
_APPEND = re.compile(rf"{_BEFORE}(?:add|write|put)(?: this| that)? (?:to|into|in|under) {_note('a')}[ ]*[:,\n][ ]*(?P<text>\S.*)", re.IGNORECASE | re.DOTALL)
_CHANGE = re.compile(rf"{_BEFORE}(?:(?P<do>shorten|summari[sz]e|tidy up|clean up|rewrite|correct|improve|translate) {_note('a')}(?P<rest>(?: (?:to|into|as|so that|and|in) .+)?)|(?:change|edit|update) {_note('b')}[ ]*[:,][ ]*(?P<text>\S.*))",
                     re.IGNORECASE | re.DOTALL)
_REMOVE = re.compile(rf"{_BEFORE}(?:remove|delete|throw away|get rid of) {_note('a')}{_END}", re.IGNORECASE)
_BACK = re.compile(rf"{_BEFORE}(?:bring back|restore|undelete|recover) (?:the |my )?note (?:called )?\"?(?P<name>{_NAME})\"?{_END}", re.IGNORECASE)
_UNDO = re.compile(rf"{_BEFORE}(?:(?:undo|take back) (?:the |my )?(?:last )?changes? (?:of|in|to) {_note('a')}|(?:bring back|show|use) (?:the )?(?:earlier|old|last|previous) version of {_note('b')}|undo (?:my |the |this )note){_END}", re.IGNORECASE)
_RENAME = re.compile(rf"{_BEFORE}(?:rename {_note('a')} (?:to|into|as)|call (?:this|the) note) \"?(?P<new>{_NAME})\"?{_END}", re.IGNORECASE)
_COLLECT = re.compile(rf"{_BEFORE}(?:put|add|move|save) (?:{_note('n')}|(?:this|the) (?:file|picture|image|photo|video|document)) (?:to|into|in|under) {_collection('c')}{_END}", re.IGNORECASE)
_TAKE_OUT = re.compile(rf"{_BEFORE}(?:take|remove) {_note('n')} (?:out of|from) {_collection('c')}{_END}", re.IGNORECASE)
_NEW_COLLECTION = re.compile(rf"{_BEFORE}(?:make|create|begin|add|start)?(?: me)? ?(?:a |another )?new collection(?: (?:called|named|for))?(?:[ :]+\"?(?P<name>{_NAME})\"?)?{_END}|"
                             rf"{_BEFORE}(?:make|create)(?: me)? a collection (?:called |named |for )?\"?(?P<name2>{_NAME})\"?{_END}", re.IGNORECASE)
_SHOW_COLLECTION = re.compile(rf"(?:{_BEFORE}(?:show|open|list)(?: me)? {_collection('c')}|what is in {_collection('d')}){_END}", re.IGNORECASE)
_FORGET = re.compile(rf"{_BEFORE}(?:remove|delete|forget) {_collection('c')}{_END}", re.IGNORECASE)
_RENAME_COLLECTION = re.compile(rf"{_BEFORE}rename {_collection('c')} (?:to|into|as) \"?(?P<new>{_NAME})\"?{_END}", re.IGNORECASE)
_SONG = re.compile(r"\b(?:musical|bank|high|low|sick) notes?\b", re.IGNORECASE)
MOST = 4000  # characters of a message


@dataclass(frozen=True)
class NoteWish:
    """What the user wants. ``name`` is a note, empty for the one that is open; ``collection`` a collection; ``text`` what to write, look for or change; ``title`` a new name.

    ``write``, ``keep answer``, ``new``, ``ask``, ``find``, ``list``, ``list collections``, ``list removed``, ``open``, ``append``, ``change``, ``remove``, ``bring back``, ``undo``, ``rename``,
    ``collect``, ``collect file``, ``take out``, ``new collection``, ``show collection``, ``forget collection``, ``rename collection``.
    ``only_note``: "it" or "this" was said, which means a note only while one is open."""

    what: str
    name: str = ""
    text: str = ""
    title: str = ""
    collection: str = ""
    only_note: bool = False


def understand(text: str) -> NoteWish | None:
    """Return the wish about notes that ``text`` is, or ``None``."""
    sentence = _TO_EREN.sub("", text.replace("\u2019", "'").strip(), count=1).strip()
    if not sentence or len(sentence) > MOST or _SONG.search(sentence):
        return None
    line = " ".join(sentence.split())
    if (found := _about_collections(line)) is not None:
        return found
    if match := _LAST.fullmatch(line):
        return NoteWish("keep answer", title=(match["title"] or "").strip())
    if match := _LIST.fullmatch(line):
        kind = (match["kind"] or match["kind2"]).casefold()
        return NoteWish({"notes": "list", "collections": "list collections"}.get(kind, "list removed"))
    if match := _NEW.fullmatch(line):
        return NoteWish("new", title=(match["title"] or "").strip())
    if match := _ASK.fullmatch(line):
        return NoteWish("ask", text=match["about"].strip())
    if (match := _ASK_END.fullmatch(line)) and re.match(r"(?:what|which|how|when|where|who|why|is|are|do|does|did|can|should|tell)\b", line, re.IGNORECASE):
        return NoteWish("ask", text=match["about"].strip())
    if match := _FIND.fullmatch(line):
        return NoteWish("find", text=match["about"].strip())
    if match := _APPEND.fullmatch(sentence):
        return NoteWish("append", _named(match, "a"), match["text"].strip(), only_note="note" not in sentence[:match.start("text")].casefold())
    if match := _CHANGE.fullmatch(sentence):
        what = match["text"] or f"{match['do']} it{match['rest'] or ''}"
        return NoteWish("change", _named(match, "a") or _named(match, "b"), what.strip(), only_note="note" not in line.casefold())
    if match := _UNDO.fullmatch(line):
        return NoteWish("undo", _named(match, "a") or _named(match, "b"), only_note="note" not in line.casefold())
    if match := _RENAME.fullmatch(line):
        return NoteWish("rename", _named(match, "a"), title=match["new"].strip(), only_note="note" not in line.casefold())
    if match := _BACK.fullmatch(line):
        return NoteWish("bring back", match["name"].strip())
    for pattern, what in ((_REMOVE, "remove"), (_OPEN, "open")):
        if match := pattern.fullmatch(line):
            wish = NoteWish(what, _named(match, "a"), only_note="note" not in line.casefold())
            return None if wish.only_note else wish  # "open it" and "delete it" belong to other parts
    if (match := _WRITE.fullmatch(sentence)) and _writes(sentence, match):
        return NoteWish("write", text=match["text"].strip(), title=(match["title"] or "").strip())
    return None


def _writes(sentence: str, match: re.Match[str]) -> bool:
    """Whether the words are really a note, and not "write down the steps for me" or "note the difference"."""
    if re.search(r"[:\n\-\u2013,]", match["sign"]) or match["title"]:
        return True
    if re.match(r"(?:please )?write\b.*?\bnote (?:to|for)\b", sentence, re.IGNORECASE):  # a letter to somebody is conversation
        return False
    return re.match(r".*?\b(?:note (?:that|to myself|about|to)|down that)\b", sentence, re.IGNORECASE) is not None and not sentence.rstrip().endswith("?")


def _about_collections(line: str) -> NoteWish | None:
    if "collection" not in line.casefold():
        return None
    if match := _TAKE_OUT.fullmatch(line):
        return NoteWish("take out", _named(match, "n"), collection=_named(match, "c"))
    if match := _COLLECT.fullmatch(line):
        what = "collect file" if re.search(r"\b(?:this|the) (?:file|picture|image|photo|video|document) (?:to|into|in|under)\b", line, re.IGNORECASE) else "collect"
        return NoteWish(what, _named(match, "n"), collection=_named(match, "c"))
    if match := _RENAME_COLLECTION.fullmatch(line):
        return NoteWish("rename collection", title=match["new"].strip(), collection=_named(match, "c"))
    if match := _NEW_COLLECTION.fullmatch(line):
        return NoteWish("new collection", collection=(match["name"] or match["name2"] or "").strip())
    if re.search(r"\b(?:my|all|the) collections\b|\bcollections (?:do|are)\b", line, re.IGNORECASE):
        return None  # the list
    if match := _FORGET.fullmatch(line):
        return NoteWish("forget collection", collection=_named(match, "c"))
    if match := _SHOW_COLLECTION.fullmatch(line):
        return NoteWish("show collection", collection=_named(match, "c") or _named(match, "d"))
    return None


def _named(match: re.Match[str], group: str) -> str:
    found = match.groupdict()
    return (found.get(group) or found.get(f"{group}x") or "").strip(" '\"")
