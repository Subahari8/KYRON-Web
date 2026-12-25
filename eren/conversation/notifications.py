"""Understand requests about notifications (Web M5-D): fixed rules, no model."""

from __future__ import annotations

from eren.conversation.windows import _whole

_NOTES = r"(?:notifications?|alerts|warnings)"
_RULES = {
    "normal": _whole(r"(?:(?:end|stop|leave|exit|disable) |(?:turn|switch) off )quiet mode|(?:turn|switch) quiet mode off|quiet mode off|"
                     r"(?:(?:turn|switch) on |back to |resume )?normal notifications|unmute notifications"),
    "quiet": _whole(r"(?:(?:start|enable|activate) |(?:turn|switch) on |go (?:in)?to )?quiet mode(?: on)?|(?:turn|switch) quiet mode on|"
                    r"mute notifications|do not disturb(?: me)?"),
    "show": _whole(rf"(?:show|list|read|see|open)(?: me)?(?: (?:all|the|my|new|unread))* {_NOTES}|(?:my |new |unread )?notifications|"
                   rf"what did i miss|did i miss (?:anything|something)|(?:any|are there(?: any)?) (?:new )?{_NOTES}"),
    "clear": _whole(rf"(?:clear|delete|remove)(?: (?:all|the|my|old))* {_NOTES}"),
}


def understand(text: str) -> str | None:
    """Return ``show``, ``quiet``, ``normal`` or ``clear``, or ``None`` if ``text`` is something else."""
    sentence = " ".join(text.split()).strip(" .!?")
    return next((what for what, pattern in _RULES.items() if pattern.fullmatch(sentence)), None)
