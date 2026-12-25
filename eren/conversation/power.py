"""Understand a request to shut the computer down or to put it to sleep (Web M5-B5): fixed rules, no model.

The **whole** sentence must be such a request, and it only leads to a question. "Good night", "shut up" or "how do I shut
down Windows" stay conversation. Restart, a later time and the like are understood only to say that they do not exist.
"""

from __future__ import annotations

from eren.conversation.windows import _whole

_PC = r"(?:(?:the|my|this|our) )?(?:pc|computer|laptop|system|machine|windows)"
_OFF = (rf"(?:shut ?down|power (?:off|down)|(?:turn|switch) off) {_PC}|(?:shut|power|turn|switch) {_PC} (?:off|down)|"
        r"shut ?down|power (?:off|down)")
_ASLEEP = (rf"(?:put|send) {_PC} (?:to sleep|in(?:to)? sleep mode)|(?:go|switch|change) (?:in)?to sleep mode|sleep mode|"
           rf"make {_PC} sleep|(?:sleep|suspend) {_PC}")
_LATER = r" (?:in|at|after|when|once|tonight|tomorrow|later)\b.*"
_SHUT_DOWN, _SLEEP = _whole(_OFF), _whole(_ASLEEP)
_OTHER = _whole(rf"(?:restart|reboot|hibernate|lock|log ?(?:off|out)|sign out(?: of)?)(?: {_PC})|restart|reboot|hibernate|"
                rf"log ?(?:off|out)|sign out|(?:{_OFF}|{_ASLEEP}){_LATER}")
_KYRON = _whole(r"(?:shut ?down|stop|quit|exit|end|restart|(?:turn|switch) off) kyron(?: web)?|(?:shut|turn|switch) kyron (?:down|off)")
_CANCEL = _whole(rf"(?:cancel|stop|abort)(?: the| my)? (?:shut ?down|sleep|countdown)")


def understand(text: str) -> str | None:
    """Return ``shut down``, ``sleep``, ``other``, ``kyron``, ``cancel``, or ``None`` if it is no such request."""
    sentence = " ".join(text.split()).strip(" .!?")
    for what, pattern in (("shut down", _SHUT_DOWN), ("sleep", _SLEEP), ("kyron", _KYRON), ("cancel", _CANCEL),
                          ("other", _OTHER)):
        if pattern.fullmatch(sentence):
            return what
    return None
