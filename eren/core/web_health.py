"""KYRON looks at itself (Web HC-1): only when the user asks, and it changes, repairs, opens and downloads nothing.

What is wrong and what helps come from the fixed table here, never from the AI model. The model is only asked one short
question, to prove that it answers; its words are not kept. The result lives in memory. The log gets the kind of each check and how it
ended, no name and no path. The checks run on a thread of their own, because a model may first have to be loaded.
"""

from __future__ import annotations

import logging
import shutil
import threading
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path

from eren.ai.web import CHAT_MODEL, CODE_MODEL, LOAD_SECONDS, AILook, Asked, WebAIService
from eren.conversation.control import health_wanted
from eren.core.contracts import ResultStatus
from eren.core.web_apps import AppAnswer
from eren.core.web_data import Condition, check
from eren.engines.apps import AppsView

_LOGGER = logging.getLogger(__name__)
WORKER_NAME = "eren-health"
WAIT_SECONDS = 20.0  # that a message waits for the result; the check itself may take longer
STOP_SECONDS = 1.0
GB = 1024 ** 3
FULL, NEARLY_FULL = 1 * GB, 5 * GB

OK, WARNING, PROBLEM, SKIPPED = "ok", "warning", "problem", "skipped"
STILL = "I am still checking, because the AI model may have to be loaded first. You will find the result in System, under Check health."
NOT_NOW = "I cannot check myself now, because KYRON is starting or stopping."
UNKNOWN = "This could not be checked."


@dataclass(frozen=True)
class Row:
    """One line of the result."""

    name: str
    state: str
    words: str
    help: str = ""  # what the user can do


@dataclass(frozen=True)
class Parts:
    """What is looked at. Every function only reads."""

    ai: WebAIService | None
    gaming: Callable[[], bool]
    voice: Callable[[], str]  # why it cannot be used, or an empty text
    speaking: Callable[[], str]
    apps: Callable[[], AppsView]
    notifications: Callable[[], str]  # why they cannot be saved, or an empty text
    memory: Path
    missions: Path


