"""The user's own flashcards and when they come back (Web FC-1, FC-2, FC-6).

A card that was known comes back after 1, 3, 7, 14, 30 and then every 60 days; one that was not begins again. **Only the user says whether they knew it.**
Nothing is deleted: a removed card can come back.
"""

from __future__ import annotations

import logging
import re
import threading
from collections.abc import Callable
from dataclasses import replace
from datetime import date, timedelta

from shared.storage.flashcards import LONGEST_BACK, LONGEST_FRONT, LONGEST_TOPIC, MOST_BOX, MOST_CARDS, Flashcard, FlashcardStore

_LOGGER = logging.getLogger(__name__)
DAYS = (1, 3, 7, 14, 30, 60)  # after the first, second ... time it was known


class CardProblem(Exception):
    """Something is not possible; the text is for the user."""


class Flashcards:
    """All cards. Safe to use from several threads. Raises ``CardProblem`` with words for the user."""

    def __init__(self, store: FlashcardStore, today: Callable[[], date] = date.today) -> None:
        """Nothing is read yet."""
        self._store, self._today = store, today
        self._guard = threading.RLock()
        self._known: tuple[Flashcard, ...] | None = None
        self.changed: Callable[[], None] = lambda: None
        self.news = 0

    # -- looking -------------------------------------------------------------------------------------------------------

    def all(self, topic: str = "") -> tuple[Flashcard, ...]:
        """Return the cards, the newest first; ``topic``: only of this one."""
        wanted = topic.casefold()
        return tuple(sorted((one for one in self._load() if not one.removed and (not wanted or one.topic.casefold() == wanted)), key=lambda one: -one.number))

    def due(self, topic: str = "") -> tuple[Flashcard, ...]:
        """Return the cards that are to be repeated today, the longest waiting first."""
        today = self._today().isoformat()
        return tuple(sorted((one for one in self.all(topic) if one.due <= today), key=lambda one: (one.due, one.number)))

    def removed(self) -> tuple[Flashcard, ...]:
        """Return the removed cards, the newest first."""
        return tuple(sorted((one for one in self._load() if one.removed), key=lambda one: -one.number))

    def topics(self) -> tuple[str, ...]:
        """Return the topics that are used."""
        return tuple(sorted({one.topic for one in self.all() if one.topic}, key=str.casefold))

    def topic(self, words: str) -> str:
        """Return the topic that ``words`` mean, or an empty text."""
        wanted = " ".join(words.split()).casefold()
        return next((one for one in self.topics() if one.casefold() == wanted), "") or next((one for one in self.topics() if wanted and (wanted in one.casefold() or one.casefold() in wanted)), "")

    def card(self, number: int) -> Flashcard:
        """Return one card."""
        found = next((one for one in self._load() if one.number == number), None)
        if found is None:
            raise CardProblem("This card is not there any more.")
        return found

    def find(self, words: str, *, removed: bool = False) -> tuple[Flashcard, ...]:
        """Return the cards that hold every word, or exactly this front."""
        cards = self.removed() if removed else self.all()
        wanted = " ".join(words.split()).casefold().strip(" ?.!")
        exact = tuple(one for one in cards if one.front.casefold().strip(" ?.!") == wanted)
        parts = set(re.findall(r"\w+", wanted))
        return exact or tuple(one for one in cards if parts and parts <= set(re.findall(r"\w+", f"{one.front} {one.back} {one.topic}".casefold())))

    # -- changing ------------------------------------------------------------------------------------------------------

    def add(self, front: str, back: str, topic: str = "") -> tuple[Flashcard, bool]:
        """Add a card; return it, and ``False`` if there is one with this front already."""
        with self._guard:
            front, back, topic = _checked(front, back, topic)
            cards = self._load()
            same = next((one for one in cards if not one.removed and one.front.casefold() == front.casefold()), None)
            if same is not None:
                return same, False
            if len(cards) >= MOST_CARDS:
                raise CardProblem(f"I can keep at most {MOST_CARDS:,} cards.")
            new = Flashcard(max((one.number for one in cards), default=0) + 1, front, back, self.topic_named(topic))
            self._save((*cards, new))
            return new, True

    def topic_named(self, topic: str) -> str:
        """Return the topic as it is written on other cards."""
        return next((one for one in self.topics() if one.casefold() == topic.casefold()), topic)

    def change(self, number: int, front: str, back: str, topic: str) -> Flashcard:
        """Give a card other words; when it is due stays."""
        front, back, topic = _checked(front, back, topic)
        return self._change(number, front=front, back=back, topic=self.topic_named(topic))

    def judge(self, number: int, knew: bool) -> Flashcard:
        """The user says whether they knew it; return the card with its next day."""
        card = self.card(number)
        box = min(card.box + 1, MOST_BOX) if knew else 0
        days = DAYS[box - 1] if knew else 1
        return self._change(number, box=box, due=(self._today() + timedelta(days=days)).isoformat(), known=card.known + knew, missed=card.missed + (not knew))

    def remove(self, number: int) -> Flashcard:
        """Take a card away; it can come back."""
        return self._change(number, removed=True)

    def bring_back(self, number: int) -> Flashcard:
        """Bring a removed card back."""
        return self._change(number, removed=False)

    # -- inside --------------------------------------------------------------------------------------------------------

    def _load(self) -> tuple[Flashcard, ...]:
        with self._guard:
            if self._known is None:
                try:
                    self._known = self._store.load()
                except OSError as error:
                    _LOGGER.error("The flashcards cannot be read (%s).", type(error).__name__)
                    raise CardProblem("Your flashcards cannot be read now.") from None
            return self._known

    def _change(self, number: int, **fields: object) -> Flashcard:
        with self._guard:
            new = replace(self.card(number), **fields)  # type: ignore[arg-type]
            self._save(tuple(new if one.number == number else one for one in self._load()))
            return new

    def _save(self, cards: tuple[Flashcard, ...]) -> None:
        try:
            self._store.save(cards)
        except OSError as error:
            _LOGGER.error("The flashcards cannot be saved (%s).", type(error).__name__)
            raise CardProblem("I could not save this, so your cards are as before.") from None
        self._known = cards
        self.news += 1
        self.changed()


def _checked(front: str, back: str, topic: str) -> tuple[str, str, str]:
    def clean(text: str) -> str:
        return re.sub(r"[\x00-\x08\x0b-\x1f]", "", text.replace("\r\n", "\n")).strip()
    front, back, topic = clean(front), clean(back), " ".join(clean(topic).split())
    if not front or not back:
        raise CardProblem("A card needs a front and a back.")
    if len(front) > LONGEST_FRONT or len(back) > LONGEST_BACK or len(topic) > LONGEST_TOPIC:
        raise CardProblem(f"This is too long for a card: at most {LONGEST_FRONT} characters on the front and {LONGEST_BACK:,} on the back.")
    return front, back, topic
