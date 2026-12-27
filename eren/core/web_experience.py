"""EREN's experience (Web E1 and L1): what it has learned, and how that is used.

**The user's own words.** A sentence that EREN does not understand can stand for commands that EREN has. The user teaches it, or
EREN asks after a sentence was not understood and the next command worked.

* Only commands that EREN has can be learned (``steps_of``). It is checked when it is learned and again at every use, and the command
  then goes the same way as if the user had written it, with all its questions.
* A sentence that EREN understands itself can never be learned, and one that it understands later counts no more (``is_built_in``).
* Shutdown, sleep, typing a text, removing and renaming files, and numbers of a list cannot be learned.

**Problems of any kind.** The user tells what went wrong and what helped. If a later message describes a similar problem
(``eren.learning.matching``), EREN shows the card, and the AI model gets it as a note.

* A solution is only text. It is never carried out, whatever it says.
* It is verified only when the user says that it worked. What the AI model says never counts.
* What looks like a password or key is not saved.

The user's words are never logged.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from dataclasses import dataclass, replace

from eren.conversation import apps, downloads, files, knowledge, modes, notifications, power, sound, typing, windows
from eren.conversation.control import divide, health_wanted, help_wanted, impossible, interrupted_wanted, is_stop, opens, voice_wish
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
from eren.core.web_research import Research
from eren.engines.apps import APPS
from eren.engines.web import DEFAULT_SITES, WebAction, parse
from eren.memory.commands import parse as parse_memory_command
from eren.learning import habits, matching
from eren.learning.extract import PERFORMANCE, Learner
from eren.learning.memory import DELETED, FULL, GONE, NOT_SAVED, UNREADABLE, Memory
from shared.storage.experience import (
    ATTEMPT,
    CATEGORIES,
    CORRECTED,
    DECLINED,
    FAILED,
    IDEA,
    MADE,
    MARKED_OUTDATED,
    MARKED_REJECTED,
    MOST_SOLUTION,
    MOST_WORDS,
    OUTDATED,
    PROBLEM,
    REJECTED,
    UNRESOLVED,
    UNVERIFIED,
    USED,
    VERIFIED,
    WORDS,
    WORKED,
    Card,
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
NO_MORE = "I have learned what \"{said}\" means, but I cannot do this any more: {does}. You can correct it in Learn, under Flashcards."
NOTHING_YET = "I have learned nothing yet. You can teach me your words. For example: when I say \"work time\", open brave and open notepad."
NOTHING_ABOUT = "I have learned nothing about {name} yet."
FORGET = "Shall I forget what \"{said}\" means? Please answer yes or no."
FORGOTTEN = "I have forgotten it."
KEPT = "All right, I keep it."
NOT_KNOWN = "I have not learned \"{said}\"."
SAVED = "Saved. It counts as verified once it has worked."
REJECTED_CARD = "Rejected. I do not use this card any more."
OUTDATED_CARD = "Marked as outdated. It counts as verified again once it has worked."
NO_SOLUTION_YET = "This card has no solution yet. Please press Correct and write what helped, or tell me: I solved it by ..."
NOTED = "Noted."
PROBLEM_LEARNED = "I have kept this problem and what helps. You find it in Learn, under Flashcards. It counts as verified once you say that it worked."
SOLVED_LEARNED = "I have kept this problem and your solution. You find it in Learn, under Flashcards."
PROBLEM_KNOWN = "I know this problem with this solution already."
HOW_TO_TELL = "Please tell me both parts. For example: Remember this problem: Python says module not found. Solution: activate the .venv first."
TOO_LONG = f"This is too long. A problem can have {MOST_WORDS} characters, and a solution {MOST_SOLUTION}. Nothing was saved."
LOOKS_PRIVATE = "This looks as if it holds a password or key, so I did not save it. Please leave it out."
WHICH_PROBLEM = "I do not know which problem you mean. " + HOW_TO_TELL
ASK_SOLVED = "Shall I remember this?\nProblem: {problem}\nSolution: {solution}\nPlease answer yes or no."
WHICH_FURTHER = "I do not know which problem you mean. Please describe it first, for example: Lumen makes no captions."
WHICH_IDEA = "Which idea helped? Please say for example: idea 1 worked. If it was something else: I solved it by ..."
REMEMBERED = "Next time I do this at once when you say \"{said}\"."
NOT_OPENED = "All right, nothing was opened. Say \"look further\" for the next source."
HABIT = "You have done this on three days: {does}. Shall I make one command of it? Please answer yes or no."
WHICH_WORDS = "Which words shall start it? For example: work time"
YOU_SAID = "You said that it worked"
YOU_SOLVED = "You solved it this way"
MEASURED = "I saw that it worked"
IT_WORKED = "Good. I have noted that this worked: {solution}"
IT_FAILED = "I have noted that this did not help. If you find the solution, tell me: I solved it by ..."
ATTEMPT_NOTED = "I have noted that this did not help: {what}."
SIMILAR = "I know a similar problem: {problem}"
SIMILAR_SECONDS = 1800.0  # so long "that worked" means the card that was shown last
_NOT_SUCCESS = frozenset(("declined", "stopped", "ended early", "still waiting"))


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


def fixed_name(command: str) -> str:
    """Return ``command`` in EREN's own words, or an empty text if it holds anything that the user has chosen freely."""
    if len(steps_of(command)) != 1:
        return ""
    app, heard = apps.understand(command), sound.understand(command)
    if app is not None:
        return f"open {APPS[app.apps[0]].lower()}" if app.kind is apps.WishKind.OPEN and len(app.apps) == 1 else ""
    if heard is not None:
        return {"set": f"set volume to {heard.percent}", "mute": "mute", "unmute": "unmute"}.get(heard.what, "")
    if (mode := modes.understand(command)) in ("gaming", "creation", "normal"):
        return f"{mode} mode"
    if (note := notifications.understand(command)) in ("quiet", "normal"):
        return {"quiet": "quiet mode", "normal": "normal notifications"}[note]
    if (what := downloads.understand(command)) in ("show", "organise"):
        return f"{what} my downloads"
    if (file := files.understand(command)) is not None and file.what in ("workspace", "recent"):
        return "show recent files" if file.what == "recent" else f"open my {file.workspace} workspace".replace("  ", " ")
    if health_wanted(command):
        return "check your health"
    if (web := parse(command)) is not None and web.action is WebAction.OPEN:
        return next((f"open {site.lower()}" for site in DEFAULT_SITES if site.casefold() == web.text.strip(" .!?").casefold()), "")
    return ""


