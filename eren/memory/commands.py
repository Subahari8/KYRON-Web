"""User-memory command recognition (MM-004 FR-MM-01 to FR-MM-05; Architecture Authority AA-M1).

A pure parser: no I/O. It is called by the EREN facade only for requests the
Brain returned as ``NOT_UNDERSTOOD`` (FR-MM-06). It recognizes exactly four
commands, matched against the **whole** normalized request:

- remember: ``remember my <key> is <value>`` / ``remember that my <key> is <value>``
- recall: ``what is my <key>`` / ``what's my <key>``
- forget: ``forget my <key>``
- list: ``what do you remember`` / ``what do you remember about me``

A request with a command's structure but an empty argument is a malformed
command and gets a help answer (FR-MM-03). **Everything else is not a memory
command** and returns ``None`` (FR-MM-04), so ordinary sentences such as
"remember to call mum" or "forget it" still reach the chat.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum

MAX_KEY_LENGTH = 80
MAX_VALUE_LENGTH = 500

_WHITESPACE = re.compile(r"\s+")
_TRAILING_PUNCTUATION = re.compile(r"[.?!]+$")
_APOSTROPHE = "['’]"  # U+0027 or U+2019 (FR-MM-01)
_FLAGS = re.IGNORECASE | re.DOTALL

_REMEMBER = re.compile(r"remember (?:that )?my (?P<key>.+?) is (?P<value>.+)", _FLAGS)
_RECALL = re.compile(rf"what(?: is|{_APOSTROPHE}s) my (?P<key>.+)", _FLAGS)
_FORGET = re.compile(r"forget my (?P<key>.+)", _FLAGS)
_LIST = re.compile(r"what do you remember(?: about me)?", _FLAGS)

# FR-MM-03: malformed only when a command's structure has an empty argument.
_REMEMBER_EMPTY = re.compile(r"remember (?:that )?my", _FLAGS)  # (a)
_REMEMBER_EMPTY_KEY = re.compile(r"remember (?:that )?my is(?: .*)?", _FLAGS)  # (b)
_REMEMBER_EMPTY_VALUE = re.compile(r"remember (?:that )?my .+ is", _FLAGS)  # (c)
_RECALL_EMPTY = re.compile(rf"what(?: is|{_APOSTROPHE}s) my", _FLAGS)  # (d)
_FORGET_EMPTY = re.compile(r"forget my", _FLAGS)  # (e)


class CommandKind(Enum):
    """The four memory commands, and a malformed one that gets a help answer."""

    REMEMBER = "remember"
    RECALL = "recall"
    FORGET = "forget"
    LIST = "list"
    HELP = "help"


@dataclass(frozen=True)
class MemoryCommand:
    """A recognized memory command.

    Attributes:
        kind: Which command.
        key: The normalized key (remember, recall, forget); empty otherwise.
        value: The value as typed, trimmed (remember only); empty otherwise.
        help_for: For ``HELP``, the command whose form was incomplete.
    """

    kind: CommandKind
    key: str = ""
    value: str = ""
    help_for: CommandKind | None = None


def normalize_request(text: str) -> str:
    """Trim, drop a trailing run of ``.?!``, trim again and collapse whitespace (FR-MM-01)."""
    stripped = _TRAILING_PUNCTUATION.sub("", text.strip()).strip()
    return _WHITESPACE.sub(" ", stripped)


def normalize_key(text: str) -> str:
    """Return ``text`` lower-cased, trimmed, with single spaces (FR-MM-05, FR-MM-12)."""
    return _WHITESPACE.sub(" ", text).strip().lower()


def parse(text: str) -> MemoryCommand | None:
    """Return the memory command in ``text``, or ``None`` if it is not one (FR-MM-02 to FR-MM-04)."""
    request = normalize_request(text)
    if _REMEMBER_EMPTY.fullmatch(request) or _REMEMBER_EMPTY_KEY.fullmatch(request):
        return MemoryCommand(CommandKind.HELP, help_for=CommandKind.REMEMBER)
    if match := _REMEMBER.fullmatch(request):
        return MemoryCommand(CommandKind.REMEMBER, normalize_key(match["key"]), match["value"].strip())
    if _REMEMBER_EMPTY_VALUE.fullmatch(request):
        return MemoryCommand(CommandKind.HELP, help_for=CommandKind.REMEMBER)
    if _LIST.fullmatch(request):
        return MemoryCommand(CommandKind.LIST)
    if _RECALL_EMPTY.fullmatch(request):
        return MemoryCommand(CommandKind.HELP, help_for=CommandKind.RECALL)
    if match := _RECALL.fullmatch(request):
        return MemoryCommand(CommandKind.RECALL, normalize_key(match["key"]))
    if _FORGET_EMPTY.fullmatch(request):
        return MemoryCommand(CommandKind.HELP, help_for=CommandKind.FORGET)
    if match := _FORGET.fullmatch(request):
        return MemoryCommand(CommandKind.FORGET, normalize_key(match["key"]))
    return None
