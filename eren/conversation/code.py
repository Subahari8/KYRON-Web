"""Understand requests about the user's code project (Web V2): fixed rules, no model.

The **whole** message must be such a request. "Open main.py" alone means the file search of the workspaces; only with a line, or "in
the editor", it is about the code project.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_BEFORE = (r"\s*(?:(?:hey|hi|hello|ok|okay)[ ,]+)?(?:eren[ ,:]+)?(?:(?:please|now)[ ,]+)?"
           r"(?:(?:can|could|will|would) you |i (?:want|need) you to |i(?:'d| would) like you to )?(?:please )?")
_AFTER = r"(?:[ ,]+(?:please|now|again|for me|eren))*[ .!?]*"
_MY = r"(?:my |the |this |our )?"
_NAME = r"[\"']?(?P<{0}>[^\"'\n<>|?*:]{{1,120}}?\.[A-Za-z0-9]{{1,8}})[\"']?"


def _whole(pattern: str) -> re.Pattern[str]:
    return re.compile(f"{_BEFORE}(?:{pattern}){_AFTER}", re.IGNORECASE)


_STOP = _whole(rf"(?:stop|end|quit|kill|cancel) {_MY}(?:running )?(?:program|script|tests?|run|python program)")
_TEST = _whole(rf"(?:run|start|do|execute) (?:all )?{_MY}(?:unit )?tests?(?: of {_MY}project)?|test (?:it|{_MY}(?:code|project|program))")
_RUN = _whole(rf"(?:run|start|execute) (?:it|{_MY}(?:program|script|code|project|file|python (?:file|program|script)))")
_RUN_FILE = _whole(r"(?:run|execute|start) (?:the file )?[\"']?(?P<file>[^\"'\n<>|?*:]{1,120}?\.pyw?)[\"']?")
_OPEN = _whole(rf"(?:open|show|go to)(?: me)? {_NAME.format('open')}(?: (?:at|on|in))? line (?P<line>[0-9]{{1,6}})(?: in (?:the |my )?(?:code )?editor)?|"
               rf"(?:open|show)(?: me)? {_NAME.format('there')} in (?:the |my )?(?:code )?editor|(?:go|jump) to line (?P<go>[0-9]{{1,6}})")
_CHECK = _whole(rf"what(?:'s| is) wrong (?:here|(?:in|with) {_MY}(?:code|file|program|script|project))|check {_MY}(?:code|project|program)(?: for (?:errors|mistakes))?|"
                rf"(?:show|find|are there)(?: me)?(?: any| the| all)? (?:errors|mistakes|problems) in {_MY}(?:code|project|program|file)")
_CHANGES = _whole(rf"what (?:have i|did i|has) changed?(?: in {_MY}(?:code|project))?|what (?:have i|did i) change(?:d)?|(?:show|tell)(?: me)? (?:my |the )?(?:git (?:status|state|changes)|code changes|"
                  rf"changes in {_MY}(?:code|project))|git status")


@dataclass(frozen=True)
class CodeWish:
    """An understood request: ``stop``, ``test``, ``run``, ``open``, ``check`` or ``changes``."""

    what: str
    name: str = ""
    line: int = 0


def understand(text: str) -> CodeWish | None:
    """Return the request that ``text`` is, or ``None``."""
    text = " ".join(text.split())
    for pattern, what in ((_STOP, "stop"), (_TEST, "test"), (_RUN, "run"), (_CHECK, "check"), (_CHANGES, "changes")):
        if pattern.fullmatch(text):
            return CodeWish(what)
    if match := _RUN_FILE.fullmatch(text):
        return CodeWish("run", match["file"])
    if match := _OPEN.fullmatch(text):
        return CodeWish("open", match["open"] or match["there"] or "", int(match["line"] or match["go"] or 0))
    return None