def is_built_in(text: str) -> bool:
    """Whether EREN itself gives ``text`` a meaning, so that no learned one may count."""
    whole = judge(text)
    if whole == "several":  # "open brave and mute", but also "open brave and start the show"
        whole = "" if divide(text, is_step)[1] else whole
    return bool(whole or is_stop(text) or help_wanted(text) or impossible(text) or voice_wish(text) or interrupted_wanted(text)
                or YES.fullmatch(plain(text)) or NO.fullmatch(plain(text)) or parse_memory_command(text) or understand(text))


class Experience(Memory):
    """The memory, and what may be learned."""

    def about(self, said: str) -> Card | None:
        """Return the card for the sentence ``said``, also one that the user has declined."""
        words = plain(said)
        return self.find(lambda card: card.kind == WORDS and card.said == words)

    def learn(self, said: str, does: str, worked: bool) -> str:
        """Keep what the sentence ``said`` stands for; return what to tell the user."""
        said, does = plain(said), _tidy(does)
        if not self.usable:
            return UNREADABLE
        if not LEAST_SAID <= len(said) <= MOST_SAID:
            return LENGTH
        if is_built_in(said):
            return BUILT_IN.format(said=said)
        if not steps_of(does):
            return NOT_ALLOWED.format(most=MOST_STEPS)
        before = self.about(said)
        known = before is not None and before.state != DECLINED
        if before is not None and before.state not in (DECLINED, REJECTED) and before.solution.casefold() == does.casefold():
            return KNOWN.format(said=said, does=does)
        card = before if before is not None else Card(0, WORDS, said, "", category="Your words")
        problem = self.put(replace(card, solution=does, about=_apps_of(does), state=VERIFIED if worked else UNVERIFIED, worked=card.worked + worked),
                           (CORRECTED if known else MADE, ""), *(((WORKED, MEASURED),) if worked else ()))
        return problem or (REPLACED if known else LEARNED).format(said=said, does=does)

    def decline(self, said: str) -> None:
        """The user does not want this sentence to be learned: never ask again."""
        if self.about(said) is None:
            self.put(Card(0, WORDS, plain(said), "", category="Your words", state=DECLINED))

    def keep_problem(self, problem: str, solution: str, cause: str = "", *, category: str = "", solved: bool = False, tried: tuple[str, ...] = (),
                     number: int = 0) -> str:
        """Keep or, with ``number``, correct a problem and what helps; return what to tell. ``solved``: the user says that it worked."""
        problem, cause, solution = " ".join(problem.split()), " ".join(cause.split()), _lines(solution)
        if not problem or not solution or category not in ("", *CATEGORIES):
            return HOW_TO_TELL
        if max(len(problem), len(cause)) > MOST_WORDS or len(solution) > MOST_SOLUTION:
            return TOO_LONG
        if any(map(matching.looks_secret, (problem, cause, solution, *tried))):
            return LOOKS_PRIVATE
        same = self.find(lambda one: one.kind != WORDS and one.number != number and plain(one.said) == plain(problem) and plain(one.solution) == plain(solution))
        if same is not None:
            if not solved and same.state != REJECTED:
                return PROBLEM_KNOWN
            return self.happened(same.number, WORKED, YOU_SOLVED) if solved else self.put(replace(same, state=UNVERIFIED), (CORRECTED, "")) or PROBLEM_LEARNED
        everything = f"{problem} {cause} {solution}"
        card = self.card(number) if number else Card(0, PROBLEM, problem, solution)
        if card is None or card.kind == WORDS:
            return GONE
        changed = replace(card, said=problem, cause=cause, solution=solution, about=matching.about(problem) or matching.about(everything),
                          category=category or matching.category_of(problem))
        if number and changed == card:
            return SAVED
        if number and changed.solution == card.solution:  # only the description has changed, so the evidence still holds
            return self.put(changed, (CORRECTED, "")) or "Saved."
        changed = replace(changed, remedy="", state=VERIFIED if solved else UNVERIFIED, worked=changed.worked + solved)
        events = ((CORRECTED if number else MADE, ""), *((ATTEMPT, _short(one)) for one in tried), *(((WORKED, YOU_SOLVED),) if solved else ()))
        return self.put(changed, *events) or (SOLVED_LEARNED if solved else SAVED if number else PROBLEM_LEARNED)

    def similar(self, text: str) -> Card | None:
        """Return the card whose problem ``text`` describes, the best one, or ``None``."""
        found = [(fit, _RANK[card.state], card.worked - card.failed, card.changed, card.number, card) for card in self.cards()
                 if card.kind != WORDS and not card.key.endswith(f"|{PERFORMANCE}") and card.state in _RANK and (fit := matching.fit(card.said, text))]
        if not found:
            return None
        best = max(found)[0]
        return max((one for one in found if one[0] >= best - 1), key=lambda one: one[1:5])[5]  # among those that fit well, what is proven

    def correct(self, number: int, new: dict[str, str]) -> str:
        """The user corrects a card; return what to tell. ``new``: ``solution``, and for a problem also ``problem``, ``cause``, ``category``."""
        card = self.card(number)
        if card is None:
            return GONE
        if card.kind != WORDS:
            return self.keep_problem(new.get("problem", ""), new.get("solution", ""), new.get("cause", ""), category=new.get("category", ""), number=number)
        does = _tidy(new.get("solution", ""))
        if not steps_of(does):
            return NOT_ALLOWED.format(most=MOST_STEPS)
        if card.solution == does:
            return SAVED
        return self.put(replace(card, solution=does, about=_apps_of(does), state=UNVERIFIED), (CORRECTED, "")) or SAVED

    def mark(self, number: int, what: str) -> str:
        """The user says of a card that it ``worked``, ``failed``, or is ``outdated`` or ``rejected``; return what to tell."""
        card = self.card(number)
        if card is None:
            return GONE
        if what == "worked" and not card.solution:
            return NO_SOLUTION_YET
        if what == "worked":
            return self.happened(number, WORKED, YOU_SAID) or NOTED
        if what == "failed":
            return self.happened(number, FAILED, "You said that it did not help") or NOTED
        state, event, told = {"outdated": (OUTDATED, MARKED_OUTDATED, OUTDATED_CARD), "rejected": (REJECTED, MARKED_REJECTED, REJECTED_CARD)}[what]
        return told if card.state == state else self.put(replace(card, state=state), (event, "")) or told