class Health:
    """The checks and their last result. Safe to use from several threads."""

    def __init__(self, parts: Parts, *, limit: float = LOAD_SECONDS, free: Callable[[Path], int] | None = None) -> None:
        """``limit``: how long the AI model may take. ``free`` returns the free bytes where a file lies. Nothing starts yet."""
        self._parts, self._limit = parts, limit
        self._free = free if free is not None else lambda path: shutil.disk_usage(path.parent).free
        self._changed: Callable[[], None] = lambda: None
        self._guard = threading.Lock()
        self._done = threading.Event()
        self._thread: threading.Thread | None = None
        self._rows: tuple[Row, ...] = ()
        self._at: float | None = None  # when the last result was complete
        self._ready = self._closed = self._waiting = self._stopped = False
        self._last_end: tuple[str, ...] = ()
        self.news = 0  # changes with every change of the result

    def begin(self, changed: Callable[[], None]) -> None:
        """KYRON starts; ``changed`` is called when there is something new to show."""
        self._changed = changed

    def open(self) -> None:
        """KYRON's start is complete. Before that no thread may begin: one that ends would look like a lost part."""
        self._ready = True

    def recovered(self, lines: tuple[str, ...]) -> None:
        """Remember what this start had to report."""
        self._last_end = lines

    def view(self) -> dict[str, object]:
        """Return the last result for the page: whether a check is running, when it was, the worst state and the lines."""
        with self._guard:
            rows, running = self._rows, self._thread is not None
            return {"running": running, "at": self._at, "state": "" if running or not rows else _worst(rows),
                    "rows": [asdict(row) for row in rows]}

    def check(self) -> bool:
        """Begin a check, if none is running; return whether one is running now."""
        with self._guard:
            if self._closed or not self._ready:
                return False
            if self._thread is None:
                self._rows, self._stopped = (), False
                self._done.clear()
                self._thread = threading.Thread(target=self._run, name=WORKER_NAME, daemon=True)
                self._thread.start()
        self._tell()
        return True

    def cancel(self) -> bool:
        """The user has said stop, from any thread; return whether a message was waiting for the result."""
        waiting = self._waiting
        if waiting:
            self._stop()
        return waiting

    def close(self) -> None:
        """KYRON stops: end a running check."""
        with self._guard:
            self._closed, thread = True, self._thread
        self._stop()
        if thread is not None:
            thread.join(STOP_SECONDS)

    def answer(self, text: str) -> AppAnswer | None:
        """Check and tell the result if ``text`` asks for it, or return ``None``. Waits only a moment."""
        if not health_wanted(text):
            return None
        self._waiting = True
        try:
            if not self.check():
                return AppAnswer(ResultStatus.UNSUPPORTED, NOT_NOW, "health: not now")
            if not self._done.wait(WAIT_SECONDS):
                return AppAnswer(ResultStatus.COMPLETED, STILL, "health: still running")
        finally:
            self._waiting = False
        if self._stopped:
            return AppAnswer(ResultStatus.COMPLETED, "I stopped the check.", "stopped")
        return AppAnswer(ResultStatus.COMPLETED, told(self._rows), "health")

    # -- on the thread of the check -------------------------------------------------------------------------------

    def _run(self) -> None:
        for name, look in (("saved data", self._saved), ("applications", self._apps), ("disk", self._disk), ("last end", self._end),
                           ("voice", self._voices), ("AI", self._ai)):  # the slowest one last
            if self._stopped or self._closed:
                break
            try:
                rows = look()
            except Exception as error:  # noqa: BLE001 - the other checks still tell something
                _LOGGER.error("Health check %s failed: %s.", name, type(error).__name__)
                rows = (Row(name[0].upper() + name[1:], WARNING, UNKNOWN, "Please check again."),)
            _LOGGER.info("Health check %s: %s.", name, _worst(rows))
            with self._guard:
                self._rows = (*self._rows, *rows)
            self._tell()
        with self._guard:
            self._thread, self._at = None, time.time()
        self._done.set()
        self._tell()

    def _stop(self) -> None:
        self._stopped = True
        if self._parts.ai is not None:
            self._parts.ai.stop_check()

    def _tell(self) -> None:
        self.news += 1
        if not self._closed:
            self._changed()

    def _saved(self) -> tuple[Row, ...]:
        rows = []
        for name, kind, path in (("EREN's memory", "memory", self._parts.memory), ("The missions", "missions", self._parts.missions)):
            found = check(kind, path)
            if found is Condition.GOOD:
                rows.append(Row(name, OK, "Saved and readable."))
            elif found is Condition.MISSING:
                rows.append(Row(name, OK, "Nothing has been saved yet."))
            elif found is Condition.UNREADABLE:
                rows.append(Row(name, WARNING, "The file cannot be read now.", "Close other programs that use KYRON's files and check again."))
            else:
                rows.append(Row(name, PROBLEM, "The file cannot be used.", "End KYRON and start it again. The start repairs what it can and tells you."))
        unsaved = self._parts.notifications()
        rows.append(Row("Notifications", WARNING, unsaved, "Look whether the disk is full.") if unsaved else Row("Notifications", OK, "Saved and readable."))
        return tuple(rows)

    def _apps(self) -> tuple[Row, ...]:
        view = self._parts.apps()
        if not view.usable:
            return (Row("Applications", PROBLEM, "The application settings cannot be used, so every application is OFF.",
                        "Open Applications in System. It says what you can do."),)
        on = [app for app in view.apps if app.on]
        lost = [app.name for app in on if app.presence != "installed"]
        words = f"{len(on)} of {len(view.apps)} are ON for EREN."
        if lost:
            return (Row("Applications", WARNING, f"{words} Not found on this PC: {', '.join(lost)}.", "Install it again, or turn it OFF in System, under Applications."),)
        return (Row("Applications", OK, words),)

    def _disk(self) -> tuple[Row, ...]:
        free = self._free(self._parts.missions)
        words = f"{free / GB:.0f} GB are free where KYRON keeps its data." if free >= NEARLY_FULL else f"Only {free / GB:.1f} GB are free where KYRON keeps its data."
        if free >= NEARLY_FULL:
            return (Row("Disk space", OK, words),)
        return (Row("Disk space", PROBLEM if free < FULL else WARNING, words, "Please make room on this drive."),)

    def _end(self) -> tuple[Row, ...]:
        if self._last_end:
            return (Row("Last start", WARNING, "KYRON had something to report when it started: it did not end normally before, or it repaired a file.",
                        "Open Notifications and look for Recovery."),)
        return (Row("Last start", OK, "Nothing had to be repaired."),)

    def _voices(self) -> tuple[Row, ...]:
        found = (("Voice input", self._parts.voice()), ("EREN's voice", self._parts.speaking()))
        return tuple(Row(name, WARNING, why, "Everything else works without it.") if why else Row(name, OK, "Its program is ready to start.")
                     for name, why in found)

    def _ai(self) -> tuple[Row, ...]:
        if self._parts.ai is None:
            return (Row("AI program", PROBLEM, "No AI is connected."),)
        return ai_rows(self._parts.ai.look(lambda: not self._parts.gaming(), self._limit), self._parts.gaming())


