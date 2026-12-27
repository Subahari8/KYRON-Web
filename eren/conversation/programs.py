"""Understand that the user wants EREN to write or change a program (Web V3): fixed rules, no model.

"Make a calculator with a window", "write a program that ...", "change it: make the text bigger", "go back". A wish for other languages, for
an explanation or for a single function stays conversation.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from eren.conversation.control import _TO_EREN

_BEFORE = r"(?:(?:hey|hi|hello|ok|okay)[ ,]+)?(?:(?:please|now)[ ,]+)?(?:(?:can|could|will|would) you |i (?:want|need) you to |i(?:'d| would) like you to )?(?:please )?"
_KIND = (r"(?:programs?|programme|scripts?|apps?|applications?|tools?|software|games?|calculators?|timers?|countdowns?|stop ?watch|alarm|clocks?|quiz(?:zes)?|to-?do(?: list| app)?|"
         r"converters?|counters?|planners?|trackers?|generators?|organi[sz]ers?|renamers?|sorters?|flash ?card (?:program|app|trainer))")
_WRITE = r"(?:write|make|create|build|program|code|develop|design)"
_WORD = r"(?!(?:about|for|of|on|at|in|with|that|which|poem|story|letter|text|e?mail|song|review|report|post|video|picture|image|article|essay|joke|list|note)\b)[\w'-]+"
_NEW = re.compile(rf"{_BEFORE}{_WRITE} (?:me |us )?(?:(?:the |some )?code for )?(?:a |an |another |one |some )(?:{_WORD} ){{0,4}}?{_KIND}\b.*", re.IGNORECASE | re.DOTALL)
_AT_THE_END = re.compile(rf"(?P<before>[^?]{{10,}}?)[.:;,!-]+ ?(?:please )?{_WRITE} (?:me )?(?:a |an |the )(?:small |simple |python )*(?:program|script|app)\b(?: (?:for|that does|which does) (?:it|this|that))?\b.*", re.IGNORECASE | re.DOTALL)
_WANT = re.compile(rf"(?:please )?i (?:want|need|would like|'d like) (?:a |an )(?:{_WORD} ){{0,3}}?{_KIND}\b.{{8,}}", re.IGNORECASE | re.DOTALL)
_OTHER = re.compile(r"\b(?:html|css|javascript|typescript|java|c\+\+|c#|rust|php|sql|powershell|bash|batch|gdscript|godot|unity|unreal|blender|web ?(?:site|page|app)|android|iphone|ios)\b|"
                    r"\bc\+\+|\bc#|\b(?:functions?|class|method|regex|snippet)\b(?= (?:that|which|to|for|in)\b)|"
                    r"\b(?:ideas?|names?|list|review|description|script for (?:a|my|the) (?:video|film|short|reel|movie)|video script|plan) (?:for|of|about)\b", re.IGNORECASE)
_IT = r"(?:it|the (?:program|game|app|tool|script|window)|my (?:program|game|app|tool))"
_CHANGE = re.compile(rf"{_BEFORE}(?:(?:change|improve|fix|repair|correct|update) {_IT}(?: so that|:|,| and| to| by| -)? (?P<a>\S.{{2,}})|"
                     rf"(?:in|for) (?:the|my) (?:program|game|app|tool)[ ,:]+(?P<b>\S.{{4,}}))", re.IGNORECASE | re.DOTALL)
_FIX = re.compile(rf"{_BEFORE}(?:fix|repair|correct) (?:{_IT}|the (?:error|mistake|problem) in {_IT})(?: please)?[ .!]*", re.IGNORECASE)
_PERHAPS = re.compile(rf"(?:no[ ,]+|but )?(?:{_IT} (?:should|must|does(?: not|n't)|needs|crashes|stops|ends|never|always|still|cannot|can't)\b|(?:the|my) (?:program|game|app|tool|window) \w+|"
                      r"(?:the|a|when i|if i|there (?:is|are)|i (?:cannot|can't|do not see|don't see|want)|nothing) .*\b(?:button|window|text|colou?r|ball|snake|food|score|points?|question|answer|number|list|"
                      r"key|keys|speed|size|font|field|screen|picture|sound|line|bar|timer|clock|result|player|level|happens|work|works)\b|"
                      r"(?:make|add|remove|show|let|use|put) (?:the |a |an |it |more |less |another )\S+)", re.IGNORECASE | re.DOTALL)
_BACK = re.compile(rf"{_BEFORE}(?:go back(?: (?:to|one) (?:the )?(?:last |old |earlier |previous )?(?:version|step))?|(?:undo|take back) (?:the |my |this |that |last )*(?:change|version)|"
                   r"(?:bring back|restore|use) (?:the |my )?(?:old|last|earlier|previous) (?:version|program|one)|the old (?:one|version) was better)(?: please)?[ .!]*", re.IGNORECASE)
_LIST = re.compile(rf"{_BEFORE}(?:show|list|open)(?: me)? (?:my|your|the|all)(?: my| your)? (?:own )?programs|{_BEFORE}(?:what|which) programs (?:have you|did you) (?:written|write|made|make)[ ?.!]*", re.IGNORECASE)
_START = re.compile(rf"{_BEFORE}(?:run|start|open|show|play|use) (?:the |my |your )?(?:program|game|app|tool) (?:called |named )?[\"']?(?P<name>[A-Za-z0-9][\w -]{{0,50}}?)[\"']?[ .!]*", re.IGNORECASE)
_MORE = re.compile(r"(?:yes|yeah|ok|okay|sure|no|nope|not quite)[ ,.;:-]+(?:but |and |with |please |also |instead )*(?P<more>\S.{5,})", re.IGNORECASE | re.DOTALL)
_POLITE = re.compile(r"(?:please|thanks|thank you|eren|do it|go ahead|write it|make it|start|now|for me|build it|[ ,.!])+", re.IGNORECASE)
MOST_WISH = 1500


@dataclass(frozen=True)
class ProgramWish:
    """An understood request: ``new`` (``text`` is the wish), ``change`` (``text`` is what), ``fix``, ``back``, ``list`` or ``start`` (``text`` is the name)."""

    what: str
    text: str = ""


def understand(text: str) -> ProgramWish | None:
    """Return the request that ``text`` is, or ``None``."""
    sentence = _TO_EREN.sub("", text.strip(), count=1).strip()
    if not sentence or len(sentence) > MOST_WISH or "```" in sentence:
        return None
    for pattern, what in ((_BACK, "back"), (_LIST, "list"), (_FIX, "fix")):
        if pattern.fullmatch(sentence):
            return ProgramWish(what)
    if match := _CHANGE.fullmatch(sentence):
        return ProgramWish("change", (match["a"] or match["b"]).strip())
    if match := _START.fullmatch(sentence):
        return ProgramWish("start", match["name"].strip())
    if (_NEW.fullmatch(sentence) or _WANT.fullmatch(sentence) or _AT_THE_END.fullmatch(sentence)) and not _OTHER.search(sentence):
        return ProgramWish("new", sentence)
    return None


def perhaps_a_change(text: str) -> bool:
    """Whether ``text``, which nobody understood, could tell what is wrong with the program that EREN has just written. It must be asked."""
    sentence = _TO_EREN.sub("", " ".join(text.split()), count=1)
    return len(sentence) <= 400 and "?" not in sentence and _PERHAPS.match(sentence) is not None


def more_about_it(text: str) -> str:
    """Return what "yes, but with four colours" or "no, make it blue" adds to a plan, or an empty text."""
    match = _MORE.fullmatch(_TO_EREN.sub("", text.strip(), count=1).strip())
    return match["more"].strip() if match and not _POLITE.fullmatch(match["more"].strip()) else ""