_RANK = {VERIFIED: 2, UNVERIFIED: 1, OUTDATED: 0, UNRESOLVED: -1}  # a rejected card is never shown again


def ideas_of(message: str) -> list[str]:
    """Return the numbered lines of ``message``."""
    return [line for line in message.splitlines() if line[:1].isdigit() and line[1:3] == ". "]


def _tidy(command: str) -> str:
    return " ".join(command.split()).strip(" .!?,;:")


def _lines(text: str) -> str:
    return "\n".join(line for line in (" ".join(one.split()) for one in text.splitlines()) if line)


def _short(text: str) -> str:
    return " ".join(text.split())[:MOST_WORDS]


def _apps_of(command: str) -> str:
    return ", ".join(dict.fromkeys(APPS[app] for step in steps_of(command) for app in opens(step)))


@dataclass(frozen=True)
class _Question:
    """``said`` shall be learned for ``does``; with ``problem`` it is one, and ``does`` solved it; without ``does``, the card ``number`` shall be forgotten."""

    asked: float
    said: str = ""
    does: str = ""
    worked: bool = False
    number: int = 0
    own_idea: bool = False  # EREN has asked by itself
    opens: tuple[str, str] | None = None  # a page that a yes opens, and what to say then
    habit: bool = False  # ``does`` is what the user does again and again
    problem: bool = False


