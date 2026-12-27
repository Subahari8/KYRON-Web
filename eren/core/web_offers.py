"""The commands that EREN names in an answer (Web QM-5): 'say "go back"' gets a button that says it.

Only what EREN itself understands as a command, and only where the words before it tell the user to say it, so that the name of a file or a
program in an answer never becomes a button by chance. A button only sends its words; EREN asks before the same things as always.
"""

from __future__ import annotations

import re

from eren.conversation import experience, flashcards, notes, programs, projects
from eren.conversation.control import interrupted_wanted, resume_wish, voice_wish
from eren.conversation.flashcards import reply
from eren.conversation.home import place_wish, plan_wish
from eren.core.web_steps import is_step

MOST = 4
_NAMED = re.compile(r"""(?:\b(?:say|or|and|again)\b(?: (?:for example|first|again))?[:,]?\s+|(?:^|[.!?\n]\s*))"([^"\n.]{2,80})"(?= brings\b|[^"]*)""", re.IGNORECASE)
_SAYS = re.compile(r"\bsay\b|\bbrings\b", re.IGNORECASE)


def offers(message: str) -> tuple[str, ...]:
    """Return the commands in ``message`` that the user can say now, or nothing if there are more than ``MOST``, as in the help."""
    found: dict[str, str] = {}
    for sentence in re.split(r"(?<=[.!?])\s+|\n", message):
        if _SAYS.search(sentence) is None:
            continue
        for one in _NAMED.finditer(sentence):
            words = " ".join(one[1].split())
            if is_command(words) or reply(words):
                found.setdefault(words.casefold(), words[:1].upper() + words[1:])
    return tuple(found.values()) if len(found) <= MOST else ()


def is_command(words: str) -> bool:
    """Whether ``words`` alone are a command of EREN that needs no more words."""
    wish = programs.understand(words)
    plan = plan_wish(words)
    return (is_step(words) or interrupted_wanted(words) or place_wish(words) is not None or plan is not None and plan.what not in ("new", "change") or projects.understand(words) is not None or (card := flashcards.understand(words)) is not None and card.what != "new" or (note := notes.understand(words)) is not None and note.what not in ("write", "append", "change") or wish is not None and wish.what not in ("new", "change") or bool(resume_wish(words)) or voice_wish(words) is not None
            or experience.understand(words) is not None or words.casefold().startswith("open "))
