"""The briefing on Home, and the user's plan with its steps (Web EH-2).

At the start EREN tells what is unfinished, or asks for the plans. A goal in everyday words becomes a plan with a few steps, each in one workspace; the
local AI only splits it. **Only a yes keeps the plan, and only a yes goes to the workspace of a step**, where the same conversation goes on. No step is ever
done as a command: for a program EREN asks whether to begin, and then makes its usual plan, which needs a yes as well. Only the user says that a step is done.

``answer`` is called on EREN's request worker and never waits for the AI. Goals, steps and names are in no log and in no mission.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any, Protocol

from eren.ai import plans as ai_words
from eren.ai.web import Asked
from eren.conversation.home import PLACES, PlanWish, goal_in, no_plans, plan_wish
from eren.conversation.programs import more_about_it, understand
from eren.core.contracts import ResultStatus
from eren.core.web_apps import NO, TO_EREN, YES, AppAnswer
from eren.core.web_mission_view import DONE, FAILED, shown
from eren.core.web_places import PlaceControl
from eren.core.web_steps import is_step
from eren.execution.history import HISTORY_LIMIT
from eren.execution.mission_manager import MissionManager
from shared.storage.plans import Kept, PlanStep, PlanStore, UserPlan

_LOGGER = logging.getLogger(__name__)

QUESTION_SECONDS = 1800.0
DAY = 86400.0
MOST_FAILED = 3  # kinds of work that are named
THINK_SECONDS = 120.0
TRIES = 3  # while the AI is still busy with something else

GREETING = "{greeting}. KYRON is ready."
NOTHING_OPEN = "Nothing is unfinished."
YOUR_PLANS = "What are your plans for today?"
WHAT_GOAL = "What do you want to do? Tell me in your own words, and I split it into steps."
PLAN = "This is my plan for \"{name}\":\n{steps}\n{more}Shall I keep it? Please answer yes or no, or tell me what should be different."
REPLACES = "It takes the place of your plan \"{name}\", which still has open steps.\n"
NOT_KEPT = "All right, I keep no plan."
KEPT = "I have kept the plan."
SHOWN = "Your plan \"{name}\":\n{steps}"
SWITCH = "Can we switch to {place} for step {number}: {what}? Please answer yes or no."
GO_ON = "Shall we go on with step {number}: {what}? Please answer yes or no."
STAY = "All right, we stay here. Say \"go on with my plan\" when you want to."
THERE = "We are in {place} now. "
STEP = "Step {number}: {what}."
BEGIN = "Shall I begin with it? Please answer yes or no."
NOT_BEGUN = "All right, I do not begin. Tell me when, or what should be different. When this step is done, say \"step done\"."
HOW = {
    "home": "We can do this here in our conversation.",
    "create": "The editing is yours, in your own program. I can help: say \"open OpenShot\" or \"show recent videos\".",
    "develop": "Tell me what I should write or change.",
    "record": "The recording is yours. I can help: say \"open OBS\".",
    "learn": "Say \"show my references\" to see what you have collected.",
    "projects": "Say \"show recent files\" or \"show my programs\".",
    "system": "Say \"show my downloads\" or \"check your health\".",
    "outside": "This one is yours, outside of KYRON.",
}
SAY_DONE = "When it is done, say \"step done\"."
IS_IT_DONE = "Is step {number} of your plan done with this? Please try it first, and then answer yes or no."
ASK_DONE = "Is step {number} done: {what}? Please answer yes or no."
NOT_YET = "All right, step {number} stays open. Tell me what is still missing."
STEP_DONE = "Step {number} is done."
STEP_SKIPPED = "Step {number} is left out."
STEP_OPEN = "Step {number} is open again."
FINISHED = "Your plan \"{name}\" is finished. What do you want to do next?"
NO_PLAN = "There is no plan now. Tell me what you want to do, for example: make a plan to record a video about my game."
NO_STEP = "Your plan has no step {number}."
DELETE = "Shall I delete your plan \"{name}\"? Your files and programs stay. Please answer yes or no."
DELETED = "Your plan is deleted."
STAYS = "All right, your plan stays."
CHANGE_HOW = "What should be different? Say for example: change the plan: without the thumbnail."
REST = "All right. I am here when you need me."
NO_AI = "The local AI cannot be used now, so I could not make a plan. Please try again soon, or check my health in System."
GAMING = "Gaming Mode is on, and making a plan needs the graphics card. Say \"normal mode\" first."
NO_USE = "I could not make a plan of this. Please say it in a simpler way."
STOPPED = "I stopped. No plan was made."
NOT_SAVED = "I could not save the plan, so it is as before."
UNREADABLE = "Your plan cannot be read now. Nothing was changed. Please try again."
_DIFFERENT = re.compile(r"(?:and |but |please |also |no[ ,]+)*(?:without|with|but|also|add|remove|leave out|drop|skip|instead|first|then|after|before|step \d|the (?:first|second|third|fourth|fifth|sixth|last) step|"
                        r"make (?:it|step|the)|change|replace|put|move|swap|i (?:do not|don't|also|only|already)|not )\b.+", re.IGNORECASE | re.DOTALL)  # what changes a plan that waits for a yes
_MARKS = {"open": "\u2610", "done": "\u2611", "skipped": "\u2013"}

Job = Callable[[], AppAnswer]


@dataclass(frozen=True)
class Begin:
    """The user has said yes: hand this wish for a program to the part that writes programs, as if they had written it."""

    wish: str


@dataclass(frozen=True)
class _Question:
    """What a yes does: ``keep`` the plan, ``switch`` to a step or ``go on`` with it, ``begin`` it, it is ``done``, or ``delete`` the plan."""

    what: str
    asked: float
    number: int = 0
    plan: UserPlan | None = None


class Thinks(Protocol):
    """What is needed of the AI service."""

    def think(self, question: str, form: dict[str, object], coding: bool, may_ask: Callable[[], bool], limit: float) -> tuple[Asked, str]: ...

    def stop_check(self) -> None: ...


class PlanControl:
    """The briefing and the plan. Safe to use from several threads."""

    def __init__(self, store: PlanStore, places: PlaceControl, ai: Thinks | None, gaming: Callable[[], bool], *, missions: MissionManager | None = None,
                 interrupted: Callable[[], bool] = lambda: False, shared: Callable[[], int] = lambda: 0, clock: Callable[[], float] = time.monotonic,
                 now: Callable[[], float] = time.time) -> None:
        """``interrupted``: whether KYRON ended before work was finished. ``shared``: how many files wait in the Shared Workspace."""
        self._store, self._places, self._ai, self._gaming = store, places, ai, gaming
        self._missions, self._interrupted, self._shared, self._clock, self._now = missions, interrupted, shared, clock, now
        self._guard = threading.RLock()
        self._question: _Question | None = None
        self._asked_for_plans: float | None = None  # "What are your plans?" was the last thing EREN has said
        self._active = 0  # the step at which the user works since this start
        self._begun = False  # EREN has begun it, so it asks at the end
        self._program: tuple[str, str] | None = None  # that could not be finished; also after it was told
        self._stop = threading.Event()
        self._working = False
        self.step = ""  # for the page

    # -- for the facade ------------------------------------------------------------------------------------------------

    def cancel(self) -> bool:
        """The user has said stop, from any thread."""
        if not self._working:
            return False
        self._stop.set()
        if self._ai is not None:
            self._ai.stop_check()
        return True

    def drop_question(self) -> None:
        """Another part of EREN has taken the message."""
        with self._guard:
            self._question = None

    def briefing(self, greeting: str = "", *, start: bool = False) -> AppAnswer:
        """Say what is unfinished, or ask for the plans. ``start``: KYRON has just started."""
        try:
            kept = self._store.load()
        except OSError as error:
            _LOGGER.error("The plan cannot be read (%s).", type(error).__name__)
            return _said(f"{GREETING.format(greeting=greeting)}\n{YOUR_PLANS}" if start else UNREADABLE, "unreadable")
        self._program = kept.program or self._program
        lines = [GREETING.format(greeting=greeting)] if start else []
        lines += self._unfinished(kept, max(kept.told, self._now() - 7 * DAY) if start and kept.told else self._now() - DAY)
        if start:
            self._keep(program=None, told=self._now())
        number = _next(kept.plan)
        with self._guard:
            if kept.plan is not None and number:
                done = sum(one.state != "open" for one in kept.plan.steps)
                lines.append(f"Your plan \"{kept.plan.name}\": {done} of {len(kept.plan.steps)} steps {'is' if done == 1 else 'are'} done.")
                lines.append(self._ask_for(kept.plan, number))
                return _said("\n".join(lines), "question: go on")
            if len(lines) == (1 if start else 0):
                lines.append(NOTHING_OPEN)
            self._asked_for_plans = self._clock()
        return _said("\n".join((*lines, YOUR_PLANS)), "briefing")

    def program(self, name: str, wish: str) -> None:
        """EREN begins to write a program, or, with empty texts, it is finished or no longer wanted."""
        self._program = (name, wish) if name else None
        self._keep(program=self._program)

    def after(self, answer: AppAnswer) -> AppAnswer:
        """EREN has written what was a step of the plan: ask whether the step is done."""
        with self._guard:
            if not self._begun or answer.reason != "ready":
                return answer
            self._begun = False
            self._question = _Question("done", self._clock(), self._active)
            return replace(answer, message=f"{answer.message}\n{IS_IT_DONE.format(number=self._active)}")

    def answer(self, text: str) -> AppAnswer | Job | Begin | None:
        """Answer ``text``, return what has to be done for it beside everything else, or ``None`` if it is about no plan."""
        with self._guard:
            question, self._question = self._question, None
            asked, self._asked_for_plans = self._asked_for_plans, None
        try:
            if question is not None and self._clock() - question.asked < QUESTION_SECONDS:
                short = TO_EREN.sub("", " ".join(text.split())).strip(" .!?")
                if YES.fullmatch(short):
                    return self._yes(question)
                if NO.fullmatch(short):
                    return self._no(question)
                if question.what == "keep" and question.plan is not None and not is_step(text):
                    wish = plan_wish(text)
                    if more := more_about_it(text) or (wish.text if wish is not None and wish.what == "change" else "") or (
                            " ".join(text.split()) if _DIFFERENT.fullmatch(text.strip()) and "?" not in text else ""):
                        return self._begin(f"{question.plan.goal}. {more}")
            wish = plan_wish(text)
            if wish is not None:
                return self._wish(wish)
            if asked is not None and self._clock() - asked < QUESTION_SECONDS:
                if no_plans(text):
                    return _said(REST, "no plans")
                if is_step(text) or understand(text) is not None:
                    self._asked_for_plans = asked  # a command in between
                elif goal := goal_in(text):
                    return self._begin(goal)
            return None
        except OSError as error:
            _LOGGER.error("The plan cannot be read or saved (%s).", type(error).__name__)
            return _no(UNREADABLE, "unreadable")

    # -- the parts, on the request worker ------------------------------------------------------------------------------

    def _yes(self, question: _Question) -> AppAnswer | Begin:
        if question.what == "keep":
            assert question.plan is not None
            if not self._keep(plan=question.plan):
                return _no(NOT_SAVED, "not saved")
            self._active, self._begun = 0, False
            return self._ask_next(KEPT, question.plan)
        plan = self._store.load().plan
        if plan is None or question.number > len(plan.steps):
            return _no(NO_PLAN, "no plan")
        if question.what == "delete":
            return self._save(None, DELETED, "deleted")
        if question.what == "done":
            return self._mark(plan, question.number, "done")
        if question.what == "begin":
            self._begun = True
            return Begin(plan.steps[question.number - 1].what)
        return self._arrive(plan, question.number)

    def _no(self, question: _Question) -> AppAnswer:
        told = {"keep": NOT_KEPT, "delete": STAYS, "done": NOT_YET, "begin": NOT_BEGUN}.get(question.what, STAY)
        return _said(told.format(number=question.number), "declined")

    def _wish(self, wish: PlanWish) -> AppAnswer | Job | Begin | None:
        if wish.what == "brief":
            return self.briefing()
        if wish.what == "new":
            if wish.text:
                return self._begin(wish.text)
            with self._guard:
                self._asked_for_plans = self._clock()
            return _said(WHAT_GOAL, "asks for the goal")
        if wish.what == "again":
            known = self._program
            return Begin(known[1]) if known is not None and known[0].casefold() == wish.text.casefold() else None
        plan = self._store.load().plan
        if plan is None:
            return _no(NO_PLAN, "no plan") if wish.what in ("show", "go on", "delete", "change") else None  # the rest can be meant otherwise
        number = wish.number or self._active or _next(plan)
        if wish.what in ("done", "not done", "skip") and not 0 < number <= len(plan.steps):
            return _no(NO_STEP.format(number=number), "no such step")
        if wish.what == "show":
            return self._ask_next(SHOWN.format(name=plan.name, steps=_listed(plan)), plan)
        if wish.what == "go on":
            return self._ask_next("", plan)
        if wish.what == "next":
            return self._ask("done", self._active, ASK_DONE.format(number=self._active, what=plan.steps[self._active - 1].what)) if self._is_active(plan) else self._ask_next("", plan)
        if wish.what == "perhaps done":
            return self._mark(plan, number, "done") if self._is_active(plan) else None
        if wish.what in ("done", "skip", "not done"):
            return self._mark(plan, number, {"done": "done", "skip": "skipped"}.get(wish.what, "open"))
        if wish.what == "delete":
            return self._ask("delete", 0, DELETE.format(name=plan.name))
        return self._begin(f"{plan.goal}. {wish.text}") if wish.text else _said(CHANGE_HOW, "change how")

    def _is_active(self, plan: UserPlan) -> bool:
        return 0 < self._active <= len(plan.steps) and plan.steps[self._active - 1].state == "open"

    def _mark(self, plan: UserPlan, number: int, state: str) -> AppAnswer:
        steps = tuple(replace(one, state=state) if at == number else one for at, one in enumerate(plan.steps, 1))
        plan = replace(plan, steps=steps)
        told = {"done": STEP_DONE, "skipped": STEP_SKIPPED}.get(state, STEP_OPEN).format(number=number)
        if not self._keep(plan=plan if _next(plan) else None):
            return _no(NOT_SAVED, "not saved")
        if number == self._active:
            self._active, self._begun = 0, False
        return self._ask_next(told, plan)

    def _save(self, plan: UserPlan | None, told: str, reason: str) -> AppAnswer:
        if not self._keep(plan=plan):
            return _no(NOT_SAVED, "not saved")
        self._active, self._begun = 0, False
        return _said(told, reason)

    def _ask_next(self, lead: str, plan: UserPlan) -> AppAnswer:
        """Ask whether to go to the next open step, or say that the plan is finished."""
        number = _next(plan)
        with self._guard:
            if not number:
                self._asked_for_plans = self._clock()
                return _said(f"{lead} {FINISHED.format(name=plan.name)}".strip(), "finished")
            return _said("\n".join(filter(None, (lead, self._ask_for(plan, number)))), "question: go on")

    def _ask_for(self, plan: UserPlan, number: int) -> str:
        step = plan.steps[number - 1]
        there = step.where == "outside" or step.where == self._places.at.place
        self._question = _Question("go on" if there else "switch", self._clock(), number)
        return (GO_ON if there else SWITCH).format(place=PLACES.get(step.where, ""), number=number, what=step.what)

    def _arrive(self, plan: UserPlan, number: int) -> AppAnswer:
        """The user has said yes: go to the workspace of the step, and tell how to do it."""
        step = plan.steps[number - 1]
        lead = ""
        if step.where in PLACES and step.where != self._places.at.place:
            self._places.go(step.where)
            lead = THERE.format(place=PLACES[step.where])
        self._active, self._begun = number, False
        lead += STEP.format(number=number, what=step.what)
        wish = understand(step.what)
        if step.where == "develop" and wish is not None and wish.what == "new":
            return self._ask("begin", number, f"{lead}\n{BEGIN}")
        return _said(f"{lead}\n{HOW[step.where]}\n{SAY_DONE}", "at a step")

    def _ask(self, what: str, number: int, told: str) -> AppAnswer:
        with self._guard:
            self._question = _Question(what, self._clock(), number)
        return _said(told, f"question: {what}")

    def _keep(self, **changes: Any) -> bool:
        """Change only this in what is kept; several threads may do so."""
        try:
            with self._guard:
                self._store.save(replace(self._store.load(), **changes))
        except OSError as error:
            _LOGGER.error("The plan cannot be saved (%s).", type(error).__name__)
            return False
        return True

    def _unfinished(self, kept: Kept, since: float) -> list[str]:
        lines = []
        if self._interrupted():
            lines.append("KYRON ended before some work was finished. Say \"what was interrupted\" to hear more.")
        if failed := self._failed(since):
            lines.append(f"This did not work: {', '.join(failed[:MOST_FAILED])}{' and more' if len(failed) > MOST_FAILED else ''}. Mission Center shows why.")
        if self._program is not None:
            lines.append(f"The program \"{self._program[0]}\" is not finished. Say \"try {self._program[0]} again\".")
        if waiting := self._shared():
            lines.append(f"{waiting} new file{'s wait' if waiting > 1 else ' waits'} in the Shared Workspace. Say \"take my shared files\".")
        return lines

    def _failed(self, since: float) -> list[str]:
        """Return the kinds of work that have failed since then and have not worked later. Only names that the core has made."""
        if self._missions is None:
            return []
        found: list[str] = []
        settled: set[str] = set()
        ended = shown(self._missions.view(HISTORY_LIMIT))["ended"]
        for one in ended if isinstance(ended, list) else ():  # the newest first
            what = str(one["what"])
            if one["began"] < since:
                break
            if one["result"] == DONE:
                settled.add(what)
            elif one["result"] == FAILED and what not in settled and what not in found:
                found.append(what)
        return found

    # -- the job, on the thread of the AI's answers -----------------------------------------------------------------------

    def _begin(self, goal: str) -> AppAnswer | Job:
        if self._gaming():
            return _no(GAMING, "gaming mode")
        if self._ai is None:
            return _no(NO_AI, "no ai")
        self._stop = threading.Event()
        self._working, self.step = True, "Making a plan"
        return lambda: self._made(goal)

    def forget_job(self) -> None:
        """A job that was given is not done any more, because EREN stops."""
        self._working, self.step = False, ""

    def _made(self, goal: str) -> AppAnswer:
        """Let the AI split the goal, and ask whether to keep the plan."""
        assert self._ai is not None
        try:
            for _ in range(TRIES):
                if self._stop.is_set():
                    return AppAnswer(ResultStatus.UNSUPPORTED, STOPPED, "stopped")
                asked, answer = self._ai.think(ai_words.question(goal), ai_words.FORM, False, lambda: not self._gaming(), THINK_SECONDS)
                if asked is not Asked.BUSY:
                    break
                self._stop.wait(1.0)
            if asked is Asked.STOPPED or self._stop.is_set():
                return AppAnswer(ResultStatus.UNSUPPORTED, STOPPED, "stopped")
            if asked is not Asked.ANSWERED:
                return _no(NO_AI, "no ai")
            plan = ai_words.plan_in(answer, goal)
            if plan is None:
                return _no(NO_USE, "not usable")
            before = self._store.load().plan
        except OSError as error:
            _LOGGER.error("The plan cannot be read (%s).", type(error).__name__)
            return _no(UNREADABLE, "unreadable")
        finally:
            self.forget_job()
        done = {one.what.casefold(): one.state for one in before.steps} if before is not None else {}
        plan = replace(plan, steps=tuple(replace(one, state=done.get(one.what.casefold(), "open")) for one in plan.steps))
        more = REPLACES.format(name=before.name) if before is not None and _next(before) else ""
        with self._guard:
            self._question = _Question("keep", self._clock(), plan=plan)
        return _said(PLAN.format(name=plan.name, steps=_listed(plan), more=more), "question: keep")


def _next(plan: UserPlan | None) -> int:
    """Return the number of the first open step, or 0."""
    return next((at for at, one in enumerate(plan.steps, 1) if one.state == "open"), 0) if plan is not None else 0


def _listed(plan: UserPlan) -> str:
    def line(at: int, one: PlanStep) -> str:
        return f"{at}. {_MARKS[one.state]} {one.what} ({PLACES.get(one.where, 'outside of KYRON')})"
    return "\n".join(line(at, one) for at, one in enumerate(plan.steps, 1))


def _said(message: str, reason: str) -> AppAnswer:
    return AppAnswer(ResultStatus.COMPLETED, message, reason)


def _no(message: str, reason: str) -> AppAnswer:
    return AppAnswer(ResultStatus.UNSUPPORTED, message, reason)