def ai_rows(look: AILook, gaming: bool) -> tuple[Row, ...]:
    """Say what ``look`` means."""
    if look.asked is Asked.STOPPED:
        return (Row("AI program", SKIPPED, "The check was stopped."),)
    if look.problem:
        return (Row("AI program", PROBLEM, look.problem, "Commands work without it. Look whether Ollama is running, wait a moment and check again."),)
    rows = [Row("AI program", OK, "Ollama answers.")]
    for name, there, needed in (("Conversation model", look.chat, CHAT_MODEL), ("Coding model", look.code, CODE_MODEL)):
        rows.append(Row(name, OK, "Installed.") if there else
                    Row(name, PROBLEM if needed == CHAT_MODEL else WARNING, f"{needed} is not installed.", "Install it in Ollama. KYRON downloads nothing itself."))
    if not look.chat:
        return tuple(rows)
    rows.append({
        Asked.ANSWERED: Row("AI answer", OK, f"It answered a short question in {max(look.seconds, 0.1):.1f} seconds."),
        Asked.BUSY: Row("AI answer", OK, "It is busy with an answer for you, so it was not asked."),
        Asked.NOT_ASKED: Row("AI answer", SKIPPED, "Not asked in Gaming Mode, so that your game keeps the video memory." if gaming else "Not asked."),
        Asked.LATE: Row("AI answer", PROBLEM, "It did not answer in time.", "Close programs that need much memory and check again."),
        Asked.NO_ANSWER: Row("AI answer", PROBLEM, "It gave no answer.", "Check again. If it stays like this, start Ollama again."),
    }[look.asked])
    return tuple(rows)


def _worst(rows: tuple[Row, ...]) -> str:
    states = {row.state for row in rows}
    return next((state for state in (PROBLEM, WARNING, OK) if state in states), SKIPPED)


def told(rows: tuple[Row, ...]) -> str:
    """Say the result in a message: what is not fine, or that everything is."""
    bad = [f"{row.name}: {row.words} {row.help}".strip() for row in rows if row.state in (WARNING, PROBLEM)]
    left = [f"{row.name}: {row.words}" for row in rows if row.state == SKIPPED]
    fine = sum(row.state == OK for row in rows)
    first = f"I checked myself. {fine} of {len(rows)} checks are fine." if bad or left else f"I checked myself. All {len(rows)} checks are fine."
    answer = [row.words for row in rows if row.name == "AI answer" and row.state == OK]
    return "\n".join((first, *bad, *left, *(f"AI answer: {words}" for words in answer)))
