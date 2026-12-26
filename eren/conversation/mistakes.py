"""Find the command that a message with a typing mistake probably means (Web TM-1): fixed rules, no model.

The result is always one of the commands listed here, never words put together freely: "closed doors" leads to nothing,
because "close doors" is no command. It must be asked, never just done.

What the user looks for or types is kept as it is: only the command around it is corrected. The name of a file is
unknown here, so "find" and "open" with a name are never corrected.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable

from eren.conversation.apps import _NAMES as _APPS

MOST_WORDS = 8
MOST_WRONG = 2  # corrected words in one message
_SITES = ("youtube", "google", "chatgpt", "gmail", "instagram", "facebook")
_NEVER = frozenset(("start epic", "start launcher"))  # they can mean anything
_VERBS = ("open", "launch", "start", "close", "minimise", "minimize", "maximise", "maximize", "restore", "switch to")
_FIXED = """
increase volume|decrease volume|raise the volume|lower the volume|turn up the volume|turn down the volume|turn the volume up
turn the volume down|set volume to #|increase volume by #|decrease volume by #|mute|unmute|quieter|what is the volume
mute the sound|unmute the sound
show my downloads|organise my downloads|organize my downloads|sort my downloads|sort downloads automatically|undo that
stop sorting automatically|what did you sort
show recent files|show my windows|close this window|minimise this window|minimize this window|maximise this window
maximize this window|restore this window|open my c workspace|open my e workspace|open my workspace|switch back
scroll up in notepad|scroll down in notepad
shut down my pc|shut down my computer|shutdown my pc|put the pc to sleep|put the computer to sleep
gaming mode|creation mode|normal mode|start gaming mode|start creation mode|stop gaming mode|stop creation mode
turn on gaming mode|turn off gaming mode|turn on creation mode|turn off creation mode|which mode is on
take my shared files|show my references|open the galaxy|check your health|how is my pc doing|how is my computer doing|is a game running|show my games|this is a game
show my notifications|clear notifications|quiet mode|normal notifications|turn on quiet mode|turn off quiet mode
"""
_NO_MISTAKE = frozenset(("stream", "streams", "loader", "call"))  # real words beside a command that mean something else
_LEFT_OUT = frozenset(("a", "the", "my", "me", "please"))  # they change no command
_BEFORE = re.compile(r"(?:(?:hey|hi|hello|ok|okay)[ ,]+)?(?:eren[ ,:]+)?(?:(?:please|now)[ ,]+)?"
                     r"(?:(?:can|could|will|would) you |i (?:want|need) (?:you )?to |i(?:'d| would) like (?:you )?to )?"
                     r"(?:please )?", re.IGNORECASE)
_AFTER = re.compile(r"(?:[ ,]+(?:please|now|for me|eren|sir|again))+$", re.IGNORECASE)
_SEARCH = re.compile(r"(?P<verb>\S+) (?P<where>\S+) (?P<word>for) (?P<kept>.+)", re.IGNORECASE | re.DOTALL)
_TYPE = re.compile(r"(?P<verb>\S+) (?P<kept>.+) (?P<word>in|into) (?P<where>\S+)", re.IGNORECASE | re.DOTALL)


def _commands() -> dict[int, dict[tuple[str, ...], str]]:
    """Return every command by its important words, and those by their number. ``#`` is a number."""
    lines = [*re.split(r"[|\n]", _FIXED.strip()), *(f"{verb} {name}" for verb in _VERBS for name in _APPS),
             *(f"{verb} {site}" for verb in _VERBS[:3] for site in _SITES)]
    by_length: dict[int, dict[tuple[str, ...], str]] = {}
    for line in lines:
        if line not in _NEVER:
            words = tuple(word for word in line.split() if word not in _LEFT_OUT)
            by_length.setdefault(len(words), {}).setdefault(words, line)
    return by_length


_COMMANDS = _commands()


def commands() -> Iterable[str]:
    """Return every command that can be the result, with 40 as its number."""
    return (line.replace("#", "40") for some in _COMMANDS.values() for line in some.values())


def meant(text: str, is_command: Callable[[str], bool]) -> str | None:
    """Return the one command that ``text`` means with its typing mistakes corrected, or ``None``.

    ``is_command`` has the last word on whether the result is a command.
    """
    text = _BEFORE.sub("", text.strip(), count=1).rstrip(" .!?")
    text = _AFTER.sub("", text)
    found = _around(text) or _fixed(text)
    return found if found is not None and is_command(found) else None


def _around(text: str) -> str | None:
    """Correct only what stands around the words to look for or to type."""
    if match := _SEARCH.fullmatch(text):
        verb, where = _apart(match["verb"], "search"), _best(match["where"], ("google", "youtube"))
        if verb is not None and where is not None and 0 < verb + where[0]:
            return f"search {where[1]} for {match['kept']}"
    if match := _TYPE.fullmatch(text):
        verb, place = _apart(match["verb"], "type"), _apart(match["where"], "notepad")
        if verb is not None and place is not None and 0 < verb + place:
            return f"type {match['kept']} in notepad"
    return None


def _fixed(text: str) -> str | None:
    if re.search(r"[\"\u201c\u201d\n]", text):
        return None
    said = [word for word in text.lower().split() if word not in _LEFT_OUT]
    if not said or len(said) > MOST_WORDS:
        return None
    best, results = None, set()
    for words, line in _COMMANDS.get(len(said), {}).items():
        total = _together(said, words)
        if total is None or (best is not None and total > best):
            continue
        if total != best:
            best, results = total, set()
        results.add(line.replace("#", said[words.index("#")]) if "#" in words else line)
    return results.pop() if best and len(results) == 1 else None


def _together(said: list[str], words: tuple[str, ...]) -> int | None:
    total = wrong = 0
    for one, word in zip(said, words):
        if word == "#":
            if not one.rstrip("%").isdigit():
                return None
            continue
        apart = _apart(one, word)
        if apart is None:
            return None
        total, wrong = total + apart, wrong + (apart > 0)
    return total if wrong <= MOST_WRONG else None


def _best(said: str, words: tuple[str, ...]) -> tuple[int, str] | None:
    found = [(apart, word) for word in words if (apart := _apart(said, word)) is not None]
    return min(found) if found else None


def _apart(said: str, word: str) -> int | None:
    """Return how many letters ``said`` is apart from ``word``, or ``None`` if it is not this word with a mistake."""
    said = said.lower()
    if said == word:
        return 0
    if len(word) < 4 or len(said) < 3 or said in _NO_MISTAKE or not said.isalpha() or abs(len(said) - len(word)) > 2:
        return None
    if said[0] != word[0] and said[:2] != word[1::-1]:  # the first letter is right, or has changed places
        return None
    apart = _distance(said, word)
    return apart if apart <= (2 if len(word) >= 7 else 1) else None


def _distance(one: str, other: str) -> int:
    """Count wrong, missing, extra and swapped letters."""
    before: list[int] = []
    row = list(range(len(other) + 1))
    for at, letter in enumerate(one, 1):
        now = [at]
        for place, wanted in enumerate(other, 1):
            cost = min(row[place] + 1, now[-1] + 1, row[place - 1] + (letter != wanted))
            if at > 1 and place > 1 and letter == other[place - 2] and one[at - 2] == wanted:
                cost = min(cost, before[place - 2] + 1)
            now.append(cost)
        before, row = row, now
    return row[-1]
