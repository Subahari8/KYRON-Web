"""Understand questions about this computer itself, its power plan and Windows' own tools (Web SY-6 to SY-11). Fixed rules, no model."""

from __future__ import annotations

import re
from dataclasses import dataclass

from eren.conversation.control import _TO_EREN

_BEFORE = r"(?:(?:please|now|ok|okay|and)[ ,]+)*(?:(?:can|could|will|would) you |i (?:want|would like|'d like) to )?(?:please )?"
_END = r"(?: (?:now|please|right now|for me|again))*[ ?.!]*"
_PC = r"(?:(?:my |the |this )?(?:pc|computer|system|windows|machine))"
_WHOLE = re.compile(rf"(?:{_BEFORE}(?:show|tell)(?: me)? (?:my |the )?(?:system|pc|computer|hardware) (?:information|info|details|specs|specifications)|(?:system|pc|computer) (?:information|info|specs)|"
                    rf"what (?:kind of )?(?:pc|computer|hardware) (?:do i have|is this)|what is in {_PC}){_END}", re.IGNORECASE)
_PART = re.compile(rf"(?:which|what)(?: kind of)? (?P<part>graphics card|graphics|gpu|processor|cpu|mainboard|motherboard|board|windows(?: version)?|version of windows|screen|display|monitor|memory|ram)(?: (?:do i have|is (?:in )?(?:this|installed|{_PC})|am i using))*{_END}", re.IGNORECASE)
_RUNNING = re.compile(rf"(?:how long (?:has|is) {_PC} (?:been )?(?:on|running|up)|(?:when did (?:i|{_PC}) (?:last )?(?:start|restart)|when was the last restart)(?: {_PC})?|(?:uptime|{_PC} uptime)){_END}", re.IGNORECASE)
_DRIVERS = re.compile(rf"(?:{_BEFORE}(?:show|check|list|tell)(?: me)? (?:my |the )?drivers|(?:are )?(?:my |the )?drivers(?: (?:up to date|ok|okay|new|current|working))?|how old (?:are|is) (?:my |the )?(?:graphics )?drivers?|"
                      rf"(?:does|do) (?:any|all) devices? (?:have (?:a )?problems?|work)|(?:is|are) (?:any|all) devices? (?:broken|working)){_END}", re.IGNORECASE)
_UPDATES = re.compile(rf"(?:{_BEFORE}(?:show|check|tell)(?: me)? (?:about )?(?:my |the |for )?(?:windows )?updates|(?:is|was) there (?:an? )?(?:windows )?update|when was (?:the |my )?last (?:windows )?update|(?:windows )?updates|"
                      rf"(?:does|must) {_PC} (?:need (?:a |an )?(?:restart|update)|(?:be )?restart(?:ed)?)|is {_PC} up to date){_END}", re.IGNORECASE)
_SECURITY = re.compile(rf"(?:is {_PC} (?:safe|secure|protected)|(?:is )?(?:my |the )?(?:firewall|virus protection|antivirus|defender)(?: (?:on|off|working|active|running))?|{_BEFORE}(?:show|check|tell)(?: me)? (?:my |the )?security(?: status)?|am i protected(?: from viruses)?){_END}", re.IGNORECASE)
_BACKUP = re.compile(rf"(?:when was (?:the |my |your )?last backup(?: of kyron)?(?: made)?|{_BEFORE}(?:show|check)(?: me)? (?:the |my )?(?:last )?backups?|(?:is|are) (?:kyron|you) backed up|(?:the )?last backup){_END}", re.IGNORECASE)
_POWER = re.compile(rf"(?:{_BEFORE}(?:show|tell|list)(?: me)? (?:my |the |all )*power (?:plans?|settings|status)|(?:which|what) power plans? (?:is|are) (?:on|active|there|used)|what is (?:my |the )?power plan|power plans?|"
                    rf"when does (?:my |the )?(?:screen|pc|computer) (?:go off|turn off|sleep|go to sleep)|does {_PC} (?:go to )?sleep){_END}", re.IGNORECASE)
_USE = re.compile(rf"{_BEFORE}(?:(?:use|activate|turn on|enable|choose|set) (?:the )?(?:power plan (?:to )?(?P<a>[\w ]{{3,40}}?)|(?P<b>[\w ]{{3,40}}?) power ?plan)|(?:switch|change|go)(?: (?:the |my )?power plan)? (?:back )?to (?:the )?(?:power plan )?(?P<c>[\w ]{{3,40}}?)(?P<said> power ?plan)?|"
                  rf"(?:switch|change|set) (?:the |my )?power plan to (?:the )?(?P<d>[\w ]{{3,40}}?)){_END}", re.IGNORECASE)
_TOOL = re.compile(rf"{_BEFORE}(?:open|start|show)(?: me)? (?:the )?(?:(?P<settings>(?:windows |pc |computer |system )settings)|(?P<name>control panel|(?:windows )?terminal|power ?shell|task ?manager|device manager|system restore|(?:the )?power settings|(?:windows )?update settings)){_END}", re.IGNORECASE)
_NAMES = {"graphics card": "graphics", "gpu": "graphics", "graphics": "graphics", "cpu": "processor", "processor": "processor", "mainboard": "board", "motherboard": "board", "board": "board", "screen": "display",
          "display": "display", "monitor": "display", "memory": "memory", "ram": "memory"}


@dataclass(frozen=True)
class DetailWish:
    """``all``, ``part`` (``name`` of it), ``running``, ``drivers``, ``updates``, ``security``, ``backup``, ``power``, ``use`` (``name`` of a power plan) or ``tool`` (``name``). ``sure``: a power plan was really said."""

    what: str
    name: str = ""
    sure: bool = True


def understand(text: str) -> DetailWish | None:
    """Return the wish that ``text`` is, or ``None``."""
    sentence = " ".join(_TO_EREN.sub("", text.replace("\u2019", "'").strip(), count=1).split())
    if not sentence or len(sentence) > 200:
        return None
    if match := _TOOL.fullmatch(sentence):
        name = (match["name"] or "settings").casefold().replace("the ", "").replace("windows ", "")
        return DetailWish("tool", {"taskmanager": "task manager", "power shell": "terminal", "powershell": "terminal", "power settings": "power", "update settings": "updates"}.get(name, name))
    if match := _PART.fullmatch(sentence):
        part = match["part"].casefold()
        return DetailWish("part", _NAMES.get(part, "windows"))
    for pattern, what in ((_WHOLE, "all"), (_RUNNING, "running"), (_DRIVERS, "drivers"), (_UPDATES, "updates"), (_SECURITY, "security"), (_BACKUP, "backup"), (_POWER, "power")):
        if pattern.fullmatch(sentence):
            return DetailWish(what)
    if match := _USE.fullmatch(sentence):
        name = next(one for one in (match["a"], match["b"], match["c"], match["d"]) if one).strip()
        return DetailWish("use", name, sure="power plan" in sentence.casefold() or "powerplan" in sentence.casefold())
    return None
