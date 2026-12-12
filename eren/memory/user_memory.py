"""User Memory store and answers (MM-004 FR-MM-10 to FR-MM-22; ADR-011 D14; AA-M2, AA-M4).

Facts the user explicitly asks EREN to remember, in
``%LOCALAPPDATA%\\KYRON\\memory\\user_memory.json`` (format version 1). The file
is read afresh for every command. A file that cannot be read or is not valid
is **never** changed (no overwrite, deletion, move or repair; AA-M4); a save
happens only after a successful read in the same command, through a
temporary file and an atomic replace. Keys and values never appear in logs
(D16): logs name the state code and the error type only. The legacy ErenAI
memory file is never used (M10-D1).
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from eren.memory.commands import MAX_KEY_LENGTH, MAX_VALUE_LENGTH, CommandKind, MemoryCommand, normalize_key

_LOGGER = logging.getLogger(__name__)

FORMAT = "kyron-user-memory"
FORMAT_VERSION = 1
MAX_FACTS = 200
RECALL_LIMIT = 5
LIST_LIMIT = 10

_ROOT_FIELDS = frozenset({"format", "format_version", "facts"})
_FACT_FIELDS = frozenset({"key", "value"})


def default_store_path() -> Path:
    """Return ``%LOCALAPPDATA%\\KYRON\\memory\\user_memory.json`` (or the home fallback)."""
    base = os.environ.get("LOCALAPPDATA")
    root = Path(base) if base else Path.home() / "AppData" / "Local"
    return root / "KYRON" / "memory" / "user_memory.json"


class StoreState(Enum):
    """Why the store cannot be used (FR-MM-13, S-3 to S-7)."""

    READ_FAILED = "read_failed"
    MALFORMED = "malformed"
    INVALID_ROOT = "invalid_root"
    UNSUPPORTED_VERSION = "unsupported_version"
    INVALID_FACTS = "invalid_facts"


class AnswerStatus(Enum):
    """How the facade reports an answer (FR-MM-07)."""

    COMPLETED = "completed"
    UNSUPPORTED = "unsupported"
    ERROR = "error"


@dataclass(frozen=True)
class Fact:
    """One remembered fact: a normalized key and its value."""

    key: str
    value: str


@dataclass(frozen=True)
class MemoryAnswer:
    """The answer to one memory command (§2.6).

    Attributes:
        status: Completed, unsupported or error.
        reason: The outcome code (``saved``, ``not_found``, ``store_unreadable``…).
        message: The text for the feedback line.
        error: The error type name, for a failed save only.
    """

    status: AnswerStatus
    reason: str
    message: str
    error: str | None = None


class _Unusable(Exception):
    def __init__(self, state: StoreState, cause: str) -> None:
        super().__init__(state.value)
        self.state = state
        self.cause = cause


class _SaveFailed(Exception):
    def __init__(self, stage: str, cause: str) -> None:
        super().__init__(stage)
        self.stage = stage
        self.cause = cause


_HELP = {
    CommandKind.REMEMBER: "To save a fact, say: remember my favourite colour is black.",
    CommandKind.RECALL: "To recall a fact, say: what is my favourite colour.",
    CommandKind.FORGET: "To remove a fact, say: forget my favourite colour.",
}
_TOO_LONG = "That fact is too long to remember (key up to 80 characters, value up to 500)."
_FULL = f"EREN's memory is full ({MAX_FACTS} facts). Forget one first."
_UNREADABLE = "EREN's memory file could not be read, so nothing was changed."
_UNSUPPORTED = "EREN's memory file has an unsupported version, so nothing was changed."
_SAVE_FAILED = "EREN could not save its memory file, so nothing was changed."


class UserMemory:
    """The per-user fact store. Used only on EREN's request worker (FR-MM-22)."""

    def __init__(self, path: Path | None = None) -> None:
        """Use ``path``, or ``%LOCALAPPDATA%\\KYRON\\memory\\user_memory.json``."""
        self.path = path if path is not None else default_store_path()

    @property
    def temporary_path(self) -> Path:
        """The temporary file used for atomic saves (FR-MM-15)."""
        return self.path.with_name(self.path.name + ".tmp")

    def execute(self, command: MemoryCommand) -> MemoryAnswer:
        """Carry out ``command`` and return its answer; never raises for store problems."""
        if command.kind is CommandKind.HELP:
            return MemoryAnswer(AnswerStatus.UNSUPPORTED, "help", _HELP[command.help_for or CommandKind.REMEMBER])
        if command.kind is CommandKind.REMEMBER and not _within_bounds(command.key, command.value):
            return MemoryAnswer(AnswerStatus.UNSUPPORTED, "too_long", _TOO_LONG)
        try:
            facts = self._load()
        except _Unusable as problem:
            _LOGGER.warning("User memory store not usable (%s, %s).", problem.state.value, problem.cause)
            if problem.state is StoreState.UNSUPPORTED_VERSION:
                return MemoryAnswer(AnswerStatus.UNSUPPORTED, "store_unsupported_version", _UNSUPPORTED)
            return MemoryAnswer(AnswerStatus.UNSUPPORTED, "store_unreadable", _UNREADABLE)
        if command.kind is CommandKind.REMEMBER:
            return self._remember(facts, command.key, command.value)
        if command.kind is CommandKind.FORGET:
            return self._forget(facts, command.key)
        if command.kind is CommandKind.RECALL:
            return _recall(facts, command.key)
        return _list(facts)

    def facts(self) -> list[Fact]:
        """Return the stored facts in saving order.

        Raises:
            ValueError: If the store cannot be used (its state code is the message).
        """
        try:
            return self._load()
        except _Unusable as problem:
            raise ValueError(problem.state.value) from None

    # -- commands that write ---------------------------------------------------

    def _remember(self, facts: list[Fact], key: str, value: str) -> MemoryAnswer:
        for index, fact in enumerate(facts):
            if fact.key == key:
                facts[index] = Fact(key, value)  # an updated fact keeps its place (FR-MM-12)
                return self._saved(facts, "updated", f"I've updated your {key}.")
        if len(facts) >= MAX_FACTS:
            return MemoryAnswer(AnswerStatus.UNSUPPORTED, "full", _FULL)
        facts.append(Fact(key, value))
        return self._saved(facts, "saved", f"I'll remember your {key}.")

    def _forget(self, facts: list[Fact], key: str) -> MemoryAnswer:
        remaining = [fact for fact in facts if fact.key != key]  # exact key only (FR-MM-18)
        if len(remaining) == len(facts):
            return MemoryAnswer(AnswerStatus.COMPLETED, "not_found", f"I don't remember your {key}.")
        return self._saved(remaining, "forgotten", f"I've forgotten your {key}.")

    def _saved(self, facts: list[Fact], reason: str, message: str) -> MemoryAnswer:
        try:
            self._save(facts)
        except _SaveFailed as failure:
            _LOGGER.error("User memory could not be saved (%s, %s).", failure.stage, failure.cause)
            return MemoryAnswer(AnswerStatus.ERROR, "save_failed", _SAVE_FAILED, failure.cause)
        return MemoryAnswer(AnswerStatus.COMPLETED, reason, message)

    # -- file ------------------------------------------------------------------

    def _load(self) -> list[Fact]:
        """Read and validate the store (FR-MM-11 to FR-MM-13); a missing file is empty memory."""
        try:
            raw = self.path.read_bytes()
        except FileNotFoundError:
            return []
        except OSError as error:
            raise _Unusable(StoreState.READ_FAILED, type(error).__name__) from None
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as error:
            raise _Unusable(StoreState.READ_FAILED, type(error).__name__) from None
        try:
            data = json.loads(text)
        except ValueError as error:
            raise _Unusable(StoreState.MALFORMED, type(error).__name__) from None
        return _validate(data)

    def _save(self, facts: list[Fact]) -> None:
        """Write a temporary file, sync it, then replace the store (FR-MM-15)."""
        data = {
            "format": FORMAT,
            "format_version": FORMAT_VERSION,
            "facts": [{"key": fact.key, "value": fact.value} for fact in facts],
        }
        content = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        temporary = self.temporary_path
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(temporary, "wb") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
        except OSError as error:
            _remove_quietly(temporary)
            raise _SaveFailed("write", type(error).__name__) from None
        try:
            os.replace(temporary, self.path)
        except OSError as error:
            _remove_quietly(temporary)
            raise _SaveFailed("replace", type(error).__name__) from None


