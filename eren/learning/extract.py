"""Make cards from what EREN has measured (Web L2): fixed rules, no model.

* A step that helped makes a verified card, with the measured time as evidence. "Once more" is different: a repetition that helped can
  be chance, so it makes a card only after three times in 30 days.
* The same problem always changes the same card. A proven step that fails is not proven any more.
* Another version of the program makes a card outdated until it has worked again.
* If nothing helped, the card says "unresolved" and keeps what was tried.
* A card that the user has rejected is left alone.

Only fixed names, numbers and times get in here.
"""

from __future__ import annotations

import threading
from dataclasses import replace

from eren.learning.memory import Memory
from eren.learning.operations import NO_CAUSE, Operation, Step
from shared.storage.experience import (
    ATTEMPT,
    FAILED,
    MADE,
    OUTDATED,
    OWN,
    REJECTED,
    UNRESOLVED,
    UNVERIFIED,
    VERIFIED,
    WORKED,
    Card,
)

OFTEN = 3  # so often "once more" must have helped
OFTEN_SECONDS = 30 * 86400.0
IN_A_ROW = 2  # so often a step may fail before it is left out
SLOWER = " It took {seconds} seconds, longer than usual. I have learned that."
SOLVED = " There was a problem ({problem}). This helped: {words}. I have learned that."
SECOND_TRY = " It worked at the second try."
USED = " I used my experience: {words}."
NOT_SOLVED = " {checked}The cause is not known. If you find the solution, tell me: I solved it by ..."
SLOW = " That took {now} seconds; usually it takes {usual}."
PERFORMANCE = "performance"  # ends the key of a card about how long something takes
ENOUGH, MOST_COMPARED = 5, 20  # measurements
MUCH, LEAST_MORE = 2.0, 5.0  # so much longer than usual is worth a word: times, and seconds
KNOWN_UNSOLVED = " I know this problem, but no solution yet. {checked}If you find one, tell me: I solved it by ..."


class Learner:
    """Keeps what the monitor sees. ``last_unsolved`` is the number of the card that was made last without a solution."""

    def __init__(self, memory: Memory) -> None:
        self.memory = memory
        self.last_unsolved = 0
        self._guard = threading.Lock()

    @property
    def ready(self) -> bool:
        """Whether something can be learned."""
        return self.memory.usable

    def case(self, engine: str, action: str, about: Operation) -> Case:
        """Return what is known about one action, for as long as it takes."""
        return Case(self, f"{engine}|{action}|{about.subject}", about)

    def take_unsolved(self) -> int:
        """Return the number of the last card without a solution, once."""
        with self._guard:
            number, self.last_unsolved = self.last_unsolved, 0
            return number


