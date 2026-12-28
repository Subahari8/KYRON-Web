"""Stop, several steps in one message, and what EREN can do (Web M5-C): fixed rules, no model.

* ``is_stop``: the whole message only says that the present work shall end.
* ``divide``: a message is divided at "and", "then" and commas, never inside quotation marks, into as few steps as
  possible. Every step must be a request that ``known`` accepts. So "type a and b in Notepad" stays one step.
* ``help_wanted``, ``hint``, ``impossible``: whole sentences that the AI model would answer wrongly, because it does not
  know the commands.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from eren.conversation.apps import named
from eren.conversation.coding import is_coding_request
from eren.conversation.windows import _whole

MOST_PARTS = 12  # between separators; a longer sentence is conversation
_TO_EREN = re.compile(r"^\s*(?:(?:hey|hi|hello|ok|okay)[ ,]+)?eren[ ,:]+(?=\S)", re.IGNORECASE)
_SEPARATOR = re.compile(r"\s*[,;]?\s+(?:and then|then|and)\s+|\s*[,;]\s+", re.IGNORECASE)
_QUOTED = re.compile(r"\"[^\"]*\"|\u201c[^\u201d]*\u201d|(?<!\S)'[^']*'(?!\S)")

_STOP = _whole(r"(?:stop|cancel|abort|halt)(?: (?:it|that|this|everything|all|working|typing|searching|answering|"
               r"(?:the|my|your) (?:work|search|answer|countdown|shut ?down|sleep)|shut ?down|sleep|countdown))?")
_HELP = _whole(r"what (?:can|could) (?:you|eren) do(?: for me)?|what are you able to do|how can you help(?: me)?|help(?: me)?|"
               r"(?:show|list|tell)(?: me)?(?: (?:all|the|your|my))* commands|what commands (?:do you (?:know|understand|have)|"
               r"are there|can i (?:use|say))|what can i (?:say|ask(?: you)?)")
_INTERRUPTED = _whole(r"(?:what|which work) (?:was|has been|got|did you) interrupted|(?:was|has) (?:anything|something) (?:been )?interrupted|"
                      r"(?:show|list)(?: me)? (?:the )?interrupted work|what happened (?:before|during|in|at) the (?:crash|restart)")
_HEALTH = _whole(r"(?:check|test) (?:your health|yourself|kyron|eren|your ?self)|(?:do|run|start|make) (?:a |the |your )?(?:health|self) ?check|"
                 r"(?:health|self) ?check|are you (?:healthy|working (?:correctly|properly))|is (?:kyron|eren) (?:healthy|working (?:correctly|properly))")
_REST = r"(?: with)? (?:the |my )?(?:rest|(?:other |remaining |next |last )?steps?)"
_AGAIN = _whole(rf"(?:try|do) (?:it |that |this )?again|retry(?: it| that)?|(?:go on|continue|carry on|resume){_REST}|resume")
_SKIP = _whole(r"skip (?:it|this|that|this step|that step|the step)(?: and (?:go on|continue))?|(?:go on|continue) without (?:it|that|this)")
_GO_ON = _whole(r"go on|continue|carry on")
_VOICE_ON = _whole(r"speak to me|(?:speak|say|read) your answers(?: (?:aloud|out loud))?|(?:turn|switch) (?:on your voice|your voice on)|"
                   r"(?:your )?voice on")
_VOICE_OFF = _whole(r"(?:stop speaking|do not speak|don'?t speak) to me(?: any ?more)?|(?:stop speaking|stop reading) your answers|"
                    r"(?:turn|switch) (?:off your voice|your voice off)|(?:your )?voice off")
_HUSH = _whole(r"(?:be|stay) (?:quiet|silent)|stop (?:speaking|talking)|shut up|hush|silence")
_SAY = r"(?:alerts|notifications|warnings)"
_ALERTS_ON = _whole(rf"(?:speak|say)(?: my| the)? {_SAY}(?: (?:aloud|out loud|to me))?|(?:turn|switch) (?:on (?:spoken|voice) {_SAY}|(?:spoken|voice) {_SAY} on)|"
                    rf"(?:spoken|voice) {_SAY}(?: on)?")
_ALERTS_OFF = _whole(rf"(?:stop speaking|stop saying|do not speak|don'?t speak)(?: my| the)? {_SAY}(?: (?:aloud|to me))?(?: any ?more)?|"
                     rf"(?:turn|switch) (?:off (?:spoken|voice) {_SAY}|(?:spoken|voice) {_SAY} off)|(?:spoken|voice) {_SAY} off")
_HINTS = (
    (_whole(r"(?:turn|crank) it up|(?:it is|it'?s) too quiet|i can(?:'?t|not) hear (?:it|anything)"), "increase volume"),
    (_whole(r"turn it down|(?:it is|it'?s) too loud"), "decrease volume"),
    (_whole(r"(?:show|list|see)(?: me)?(?: (?:all|the|my))* files|my files"), "show recent files"),
    (_whole(r"what(?: is|'?s| programs are| apps are) open(?: now)?"), "show my windows"),
    (_whole(r"close (?:it|this|that)"), "close this window"),
)
_OPEN = _whole(r"open (?P<name>(?!the |my |a |an |your |up$|(?:it|this|that|source)\b)[\w-]+(?: [\w-]+){0,2})")

_NAME = r"(?:[0-9]+|(?:the |my )?(?:file |folder )?\S[^,;]*?\.[a-z0-9]{2,5}|(?:the |my )?(?:\S+ ){0,3}(?:files?|folders?))"
_FILES = _whole(rf"(?:delete|erase|remove|rename|copy|move|duplicate) {_NAME}(?: (?:to|into|as|from) .+)?")
_SAVE = _whole(r"save (?:it|this|that|(?:the|my) (?:note|file|text|document))(?: (?:as|to|in) .+)?")
_REMIND = _whole(r"remind me .+|set (?:a|an|the|my) (?:alarm|timer|reminder)(?: .+)?")
_SEND = _whole(r"send (?:a|an|the|my) (?:e-?mail|mail|message|text)(?: .+)?")
_SCREEN = _whole(r"(?:take|make) (?:a )?(?:screenshot|screen shot|picture of (?:the|my) screen)")

HELP = ("I understand fixed commands. For example:\n"
        "KYRON: \"go to Learn\", \"where am I\", \"open this\", \"what is this\"\n"
        "Flashcards: \"make a flashcard: question? Answer: ...\", \"quiz me\", \"make flashcards from this note\", \"show my flashcards\"\n"
        "Notes: \"write this down: ...\", \"write that down\", \"what did I note about captions\", \"open the note Tips\", \"shorten this note\", \"put this note into the collection Editing\"\n"
        "Projects: \"show my projects\", \"open project snake\", \"add this to my project\", \"what is left in my project\", \"the project is finished\"\n"
        "Plans: \"what is unfinished\", \"make a plan to record a video about my game\", \"show my plan\", \"step done\", \"go on with my plan\"\n"
        "Applications: \"open notepad\", \"open youtube\", \"search google for blender\"\n"
        "Windows: \"show my windows\", \"minimise brave\", \"switch to notepad\", \"close this window\"\n"
        "Sound: \"increase volume\", \"set volume to 40\", \"mute\"\n"
        "Files: \"find budget\", \"show recent files\", \"open 2\", \"open my C workspace\"\n"
        "Programs: \"make a countdown timer with a window\", \"change it: make the text bigger\", \"go back\", \"show my programs\"\n"
        "References: \"take my shared files\", \"show my gameplay references\", \"find references about fast cuts\", \"describe 1 as zoom effect\", "
        "\"move 1 to gameplay\", \"rename 1 to zoom\", \"remove 1\"\n"
        "Downloads: \"show my downloads\", \"organise my downloads\", \"undo that\", \"sort downloads automatically\", "
        "\"stop sorting automatically\", \"what did you sort\"\n"
        "Notepad: \"type hello in Notepad\", \"scroll down in Notepad\"\n"
        "Storage and network: \"how much space is free\", \"what takes up so much space\", \"am I online\"\n"
        "Recording: \"start recording\", then your own key of OBS, and F7 for marks, \"mark this as great shot\", \"private from here\", \"pause recording\", \"stop recording\", \"show my recordings\"\n"
        "This PC: \"what pc do I have\", \"check my drivers\", \"is my pc safe\", \"which power plan is on\", \"open device manager\"\n"
        "Startup: \"show my startup apps\", \"turn off steam at startup\"\n"
        "PC: \"shut down my PC\", \"put the PC to sleep\"\n"
        "Modes: \"gaming mode\", \"editing mode\", \"normal mode\", \"how is my PC doing\"\n"
        "Games: \"is a game running\", \"this is a game\", \"show my games\", \"remove 1 from my games\"\n"
        "Notifications: \"show notifications\", \"quiet mode\", \"normal notifications\"\n"
        "Several steps: \"open notepad and type hello\". And \"stop\" ends what I am doing.\n"
        "My voice: \"speak to me\", \"stop speaking to me\", \"speak alerts\", \"stop speaking alerts\"\n"
        "After a crash: \"what was interrupted\"\n"
        "Health: \"check your health\"\n"
        "My experience: \"when I say work time, open brave and open notepad\", \"what have you learned\", \"remember this problem: ... solution: ...\", "
        "\"I solved it by ...\", \"that worked\", \"look further\"\n"
        "Applications must be ON in System, under Applications. I change files only in my own two workspaces. I cannot save files, press keys, start downloads, or "
        "send anything. Everything else you write leads to options, and one of them is to ask the local AI.")
_CANNOT = ((_FILES, "I cannot delete, rename, copy or move files by their name. In my own workspaces I can do it by number: find the file first, then say for example \"rename 1 to ...\" or \"remove 1\"."),
           (_SAVE, "I cannot save files. Please save it yourself."),
           (_REMIND, "I have no reminders, alarms or timers yet."),
           (_SEND, "I cannot send messages or emails."),
           (_SCREEN, "I cannot take screenshots."))


def is_stop(text: str) -> bool:
    """Whether ``text`` only says that the present work shall end."""
    return _STOP.fullmatch(_plain(text)) is not None


def help_wanted(text: str) -> bool:
    """Whether ``text`` asks what EREN can do."""
    return _HELP.fullmatch(_plain(text)) is not None


def voice_wish(text: str) -> str | None:
    """Return ``on``, ``off`` or ``hush`` (only for now) for a request about EREN's voice, ``alerts on`` or ``alerts off`` for one about
    spoken alerts, or ``None``."""
    sentence = _plain(text)
    return next((what for what, pattern in (("on", _VOICE_ON), ("off", _VOICE_OFF), ("hush", _HUSH),
                                             ("alerts on", _ALERTS_ON), ("alerts off", _ALERTS_OFF)) if pattern.fullmatch(sentence)), None)


def health_wanted(text: str) -> bool:
    """Whether ``text`` asks KYRON to look at itself."""
    return _HEALTH.fullmatch(_plain(text)) is not None


def resume_wish(text: str) -> str:
    """Return ``again`` (from the step that failed), ``skip`` (from the next one), ``perhaps`` (as ``again``, but it can also mean a
    conversation), or an empty text."""
    sentence = _plain(text)
    return next((what for what, pattern in (("again", _AGAIN), ("skip", _SKIP), ("perhaps", _GO_ON)) if pattern.fullmatch(sentence)), "")


def interrupted_wanted(text: str) -> bool:
    """Whether ``text`` asks what was interrupted when KYRON ended."""
    return _INTERRUPTED.fullmatch(_plain(text)) is not None


def hint(text: str) -> str | None:
    """Return the command that ``text`` probably means, or ``None``. It must be asked, never just done."""
    sentence = _plain(text)
    for pattern, command in _HINTS:
        if pattern.fullmatch(sentence):
            return command
    if (match := _OPEN.fullmatch(sentence)) and not is_coding_request(sentence):
        return f"find {match['name']}"
    return None


def impossible(text: str) -> str | None:
    """Return why ``text``, which sounds like a command, cannot be done, or ``None`` if it is something else."""
    sentence = _plain(text)
    if is_coding_request(sentence):
        return None
    return next((why for pattern, why in _CANNOT if pattern.fullmatch(sentence)), None)


def _cuts(text: str) -> list[tuple[int, int]]:
    """Return where "and", "then" and commas are, but not those in quotation marks."""
    quoted = [match.span() for match in _QUOTED.finditer(text)]
    return [match.span() for match in _SEPARATOR.finditer(text)
            if not any(start < match.end() and match.start() < end for start, end in quoted)]


def corrected(text: str, known: Callable[[str], bool], correct: Callable[[str], str | None]) -> str | None:
    """Return ``text`` with its wrong steps corrected by ``correct``; ``None`` if one is not understood or none is wrong."""
    text = _TO_EREN.sub("", text, count=1).strip()
    cuts = _cuts(text)
    if not 0 < len(cuts) < MOST_PARTS:
        return None
    result, before, changed, at = "", "", False, 0
    for start, end in [*cuts, (len(text), len(text))]:
        step = text[at:start].strip()
        better = None if known(step) else correct(step)
        whole = better or in_context(step, before)
        if better is None and not (whole and known(whole)):
            return None
        step, changed = better or step, changed or better is not None
        result, before, at = result + step + text[start:end], whole, end
    return result if changed else None


def divide(text: str, known: Callable[[str], bool]) -> tuple[tuple[str, ...], str]:
    """Divide ``text`` into the fewest steps that ``known`` accepts.

    Returns the steps and an empty text; or the steps up to the first part that is not understood, and that part. A
    text without a separator is one part.
    """
    text = _TO_EREN.sub("", text, count=1).strip()
    cuts = _cuts(text)
    if len(cuts) >= MOST_PARTS:
        return (), text
    starts, ends = [0, *(end for _, end in cuts)], [*(start for start, _ in cuts), len(text)]
    best: list[tuple[str, ...] | None] = [()] + [None] * len(starts)  # the fewest steps for the first parts
    for last in range(len(starts)):
        for first in range(last + 1):
            before = best[first]
            if before is None or (best[last + 1] is not None and len(before) + 1 >= len(best[last + 1] or ())):
                continue
            step = in_context(text[starts[first]:ends[last]].strip(), before[-1] if before else "")
            if step and known(step):
                best[last + 1] = (*before, step)
    if best[-1] is not None:
        return best[-1], ""
    reached = max(place for place, steps in enumerate(best) if steps is not None)
    return best[reached] or (), text[starts[reached]:ends[reached]].strip()


_TYPES = re.compile(r"(?:type|write|enter|put)\b", re.IGNORECASE)
_TYPES_QUOTED = re.compile(r"(?:type|write|enter|put)(?: (?:the|this) (?:text|words?))?:?\s*[\"'\u201c]", re.IGNORECASE)
_IN_NOTEPAD = re.compile(r"\bnotepad\b", re.IGNORECASE)
_SCROLLS = re.compile(r"scroll (?:up|down)(?: (?:a|one) page)?", re.IGNORECASE)
_SEARCHES = re.compile(r"search(?: for)? (?!google\b|youtube\b)(?P<text>.+)", re.IGNORECASE)
_OPENS = re.compile(r"(?:open|launch|start|switch to)(?: up)? (?P<name>.+)", re.IGNORECASE)


def opens(step: str) -> tuple[str, ...]:
    """Return the applications that ``step`` opens, or nothing."""
    match = _OPENS.fullmatch(step.strip(" .!?"))
    return named(match["name"]) if match else ()


def in_context(step: str, before: str) -> str:
    """Complete ``step`` with what the step ``before`` it says: "open Notepad and type hello" means Notepad."""
    if (_TYPES.match(step) or _SCROLLS.fullmatch(step)) and not _IN_NOTEPAD.search(step) and _IN_NOTEPAD.search(before):
        step = step.rstrip() if _TYPES.match(step) else step.strip(" .!?")
        if _TYPES_QUOTED.match(step) and step.rstrip(" .!?")[-1] not in "\"'\u201d":
            return ""  # something follows the quoted words, so this is more than one step
        return f"{step} in Notepad"
    if opens(before) == ("brave",) and (match := _SEARCHES.fullmatch(step)):
        return f"search google for {match['text']}"
    if opens(before) and named(step):
        return f"open {step}"
    return step


def _plain(text: str) -> str:
    return " ".join(text.split()).strip(" .!?")
