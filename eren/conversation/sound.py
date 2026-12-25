"""Understand a request about the system volume (Web M5-B4): fixed rules for the whole sentence, no model.

"What is the volume of a sphere" and "set the volume of the cube to 3" stay conversation. A sentence that surely means
the system volume but names no possible number is a request too: EREN then says what is possible and changes nothing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from eren.conversation.apps import _OTHERS, named
from eren.conversation.windows import _whole

STEP = 10  # percentage points for "louder" and "quieter" (Owner decision)

_THE = r"(?:(?:the|my) )?(?:(?:current|system|master|windows|computer|pc) )?"
_VOLUME = _THE + r"(?:volume|sound volume|volume level|sound level|sound|audio)"
_SYSTEM = r"(?:the |my |this )?(?:system|computer|pc|sound|system sound|audio|volume|speakers?|everything|it all)"
_NUMBER = r"(?P<number>\S+?)(?: ?%| percent| percentage points?| points?)?"

_READ = _whole(
    r"(?:what(?:'s| is)|tell me|show me|check|read) (?=(?:the|my|current) )" + _THE + r"(?:volume|sound)(?: level)?"
    r"(?: (?:now|at|set to|at the moment|right now))*|(?:current )?volume(?: level)?|"
    r"how loud is (?:it|the sound|the volume|my computer|my system|my pc)|what volume (?:is it|am i) (?:at|on)|"
    r"(?:is|are) " + _SYSTEM + r"(?: (?:sound|audio))? (?:muted|unmuted|on mute)|is it muted")
_UP = _whole(rf"(?:increase|raise|turn up|boost) {_VOLUME}(?: by {_NUMBER})?|volume up|louder|make it louder")
_UP_AFTER = _whole(rf"(?:turn )?{_VOLUME} up(?: by {_NUMBER})?")
_DOWN = _whole(rf"(?:decrease|lower|reduce|turn down) {_VOLUME}(?: by {_NUMBER})?|volume down|quieter|make it quieter")
_DOWN_AFTER = _whole(rf"(?:turn )?{_VOLUME} down(?: by {_NUMBER})?")
_SET = _whole(rf"(?:set|change|put|turn|increase|raise|decrease|lower|reduce|turn up|turn down) {_VOLUME} (?:to|at) {_NUMBER}")
_SET_SHORT = _whole(r"(?:set )?volume (?:to )?(?P<number>[+-]?[0-9][0-9.,]*)(?: ?%| percent)?")
_MUTE = _whole(rf"mute(?: {_SYSTEM})?|turn off (?:the |my )?(?:sound|audio|system sound)|"
               rf"turn (?:the |my )?(?:sound|audio|system sound) off")
_UNMUTE = _whole(rf"unmute(?: {_SYSTEM})?|turn on (?:the |my )?(?:sound|audio|system sound)|"
                 rf"turn (?:the |my )?(?:sound|audio|system sound) (?:back )?on")
_ONE = (  # only one program, tab or device: not possible
    _whole(r"(?:un)?mute (?P<one>.+?)"),
    _whole(r"(?:set|change|increase|decrease|raise|lower|reduce|turn up|turn down) (?:the )?(?:volume|sound) (?:of|for|in|on) "
           r"(?P<one>.+?)(?: (?:to|by) \S+(?: percent| %)?)?"),
    _whole(r"(?:set|change|increase|decrease|raise|lower|reduce|turn up|turn down) (?P<one>.+?)(?:'s)? volume"
           r"(?: (?:to|by) \S+(?: percent| %)?)?"),
)
_NO_SYSTEM = frozenset({
    "mic", "microphone", "headset", "headphones", "call", "discord", "spotify", "youtube", "tab", "this tab", "this app",
    "this application", "this program", "this window", "game", "video"})
_WHOLE_NUMBER = re.compile(r"\+?([0-9]{1,9})")


@dataclass(frozen=True)
class SoundWish:
    """An understood request.

    ``what``: ``read``, ``set`` (``percent`` is the volume), ``change`` (``percent`` is the difference), ``mute``,
    ``unmute``, ``bad volume`` or ``bad step`` (no possible number was named), or ``one`` (only one program or device).
    """

    what: str
    percent: int = 0


def understand(text: str) -> SoundWish | None:
    """Return the request about the system volume that ``text`` is, or ``None``."""
    sentence = " ".join(text.replace("\u2019", "'").replace("\u2212", "-").split()).strip(" !?")
    sentence = sentence.rstrip(".")
    if _MUTE.fullmatch(sentence):
        return SoundWish("mute")
    if _UNMUTE.fullmatch(sentence):
        return SoundWish("unmute")
    if _READ.fullmatch(sentence):
        return SoundWish("read")
    for pattern in (_SET, _SET_SHORT):
        if match := pattern.fullmatch(sentence):
            number = _number(match["number"], 0)
            return SoundWish("bad volume") if number is None else SoundWish("set", number)
    for patterns, sign in (((_UP, _UP_AFTER), 1), ((_DOWN, _DOWN_AFTER), -1)):
        for pattern in patterns:
            if match := pattern.fullmatch(sentence):
                if match["number"] is None:
                    return SoundWish("change", sign * STEP)
                number = _number(match["number"], 1)
                return SoundWish("bad step") if number is None else SoundWish("change", sign * number)
    for pattern in _ONE:
        if (match := pattern.fullmatch(sentence)) and _is_one(match["one"]):
            return SoundWish("one")
    return None


def _number(words: str, least: int) -> int | None:
    """Return the whole number from ``least`` to 100 that ``words`` is, or ``None``."""
    match = _WHOLE_NUMBER.fullmatch(words.removesuffix("%"))
    return int(match[1]) if match and least <= int(match[1]) <= 100 else None


def _is_one(words: str) -> bool:
    plain = re.sub(r"^(?:the|my)\s+", "", words.lower())
    return bool(named(words)) or plain in _OTHERS or plain in _NO_SYSTEM