@dataclass(frozen=True)
class _Trial:
    """A command that is under way, perhaps after a question: it follows a sentence that was not understood, or a card."""

    command: str
    said: str = ""
    card: int = 0
    agreed: bool = False  # the user has said yes to "Did you mean ...?", so it is learned without another question


class ExperienceControl:
    """Answers requests about what EREN has learned, and notices what could be learned. On EREN's request worker only."""

    def __init__(self, experience: Experience, *, learner: Learner | None = None, research: Research | None = None,
                 open_web: Callable[[str, str], AppAnswer] | None = None, show: Callable[[str], None] = lambda _: None, clock: Callable[[], float] = time.monotonic) -> None:
        """``learner`` keeps what EREN learns from its own actions, ``research`` looks further, ``open_web`` opens a page in Brave; ``show`` lets the page show a star of the galaxy."""
        self._learner, self._research, self._open_web = learner, research, open_web
        self._ideas: tuple[tuple[int, tuple[str, ...]], float] | None = None  # the ones that were shown last, and for which card
        self._noted = False  # whether the last thing was a command that is noted for habits
        self._naming: tuple[str, float] | None = None  # the commands for which the user gives the words now
        self.experience = experience
        self._show, self._clock = show, clock
        self._question: _Question | None = None
        self._missed: tuple[str, float] | None = None
        self._trial: _Trial | None = None
        self._told: tuple[str, float] | None = None  # the last problem that the user has described
        self._tried: tuple[str, ...] = ()  # what did not help with it
        self._unsolved = 0  # the card of the last problem, if EREN has met it itself
        self._card: tuple[int, float] | None = None  # the card that was shown last for a similar problem

    def drop(self) -> None:
        """The user has said stop: no question waits, and nothing is noticed."""
        self._question = self._missed = self._trial = self._naming = None

    def cancel(self) -> bool:
        """End the thinking of the AI model about a problem, from any thread."""
        return self._research is not None and self._research.cancel()

    def answer(self, text: str) -> AppAnswer | None:
        """Answer ``text`` if it is about what EREN has learned, or answers a question asked here; otherwise ``None``."""
        question, self._question = self._question, None
        naming, self._naming = self._naming, None
        if naming is not None and self._clock() - naming[1] < QUESTION_SECONDS and (answer := self._named(text, naming[0])) is not None:
            return answer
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
        return card if card is not None and card.state not in (DECLINED, REJECTED) and not is_built_in(text) else None

    def use(self, card: Card, do: Callable[[str], AppAnswer | None]) -> AppAnswer:
        """Do what ``card`` stands for with ``do``, which takes a command as the user would have written it."""
        self._missed, self._trial = None, _Trial(card.solution, card=card.number)
        answer = do(card.solution) if steps_of(card.solution) else None
        return answer or AppAnswer(ResultStatus.UNSUPPORTED, NO_MORE.format(said=card.said, does=card.solution), "not possible any more")

    def declined(self, text: str) -> bool:
        """Whether the user does not want a command to be suggested for ``text``."""
        card = self.experience.about(text)
        return card is not None and card.state in (DECLINED, REJECTED)

    def meant(self, said: str, command: str, yes: bool) -> None:
        """The user has answered "Did you mean ``command``?". A yes is learned as soon as the command has worked (``after``)."""
        if not yes:
            self.experience.decline(said)
        elif LEAST_SAID <= len(plain(said)) <= MOST_SAID:
            self._trial = _Trial(command, said=plain(said), agreed=True)

    def after(self, text: str, answer: AppAnswer | None) -> AppAnswer | None:
        """Look at what came of ``text`` (``None``: nobody understood it). Returns ``answer``, perhaps with a question."""
        if self._learner is not None and (number := self._learner.take_unsolved()) and (card := self.experience.card(number)) is not None:
            self._told, self._tried, self._unsolved = (card.said, self._clock()), (), number  # "I solved it by ..." means this one
        missed, self._missed = self._missed, None
        trial, self._trial = self._trial, None
        if answer is None or answer.reason == "a step":
            self._note_habit("")
            if sounds_like_a_command(text) and self.experience.usable and self.experience.about(text) is None:
                self._missed = (plain(text), self._clock())
            return answer
        if judge(text) or steps_of(text):  # a command of its own, not the answer to a question
            soon = missed is not None and self._clock() - missed[1] < MISSED_SECONDS
            trial = _Trial(text, said=missed[0] if soon and missed is not None else "")
        if trial is None:
            return answer
        if answer.reason.startswith("question"):
            self._trial = trial
            return answer
        if answer.reason in _NOT_SUCCESS:
            return answer
        worked = answer.status is ResultStatus.COMPLETED
        if trial.card:
            self.experience.happened(trial.card, WORKED if worked else FAILED, MEASURED if worked else "")
            return answer
        if not worked:
            return answer
        again = self._note_habit(fixed_name(trial.command))
        if not trial.said:
            return self._offer_habit(answer, again) if again else answer
        if not steps_of(trial.command) or is_built_in(trial.said):
            return answer
        does = " ".join(TO_EREN.sub("", trial.command).split()).strip(" .!?,;:")
        if trial.agreed:
            self.experience.learn(trial.said, does, worked=True)
            card = self.experience.about(trial.said)
            learned = card is not None and card.state == VERIFIED and card.solution == does
            return replace(answer, message=f"{answer.message}\n\n{REMEMBERED.format(said=trial.said)}") if learned else answer
        self._question = _Question(self._clock(), trial.said, does, worked=True, own_idea=True)
        return replace(answer, message=f"{answer.message}\n\n{ASK.format(said=trial.said, does=does)}")

    # -- the parts ---------------------------------------------------------------------------------------------

    def _note_habit(self, command: str) -> tuple[str, ...]:
        """Note a command, or that something else came after one; talking alone writes nothing."""
        if not command and not self._noted:
            return ()
        self._noted = bool(command)
        return habits.series(self.experience, command)

    def _offer_habit(self, answer: AppAnswer, commands: tuple[str, ...]) -> AppAnswer:
        """Ask once whether what the user does again and again shall become one command."""
        does = ", ".join(commands[:-1]) + f" and {commands[-1]}"
        if not steps_of(does) or self.experience.about(f"habit {does}") is not None or self.experience.find(lambda card: card.kind == WORDS and card.solution == does) is not None:
            return answer
        self._question = _Question(self._clock(), f"habit {does}", does, habit=True, own_idea=True)
        return replace(answer, message=f"{answer.message}\n\n{HABIT.format(does=does)}")

    def _named(self, text: str, does: str) -> AppAnswer | None:
        """Take ``text`` as the words for ``does``; ``None`` if it is something else."""
        said = plain(text)
        if NO.fullmatch(said):
            return AppAnswer(ResultStatus.COMPLETED, NOT_LEARNED, "declined")
        if is_built_in(text) or steps_of(text) or "?" in text or not LEAST_SAID <= len(said) <= MOST_SAID or len(said.split()) > 6:
            return None
        return _told(self.experience.learn(said, does, worked=True), "learned")

    def _further(self, wish: ExperienceWish) -> AppAnswer | None:
        """Look further for the card that is named, or for the last problem."""
        number = wish.number or self._unsolved or (self._card[0] if self._card is not None and self._recent(self._card) else 0)
        card = self.experience.card(number) if number else None
        if card is None and not wish.number and self._recent(self._told) and self._told is not None:
            told = self._told[0]
            card = self.experience.find(lambda one: one.kind != WORDS and one.said == told and one.state != DECLINED)
            if card is None:
                self.experience.put(Card(0, PROBLEM, told, "", about=matching.about(told), category=matching.category_of(told), state=UNRESOLVED),
                                    (MADE, ""), *((ATTEMPT, _short(one)) for one in self._tried))
                card = self.experience.find(lambda one: one.kind == PROBLEM and one.said == told)
        if card is None or card.kind == WORDS:
            return _told(WHICH_FURTHER, "further") if wish.must else None
        self._told, self._unsolved, self._card = (card.said, self._clock()), card.number, (card.number, self._clock())
        if self._research is None:
            return None
        answer, opens = self._research.further(card)
        if answer.reason == "further: ideas" and (now := self.experience.card(card.number)) is not None:
            self._ideas = (card.number, self.experience.ideas(now)[-len(ideas_of(answer.message)):]), self._clock()
        if opens is not None:
            self._question = _Question(self._clock(), opens=opens)
        return answer

    def _idea(self, wish: ExperienceWish) -> AppAnswer | None:
        """The user says of an idea that it worked or did not help."""
        if self._ideas is None or not self._recent(self._ideas):
            return None
        number, shown_ones = self._ideas[0]
        card = self.experience.card(number)
        if card is None or not 0 < wish.number <= len(shown_ones):
            return None
        idea = shown_ones[wish.number - 1]
        if wish.what == "failed":
            told = self.experience.put(card, (ATTEMPT, idea))
            return _told(told, "noted") if told else AppAnswer(ResultStatus.COMPLETED, ATTEMPT_NOTED.format(what=idea.rstrip(".")), "attempt")
        told = self.experience.keep_problem(card.said, idea, card.cause, category=card.category, solved=True, number=number)
        self._told, self._tried, self._unsolved, self._ideas = None, (), 0, None
        return _told(told or SOLVED_LEARNED, "kept")

    def _reply(self, question: _Question, yes: bool) -> AppAnswer:
        if question.opens is not None:
            if not yes or self._open_web is None:
                return AppAnswer(ResultStatus.COMPLETED, NOT_OPENED, "declined")
            return self._open_web(*question.opens)
        if question.habit and yes:
            self._naming = question.does, self._clock()
            return AppAnswer(ResultStatus.COMPLETED, WHICH_WORDS, "question: words")
        if question.problem:
            if not yes:
                return AppAnswer(ResultStatus.COMPLETED, NOT_LEARNED, "declined")
            told = self.experience.keep_problem(question.said, question.does, solved=True, tried=self._tried, number=self._unsolved)
            self._told, self._tried, self._unsolved = None, (), 0
            return _told(told or SOLVED_LEARNED, "kept")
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
        if wish.what == "further":
            return self._further(wish)
        if wish.number and wish.what in ("worked", "failed"):
            return self._idea(wish)
        if wish.what in ("problem", "solved", "worked", "failed", "attempt"):
            return self._problem(wish)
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

    def _recent(self, what: tuple[object, float] | None) -> bool:
        return what is not None and self._clock() - what[1] < SIMILAR_SECONDS

    def _problem(self, wish: ExperienceWish) -> AppAnswer | None:
        """Keep a problem, or what the user says about the last one. ``None``: it is about nothing that is known here."""
        if wish.what == "problem":
            return _told(self.experience.keep_problem(wish.said, wish.does, wish.cause), "kept")
        if wish.what == "solved":
            if not self._recent(self._told) or self._told is None:
                return _told(WHICH_PROBLEM, "kept")
            if matching.looks_secret(wish.does):
                return _told(LOOKS_PRIVATE, "kept")
            solution = _lines(wish.does)
            self._question = _Question(self._clock(), self._told[0], solution, problem=True)
            return AppAnswer(ResultStatus.COMPLETED, ASK_SOLVED.format(problem=self._told[0], solution=solution), "question: solved")
        if wish.what == "attempt":
            if not self._recent(self._told):
                return None
            self._tried = (*self._tried, wish.said)[-5:]
            return AppAnswer(ResultStatus.COMPLETED, ATTEMPT_NOTED.format(what=wish.said), "attempt")
        card = self.experience.card(self._card[0]) if self._card is not None and self._recent(self._card) else None
        if card is None:
            return None
        if wish.what == "worked" and not card.solution and self._recent(self._ideas):
            return _told(WHICH_IDEA, "noted")
        self._card = None
        told = self.experience.mark(card.number, wish.what)
        if told != NOTED:
            return _told(told, "noted")
        return AppAnswer(ResultStatus.COMPLETED, IT_WORKED.format(solution=card.solution) if wish.what == "worked" else IT_FAILED, "noted")

    def recall(self, text: str) -> tuple[str, str] | None:
        """``text`` goes to the AI model: return what EREN knows about such a problem, for the user and as a note for the model."""
        if parse_memory_command(text) is not None:
            return None
        if matching.sounds_like_a_problem(text) and not matching.looks_secret(text) and len(text) <= MOST_WORDS:
            self._told, self._tried, self._unsolved = (" ".join(text.split()), self._clock()), (), 0
            self._card = self._ideas = None  # from now on it is about this one
        card = self.experience.similar(text)
        if card is None:
            return None
        self.experience.happened(card.number, USED)
        self._card = card.number, self._clock()
        tried = self.experience.attempts(card)
        parts = [SIMILAR.format(problem=card.said), *([f"Cause: {card.cause}"] if card.cause else []),
                 *([f"{'What helped' if card.state == VERIFIED else 'What may help'}: {card.solution}"] if card.solution else []), *([f"What did not help: {'; '.join(tried)}"] if tried else [])]
        if not card.solution:
            end = "I have no solution yet. If you find it, tell me: I solved it by ..."
            self._told, self._unsolved, self._card = (card.said, self._clock()), card.number, None
            return "\n".join((*parts, end)), "\n".join((*parts, "State: no solution is known yet"))
        end = {VERIFIED: "Verified", OUTDATED: "Outdated"}.get(card.state, "Not verified yet")
        return ("\n".join((*parts, f"{end}. {_times(card)} Tell me \"that worked\" or \"that did not help\".")), "\n".join((*parts, f"State: {end}")))

    def _about(self, wish: ExperienceWish) -> AppAnswer | None:
        found = apps.named(wish.said)
        if len(found) != 1:
            if not wish.must:
                return None  # "what do you know about cats" is conversation
            words = plain(wish.said)
            return self._list(tuple(card for card in self.experience.cards() if words in f"{card.said} {card.solution} {card.cause}".casefold()),
                              NOTHING_ABOUT.format(name=f"\"{words}\""))
        return self._list(tuple(card for card in self.experience.cards() if APPS[found[0]] in card.about.split(", ")), NOTHING_ABOUT.format(name=APPS[found[0]]))

    def _list(self, cards: tuple[Card, ...], nothing: str) -> AppAnswer:
        if not cards:
            return AppAnswer(ResultStatus.COMPLETED, nothing, "experience: nothing")
        self._show(STAR)
        lines = [f"\"{card.said}\": {card.solution} ({_STATE[card.state].lower()})" for card in cards[:MOST_TOLD]]
        more = [f"And {len(cards) - MOST_TOLD} more."] if len(cards) > MOST_TOLD else []
        return AppAnswer(ResultStatus.COMPLETED, "\n".join(("I have learned:", *lines, *more)), "experience: list")