def _validate(data: object) -> list[Fact]:
    """Return the facts of a valid store, or raise ``_Unusable`` (S-5 to S-7)."""
    if not isinstance(data, dict):
        raise _Unusable(StoreState.INVALID_ROOT, "root")
    version = data.get("format_version")
    if isinstance(version, int) and not isinstance(version, bool) and version != FORMAT_VERSION:
        raise _Unusable(StoreState.UNSUPPORTED_VERSION, "version")
    if set(data) != _ROOT_FIELDS or data["format"] != FORMAT or version != FORMAT_VERSION or isinstance(version, bool):
        raise _Unusable(StoreState.INVALID_ROOT, "root")
    entries = data["facts"]
    if not isinstance(entries, list) or len(entries) > MAX_FACTS:
        raise _Unusable(StoreState.INVALID_FACTS, "facts")
    facts: list[Fact] = []
    seen: set[str] = set()
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != _FACT_FIELDS:
            raise _Unusable(StoreState.INVALID_FACTS, "fact")
        key, value = entry["key"], entry["value"]
        if not isinstance(key, str) or not isinstance(value, str):
            raise _Unusable(StoreState.INVALID_FACTS, "fact")
        if key != normalize_key(key) or not _within_bounds(key, value) or key in seen:
            raise _Unusable(StoreState.INVALID_FACTS, "fact")
        seen.add(key)
        facts.append(Fact(key, value))
    return facts


