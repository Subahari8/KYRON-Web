"""Understand what the user says about recording (Web CR-11, CR-18). Fixed rules, no model."""

from __future__ import annotations

import re
from dataclasses import dataclass

from eren.conversation.control import _TO_EREN

_BEFORE = r"(?:(?:please|now|ok|okay|and)[ ,]+)*(?:(?:can|could|will|would) you |i (?:want|would like|'d like) to |let'?s )?(?:please )?"
_END = r"(?: (?:now|please|right now|for me|with obs|in obs|with obs studio))*[ ?.!]*"
_IT = r"(?:the |my |this |a |obs )?(?:screen )?recording"
_START = re.compile(rf"(?:{_BEFORE}(?:start|begin) (?:{_IT}|to record)(?: (?:my |the )?(?:screen|game|gameplay))?|{_BEFORE}record (?:(?:my |the )?(?:screen|game|gameplay)|this|now)|start recording){_END}", re.IGNORECASE)
_CANCEL = re.compile(rf"{_BEFORE}(?:cancel|forget|don'?t start|do not start|never ?mind) {_IT}{_END}|(?:i am|i'm) not ready{_END}|no recording{_END}", re.IGNORECASE)
_FOR = re.compile(rf"{_BEFORE}(?:start (?:a |the )?recording|record) (?:for|in|into) (?:the |my )?(?:project )?(?P<name>.+?)[ .!]*", re.IGNORECASE)
_NO_PROJECT = re.compile(r"(?:an? |the |about |around )?(?:\d+|one|two|three|five|ten|few|half|couple)\b.*\b(?:seconds?|minutes?|hours?|days?)|(?:a )?(?:while|moment|bit)|later|tomorrow|ever", re.IGNORECASE)
_WITHOUT = re.compile(rf"{_BEFORE}(?:start (?:a |the )?recording|record) without (?:a |any )?(?:project|name){_END}", re.IGNORECASE)
_SAVE_AS = re.compile(rf"{_BEFORE}(?:save|name|call|rename) (?:the |my )?last recording (?:as|for|to|in|into)? ?(?:the )?(?:project )?(?P<name>.+?)[ .!]*", re.IGNORECASE)
_STOP = re.compile(rf"{_BEFORE}(?:stop|end|finish) (?:{_IT}|to record){_END}", re.IGNORECASE)
_PAUSE = re.compile(rf"{_BEFORE}pause {_IT}{_END}", re.IGNORECASE)
_GO_ON = re.compile(rf"{_BEFORE}(?:resume|continue|unpause|go on with|carry on with) {_IT}{_END}", re.IGNORECASE)
_MARK = re.compile(r"(?:please )?(?:mark (?:this|that|it|here|this (?:moment|place|part))|(?:set|save|add|make) a (?:mark|marker)(?: here)?|good moment)"
                   r"(?:(?: as| with the note| note)?[ :,]+(?P<note>.+?))?[ .!]*", re.IGNORECASE)
_PRIVATE = re.compile(r"(?:please )?(?:(?:it is |this is |it's )?private from (?:here|now)(?: on)?|(?:start|begin) (?:the )?private(?: part)?|private (?:start|begin|on))[ .!]*", re.IGNORECASE)
_PUBLIC = re.compile(r"(?:please )?(?:private (?:end|ends|off|over|is over|ends here|until here)|(?:end|stop) (?:the )?private(?: part)?|(?:not private any ?more|no longer private))[ .!]*", re.IGNORECASE)
_STATE = re.compile(rf"(?:are (?:you|we) recording|is (?:it|obs|kyron|my screen|the screen|{_IT}) (?:recording|running|on)|am i recording|how long (?:have (?:i|we) been recording|is {_IT}|has {_IT} been running)|"
                    rf"(?:what is )?(?:the )?(?:recording status|status of {_IT})){_END}", re.IGNORECASE)
_LIST = re.compile(rf"{_BEFORE}(?:show|list|open)(?: me)? (?:all |my |the |recent |last |newest )*recordings{_END}|(?:what|which recordings) (?:have i|did i) (?:recorded?|made?){_END}|(?:my |recent |last )+recordings{_END}", re.IGNORECASE)
_FOLDER = re.compile(rf"{_BEFORE}(?:show|open)(?: me)? (?:the |my )?(?:recording folder|recordings folder|folder (?:of|with) (?:the |my )?(?:last )?recordings?|last recording|newest recording)(?: in (?:the )?(?:file )?explorer)?{_END}", re.IGNORECASE)


@dataclass(frozen=True)
class RecordingWish:
    """``start``, ``cancel``, ``stop``, ``pause``, ``go on``, ``mark`` (with ``note``), ``for`` and ``save as`` (``note`` is the project), ``without`` a project, ``private``, ``public``, ``state``, ``list`` or ``folder``."""

    what: str
    note: str = ""


def understand(text: str) -> RecordingWish | None:
    """Return the wish that ``text`` is, or ``None``."""
    sentence = " ".join(_TO_EREN.sub("", text.replace("\u2019", "'").strip(), count=1).split())
    if not sentence or len(sentence) > 200:
        return None
    for pattern, what in ((_START, "start"), (_CANCEL, "cancel"), (_STOP, "stop"), (_PAUSE, "pause"), (_GO_ON, "go on"), (_PRIVATE, "private"), (_PUBLIC, "public"), (_STATE, "state"), (_FOLDER, "folder"), (_LIST, "list")):
        if pattern.fullmatch(sentence):
            return RecordingWish(what)
    if _WITHOUT.fullmatch(sentence):
        return RecordingWish("without")
    if match := _FOR.fullmatch(sentence) or _SAVE_AS.fullmatch(sentence):
        name = match["name"].strip(" \"'")
        if _NO_PROJECT.fullmatch(name):
            return None  # "record for five minutes" is something that EREN cannot do
        if match.re is _FOR and name.casefold() in ("me", "us", "it", "this", "project", "this project", "now"):
            return RecordingWish("start")
        return RecordingWish("save as" if match.re is _SAVE_AS else "for", name)
    if match := _MARK.fullmatch(sentence):
        return RecordingWish("mark", (match["note"] or "").strip(" \"'"))
    return None