_GOOD = tuple(text.split("{")[0] for text in (LEARNED, REPLACED, FORGOTTEN, "I know that already", PROBLEM_LEARNED, SOLVED_LEARNED, PROBLEM_KNOWN, NOTED))


def _told(message: str, reason: str) -> AppAnswer:
    if message.startswith(_GOOD):
        return AppAnswer(ResultStatus.COMPLETED, message, reason)
    return AppAnswer(ResultStatus.UNSUPPORTED, message, f"not {reason}" if not reason.startswith("not") else reason)


_STATE = {UNRESOLVED: "Unresolved", VERIFIED: "Verified", UNVERIFIED: "Not verified", OUTDATED: "Outdated", REJECTED: "Rejected"}
_HISTORY = {MADE: "Learned", WORKED: "Worked", FAILED: "Did not work", CORRECTED: "Corrected by you", USED: "Shown for a similar problem", ATTEMPT: "Did not help", IDEA: "Idea of the local AI, not proven",
            MARKED_OUTDATED: "Marked as outdated by you", MARKED_REJECTED: "Rejected by you"}


def _times(card: Card) -> str:
    all_of_them = card.worked + card.failed
    return f"Worked {card.worked} of {all_of_them} time{'s' if all_of_them != 1 else ''}." if all_of_them else "Not tried yet."


