"""The user's own flashcards in the conversation and on the page (Web FC-1 to FC-6). ``eren.engines.flashcards`` keeps them.

EREN asks one card after another. It shows the back when the user has answered or gives up, and **only the user says whether they knew it**; nothing here
compares an answer. Cards that the local AI suggests from a note are kept only after a yes. Cards are in the answers only, and in no log and no mission.
"""

from __future__ import annotations

import json
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from typing import Protocol

from eren.ai import flashcards as ai_words
from eren.ai.web import Asked
from eren.conversation.flashcards import CardWish, divided, reply, understand
from eren.core.contracts import ResultStatus
from eren.core.web_apps import NO, TO_EREN, YES, AppAnswer
from eren.core.web_offers import is_command
from eren.core.web_places import PlaceControl
from eren.engines.flashcards import CardProblem, Flashcards
from shared.storage.flashcards import Flashcard

QUESTION_SECONDS = 1800.0
THINK_SECONDS = 120.0
TRIES = 3
MOST_NAMED = 8
MOST_IN_A_QUIZ = 20
TAB = "learn/cards"

ASK_FRONT = "What shall stand on the front? Tell me the question."
ASK_BACK = "And what is the answer, for the back?"
ADDED = "I have made the card: \"{front}\". It is due today. Say \"quiz me\" when you want."
THERE = "You have a card with this question already."
LISTED = "You have {number} card{s}{topics}, and {due} due today.\n{ways}"
NONE_YET = "You have no flashcards yet. Tell me for example: make a flashcard: What is the best size for reels? Answer: 1080 x 1920."
NOTHING_DUE = "No card is due today. The next one comes back on {day}."
CARD = "Card {at} of {all}{topic}:\n{front}\nSay for example \"show the answer\", or \"skip it\"."
BACK = "The answer is:\n{back}\nDid you know it? Say for example \"I knew it\", or \"not yet\"."
KNEW = "Good, it comes back {when}."
MISSED = "All right, it comes back tomorrow."
OVER = "That was the last one. You knew {knew} of {all}."
STOPPED = "All right, we stop here. You knew {knew} of {all}."
SUGGESTED = "I suggest these cards{topic}:\n{cards}\nShall I keep them? Please answer yes or no."
KEPT = "I have made {number} card{s}. Say \"quiz me\" when you want."
KEPT_NONE = "You have all of these cards already."
DECLINED = "All right, I keep none of them."
NO_TEXT = "I do not know which text you mean. Open a note, or say its name: make flashcards from the note Tips."
NO_CARDS = "I found nothing in this text that makes a good card."
NO_AI = "The local AI cannot be used now, so I could not suggest cards."
GAMING = "My AI model rests now, so that your game or editing program has the graphics card, and I need it for this. Say \"normal mode\" first."
ENDED = "I stopped. No card was made."
REMOVED = "I have taken the card \"{front}\" away. To have it again, say \"bring back the flashcard {front}\"."
IS_BACK = "The card \"{front}\" is there again."
NO_SUCH = "You have no card like that. Say \"show my flashcards\"."
WHICH = "Which card do you mean?\n{cards}"

Job = Callable[[], AppAnswer]


class Thinks(Protocol):
    """What is needed of the AI service."""

    def think(self, question: str, form: dict[str, object], coding: bool, may_ask: Callable[[], bool], limit: float) -> tuple[Asked, str]: ...

    def stop_check(self) -> None: ...


@dataclass
class _Quiz:
    """Which cards are asked, and where we are."""

    cards: tuple[int, ...]
    at: int = 0
    shown: bool = False  # the back of the present one
    knew: int = 0
    judged: int = 0
    asked: float = 0.0
    aside: bool = False  # something else was said since: "yes" can belong to that


@dataclass(frozen=True)
class _Question:
    """What waits for an answer: ``front``, ``back`` (of the card with ``front``), or ``keep`` (``cards``)."""

    what: str
    asked: float
    front: str = ""
    topic: str = ""
    cards: tuple[tuple[str, str], ...] = field(default=())


