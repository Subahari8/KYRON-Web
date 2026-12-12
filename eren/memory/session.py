"""The in-memory Session Cache for chat follow-ups (AI-010 FR-AI-07; ADR-011 D14; Architecture Authority AA-1).

Holds the recent chat exchanges of the current session so that follow-up
questions have context. **In memory only:** never written to disk, logs or
mission history, and cleared when the facade stops (application exit).
Bounded: at most ``MAX_EXCHANGES`` exchanges and ``MAX_CHARACTERS`` characters
in total; the oldest exchanges are dropped first. Only completed chat
exchanges are added; commands and refusals are not. Persistent user memory
(D14 "User memory") is not part of M9.

Thread-safe: the EREN request worker adds and reads; ``clear`` may run on
the thread that stops the facade.
"""

from __future__ import annotations

import threading
from collections import deque

from eren.ai.provider import Message

MAX_EXCHANGES = 10
MAX_CHARACTERS = 12_000


class SessionCache:
    """The current session's recent chat exchanges (user text, assistant answer)."""

    def __init__(self, max_exchanges: int = MAX_EXCHANGES, max_characters: int = MAX_CHARACTERS) -> None:
        """Bound the cache to ``max_exchanges`` exchanges and ``max_characters`` characters."""
        if max_exchanges <= 0 or max_characters <= 0:
            raise ValueError("Session bounds must be positive.")
        self._max_exchanges = max_exchanges
        self._max_characters = max_characters
        self._exchanges: deque[tuple[str, str]] = deque()
        self._lock = threading.Lock()

    def add(self, user_text: str, answer: str) -> None:
        """Add one completed exchange, then drop the oldest until both bounds hold."""
        with self._lock:
            self._exchanges.append((user_text, answer))
            while len(self._exchanges) > self._max_exchanges or self._size() > self._max_characters:
                self._exchanges.popleft()

    def messages(self) -> list[Message]:
        """Return the exchanges as alternating user and assistant messages, oldest first."""
        with self._lock:
            pairs = list(self._exchanges)
        return [message for user, answer in pairs for message in (Message("user", user), Message("assistant", answer))]

    def clear(self) -> None:
        """Forget every exchange."""
        with self._lock:
            self._exchanges.clear()

    def __len__(self) -> int:
        with self._lock:
            return len(self._exchanges)

    def _size(self) -> int:
        return sum(len(user) + len(answer) for user, answer in self._exchanges)