def is_workflow(card: Card) -> bool:
    """Whether ``card`` does several things after one another."""
    return card.kind == WORDS and len(steps_of(card.solution)) > 1


def changed_by_page(experience: Experience, what: str) -> str:
    """Do what the page asks for: ``add {...}``, ``correct 12 {...}``, ``delete 12`` or ``worked``, ``failed``, ``outdated``, ``rejected 12``.

    Raises:
        ValueError: If it is nothing of that.
    """
    verb, _, rest = what.partition(" ")
    if verb == "add":
        new = _fields(rest)
        return experience.keep_problem(new.get("problem", ""), new.get("solution", ""), new.get("cause", ""), category=new.get("category", ""))
    number, _, content = rest.partition(" ")
    if not (number.isascii() and number.isdigit() and 0 < len(number) < 10):
        raise ValueError("no card")
    if verb == "correct":
        return experience.correct(int(number), _fields(content))
    if content or verb not in ("delete", "worked", "failed", "outdated", "rejected"):
        raise ValueError("nothing that can be done")
    return experience.delete(int(number)) if verb == "delete" else experience.mark(int(number), verb)


def _fields(content: str) -> dict[str, str]:
    data = json.loads(content)
    if not isinstance(data, dict) or not set(data) <= {"problem", "cause", "solution", "category"} or not all(isinstance(text, str) for text in data.values()):
        raise ValueError("not the parts of a card")
    return data


