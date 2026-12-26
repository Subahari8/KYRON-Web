"""EREN's experience (Web E1): what it has learned, and how that is used.

**The user's own words.** A sentence that EREN does not understand can stand for commands that EREN has. The user teaches it, or
EREN asks after a sentence was not understood and the next command worked.

What keeps it safe:

* Only commands that EREN has can be learned (``steps_of``). It is checked when it is learned and again at every use, and the command
  then goes the same way as if the user had written it, with all its questions.
* A sentence that EREN understands itself can never be learned, and one that it understands later counts no more (``is_built_in``).
* Shutdown, sleep, typing a text, removing and renaming files, and numbers of a list cannot be learned.

A card is verified once its commands have worked. The user's words are never logged.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, replace

from eren.conversation import apps, downloads, files, knowledge, modes, power, typing, windows
from eren.conversation.control import divide, help_wanted, impossible, interrupted_wanted, is_stop, opens, voice_wish
from eren.conversation.experience import (
    LEAST_SAID,
    MOST_SAID,
    ExperienceWish,
    divisions,
    plain,
    sounds_like_a_command,
    understand,
)
from eren.core.contracts import ResultStatus
from eren.core.web_apps import NO, TO_EREN, YES, AppAnswer
from eren.core.web_steps import MOST_STEPS, is_step, judge, swallows
from eren.engines.apps import APPS
from eren.memory.commands import parse as parse_memory_command
from shared.storage.experience import (
    CORRECTED,
    DECLINED,
    FAILED,
    MADE,
    MOST_CARDS,
    MOST_HISTORY,
    MOST_WORDS,
    UNVERIFIED,
    VERIFIED,
    WORDS,
    WORKED,
    Card,
    ExperienceStore,
)

QUESTION_SECONDS = 60.0
MISSED_SECONDS = 120.0  # so soon the right command must follow
MOST_TOLD = 5
STAR = "EREN experience"  # the star of the galaxy that leads to the cards

ASK = "Shall I remember: when you say \"{said}\", I do this: {does}? Please answer yes or no."
LEARNED = "I have learned: when you say \"{said}\", I do this: {does}. You find it in Learn, under Flashcards."
REPLACED = "I have changed it: when you say \"{said}\", I do this now: {does}."
KNOWN = "I know that already: \"{said}\" means {does}."
NOT_LEARNED = "All right, I do not remember it."
BUILT_IN = "\"{said}\" has a meaning for me already, and I keep that one. Please choose other words."
LENGTH = f"The words must have {LEAST_SAID} to {MOST_SAID} characters. Nothing was learned."
NOT_ALLOWED = ("I can learn only commands that I have, at most {most} of them. I cannot learn shutdown, sleep, typing a text, removing or "
               "renaming files, or numbers of a list. Nothing was learned. For example: when I say \"work time\", open brave and open notepad.")
FULL = "I cannot keep more cards. Please delete some in Learn, under Flashcards."
UNREADABLE = "My saved experience cannot be read now, so I learn nothing and change nothing. Please restart KYRON."
NOT_SAVED = "This could not be saved, so nothing was changed."
NO_MORE = "I have learned what \"{said}\" means, but I cannot do this any more: {does}. You can correct it in Learn, under Flashcards."
NOTHING_YET = "I have learned nothing yet. You can teach me your words. For example: when I say \"work time\", open brave and open notepad."
NOTHING_ABOUT = "I have learned nothing about {name} yet."
FORGET = "Shall I forget what \"{said}\" means? Please answer yes or no."
FORGOTTEN = "I have forgotten it."
KEPT = "All right, I keep it."
NOT_KNOWN = "I have not learned \"{said}\"."
GONE = "This card is not there any more."
DELETED = "The card was deleted."
SAVED = "Saved. It counts as verified once it has worked."
_NOT_SUCCESS = frozenset(("declined", "stopped", "ended early", "still waiting"))
_HISTORY = {MADE: "Learned", WORKED: "Worked", FAILED: "Did not work", CORRECTED: "Corrected by you"}


def _may_be_a_step(step: str) -> bool:
    """Whether ``step`` is one command that may stand behind a learned sentence."""
    if judge(step) != "yes" or swallows(step) or power.understand(step) is not None or modes.understand(step) in ("add game", "remove game"):
        return False
    wish = knowledge.understand(step)
    if wish is not None:
        return wish.what in ("take", "waiting", "show", "galaxy", "find")
    if apps.understand(step) is not None:
        return True
    if downloads.understand(step) == "undo":
        return False
    typed = typing.understand(step)
    if typed is not None:
        return typed.what == "scroll"
    file = files.understand(step)
    if file is not None:
        return file.what not in ("number", "folder of")
    window = windows.understand(step)
    return window is None or window.number == 0


def steps_of(command: str) -> tuple[str, ...]:
    """Return the steps of ``command`` if all of them may be learned, otherwise nothing."""
    command = " ".join(command.split()).strip(" .!?,;:")
    if not command or len(command) > MOST_WORDS:
        return ()
    steps, unknown = divide(command, _may_be_a_step)
    return steps if not unknown and 0 < len(steps) <= MOST_STEPS else ()


def is_built_in(text: str) -> bool:
    """Whether EREN itself gives ``text`` a meaning, so that no learned one may count."""
    whole = judge(text)
    if whole == "several":  # "open brave and mute", but also "open brave and start the show"
        whole = "" if divide(text, is_step)[1] else whole
    return bool(whole or is_stop(text) or help_wanted(text) or impossible(text) or voice_wish(text) or interrupted_wanted(text)
                or YES.fullmatch(plain(text)) or NO.fullmatch(plain(text)) or parse_memory_command(text) or understand(text))


class Experience:
    """The cards. Safe to use from several threads."""

    def __init__(self, store: ExperienceStore, *, now: Callable[[], float] = time.time) -> None:
        """Nothing is read yet."""
        self._store, self._now = store, now
        self._lock = threading.Lock()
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

    def about(self, said: str) -> Card | None:
        """Return the card for the sentence ``said``, also one that the user has declined."""
        with self._lock:
            return next((card for card in self._cards if card.said == plain(said)), None)

    def learn(self, said: str, does: str, worked: bool) -> str:
        """Keep what ``said`` stands for; return what to tell the user."""
        said, does = plain(said), " ".join(does.split()).strip(" .!?,;:")
        if not self._usable:
            return UNREADABLE
        if not LEAST_SAID <= len(said) <= MOST_SAID:
            return LENGTH
        if is_built_in(said):
            return BUILT_IN.format(said=said)
        if not steps_of(does):
            return NOT_ALLOWED.format(most=MOST_STEPS)
        before, when = self.about(said), self._now()
        known = before is not None and before.state != DECLINED
        if known and before is not None and before.does.casefold() == does.casefold():
            return KNOWN.format(said=said, does=does)
        events = ((when, CORRECTED if known else MADE), *(((when, WORKED),) if worked else ()))
        card = Card(before.number if before is not None else 0, WORDS, said, does, VERIFIED if worked else UNVERIFIED, before.made if known and before else when, when,
                    before.helped if known and before else 0, _history(before.history if known and before else (), *events))
        problem = self._put(card)
        return problem or (REPLACED if known else LEARNED).format(said=said, does=does)

    def decline(self, said: str) -> None:
        """The user does not want this sentence to be learned: never ask again."""
        if self._usable and self.about(said) is None:
            self._put(Card(0, WORDS, plain(said), "", DECLINED, self._now(), self._now()))

    def used(self, number: int, worked: bool) -> None:
        """Note how a card has worked. If that cannot be saved, it is noted for this run only."""
        with self._lock:
            card = next((card for card in self._cards if card.number == number), None)
            if card is None:
                return
            when = self._now()
            card = replace(card, state=VERIFIED if worked else UNVERIFIED, changed=when, helped=card.helped + worked,
                           history=_history(card.history, (when, WORKED if worked else FAILED)))
            self._cards = tuple(card if one.number == number else one for one in self._cards)
            try:
                self._store.save(self._cards)
            except OSError:
                pass
        self._tell()

    def correct(self, number: int, does: str) -> str:
        """The user corrects what a card does; return what to tell."""
        does = " ".join(does.split()).strip(" .!?,;:")
        card = next((card for card in self.cards() if card.number == number), None)
        if card is None:
            return GONE
        if not steps_of(does):
            return NOT_ALLOWED.format(most=MOST_STEPS)
        if card.does == does:
            return SAVED
        when = self._now()
        return self._put(replace(card, does=does, state=UNVERIFIED, changed=when, history=_history(card.history, (when, CORRECTED)))) or SAVED

    def delete(self, number: int) -> str:
        """Delete a card; return what to tell."""
        with self._lock:
            left = tuple(card for card in self._cards if card.number != number or card.state == DECLINED)
            if len(left) == len(self._cards):
                return GONE
            if not self._keep(left):
                return NOT_SAVED
        self._tell()
        return DELETED

    # -- the parts ---------------------------------------------------------------------------------------------

    def _put(self, card: Card) -> str:
        """Save ``card``, a new one with number 0; return a problem or an empty text."""
        with self._lock:
            cards = self._cards
            if card.number == 0:
                while len(cards) >= MOST_CARDS and (declined := next((one for one in cards if one.state == DECLINED), None)) is not None:
                    cards = tuple(one for one in cards if one is not declined)  # the oldest of them
                if len(cards) >= MOST_CARDS:
                    return FULL
                card = replace(card, number=self._next)
                self._next += 1
                cards = (*cards, card)
            else:
                cards = tuple(card if one.number == card.number else one for one in cards)
            if not self._keep(cards):
                return NOT_SAVED
        self._tell()
        return ""

    def _keep(self, cards: tuple[Card, ...]) -> bool:
        if not self._usable:
            return False
        try:
            self._store.save(cards)
        except OSError:
            return False
        self._cards = cards
        return True

    def _tell(self) -> None:
        self.news += 1
        self._changed()


def _history(before: tuple[tuple[float, str], ...], *events: tuple[float, str]) -> tuple[tuple[float, str], ...]:
    return (*before, *events)[-MOST_HISTORY:]


@dataclass(frozen=True)
class _Question:
    """``said`` shall be learned for ``does``; or, without ``does``, the card ``number`` shall be forgotten."""

    asked: float
    said: str = ""
    does: str = ""
    worked: bool = False
    number: int = 0
    own_idea: bool = False  # EREN has asked by itself


@dataclass(frozen=True)
class _Trial:
    """A command that is under way, perhaps after a question: it follows a sentence that was not understood, or a card."""

    command: str
    said: str = ""
    card: int = 0


class ExperienceControl:
    """Answers requests about what EREN has learned, and notices what could be learned. On EREN's request worker only."""

    def __init__(self, experience: Experience, *, show: Callable[[str], None] = lambda _: None, clock: Callable[[], float] = time.monotonic) -> None:
        """``show`` lets the page show a star of the galaxy."""
        self.experience = experience
        self._show, self._clock = show, clock
        self._question: _Question | None = None
        self._missed: tuple[str, float] | None = None
        self._trial: _Trial | None = None

    def drop(self) -> None:
        """The user has said stop: no question waits, and nothing is noticed."""
        self._question = self._missed = self._trial = None

    def answer(self, text: str) -> AppAnswer | None:
        """Answer ``text`` if it is about what EREN has learned, or answers a question asked here; otherwise ``None``."""
        question, self._question = self._question, None
        if question is not None and self._clock() - question.asked < QUESTION_SECONDS:
            reply = TO_EREN.sub("", " ".join(text.split())).strip(" .!?")
            if (yes := YES.fullmatch(reply) is not None) or NO.fullmatch(reply):
                self._missed = self._trial = None
                return self._reply(question, yes)
        wish = understand(text)
        answer = self._wish(wish) if wish is not None else None
        if answer is not None:
            self._missed = self._trial = None
        return answer

    def meaning(self, text: str) -> Card | None:
        """Return the card for ``text``, if EREN itself does not understand it."""
        card = self.experience.about(text)
        return card if card is not None and card.state != DECLINED and not is_built_in(text) else None

    def use(self, card: Card, do: Callable[[str], AppAnswer | None]) -> AppAnswer:
        """Do what ``card`` stands for with ``do``, which takes a command as the user would have written it."""
        self._missed, self._trial = None, _Trial(card.does, card=card.number)
        answer = do(card.does) if steps_of(card.does) else None
        return answer or AppAnswer(ResultStatus.UNSUPPORTED, NO_MORE.format(said=card.said, does=card.does), "not possible any more")

    def after(self, text: str, answer: AppAnswer | None) -> AppAnswer | None:
        """Look at what came of ``text`` (``None``: nobody understood it). Returns ``answer``, perhaps with a question."""
        missed, self._missed = self._missed, None
        trial, self._trial = self._trial, None
        if answer is None or answer.reason == "a step":
            if sounds_like_a_command(text) and self.experience.usable and self.experience.about(text) is None:
                self._missed = (plain(text), self._clock())
            return answer
        if judge(text) or steps_of(text):  # a command of its own, not the answer to a question
            soon = missed is not None and self._clock() - missed[1] < MISSED_SECONDS
            trial = _Trial(text, said=missed[0]) if soon and missed is not None else None
        if trial is None:
            return answer
        if answer.reason.startswith("question"):
            self._trial = trial
            return answer
        if answer.reason in _NOT_SUCCESS:
            return answer
        worked = answer.status is ResultStatus.COMPLETED
        if trial.card:
            self.experience.used(trial.card, worked)
            return answer
        if not worked or not steps_of(trial.command) or is_built_in(trial.said):
            return answer
        does = " ".join(TO_EREN.sub("", trial.command).split()).strip(" .!?,;:")
        self._question = _Question(self._clock(), trial.said, does, worked=True, own_idea=True)
        return replace(answer, message=f"{answer.message}\n\n{ASK.format(said=trial.said, does=does)}")

    # -- the parts ---------------------------------------------------------------------------------------------

    def _reply(self, question: _Question, yes: bool) -> AppAnswer:
        if question.does:
            if yes:
                return _told(self.experience.learn(question.said, question.does, question.worked), "learned")
            if question.own_idea:
                self.experience.decline(question.said)
            return AppAnswer(ResultStatus.COMPLETED, NOT_LEARNED, "declined")
        if not yes:
            return AppAnswer(ResultStatus.COMPLETED, KEPT, "declined")
        told = self.experience.delete(question.number)
        return _told(FORGOTTEN if told == DELETED else told, "forgotten")

    def _wish(self, wish: ExperienceWish) -> AppAnswer | None:
        if wish.what == "teach":
            return self._teach(wish)
        if wish.what == "list":
            return self._list(self.experience.cards(), NOTHING_YET)
        if wish.what == "about":
            return self._about(wish)
        card = self.experience.about(wish.said)
        if card is None or card.state == DECLINED:
            return _told(NOT_KNOWN.format(said=plain(wish.said)), "not known")
        self._question = _Question(self._clock(), number=card.number)
        return AppAnswer(ResultStatus.COMPLETED, FORGET.format(said=card.said), "question: forget")

    def _teach(self, wish: ExperienceWish) -> AppAnswer:
        if wish.said:
            return _told(self.experience.learn(wish.said, wish.does, worked=False), "learned")
        found = next(((said, does) for said, does in divisions(wish.rest) if steps_of(does)), None)
        if found is None:
            return _told(NOT_ALLOWED.format(most=MOST_STEPS), "learned")
        said, does = plain(found[0]), found[1].strip(" .!?,;:")
        if is_built_in(said):
            return _told(BUILT_IN.format(said=said), "learned")
        self._question = _Question(self._clock(), said, does)  # where the sentence ends was only guessed
        return AppAnswer(ResultStatus.COMPLETED, ASK.format(said=said, does=does), "question: learn")

    def _about(self, wish: ExperienceWish) -> AppAnswer | None:
        found = apps.named(wish.said)
        if len(found) != 1:
            if not wish.must:
                return None  # "what do you know about cats" is conversation
            words = plain(wish.said)
            return self._list(tuple(card for card in self.experience.cards() if words in card.said or words in card.does.casefold()),
                              NOTHING_ABOUT.format(name=f"\"{words}\""))
        return self._list(tuple(card for card in self.experience.cards() if found[0] in used_apps(card)), NOTHING_ABOUT.format(name=APPS[found[0]]))

    def _list(self, cards: tuple[Card, ...], nothing: str) -> AppAnswer:
        if not cards:
            return AppAnswer(ResultStatus.COMPLETED, nothing, "experience: nothing")
        self._show(STAR)
        lines = [f"\"{card.said}\": {card.does} ({card.state})" for card in cards[:MOST_TOLD]]
        more = [f"And {len(cards) - MOST_TOLD} more."] if len(cards) > MOST_TOLD else []
        return AppAnswer(ResultStatus.COMPLETED, "\n".join(("I have learned:", *lines, *more)), "experience: list")


