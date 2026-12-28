"""Understand requests about the three modes and about how busy the computer is (Web M5-F1): fixed rules, no model.

The **whole** sentence must be such a request. "What is a good gaming mode for my TV" stays conversation.
"""

from __future__ import annotations

from eren.conversation.windows import _whole

GAMING, CREATION, NORMAL = "gaming", "creation", "normal"
_NAMES = {GAMING: r"(?:gaming|game|gamer)", CREATION: r"(?:editing|edit|editor|creation|creative|creator)", NORMAL: r"normal"}
_ON = (r"(?:(?:start|enable|activate|begin|enter|use|open|launch) |(?:turn|switch) on |(?:go|switch|change|set)(?: me| it| yourself)? "
       r"(?:back )?(?:in)?to |back to )?(?:the )?{name} mode(?: on)?|(?:turn|switch) (?:the )?{name} mode on")
_OFF = (rf"(?:(?:end|stop|leave|exit|quit|disable|close) |(?:turn|switch) off )(?:the )?(?:{_NAMES[GAMING]}|{_NAMES[CREATION]}) mode|"
        rf"(?:(?:turn|switch) )?(?:the )?(?:{_NAMES[GAMING]}|{_NAMES[CREATION]}) mode off")
_THE = r"(?:(?:the|my|this) )?"
_NOW = r"(?: (?:right )?now)?"
_PC = rf"{_THE}(?:pc|computer|laptop|system|machine)"
_IS = r"(?: is|'?s)"
_USE = r"(?:usage|use|load|activity)"


def _use_of(name: str) -> str:
    """"memory usage", "how much memory is used": the word alone, or "what is memory", is conversation."""
    return (rf"(?:(?:what{_IS}|how high is|show(?: me)?) )?{_THE}{name} {_USE}{_NOW}|"
            rf"how (?:full|busy) is {_THE}{name}{_NOW}|"
            rf"how much (?:of )?{_THE}{name} (?:is (?:used|free|available|in use|left)|do i have(?: left)?){_NOW}")


_RULES = {
    **{mode: _whole(_ON.format(name=name)) for mode, name in _NAMES.items()},
    "end": _whole(_OFF),
    "which": _whole(rf"(?:what|which) mode (?:(?:am i|are you|are we|is (?:kyron|eren|{_PC})) in|is (?:on|active|this))(?: now)?|"
                    rf"(?:what|which){_IS} {_THE}(?:current )?mode|current mode"),
    "temperature": _whole(rf"(?:(?:what{_IS}|how high is|show(?: me)?) )?{_THE}(?:cpu|gpu|processor|graphics(?: card)?|pc|computer)(?:'s)? "
                          rf"temperatures?{_NOW}|how (?:hot|warm) is {_THE}(?:cpu|gpu|processor|graphics card|pc|computer){_NOW}"),
    "graphics": _whole(_use_of(r"(?:gpu|vram|video memory|graphics(?: card| memory)?)")),
    "memory": _whole(_use_of(r"(?:ram|memory)")),
    "processor": _whole(_use_of(r"(?:cpu|processor)")),
    "disk": _whole(rf"(?:(?:what{_IS}|how high is|show(?: me)?) )?{_THE}disks? (?:usage|activity|load){_NOW}|how busy (?:is|are) {_THE}disks?{_NOW}"),
    "values": _whole(rf"how{_IS} {_PC}(?: (?:doing|running|performing))?{_NOW}|how busy is {_PC}{_NOW}|"
                     rf"(?:(?:show|tell|give)(?: me)? )?{_THE}(?:system|pc|computer) (?:status|values|load|usage|performance){_NOW}"),
    "add game": _whole(r"(?:this|that|it) (?:is|was) a game|(?:add|remember|count) (?:this|that|it) (?:to my games|as a game)|add this game"),
    "games": _whole(r"(?:(?:show|list|see)(?: me)? )?(?:the |my )(?:list of )?games|(?:show|list)(?: me)? (?:the |my )?games|which games do you know"),
    "remove game": _whole(r"(?:remove|delete|take|forget) (?P<number>\d{1,3}) (?:from|off|out of) (?:the |my )?(?:list of )?games|"
                          r"(?:remove|forget) game (?P<other>\d{1,3})"),
    "game": _whole(rf"(?:is|are) (?:a |any |the |my )?games? (?:running|open|on){_NOW}|what game{_IS} (?:running|open){_NOW}|"
                   rf"am i (?:gaming|playing)(?: a game)?{_NOW}"),
}


def understand(text: str) -> str | None:
    """Return the wish, or ``None`` if ``text`` is something else.

    ``gaming``, ``creation``, ``normal`` and ``end`` change the mode; ``which`` asks for it; ``values``, ``processor``,
    ``memory``, ``graphics``, ``disk`` and ``temperature`` ask for measurements; ``game`` asks whether one is running;
    ``games``, ``add game`` and ``remove game`` are about the user's own list.
    """
    sentence = " ".join(text.split()).strip(" .!?")
    return next((what for what, pattern in _RULES.items() if pattern.fullmatch(sentence)), None)


def number_of(text: str) -> int:
    """Return the number in a request to remove a game, or 0."""
    match = _RULES["remove game"].fullmatch(" ".join(text.split()).strip(" .!?"))
    return int(match["number"] or match["other"]) if match else 0