def shown(experience: Experience) -> dict[str, object]:
    """Return the cards as the page may show them. Every text except the user's own words is made here."""
    cards = experience.cards()
    return {"usable": experience.usable, "categories": list(CATEGORIES), "numbers": {
        "cards": len(cards), "verified": sum(card.state == VERIFIED for card in cards), "workflows": sum(map(is_workflow, cards)),
        "review": sum(card.state in (UNVERIFIED, OUTDATED, UNRESOLVED) for card in cards)}, "cards": [_card(experience, card) for card in cards]}


def _card(experience: Experience, card: Card) -> dict[str, object]:
    words = card.kind == WORDS
    tried, ideas = experience.attempts(card), experience.ideas(card)
    evidence = next((f"{event.note}, last time" for event in reversed(card.events) if event.what == WORKED), "") if card.state == VERIFIED else ""
    rows = [("Problem", "I did not understand these words." if words else card.said),
            ("Cause", "They are your own words, not one of my commands." if words else card.cause or "Not proven"),
            *((("Did not help", "\n".join(tried)),) if tried else ()), *((("Ideas, not proven", "\n".join(ideas)),) if ideas and card.state != VERIFIED else ()), ("Solution", card.solution or "None yet"), ("Program", (card.about or "None") + (f", version {card.version}" if card.version else "")),
            ("Evidence", evidence or "None yet"), ("Result", _times(card))]
    return {"number": card.number, "kind": card.kind, "workflow": is_workflow(card), "category": card.category, "state": card.state, "label": _STATE[card.state],
            "title": f"\"{card.said}\"" if words else card.said, "front": f"What do I do when you say \"{card.said}\"?" if words else card.said, "rows": rows,
            "fields": {"problem": card.said, "cause": card.cause, "solution": card.solution, "category": card.category}, "changed": card.changed,
            "history": [(event.when, _HISTORY[event.what] + (f": {event.note}" if event.note else "")) for event in reversed(card.events)]}