class Case:
    """One action and its cards."""

    def __init__(self, learner: Learner, key: str, about: Operation) -> None:
        self._learner, self._memory, self._key, self._about = learner, learner.memory, key, about
        self._version = about.version()[:60]

    def _card(self, problem: str) -> Card | None:
        key = f"{self._key}|{problem}"
        return self._memory.find(lambda card: card.kind == OWN and card.key == key)

    def is_known(self, step: str) -> bool:
        """Whether ``step`` is proven to be needed for this action."""
        return self._memory.find(lambda card: card.kind == OWN and card.key.startswith(self._key + "|") and card.remedy == step
                                 and card.state in (VERIFIED, OUTDATED)) is not None

    def seconds(self, problem: str, step: str) -> float:
        """Return how long it took when ``step`` helped, or 0."""
        card = self._card(problem)
        return card.seconds if card is not None and card.remedy == step else 0.0

    def in_order(self, problem: str, steps: tuple[Step, ...]) -> tuple[Step, ...]:
        """Return the steps that are worth a try, the proven one first."""
        card = self._card(problem)
        if card is None:
            return steps
        useless = {step.name for step in steps if self._failed_in_a_row(card, step) >= IN_A_ROW} if card.version == self._version else set()
        return tuple(sorted((step for step in steps if step.name not in useless), key=lambda step: step.name != card.remedy))

    def went_well(self, first: list[Step], seconds: float) -> str:
        """The action has worked at once; ``first`` is what was provided before because of experience. Return what to tell."""
        slow = self._compared(seconds) if self._about.lasts and not first else ""
        self._memory.measure(self._key, "completed", helped=first[0].name if first else "", seconds=seconds, version=self._version)
        for step in first:
            card = self._memory.find(lambda card: card.kind == OWN and card.key.startswith(self._key + "|") and card.remedy == step.name)  # noqa: B023
            if card is not None:
                self._memory.put(replace(card, state=VERIFIED, worked=card.worked + 1, version=self._version), (WORKED, "Provided before, and it worked at once"))
        return USED.format(words=", ".join(step.words for step in first)) if first else slow

    def solved(self, problem: str, step: Step, useless: tuple[Step, ...], seconds: float) -> str:
        """``step`` has helped, after those that did not. Return what to tell."""
        self._memory.measure(self._key, "completed", problem, step.name, seconds, self._version)
        card = self._card(problem)
        if card is not None and card.state == REJECTED:
            return ""
        known = card is not None and card.remedy == step.name and card.state in (VERIFIED, OUTDATED)
        if not step.lasting and not known:
            times = [one for one in self._memory.measured(self._key, OFTEN_SECONDS) if one.problem == problem and one.helped == step.name]
            if len(times) < OFTEN:
                return SECOND_TRY
        whole = max(1, round(seconds))
        new = card if card is not None else self._new(problem)
        self._memory.put(replace(new, solution=_sentence(step.words), cause="" if step.cause == NO_CAUSE else step.cause.format(seconds=whole), remedy=step.name, state=VERIFIED,
                                 worked=new.worked + 1, version=self._version, seconds=max(seconds, new.seconds) if known else seconds),
                         *(((MADE, ""),) if card is None else ()), *((ATTEMPT, one.words) for one in useless), (WORKED, f"I measured it: {whole} seconds"))
        if known:
            return USED.format(words=step.words)
        return SLOWER.format(seconds=whole) if "{seconds}" in step.cause else SOLVED.format(problem=_small(self._about.problems[problem]), words=step.words)

    def unresolved(self, problem: str, tried: tuple[Step, ...], seconds: float) -> str:
        """Nothing has helped. Return an honest report."""
        self._memory.measure(self._key, "failed", problem, "", seconds, self._version)
        card = self._card(problem)
        checked = f"What I tried: {', '.join(step.words for step in tried)}. " if tried else ""
        if card is not None and card.state == REJECTED:
            return ""
        attempts = tuple((ATTEMPT, step.words) for step in tried)
        if card is None:
            self._memory.put(replace(self._new(problem), state=UNRESOLVED, failed=1, version=self._version), (MADE, ""), *attempts)
        else:
            state = card.state if card.state == UNRESOLVED or not card.solution else OUTDATED if card.version != self._version and card.version else UNVERIFIED
            self._memory.put(replace(card, state=state, failed=card.failed + 1, version=self._version), *attempts, (FAILED, "I did not see that it worked"))
        now = self._card(problem)
        self._learner.last_unsolved = now.number if now is not None else 0
        if card is not None and card.state == UNRESOLVED:
            return KNOWN_UNSOLVED.format(checked=checked)
        return NOT_SOLVED.format(checked=checked)

    # -- the parts ---------------------------------------------------------------------------------------------

    def _compared(self, seconds: float) -> str:
        """Compare with how long it took before, and keep what is usual. Only numbers: why it was slow is not known."""
        before = sorted(one.seconds for one in self._memory.measured(self._key, OFTEN_SECONDS) if one.outcome == "completed" and not one.problem)[-MOST_COMPARED:]
        if len(before) < ENOUGH:
            return ""
        usual = max(1, round(before[len(before) // 2]))
        card, solution = self._card(PERFORMANCE), f"Usually {usual} second{'s' if usual > 1 else ''}, from {before[0]:.0f} to {before[-1]:.0f}"
        if card is None or (card.state != REJECTED and card.seconds != usual):
            new = card if card is not None else Card(0, OWN, f"How long {self._about.about} needs to open", "", about=self._about.about, category=self._about.category, key=f"{self._key}|{PERFORMANCE}")
            self._memory.put(replace(new, solution=solution, state=VERIFIED, seconds=float(usual), version=self._version, worked=max(new.worked, 1)),
                             *(((MADE, ""),) if card is None else ()), (WORKED, f"I measured it {len(before)} times"))
        return SLOW.format(now=round(seconds), usual=usual) if seconds > usual * MUCH and seconds - usual > LEAST_MORE else ""

    def _new(self, problem: str) -> Card:
        return Card(0, OWN, self._about.problems[problem], "", about=self._about.about, category=self._about.category, key=f"{self._key}|{problem}")

    @staticmethod
    def _failed_in_a_row(card: Card, step: Step) -> int:
        count = 0
        for event in reversed(card.events):
            if event.what == WORKED:
                break
            count += event.what == ATTEMPT and event.note == step.words
        return count


def _sentence(words: str) -> str:
    return words[:1].upper() + words[1:]


def _small(words: str) -> str:
    return words.rstrip(".")