class FlashcardControl:
    """``answer`` is called on EREN's request worker, ``do`` on the threads of the page's server."""

    def __init__(self, cards: Flashcards, places: PlaceControl, ai: Thinks | None, gaming: Callable[[], bool], *, clock: Callable[[], float] = time.monotonic, today: Callable[[], date] = date.today) -> None:
        self._cards, self._places, self._ai, self._gaming, self._clock, self._today = cards, places, ai, gaming, clock, today
        self._guard = threading.Lock()
        self._question: _Question | None = None
        self._quiz: _Quiz | None = None
        self._stop = threading.Event()
        self._working = False
        self.step = ""  # for the page
        self.text_of: Callable[[str], str] = lambda name: ""  # the text of a note by its name, or of the one that is open
        self.last_answer: Callable[[], str] = lambda: ""  # what EREN has said last

    @property
    def news(self) -> int:
        """A number that changes with every change of a card."""
        return self._cards.news

    def begin(self, changed: Callable[[], None]) -> None:
        """KYRON starts; ``changed`` is called after every change."""
        self._cards.changed = changed

    def cancel(self) -> bool:
        """The user has said stop, from any thread."""
        if not self._working:
            return False
        self._stop.set()
        if self._ai is not None:
            self._ai.stop_check()
        return True

    def forget_job(self) -> None:
        """A job that was given is not done any more, or it is done."""
        self._working, self.step = False, ""

    def drop_question(self) -> None:
        """Another part of EREN has taken the message. A quiz only waits: "go on with the quiz" continues it."""
        with self._guard:
            self._question = None
            if self._quiz is not None:
                self._quiz.aside = True

    def end_quiz(self) -> None:
        """The user has said stop."""
        self._quiz = None

    def due(self) -> int:
        """Return how many cards are due today, for the briefing."""
        try:
            return len(self._cards.due())
        except CardProblem:
            return 0

    # -- the conversation ----------------------------------------------------------------------------------------------

    def answer(self, text: str) -> AppAnswer | Job | None:
        """Answer ``text``, return what has to be done for it beside everything else, or ``None`` if it is about no card."""
        with self._guard:
            question, self._question = self._question, None
        try:
            wish = understand(text)
            if question is not None and self._clock() - question.asked < QUESTION_SECONDS and wish is None:
                told = self._replied(question, text)
                if told is not None:
                    return told
            if wish is not None:
                return self._wish(wish)
            quiz = self._quiz
            if quiz is not None and self._clock() - quiz.asked < QUESTION_SECONDS:
                told = self._in_quiz(quiz, text)
                quiz.aside = told is None
                return told
            return None
        except CardProblem as problem:
            return _no(str(problem), "problem")

    def _replied(self, question: _Question, text: str) -> AppAnswer | None:
        short = TO_EREN.sub("", " ".join(text.split())).strip(" .!?")
        if question.what == "keep":
            if NO.fullmatch(short):
                return _said(DECLINED, "declined")
            if YES.fullmatch(short):
                made = sum(self._cards.add(front, back, question.topic)[1] for front, back in question.cards)
                return _said(KEPT.format(number=made, s="" if made == 1 else "s") if made else KEPT_NONE, "kept")
            return None
        if is_command(text) or NO.fullmatch(short):
            return None
        if question.what == "front":
            front, back = divided(text)
            return self._add(front, back, question.topic)
        return self._add(question.front, text.strip(), question.topic)

    def _wish(self, wish: CardWish) -> AppAnswer | Job | None:
        if wish.what == "new":
            return self._add(wish.front, wish.back, wish.topic)
        if wish.what == "quiz":
            return self._begin_quiz(wish.topic)
        if wish.what == "list":
            return self._list()
        if wish.what == "from":
            return self._suggest(wish)
        found = self._cards.find(wish.front, removed=wish.what == "bring back") if wish.front else self._present()
        if len(found) != 1:
            return _no(WHICH.format(cards=_numbered([one.front for one in found])) if found else NO_SUCH, "which card")
        if wish.what == "remove":
            return _said(REMOVED.format(front=self._cards.remove(found[0].number).front), "removed")
        return _said(IS_BACK.format(front=self._cards.bring_back(found[0].number).front), "brought back")

    def _present(self) -> tuple[Flashcard, ...]:
        quiz = self._quiz
        return (self._cards.card(quiz.cards[quiz.at]),) if quiz is not None else ()

    def _add(self, front: str, back: str, topic: str) -> AppAnswer:
        if not front or not back:
            with self._guard:
                self._question = _Question("back" if front else "front", self._clock(), front, topic)
            return _said(ASK_BACK if front else ASK_FRONT, "asks for the card")
        card, new = self._cards.add(front, back, topic)
        return _said(ADDED.format(front=card.front) if new else THERE, "added" if new else "there already")

    def _list(self) -> AppAnswer:
        cards, due, topics = self._cards.all(), self._cards.due(), self._cards.topics()
        if not cards:
            return _said(NONE_YET, "none")
        self._places.go(TAB)
        about = f" about {', '.join(topics[:MOST_NAMED])}" if topics else ""
        ways = f"Say for example \"quiz me\"{f', or "quiz me on {topics[0]}"' if topics else ''}."
        return _said(LISTED.format(number=len(cards), s="" if len(cards) == 1 else "s", topics=about, due=f"{len(due)} {'is' if len(due) == 1 else 'are'}" if due else "none is", ways=ways), "list")

    # -- the quiz ------------------------------------------------------------------------------------------------------

    def _begin_quiz(self, words: str) -> AppAnswer | None:
        quiz = self._quiz
        if quiz is not None and not words:  # it was only interrupted
            quiz.shown = False
            return self._ask(quiz, "")
        if not self._cards.all():
            return _said(NONE_YET, "none") if not words else None
        topic = self._cards.topic(words) if words else ""
        if words and not topic:
            return None  # "quiz me about the history of Rome" is a wish to the AI
        cards = self._cards.due(topic)
        if not cards and not topic:
            return _said(NOTHING_DUE.format(day=_day(min(one.due for one in self._cards.all()))), "nothing due")
        cards = cards or self._cards.all(topic)  # who asks for a topic wants to be asked
        self._quiz = _Quiz(tuple(one.number for one in cards[:MOST_IN_A_QUIZ]))
        return self._ask(self._quiz, "")

    def _ask(self, quiz: _Quiz, lead: str) -> AppAnswer:
        """Show the front of the present card, or say that it is over. Cards that were removed meanwhile are left out."""
        there = {one.number: one for one in self._cards.all()}
        while quiz.at < len(quiz.cards) and quiz.cards[quiz.at] not in there:
            quiz.at += 1
        if quiz.at >= len(quiz.cards):
            self._quiz = None
            return _said("\n".join(filter(None, (lead, OVER.format(knew=quiz.knew, all=quiz.judged)))), "quiz over")
        card = there[quiz.cards[quiz.at]]
        quiz.shown, quiz.aside, quiz.asked = False, False, self._clock()
        told = CARD.format(at=quiz.at + 1, all=len(quiz.cards), topic=f" ({card.topic})" if card.topic else "", front=card.front)
        return _said("\n".join(filter(None, (lead, told))), "card")

    def _in_quiz(self, quiz: _Quiz, text: str) -> AppAnswer | None:
        said, short = reply(text), TO_EREN.sub("", " ".join(text.split())).strip(" .!?")
        if quiz.aside and (not said or YES.fullmatch(short) or NO.fullmatch(short)):
            return None
        if said == "stop":
            self._quiz = None
            return _said(STOPPED.format(knew=quiz.knew, all=quiz.judged), "quiz stopped")
        if not said and (is_command(text) or text.rstrip().endswith("?")):
            return None  # "mute" is no answer to a card
        if said == "skip":
            quiz.at += 1
            return self._ask(quiz, "")
        if quiz.shown and said in ("knew", "missed"):
            card = self._cards.judge(quiz.cards[quiz.at], said == "knew")
            quiz.at, quiz.judged, quiz.knew = quiz.at + 1, quiz.judged + 1, quiz.knew + (said == "knew")
            return self._ask(quiz, KNEW.format(when=self._when(card)) if said == "knew" else MISSED)
        if quiz.shown and said != "show":
            return None  # talk about something else
        card = self._cards.card(quiz.cards[quiz.at])
        quiz.shown, quiz.asked = True, self._clock()
        return _said(BACK.format(back=card.back), "back")

    def _when(self, card: Flashcard) -> str:
        days = (date.fromisoformat(card.due) - self._today()).days
        return "tomorrow" if days == 1 else f"in {days} days"

    # -- suggestions, on the thread of the AI's answers ------------------------------------------------------------------

    def _suggest(self, wish: CardWish) -> AppAnswer | Job:
        text = self.text_of(wish.note) or ("" if wish.note else self.last_answer())
        if not text.strip():
            return _no(NO_TEXT, "no text")
        if self._gaming():
            return _no(GAMING, "gaming mode")
        if self._ai is None:
            return _no(NO_AI, "no ai")
        self._stop = threading.Event()
        self._working, self.step = True, "Making flashcards"
        return lambda: self._suggested(text, wish.number)

    def _suggested(self, text: str, number: int) -> AppAnswer:
        assert self._ai is not None
        asked, said = Asked.BUSY, ""
        try:
            for _ in range(TRIES):
                if self._stop.is_set():
                    break
                asked, said = self._ai.think(ai_words.question(text, number), ai_words.FORM, False, lambda: not self._gaming(), THINK_SECONDS)
                if asked is not Asked.BUSY:
                    break
                self._stop.wait(1.0)
        finally:
            self.forget_job()
        if asked is Asked.STOPPED or self._stop.is_set():
            return AppAnswer(ResultStatus.UNSUPPORTED, ENDED, "stopped")
        if asked is not Asked.ANSWERED:
            return _no(NO_AI, "no ai")
        topic, cards = ai_words.cards_in(said)
        if not cards:
            return _no(NO_CARDS, "no cards")
        cards = cards[:number] if number else cards
        with self._guard:
            self._question = _Question("keep", self._clock(), topic=topic, cards=cards)
        return _said(SUGGESTED.format(topic=f" about {topic}" if topic else "", cards="\n".join(f"{at}. {front}\n   \u2192 {back}" for at, (front, back) in enumerate(cards, 1))), "question: keep")

    # -- the page ------------------------------------------------------------------------------------------------------

    def do(self, what: str) -> dict[str, object]:
        """Do what the user does on the page; return everything that it shows, and what to ``told``.

        ``show``; ``add`` and JSON with ``front``, ``back`` and ``topic``; ``change`` and the same with ``number``; ``knew``, ``missed``, ``remove`` or ``back`` and the number of a card.

        Raises:
            ValueError: If ``what`` is nothing of that.
        """
        word, _, rest = what.partition(" ")
        try:
            return {"told": self._done(word, rest), **self._view()}
        except CardProblem as problem:
            try:
                return {"told": str(problem), "problem": True, **self._view()}
            except CardProblem:
                return {"told": str(problem), "problem": True, "cards": [], "removed": []}

    def _done(self, word: str, rest: str) -> str:
        if word == "show" and not rest:
            return ""
        if word in ("add", "change"):
            data = json.loads(rest)
            wanted = {"front", "back", "topic"} | ({"number"} if word == "change" else set())
            if not isinstance(data, dict) or set(data) != wanted or not all(isinstance(data[one], str) for one in ("front", "back", "topic")) or word == "change" and type(data["number"]) is not int:
                raise ValueError("not understood")
            if word == "change":
                self._cards.change(data["number"], data["front"], data["back"], data["topic"])
                return "Saved."
            return "Saved." if self._cards.add(data["front"], data["back"], data["topic"])[1] else THERE
        if not re.fullmatch(r"\d{1,9}", rest):
            raise ValueError("not understood")
        number = int(rest)
        if word in ("knew", "missed"):
            card = self._cards.judge(number, word == "knew")
            return KNEW.format(when=self._when(card)) if word == "knew" else MISSED
        if word == "remove":
            self._cards.remove(number)
            return "The card is taken away. You can bring it back below the list."
        if word == "back":
            self._cards.bring_back(number)
            return "The card is there again."
        raise ValueError("not understood")

    def _view(self) -> dict[str, object]:
        due = {one.number for one in self._cards.due()}
        return {"cards": [{"number": one.number, "front": one.front, "back": one.back, "topic": one.topic, "due": one.number in due, "day": one.due, "known": one.known, "missed": one.missed} for one in self._cards.all()],
                "queue": [one.number for one in self._cards.due()], "removed": [{"number": one.number, "front": one.front} for one in self._cards.removed()]}


def _day(day: str) -> str:
    return date.fromisoformat(day).strftime("%d %B").lstrip("0")


def _numbered(names: list[str]) -> str:
    more = [f"and {len(names) - MOST_NAMED} more"] if len(names) > MOST_NAMED else []
    return "\n".join((*(f"{at}. {name}" for at, name in enumerate(names[:MOST_NAMED], 1)), *more))


def _said(message: str, reason: str) -> AppAnswer:
    return AppAnswer(ResultStatus.COMPLETED, message, reason)


def _no(message: str, reason: str) -> AppAnswer:
    return AppAnswer(ResultStatus.UNSUPPORTED, message, reason)