_GOOD = tuple(text.split("{")[0] for text in (LEARNED, REPLACED, FORGOTTEN, "I know that already"))


def _told(message: str, reason: str) -> AppAnswer:
    if message.startswith(_GOOD):
        return AppAnswer(ResultStatus.COMPLETED, message, reason)
    return AppAnswer(ResultStatus.UNSUPPORTED, message, f"not {reason}" if not reason.startswith("not") else reason)


def used_apps(card: Card) -> tuple[str, ...]:
    """Return the applications that the commands of ``card`` open."""
    return tuple(dict.fromkeys(app for step in steps_of(card.does) for app in opens(step)))


def shown(experience: Experience) -> dict[str, object]:
    """Return the cards as the page may show them. Every text except the user's own words is made here."""
    return {"usable": experience.usable, "cards": [_card(card) for card in experience.cards()]}


def _card(card: Card) -> dict[str, object]:
    verified = card.state == VERIFIED
    names = ", ".join(APPS[app] for app in used_apps(card))
    rows = [("Problem", "I did not understand these words."), ("Cause", "They are your own words, not one of my commands."),
            ("Solution", card.does), ("Application", names or "None"),
            ("Verified", "Yes, it has worked" if verified else "Not yet, or it did not work the last time"), ("Helped", f"{card.helped} times" if card.helped != 1 else "Once")]
    return {"number": card.number, "kind": card.kind, "state": card.state, "title": f"\"{card.said}\"",
            "front": f"What do I do when you say \"{card.said}\"?", "rows": rows, "edit": card.does, "changed": card.changed,
            "history": [(when, _HISTORY[what]) for when, what in reversed(card.history)]}
