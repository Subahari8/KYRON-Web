"""Answers of the AI model beside everything else (Web M5-H; Owner decision HR-2).

The model may write for a long time. So its answers are made on a thread of their own, one after another, while EREN's request
worker goes on with commands. Only the model works here: nothing on this thread opens, changes or moves anything.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

from eren.conversation.handler import Outcome
from eren.core.contracts import ErenResult
from eren.core.web_apps import AppAnswer

_LOGGER = logging.getLogger(__name__)
WORKER_NAME = "eren-answer-worker"
STOP_SECONDS = 1.0


@dataclass(frozen=True)
class Question:
    """One message for the model."""

    request: int
    text: str
    outcome: Outcome | None
    agreed: bool  # the user has said yes to an answer in Gaming Mode
    forgotten: int  # how often the user has made EREN forget something until then
    began: float
    note: str = ""  # what EREN has learned about such a problem
    job: Callable[[], AppAnswer] | None = None  # writing a program or making a plan instead (Web V3, EH-2)
    part: str = ""  # which part has given the job


class Answers:
    """The waiting messages and the thread that answers them. Safe to use from any thread."""

    def __init__(self, answer: Callable[[Question], ErenResult], done: Callable[[Question, ErenResult], None]) -> None:
        """``answer`` makes one answer and ``done`` gets it, both on the thread of its own. Nothing starts yet."""
        self._answer, self._done = answer, done
        self._changed = threading.Condition()
        self._waiting: deque[Question] = deque()
        self._current: int | None = None
        self._closed = False
        self._thread = threading.Thread(target=self._run, name=WORKER_NAME, daemon=True)

    def start(self) -> None:
        """KYRON starts."""
        self._thread.start()

    @property
    def current(self) -> int | None:
        """The request that the model answers now."""
        return self._current

    @property
    def waiting(self) -> int:
        """How many messages wait for the model."""
        return len(self._waiting)

    def add(self, request: int, text: str, outcome: Outcome | None, *, agreed: bool, forgotten: int, note: str = "", job: Callable[[], AppAnswer] | None = None, part: str = "") -> None:
        """Queue one message, or a ``job`` of a ``part`` that needs the model."""
        with self._changed:
            self._waiting.append(Question(request, text, outcome, agreed, forgotten, time.monotonic(), note, job, part))
            self._changed.notify_all()

    def close(self) -> None:
        """KYRON stops: answer nothing any more; also the present answer reaches nobody."""
        with self._changed:
            self._closed = True
            self._waiting.clear()
            self._changed.notify_all()

    def join(self) -> None:
        """Wait a moment for the thread, after ``close`` and after the model was stopped."""
        if self._thread.is_alive():
            self._thread.join(STOP_SECONDS)

    def _run(self) -> None:
        while True:
            with self._changed:
                self._changed.wait_for(lambda: self._waiting or self._closed)
                if self._closed:
                    return
                question = self._waiting.popleft()
                self._current = question.request
            result = self._answer(question)
            with self._changed:
                self._current = None
                if self._closed:
                    _LOGGER.info("EREN request %d: chat answer discarded at shutdown.", question.request)
                    return
            self._done(question, result)
