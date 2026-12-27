"""Understand what the user says about their flashcards (Web FC-1 to FC-4). Fixed rules, no model."""

from __future__ import annotations

import re
from dataclasses import dataclass

from eren.conversation.control import _TO_EREN

_BEFORE = r"(?:(?:please|now|ok|okay|and)[ ,]+)*(?:(?:can|could|will|would) you |i (?:want|would like|'d like) to |let'?s )?(?:please )?"
_END = r"(?: (?:now|please|for me|again|today))*[ .!?]*"
_CARDS = r"(?:(?:flash|learning|index) ?-?cards?)"
_NO_PROGRAM = r"(?! (?:program|app|application|trainer|tool|game|quiz))"
_NAME = r"[^?!\"\n]{1,60}?"
_NEW = re.compile(rf"{_BEFORE}(?:(?:make|create|add|write|new|save)(?: me)? (?:a |an |another )?(?:new )?|new ){_CARDS}{_NO_PROGRAM}(?: (?:about|for|on|in)(?: the topic)? (?P<topic>[^:\"\n?]{{1,60}}?))?(?:[ ]*[:\-,][ ]*(?P<rest>\S.*))?{_END}",
                  re.IGNORECASE | re.DOTALL)
_SPLIT = re.compile(r"\s*(?:[,;.]?\s*\b(?:answer|back|the answer is|solution)\b\s*(?:side\s*)?[:=\-]?\s+|\s*\|\s*|\s+=\s+|\s*=>\s*|\n+)", re.IGNORECASE)
_FRONT = re.compile(r"^(?:front|question|q)\s*[:=\-]\s*", re.IGNORECASE)
_QUIZ = re.compile(rf"{_BEFORE}(?:(?:quiz|test|ask|examine) me(?: (?:on |about |with |my )*(?:my |the )?(?:(?P<a>{_NAME})(?: {_CARDS})?|{_CARDS}))?|(?:repeat|practi[sc]e|review|learn|study|train)(?: with)? (?:my |the )?(?:(?P<b>{_NAME}) )?{_CARDS}|"
                   rf"(?:start|begin|go on with|continue)(?: with)? (?:the |my |a )?(?:quiz|{_CARDS})(?: (?:about|on) (?P<c>{_NAME}))?){_END}", re.IGNORECASE)
_LIST = re.compile(rf"(?:{_BEFORE}(?:show|list|open|see)(?: me)? (?:all )?(?:my |the )?{_CARDS}|(?:how many|which|what)(?: of my)? (?:{_CARDS}|cards) (?:are due|do i have|are there)|(?:are )?(?:any |my )?{_CARDS} due){_END}", re.IGNORECASE)
_FROM = re.compile(rf"{_BEFORE}(?:(?:make|create|write|build)(?: me)? (?:(?P<n>\d|a|an|some|a few|two|three|four|five|six|seven|eight) )?(?:new )?{_CARDS} (?:from|of|out of|with) |turn |make )"
                   rf"(?:(?P<this>(?:this|the|my|that|the open) note|it|this|that|your (?:last )?answer)|(?:the |my )?note (?:called )?\"?(?P<note>{_NAME})\"?|(?:the |my )(?P<notex>{_NAME}) note)(?P<into> (?:in)?to (?:some )?{_CARDS})?{_END}", re.IGNORECASE)
