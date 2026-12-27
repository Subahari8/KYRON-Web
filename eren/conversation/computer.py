"""Understand questions about storage, startup apps and the network (Web SY-1 to SY-4). Fixed rules, no model."""

from __future__ import annotations

import re
from dataclasses import dataclass

from eren.conversation.control import _TO_EREN

_BEFORE = r"(?:(?:please|now|ok|okay|and)[ ,]+)*(?:(?:can|could|will|would) you |i (?:want|would like|'d like) to )?(?:please )?"
_END = r"(?: (?:now|please|right now|for me|at the moment))*[ ?.!]*"
_DRIVE = r"(?:(?:my |the )?(?:(?:hard )?(?:drives?|disks?)|ssd|pc|computer|storage)(?: (?P<l{n}>[a-z])(?: drive)?)?|(?:drive |disk )?(?P<m{n}>[a-z]):?(?: (?:drive|disk))?)"
_START = r"(?:(?:at|from|on|in|with|when) (?:the )?(?:windows )?(?:startup|start-up|start up|autostart|boot|windows(?: startup| start(?:s)?)?|(?:my |the )?(?:pc|computer|windows) starts))"
_STORAGE = re.compile(rf"(?:{_BEFORE}(?:show|check|tell)(?: me)? (?:my |the )?(?:storage|disk space|drive space|free space)|(?:my )?(?:storage|free space|disk space)|"
                      rf"how (?:much|many) (?:free )?(?:disk |storage )?(?:space|room|storage|gb|gigabytes) (?:is|are|do i have)(?: still)?(?: (?:free|left|available|there))*(?: (?:on|in) {_DRIVE.format(n=1)})?|"
                      rf"how full (?:is|are) {_DRIVE.format(n=2)}|(?:is|are) {_DRIVE.format(n=3)} (?:nearly |almost |already )?full){_END}", re.IGNORECASE)
_LARGE = re.compile(rf"(?:what (?:takes|is taking|uses|needs) (?:up )?(?:so much |the most |all the |my )?(?:space|room|storage)(?: on (?:my |the )?(?:pc|computer|drives?))?|{_BEFORE}measure (?:my |the )?(?:storage|folders|space)){_END}", re.IGNORECASE)
_CLEAN = re.compile(rf"{_BEFORE}(?:(?:clean|free)(?: up)? (?:some )?(?:my |the )?(?:space|storage|drives?|disks?|pc|computer|temporary files|junk)(?: up)?|open (?:the )?(?:windows )?storage settings|delete (?:the |my )?(?:temporary|junk) files){_END}",
                    re.IGNORECASE)
_LIST = re.compile(rf"(?:{_BEFORE}(?:show|list|check|tell)(?: me)? (?:my |the |all )*(?:startup|start-up|start up|autostart) ?(?:apps|programs|applications|list)?|(?:what|which (?:apps|programs)) (?:starts?|runs?|opens?) "
                   rf"(?:with|when) (?:windows(?: starts)?|(?:my |the )?(?:pc|computer)(?: starts)?)|(?:my )?startup (?:apps|programs)){_END}", re.IGNORECASE)
_PAGE = re.compile(rf"{_BEFORE}open (?:the |my )?(?:windows )?(?P<page>startup|network|internet)(?: apps?)? (?:settings|page){_END}", re.IGNORECASE)
_NAME = r"(?P<name{n}>[^?!\"\n]{{1,60}}?)"
_OFF = re.compile(rf"{_BEFORE}(?:(?:turn|switch) off {_NAME.format(n=1)} {_START}|(?:turn|switch) {_NAME.format(n=2)} off {_START}|"
                  rf"(?:stop|keep|prevent) {_NAME.format(n=4)} from (?:starting|opening|running)(?: (?:up|automatically|by itself))* ?(?:{_START}|with (?:windows|(?:my |the )?(?:pc|computer)))?|"
                  rf"(?:disable|remove|stop) {_NAME.format(n=3)} {_START}|"
                  rf"(?:do not|don't) (?:start|open|run) {_NAME.format(n=5)} {_START}){_END}", re.IGNORECASE)
_ON = re.compile(rf"{_BEFORE}(?:(?:turn|switch) on {_NAME.format(n=1)} {_START}|(?:turn|switch) {_NAME.format(n=2)} (?:back )?on(?: again)? {_START}|(?:enable|start) {_NAME.format(n=3)} (?:again )?{_START}|"
                 rf"let {_NAME.format(n=4)} (?:start|open|run)(?: again)? {_START}){_END}", re.IGNORECASE)
_NETWORK = re.compile(rf"(?:(?:am i|are we|is (?:my |the |this )?(?:pc|computer)) (?:online|offline|connected(?: to the (?:internet|network))?)|(?:is|does) (?:my |the )?(?:internet|network|connection|wi-?fi)(?: connection)? "
                      rf"(?:working|work|ok|okay|on|up|down|there|connected)|(?:do i|do we) have (?:an? |the )?(?:internet|network)(?: connection)?|{_BEFORE}(?:show|check|tell)(?: me)? (?:my |the )?(?:network|internet|connection|wi-?fi)(?: (?:status|state|connection|speed))?|"
                      rf"(?:network|internet) (?:status|connection|speed)|how fast is (?:my |the )?(?:internet|network|connection|wi-?fi|line)|what is (?:my |the )?(?:network|internet)(?: connection)? doing){_END}", re.IGNORECASE)


@dataclass(frozen=True)
class ComputerWish:
    """``storage`` (``name``: the letter of a drive), ``large`` (what takes the room), ``clean``, ``startup``, ``off`` and ``on`` (``name`` of a startup app), ``network``, ``page`` (``name``: ``startup`` or ``network``)."""

    what: str
    name: str = ""


def understand(text: str) -> ComputerWish | None:
    """Return the wish that ``text`` is, or ``None``."""
    sentence = " ".join(_TO_EREN.sub("", text.replace("\u2019", "'").strip(), count=1).split())
    if not sentence or len(sentence) > 200:
        return None
    if match := _STORAGE.fullmatch(sentence):
        return ComputerWish("storage", next((one.upper() for one in match.groups() if one), ""))
    for pattern, what in ((_LARGE, "large"), (_CLEAN, "clean"), (_LIST, "startup"), (_NETWORK, "network")):
        if pattern.fullmatch(sentence):
            return ComputerWish(what)
    if match := _PAGE.fullmatch(sentence):
        return ComputerWish("page", "startup" if match["page"].casefold() == "startup" else "network")
    for pattern, what in ((_ON, "on"), (_OFF, "off")):
        if match := pattern.fullmatch(sentence):
            name = next(one for one in match.groups() if one).strip(" '")
            return ComputerWish(what, name)
    return None