def _within_bounds(key: str, value: str) -> bool:
    return 1 <= len(key) <= MAX_KEY_LENGTH and 1 <= len(value) <= MAX_VALUE_LENGTH and bool(value.strip())


def _remove_quietly(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


def _words_inside(inner: list[str], outer: list[str]) -> bool:
    """True if ``inner`` appears as a contiguous word sequence in ``outer``."""
    size = len(inner)
    return any(outer[start : start + size] == inner for start in range(len(outer) - size + 1))


def _recall(facts: list[Fact], key: str) -> MemoryAnswer:
    """Exact key, then word-based partial matches in saving order (FR-MM-17)."""
    for fact in facts:
        if fact.key == key:
            return MemoryAnswer(AnswerStatus.COMPLETED, "recalled", f"Your {fact.key} is {fact.value}.")
    wanted = key.split(" ")
    matches = [
        fact
        for fact in facts
        if _words_inside(wanted, fact.key.split(" "))
        or _words_inside(fact.key.split(" "), wanted)
        or len(set(wanted) & set(fact.key.split(" "))) >= 2
    ]
    if not matches:
        return MemoryAnswer(AnswerStatus.COMPLETED, "not_found", f"I don't remember your {key}.")
    if len(matches) == 1:
        fact = matches[0]
        return MemoryAnswer(AnswerStatus.COMPLETED, "recalled", f"Your {fact.key} is {fact.value}.")
    shown = "; ".join(f"your {fact.key} is {fact.value}" for fact in matches[:RECALL_LIMIT])
    message = "Y" + shown[1:]
    extra = len(matches) - RECALL_LIMIT
    message += f"; …and {extra} more." if extra > 0 else "."
    return MemoryAnswer(AnswerStatus.COMPLETED, "recalled_several", message)


def _list(facts: list[Fact]) -> MemoryAnswer:
    """Facts in saving order, at most ``LIST_LIMIT`` (FR-MM-19)."""
    if not facts:
        return MemoryAnswer(AnswerStatus.COMPLETED, "empty", "I don't remember anything yet.")
    shown = "; ".join(f"{fact.key} is {fact.value}" for fact in facts[:LIST_LIMIT])
    extra = len(facts) - LIST_LIMIT
    message = f"I remember: {shown}" + (f"; …and {extra} more." if extra > 0 else ".")
    return MemoryAnswer(AnswerStatus.COMPLETED, "listed", message)