_REMOVE = re.compile(rf"{_BEFORE}(?:remove|delete|throw away) (?:the |my |this )?{_CARDS}(?: (?:about|called|with|on))?(?:[: ]+\"?(?P<name>[^\"\n]{{1,300}}?)\"?)?{_END}", re.IGNORECASE)
_BACK = re.compile(rf"{_BEFORE}(?:bring back|restore|undelete) (?:the |my )?{_CARDS}(?: (?:about|called|with|on))?(?:[: ]+\"?(?P<name>[^\"\n]{{1,300}}?)\"?)?{_END}", re.IGNORECASE)
_KNEW = re.compile(r"(?:yes[, ]*)?(?:i knew (?:it|that)|(?:i )?(?:was |got it )?right|knew it|correct|known|yes|yeah|yep|easy)[ .!]*", re.IGNORECASE)
_MISSED = re.compile(r"(?:no[, ]*)?(?:not yet|i did(?: not|n't) know(?: it| that)?|(?:i was |that was )?wrong|did(?: not|n't) know(?: it)?|no|nope|not really)[ .!]*", re.IGNORECASE)
_SHOW = re.compile(r"(?:(?:show|tell|give)(?: me)? (?:the )?(?:answer|back|solution)|(?:the )?answer|what is (?:it|the answer)|i (?:do not|don't) know(?: it)?|no idea|turn (?:it|the card)(?: over| around)?)[ .!?]*", re.IGNORECASE)
_SKIP = re.compile(r"(?:skip(?: it| this(?: one| card)?)?|next(?: card| one| question)?|later)[ .!]*", re.IGNORECASE)
_STOP = re.compile(r"(?:(?:stop|end|quit|finish|leave)(?: the)? (?:quiz|cards|asking(?: me)?)|enough(?: for (?:now|today))?|that(?:'s| is) enough)[ .!]*", re.IGNORECASE)
_NUMBERS = {"a": 1, "an": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8}
MOST = 3000


@dataclass(frozen=True)
class CardWish:
    """``new`` (``front``, ``back``, ``topic``, each may be missing), ``quiz`` (``topic``), ``list``, ``from`` (``note``: a name, or empty for what is open or was said; ``number``), ``remove`` and
    ``bring back`` (``front``)."""

    what: str
    front: str = ""
    back: str = ""
    topic: str = ""
    note: str = ""
    number: int = 0


def understand(text: str) -> CardWish | None:
    """Return the wish about flashcards that ``text`` is, or ``None``."""
    sentence = _TO_EREN.sub("", text.replace("\u2019", "'").strip(), count=1).strip()
    if not sentence or len(sentence) > MOST or "```" in sentence:
        return None
    line = " ".join(sentence.split())
    if re.search(_CARDS, line, re.IGNORECASE):
        if (match := _FROM.fullmatch(line)) and (match["into"] or re.search(rf"{_CARDS} (?:from|of|out of|with) ", line, re.IGNORECASE)):
            count = (match["n"] or "").casefold()
            return CardWish("from", note=(match["note"] or match["notex"] or "").strip(), number=int(count) if count.isdigit() else _NUMBERS.get(count, 0))
        if _LIST.fullmatch(line):
            return CardWish("list")
        for pattern, what in ((_REMOVE, "remove"), (_BACK, "bring back")):
            if match := pattern.fullmatch(line):
                return CardWish(what, front=(match["name"] or "").strip())
        if match := _NEW.fullmatch(sentence):
            front, back = divided(match["rest"] or "")
            return CardWish("new", front, back, (match["topic"] or "").strip())
    if re.fullmatch(r"how many cards (?:are due|do i have)(?: today)?[ ?.!]*", line, re.IGNORECASE):
        return CardWish("list")
    if (match := _QUIZ.fullmatch(line)) and not re.search(r"\bask me (?:something|anything|a|the|about|if|when|what|why|how)\b", line, re.IGNORECASE):
        topic = next((one.strip() for one in match.groups() if one), "")
        return CardWish("quiz", topic="" if re.fullmatch(rf"(?:my |the )?(?:{_CARDS}|cards|quiz|something|anything|due)", topic, re.IGNORECASE) else topic)
    return None


def divided(text: str) -> tuple[str, str]:
    """Return the front and the back in "What is H264? Answer: a video format"; the back may be empty."""
    text = _FRONT.sub("", text.strip())
    parts = _SPLIT.split(text, maxsplit=1)
    if len(parts) == 2 and parts[0].strip() and parts[1].strip():
        return parts[0].strip(), parts[1].strip()
    at = text.find("? ")
    return (text[:at + 1].strip(), text[at + 2:].strip()) if at > 0 and text[at + 2:].strip() else (text, "")


def reply(text: str) -> str:
    """Return what ``text`` means during a quiz: ``knew``, ``missed``, ``show``, ``skip``, ``stop``, or an empty text."""
    sentence = " ".join(_TO_EREN.sub("", text.replace("\u2019", "'").strip(), count=1).split())
    return next((what for what, pattern in (("stop", _STOP), ("show", _SHOW), ("skip", _SKIP), ("missed", _MISSED), ("knew", _KNEW)) if pattern.fullmatch(sentence)), "")
