"""Understand that the user wants EREN to write or change a program (Web V3): fixed rules, no model.

A sentence that names a program which is there already, or "this game", is about that one: "make a new game button in snake game" is no new game
(the Owner's test of 2026-12-27).

"Make a calculator with a window", "write a program that ...", "change it: make the text bigger", "go back". A wish for other languages, for
an explanation or for a single function stays conversation.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from eren.conversation.control import _TO_EREN

_BEFORE = r"(?:(?:hey|hi|hello|ok|okay)[ ,]+)?(?:(?:please|now)[ ,]+)?(?:(?:can|could|will|would) you |i (?:want|need) you to |i(?:'d| would) like you to )?(?:please )?"
_KIND = (r"(?:programs?|programme|scripts?|apps?|applications?|tools?|software|games?|calculators?|timers?|countdowns?|stop ?watch|alarm|clocks?|quiz(?:zes)?|to-?do(?: list| app)?|"
         r"converters?|counters?|planners?|trackers?|generators?|organi[sz]ers?|renamers?|sorters?|flash ?card (?:program|app|trainer))")
_PART = (r"(?:buttons?|menus?|windows?|score\w*|points?|high ?scores?|levels?|sounds?|music|colou?rs?|background|texts?|labels?|fields?|speed|pause|restart|keys?|sizes?|fonts?|pictures?|images?|"
         r"icons?|titles?|bars?|lists?|messages?|options?|settings?|lives|life|food|snake|ball|questions?|answers?|border|lines?|scroll ?bar|clock|page|screen|animation|effects?|features?)")
_WRITE = r"(?:write|make|create|build|program|code|develop|design)"
_WORD = r"(?!(?:about|for|of|on|at|in|with|that|which|poem|story|letter|text|e?mail|song|review|report|post|video|picture|image|article|essay|joke|list|note)\b)[\w'-]+"
_NEW = re.compile(rf"{_BEFORE}{_WRITE} (?:me |us )?(?:(?:the |some )?code for )?(?:a |an |another |one |some )(?:{_WORD} ){{0,4}}?{_KIND}\b(?! {_PART}\b).*", re.IGNORECASE | re.DOTALL)
_AT_THE_END = re.compile(rf"(?P<before>[^?]{{10,}}?)[.:;,!-]+ ?(?:please )?{_WRITE} (?:me )?(?:a |an |the )(?:small |simple |python )*(?:program|script|app)\b(?: (?:for|that does|which does) (?:it|this|that))?\b.*", re.IGNORECASE | re.DOTALL)
_WANT = re.compile(rf"(?:please )?i (?:want|need|would like|'d like) (?:a |an )(?:{_WORD} ){{0,3}}?{_KIND}\b(?! {_PART}\b).{{8,}}", re.IGNORECASE | re.DOTALL)
_OTHER = re.compile(r"\b(?:html|css|javascript|typescript|java|c\+\+|c#|rust|php|sql|powershell|bash|batch|gdscript|godot|unity|unreal|blender|web ?(?:site|page|app)|android|iphone|ios)\b|"
                    r"\bc\+\+|\bc#|\b(?:functions?|class|method|regex|snippet)\b(?= (?:that|which|to|for|in)\b)|"
                    r"\b(?:ideas?|names?|list|review|description|script for (?:a|my|the) (?:video|film|short|reel|movie)|video script|plan) (?:for|of|about)\b", re.IGNORECASE)
_IT = r"(?:it|(?:the|this|my) (?:program|game|app|tool|script|window|file|code|project))"
_CHANGE = re.compile(rf"{_BEFORE}(?:(?:change|improve|fix|repair|correct|update) {_IT}(?: so that|:|,| and| to| by| -)? (?P<a>\S.{{2,}})|"
                     rf"(?:in|for) (?:the|my) (?:program|game|app|tool)[ ,:]+(?P<b>\S.{{4,}}))", re.IGNORECASE | re.DOTALL)
_FIX = re.compile(rf"{_BEFORE}(?:fix|repair|correct) (?:{_IT}|the (?:error|mistake|problem) in {_IT})(?: please)?[ .!]*", re.IGNORECASE)
_PERHAPS = re.compile(rf"(?:no[ ,]+|but )?(?:{_IT} (?:should|must|does(?: not|n't)|needs|crashes|stops|ends|never|always|still|cannot|can't)\b|(?:the|my) (?:program|game|app|tool|window) \w+|"
                      r"(?:the|a|when i|if i|there (?:is|are)|i (?:cannot|can't|do not see|don't see|want)|nothing) .*\b(?:button|window|text|colou?r|ball|snake|food|score|points?|question|answer|number|list|"
                      r"key|keys|speed|size|font|field|screen|picture|sound|line|bar|timer|clock|result|player|level|happens|work|works)\b|"
                      r"(?:make|add|remove|show|let|use|put) (?:the |a |an |it |more |less |another )\S+)", re.IGNORECASE | re.DOTALL)
_DO = (r"(?:add|make|create|build|put|insert|include|give|change|update|improve|modify|edit|extend|remove|delete|replace|fix|repair|correct|let|show|use|set|turn|write|design|move|rename|open|"
       r"i (?:want|need)|i(?:'d| would) like|there (?:should|must) be|in|to|for|the|my|this)")
_DOES = re.compile(rf"{_BEFORE}{_DO}\b", re.IGNORECASE)
_THIS_ONE = re.compile(r"\b(?:this|the|my|that|present|current|existing|opened?) (?:(?:existing|present|current|opened?|python|same) )?(?:program|game|app|application|tool|script)\b(?! that| which)|"
                       r"\b(?:this|the open|the opened|the current) (?:file|tab|page)\b|\b(?:in|to|into|of|for) (?:this|the|my|that|present|current|open) (?:code|file|project|window)\b|\bmain\.py\b",
                       re.IGNORECASE)
_SOME_PART = re.compile(rf"{_BEFORE}(?:add|make|create|build|put|insert|include|remove|delete|replace|change|i (?:want|need)) (?:[^?]*? )?{_PART}\b", re.IGNORECASE | re.DOTALL)
_ONLY_IT = r"(?:open|show|use|start|run|play|close|stop|remove|delete|move|rename|make|create|write|build)(?: me)? (?:(?:the|my|this) )?"
_ABOUT_IT = re.compile(r"\b(?:videos?|poems?|story|stories|songs?|reviews?|posts?|thumbnails?|reels?|shorts?|captions?|descriptions?|e?mails?|notes?|essay|article)\b.*\b(?:about|of|for|from|on|with)\b", re.IGNORECASE | re.DOTALL)
_ONLY_OPENS = re.compile(rf"{_BEFORE}(?:open|go to|switch to|continue|work on) (?!.*\b(?:and|then) (?:please )?(?:add|make|create|build|put|insert|include|change|update|improve|modify|fix|repair|correct|remove|delete|replace|let|set|turn|give|use|rename) )",
                         re.IGNORECASE | re.DOTALL)  # opening changes nothing: "open project and record snake game" (the Owner's test of 2026-12-27)
_ASKS = re.compile(r"\?\s*$|^(?:what|why|how|when|where|who|which|explain|describe|tell me)\b", re.IGNORECASE)
_BACK = re.compile(rf"{_BEFORE}(?:go back(?: (?:to|one) (?:the )?(?:last |old |earlier |previous )?(?:version|step))?|(?:undo|take back) (?:the |my |this |that |last )*(?:change|version)|"
                   r"(?:bring back|restore|use) (?:the |my )?(?:old|last|earlier|previous) (?:version|program|one)|the old (?:one|version) was better)(?: please)?[ .!]*", re.IGNORECASE)
_AWAY = r"(?:delete|erase|remove|get rid of|throw away)"
_FILE_WORD = r"(?:file|tab|page|script)"
_DELETE_THIS = re.compile(rf"{_BEFORE}{_AWAY} (?:it|(?:this|the|that|my) (?:(?:open|opened|current|present|whole) )?(?P<what>file|tab|program|game|app|tool|script|project|folder))(?: please)?[ .!]*", re.IGNORECASE)
_DELETE = re.compile(rf"{_BEFORE}{_AWAY} (?:(?:the|this|my|these) )?(?:(?:program|game|app|tool|project|files?|script)s? )?(?:called |named )?(?P<names>[^?!\"\n]{{1,300}}?)"
                     r"(?: (?:from|in|out of) (?:this|the|my) (?:project|program|game|app|folder|develop))?(?: please)?[ .!]*", re.IGNORECASE)
_OPEN = re.compile(rf"{_BEFORE}(?:open|show|go to|switch to) (?:me )?(?:the |my )?(?:(?:program|game|app|tool|file|project|tab) )?(?:called |named )?(?P<name>[^?!\"\n]{{1,80}}?)"
                   r"(?: (?:program|project|file|folder|tab))?(?P<there> in (?:develop|the editor|a tab))?(?: please)?[ .!]*", re.IGNORECASE)
_RESTORE = re.compile(rf"{_BEFORE}(?:bring back|restore|undelete|recover|get back) (?:the |my )?(?:(?:program|game|app|tool) )?(?P<name>[^?!\"\n]{{1,60}}?)(?: (?:back|again))?(?: please)?[ .!]*", re.IGNORECASE)
_WHICH = re.compile(rf"{_BEFORE}(?:(?:what|which) (?:files?|tabs?|programs?) (?:is|are|do i have|have i) (?:now )?(?:open(?:ed)?|in front)(?: (?:now|in develop|in the editor|here))*|what(?: is|'s) open in (?:develop|the editor)|"
                    r"(?:show|list|tell)(?: me)? (?:all )?(?:the )?files (?:of|in|that belong to) (?:this|the|my) (?:project|program|game|app|folder)|"
                    r"(?:what|which) files (?:are in|belong to|does|has) (?:this|the|my) (?:project|program|game|app|folder)(?: have)?|(?:what|which) (?:project|file) (?:is this|am i (?:in|looking at)))[ ?.!]*", re.IGNORECASE)
_LIST = re.compile(rf"{_BEFORE}(?:show|list|open)(?: me)? (?:my|your|the|all)(?: my| your)? (?:own )?programs|{_BEFORE}(?:what|which) programs (?:have you|did you) (?:written|write|made|make)[ ?.!]*", re.IGNORECASE)
_START = re.compile(rf"{_BEFORE}(?:run|start|play|use) (?:the |my |your )?(?:program|game|app|tool) (?:called |named )?[\"']?(?P<name>[A-Za-z0-9][\w -]{{0,50}}?)[\"']?[ .!]*", re.IGNORECASE)
_MORE = re.compile(r"(?:yes|yeah|ok|okay|sure|no|nope|not quite)[ ,.;:-]+(?:but |and |with |please |also |instead )*(?P<more>\S.{5,})", re.IGNORECASE | re.DOTALL)
_POLITE = re.compile(r"(?:please|thanks|thank you|eren|do it|go ahead|write it|make it|start|now|for me|build it|[ ,.!])+", re.IGNORECASE)
MOST_WISH = 1500


@dataclass(frozen=True)
class ProgramWish:
    """An understood request: ``new`` (``text`` is the wish), ``change`` (``text`` is what), ``fix``, ``back``, ``list``, ``start`` (``text`` is the name), ``which`` (files are open),
    ``delete this`` (``text`` is the kind that was said), ``delete`` or ``restore`` (``text`` is what was named; only what is known counts)."""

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
    if _WHICH.fullmatch(sentence):
        return ProgramWish("which")
    if match := _DELETE_THIS.fullmatch(sentence):
        return ProgramWish("delete this", (match["what"] or "").lower())
    if match := _DELETE.fullmatch(sentence):
        return ProgramWish("delete", match["names"].strip())
    if match := _RESTORE.fullmatch(sentence):
        return ProgramWish("restore", match["name"].strip())
    if match := _CHANGE.fullmatch(sentence):
        return ProgramWish("change", (match["a"] or match["b"]).strip())
    if match := _START.fullmatch(sentence):
        return ProgramWish("start", match["name"].strip())
    if (_NEW.fullmatch(sentence) or _WANT.fullmatch(sentence) or _AT_THE_END.fullmatch(sentence)) and not _OTHER.search(sentence):
        return ProgramWish("new", sentence)
    return None


def about_existing(text: str, names: Iterable[str]) -> tuple[str, str] | None:
    """Return which of the programs ``names`` the user wants to be changed, and what they said; the name is empty for "this game". ``None``: neither.

    "Make a snake game" is a new one, also if there is a program with this name: "a", "an", "another" and "new" before the name say so.
    """
    sentence = _TO_EREN.sub("", text.strip(), count=1).strip()
    if not sentence or len(sentence) > MOST_WISH or "```" in sentence or _ASKS.search(sentence) or _ABOUT_IT.search(sentence) or _ONLY_OPENS.match(sentence) or _DOES.match(sentence) is None or _START.fullmatch(sentence):
        return None
    for name in sorted(names, key=len, reverse=True):
        found = re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", sentence, re.IGNORECASE)
        if found and not re.search(r"\b(?:a|an|another|new|one)\s+(?:[\w'-]+\s+){0,2}$", sentence[:found.start()], re.IGNORECASE) and (
                not re.fullmatch(rf"{_BEFORE}{_ONLY_IT}{re.escape(name)}(?: please)?[ .!]*", sentence, re.IGNORECASE)):
            return name, sentence
    return ("", sentence) if _THIS_ONE.search(sentence) and not re.fullmatch(rf"{_BEFORE}{_ONLY_IT}(?:program|game|app|application|tool|script)(?: please)?[ .!]*", sentence, re.IGNORECASE) and _NEW.fullmatch(sentence) is None else None


def perhaps_a_change(text: str) -> bool:
    """Whether ``text``, which nobody understood, could tell what is wrong with the program that EREN has just written. It must be asked."""
    sentence = _TO_EREN.sub("", " ".join(text.split()), count=1)
    return len(sentence) <= 400 and "?" not in sentence and (_PERHAPS.match(sentence) is not None or _SOME_PART.match(sentence) is not None)


def opens(text: str) -> tuple[str, bool] | None:
    """Return what the user wants to see in Develop, and whether they have named Develop. Only a program or file that is there counts."""
    match = _OPEN.fullmatch(_TO_EREN.sub("", text.strip(), count=1).strip())
    return (match["name"].strip(), match["there"] is not None) if match else None


def named_things(names: str) -> tuple[str, ...]:
    """Return the single names in "a.py, b.py and c.py"."""
    return tuple(one for one in (part.strip(" '\"") for part in re.split(r",| and (?:the )?|\n", names)) if one)


def more_about_it(text: str) -> str:
    """Return what "yes, but with four colours" or "no, make it blue" adds to a plan, or an empty text."""
    match = _MORE.fullmatch(_TO_EREN.sub("", text.strip(), count=1).strip())
    return match["more"].strip() if match and not _POLITE.fullmatch(match["more"].strip()) else ""
