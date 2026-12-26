"""EREN's experience memory (Web L1): the cards, and the rules that hold for every change of one.

* Every change is kept in the history of the card.
* A card is verified only by evidence: something that was measured, or the user saying that it worked. The evidence is kept with it.
* A solution that fails is not verified any more.

Nothing here understands a sentence or carries anything out.
"""

from __future__ import annotations

import contextlib
import threading
import time
from collections.abc import Callable
from dataclasses import replace

from shared.storage.experience import (
    ATTEMPT,
    DECLINED,
    FAILED,
    IDEA,
    MOST_CARDS,
    MOST_EVENTS,
    OUTDATED,
    REJECTED,
    UNRESOLVED,
    UNVERIFIED,
    VERIFIED,
    WORKED,
    Card,
    Event,
    ExperienceStore,
    Measured,
)

FULL = "I cannot keep more cards. Please delete some in Learn, under Flashcards."
UNREADABLE = "My saved experience cannot be read now, so I learn nothing and change nothing. Please restart KYRON."
NOT_SAVED = "This could not be saved, so nothing was changed."
GONE = "This card is not there any more."
DELETED = "The card was deleted."


class Memory:
    """The cards. Safe to use from several threads."""

    def __init__(self, store: ExperienceStore, *, now: Callable[[], float] = time.time) -> None:
        """Nothing is read yet."""
        self._store, self._now = store, now
        self._lock = threading.RLock()
        self._cards: tuple[Card, ...] = ()
        self._next = 1
        self._usable = False
        self._changed: Callable[[], None] = lambda: None
        self.news = 0  # changes with every change of a card

    def begin(self, changed: Callable[[], None]) -> bool:
        """KYRON starts: read the cards; return whether all is well. ``changed`` is called after every change."""
        self._changed = changed
        try:
            self._cards, set_aside = self._store.load()
        except OSError:
            return False
        self._next = max((card.number for card in self._cards), default=0) + 1
        self._usable = True
        return not set_aside

    @property
    def usable(self) -> bool:
        """Whether cards can be kept."""
        return self._usable

    def cards(self) -> tuple[Card, ...]:
        """Return the cards that the user may see, the one changed last first."""
        with self._lock:
            shown = [card for card in self._cards if card.state != DECLINED]
        return tuple(sorted(shown, key=lambda card: (card.changed, card.number), reverse=True))

    def find(self, fits: Callable[[Card], bool]) -> Card | None:
        """Return the first card that ``fits``, also one that the user has declined."""
        with self._lock:
            return next((card for card in self._cards if fits(card)), None)

    def card(self, number: int) -> Card | None:
        """Return the card with this number, if the user may see it."""
        return self.find(lambda card: card.number == number and card.state != DECLINED)

    def put(self, card: Card, *events: tuple[str, str]) -> str:
        """Save ``card``, a new one with number 0, after ``events`` (what, note) happened to it; return a problem or an empty text."""
        with self._lock:
            when, gone = self._now(), ()
            card = replace(card, changed=when, events=(*card.events, *(Event(when, what, note) for what, note in events))[-MOST_EVENTS:])
            if card.number == 0:
                if len(self._cards) >= MOST_CARDS:
                    declined = next((one for one in self._cards if one.state == DECLINED), None)  # the oldest of them
                    if declined is None:
                        return FULL if self._usable else UNREADABLE
                    gone = (declined.number,)
                card = replace(card, number=self._next, made=when)
                self._next += 1
            if (problem := self._save((card,), gone)) is not None:
                return problem
        self._tell()
        return ""

    def happened(self, number: int, what: str, note: str = "") -> str:
        """Note what happened to a card: it worked or failed, was tried, shown, or marked. Return a problem or an empty text."""
        with self._lock:
            card = self.card(number)
            if card is None:
                return GONE
            if what == WORKED:
                if not note:
                    raise ValueError("no evidence")
                card = replace(card, state=VERIFIED, worked=card.worked + 1)
            elif what == FAILED:
                card = replace(card, state=card.state if card.state in (OUTDATED, REJECTED, UNRESOLVED) else UNVERIFIED, failed=card.failed + 1)
            return self.put(card, (what, note))

    def attempts(self, card: Card) -> tuple[str, ...]:
        """Return what was tried and did not help."""
        return tuple(dict.fromkeys(event.note for event in card.events if event.what == ATTEMPT and event.note))

    def measure(self, key: str, outcome: str, problem: str = "", helped: str = "", seconds: float = 0.0, version: str = "") -> None:
        """Keep how an action has ended. If that fails, nothing is lost but the measurement."""
        if self._usable:
            with contextlib.suppress(OSError):
                self._store.measure(Measured(self._now(), key, outcome, problem, helped, seconds, version))

    def measured(self, key: str, seconds: float) -> tuple[Measured, ...]:
        """Return how ``key`` has ended in the last ``seconds``."""
        try:
            return self._store.measured(key, self._now() - seconds) if self._usable else ()
        except OSError:
            return ()

    def measured_all(self, beginning: str, seconds: float) -> tuple[Measured, ...]:
        """Return how everything has ended whose key begins so, in the last ``seconds``."""
        try:
            return self._store.measured_all(beginning, self._now() - seconds) if self._usable else ()
        except OSError:
            return ()

    def ideas(self, card: Card) -> tuple[str, ...]:
        """Return the ideas of the AI model for a card, the first one first."""
        return tuple(dict.fromkeys(event.note for event in card.events if event.what == IDEA and event.note))

    def delete(self, number: int) -> str:
        """Delete a card; return what to tell."""
        with self._lock:
            if self.card(number) is None:
                return GONE
            if (problem := self._save((), (number,))) is not None:
                return problem
        self._tell()
        return DELETED

    # -- the parts ---------------------------------------------------------------------------------------------

    def _save(self, changed: tuple[Card, ...], gone: tuple[int, ...]) -> str | None:
        if not self._usable:
            return UNREADABLE
        try:
            self._store.save(changed, gone)
        except OSError:
            return NOT_SAVED
        new = {card.number: card for card in changed}
        kept = tuple(new.pop(card.number, card) for card in self._cards if card.number not in gone)
        self._cards = (*kept, *new.values())
        return None

    def _tell(self) -> None:
        self.news += 1
        self._changed()
