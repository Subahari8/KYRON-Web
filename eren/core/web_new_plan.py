"""A new plan, step by step with options (Web IX-6): its type, the name that the user writes, what fits the type, and then the plan to keep or to change.

What was chosen so far is a ``Draft`` that never changes; every option carries its own. So "back" shows the menu before exactly as it was. Nothing is made before
"Keep it". Of an unfinished plan only the type and the answers are remembered on the disk, never a name or a text.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from typing import Any, Protocol

from eren.conversation.home import PLACES
from eren.conversation.plan_types import CODING, KINDS, NAMES, OTHER, QUESTIONS, Question, kind_in, program_wish, steps_for
from eren.core.contracts import ResultStatus
from eren.core.web_apps import AppAnswer
from eren.core.web_choices import Menu, Option
from eren.engines.projects import UserProjects
from eren.engines.recording_files import safe_name
from eren.files.finder import Found
from shared.storage.choices import Begun, ChoiceStore
from shared.storage.plans import LONGEST_NAME, LONGEST_STEP, MOST_STEPS, WHERE, PlanStep
from shared.storage.user_projects import Card

_LOGGER = logging.getLogger(__name__)
MOST_PICKS = 20
MOST_LISTED = 12

WHICH_KIND = "What type of plan shall it be?"
FOR_WHICH = "\"{name}\" is open and has no plan yet. Is the plan for it?"
NAME = "What is the name of the project? Please write it."
NO_NAME = "I cannot use this as a name. Please write another one."
TAKEN = "You have a project with the name \"{name}\" already.{more}"
HAS_PLAN = " It has a plan, too."
WHAT_ELSE = "What do you want to do? Please write it in your own words."
WHAT_PROGRAM = "What shall the program do? Please write it."
WHAT_CHANGE = "What should be different in \"{name}\"? Please write it."
WHAT_WRONG = "What goes wrong in \"{name}\"? Please write it."
WHICH_PROGRAM = "Which program do you mean?"
NO_PROGRAMS = "You have no program in Develop yet, so it can only be a new one."
WHICH_FILES = "Which files do you want to edit?"
CHOSEN = "Chosen: {names}.\nDo you want to add more?"
NOTHING_THERE = "I find none of these."
SEARCH = "What is the name of the file? A part of it is enough."
PLAN = "This is the plan for \"{name}\":\n{steps}\nShall I keep it?"
CHANGE = "What shall be different?"
WHICH_STEP = "Which step do you mean?"
WHERE_TO = "Where shall the step \"{what}\" stand?"
NEW_STEP = "What is the new step? Please write it."
WHERE_DONE = "Where is it done?"
TOO_MANY = f"A plan can have at most {MOST_STEPS} steps."
LAST = "This is the only step, so it stays."
NOT_KEPT = "All right, I keep no plan."
AS_BEFORE = "All right, the plan stays as it was."
_MARKS = {"open": "\u2610", "done": "\u2611", "skipped": "\u2013"}
_SOURCES = (("recordings", "My newest recordings", ""), ("Videos", "An existing video", "The newest ones, or write its name"), ("Images", "Pictures", ""), ("Audio", "Music or sound", ""))


@dataclass(frozen=True)
class Pick:
    """One file that can be edited. ``mark`` is what the project remembers: ``recording:12`` or its place."""

    name: str
    mark: str
    hint: str = ""
    found: Found | None = field(default=None, compare=False, repr=False)


@dataclass(frozen=True)
class Draft:
    """What was chosen so far."""

    kind: str = ""
    name: str = ""
    project: int = 0  # the open project that gets the plan; 0: a new one
    goal: str = ""
    answers: tuple[tuple[str, str], ...] = ()
    text: str = ""
    program: str = ""
    picks: tuple[Pick, ...] = ()
    picked: bool = False
    steps: tuple[PlanStep, ...] = ()
    is_kept: bool = False  # it changes a plan that is kept already

    def answer(self, key: str) -> str:
        """Return what was answered to the question ``key``."""
        return dict(self.answers).get(key, "")


class Plans(Protocol):
    """What the plans themselves do (``PlanControl``)."""

    def keep(self, draft: Draft) -> Any: ...

    def split(self, goal: str, name: str, project: int) -> Any: ...


class NewPlan:
    """Every method returns an answer with its options. Called on EREN's request worker."""

    def __init__(self, projects: UserProjects, plans: Plans, programs: Callable[[], Iterable[str]], recordings: Callable[[], tuple[Pick, ...]], find: Callable[[str, str], tuple[Pick, ...]], store: ChoiceStore) -> None:
        """``recordings`` are the newest ones; ``find`` looks for files of one kind whose names hold some words, or for the newest."""
        self._projects, self._plans, self._written, self._recordings, self._find, self._store = projects, plans, programs, recordings, find, store
        self._begun: Draft | None = None

    # -- the way to the plan -------------------------------------------------------------------------------------------

    def begin(self, goal: str = "", *, kind: str = "", name: str = "") -> Any:
        """Begin a new plan. ``goal``: what the user has written already."""
        kind = kind or kind_in(goal)
        draft = Draft(kind=kind, goal=goal, name=name)
        if kind == CODING and goal and program_wish(goal) == goal:
            draft = replace(draft, answers=(("work", "new"),), text=goal)
        return self._named(draft, name) if name else self.next(draft)

    def options(self) -> tuple[Option, ...]:
        """Offer to go on with a plan that was begun and not finished, also in an earlier run of KYRON."""
        if self._begun is not None:
            draft = self._begun
        else:
            kept = self._store.load()
            if kept.kind not in NAMES:
                return ()
            keys = [one.key for one in QUESTIONS[kept.kind] if one.answers]
            words = [(key, word) for key, word in zip(keys, kept.answers) if any(one.word == word for question in QUESTIONS[kept.kind] if question.key == key for one in question.answers)]
            card = self._projects.card(kept.project) if kept.project else None
            draft = Draft(kind=kept.kind, answers=tuple(words), project=card.number if card is not None else 0, name=card.name if card is not None else "")
        return (Option(f"Go on with the new {NAMES[draft.kind]}", hint=f"For \"{draft.name}\"" if draft.name else "It is not finished yet", part="plan", do=lambda: self.next(draft)),)

    def next(self, draft: Draft) -> Any:
        """Ask for what is still missing, or show the plan."""
        self._remember(draft)
        if not draft.kind:
            return _ask(WHICH_KIND, *(self._option(one.label, lambda word=one.word: self.next(replace(draft, kind=word)), one.hint) for one in KINDS))
        if not draft.name:
            card = self._projects.present()
            if card is not None and card.state == "active" and not card.steps:
                return _ask(FOR_WHICH.format(name=card.name), self._option("Yes, for this project", lambda: self.next(replace(draft, name=card.name, project=card.number)), card.name),
                            self._option("For a new project", lambda: self._ask_name(draft)))
            return self._ask_name(draft)
        if draft.kind == OTHER:
            if not draft.goal:
                return _write(WHAT_ELSE, "What you want to do", lambda text: self.next(replace(draft, goal=text)), any_text=True)
            self.forget()
            return self._plans.split(draft.goal, draft.name, draft.project)
        for question in QUESTIONS[draft.kind]:
            if question.key == "files":
                if not draft.picked:
                    return self._files(draft)
            elif not draft.answer(question.key):
                return self._question(draft, question)
        if draft.kind == CODING:
            if draft.answer("work") != "new" and not draft.program:
                return self._which_program(draft)
            if not draft.text:
                said = {"new": WHAT_PROGRAM, "change": WHAT_CHANGE, "fix": WHAT_WRONG}[draft.answer("work")]
                return _write(said.format(name=draft.program), "What it shall do" if draft.answer("work") == "new" else "What should be different", lambda text: self.next(replace(draft, text=" ".join(text.split()))), any_text=True)
        steps = steps_for(draft.kind, dict(draft.answers), text=draft.text, program=draft.program, files=tuple(one.name for one in draft.picks))
        goal = draft.goal or (program_wish(draft.text) if draft.answer("work") == "new" else draft.text) or NAMES[draft.kind].capitalize()
        return self.show(replace(draft, steps=steps, goal=goal))

    def _question(self, draft: Draft, question: Question) -> AppAnswer:
        return _ask(question.text, *(self._option(one.label, lambda word=one.word: self.next(replace(draft, answers=(*draft.answers, (question.key, word)))), one.hint) for one in question.answers))

    def _ask_name(self, draft: Draft, told: str = NAME) -> AppAnswer:
        return _write(told, "The name of the project", lambda text: self._named(draft, text))

    def _named(self, draft: Draft, name: str) -> Any:
        """Take the name that the user has written, exactly as it is."""
        name = " ".join(name.strip(" \"'").split())
        if not safe_name(name) or len(name) > LONGEST_NAME:
            return self._ask_name(replace(draft, name=""), NO_NAME)
        card = self._projects.named(name)
        if card is None:
            return self.next(replace(draft, name=name, project=0))
        ways = [self._option("Another name", lambda: self._ask_name(replace(draft, name="")))]
        if not card.steps:
            ways.insert(0, self._option("Use this project", lambda: self.next(replace(draft, name=card.name, project=card.number)), card.name))
        return _ask(TAKEN.format(name=card.name, more=HAS_PLAN if card.steps else ""), *ways)

    def _which_program(self, draft: Draft) -> Any:
        names = tuple(self._written())
        if not names:
            asked = self.next(replace(draft, answers=(("work", "new"),)))
            return replace(asked, message=f"{NO_PROGRAMS}\n{asked.message}")
        return _ask(WHICH_PROGRAM, *(self._option(name, lambda name=name: self.next(replace(draft, program=name))) for name in names))

    # -- files to edit -------------------------------------------------------------------------------------------------

    def _files(self, draft: Draft, told: str = "") -> AppAnswer:
        ways = [self._option(label, lambda source=source: self._list(draft, source), hint) for source, label, hint in _SOURCES] if len(draft.picks) < MOST_PICKS else []
        end = self._option("That is all" if draft.picks else "I choose them later", lambda: self.next(replace(draft, picked=True)))
        names = ", ".join(one.name for one in draft.picks)
        text = CHOSEN.format(names=names) if draft.picks else WHICH_FILES
        return _ask(f"{told}\n{text}" if told else text, *((end, *ways) if draft.picks else (*ways, end)))

    def _list(self, draft: Draft, source: str, words: str = "") -> AppAnswer:
        """Offer the newest files of one kind, or those whose names hold ``words``."""
        there = self._recordings() if source == "recordings" else self._find(words, source)
        known = {one.mark for one in draft.picks}
        found = [one for one in there if one.mark not in known][:MOST_LISTED]
        if not found:
            return self._files(draft, NOTHING_THERE)
        ways = [self._option(one.name, lambda one=one: self._files(replace(draft, picks=(*draft.picks, one))), one.hint) for one in found]
        if source != "recordings":
            ways.append(self._option("I write its name", lambda: _write(SEARCH, "A part of the name", lambda text: self._list(draft, source, text), any_text=True)))
        return _ask(WHICH_FILES, *ways)

    # -- the plan itself -----------------------------------------------------------------------------------------------

    def show(self, draft: Draft) -> AppAnswer:
        """Show the plan, which can be kept or changed."""
        if not draft.is_kept:
            self._remember(draft)
        return _ask(PLAN.format(name=draft.name, steps=listed(draft.steps)), Option("Keep it", part="plan", do=lambda: self._keep(draft), role="yes"), self._option("Change it", lambda: self.change(draft)),
                    Option("Leave it as it was" if draft.is_kept else "Do not keep it", part="plan", do=lambda: self._drop(draft), role="no"))

    def change(self, draft: Draft) -> AppAnswer:
        """Ask how the plan shall be different."""
        return _ask(CHANGE, self._option("Leave out a step", lambda: self._which_step(draft, self._without)), self._option("Move a step", lambda: self._which_step(draft, self._where_to)),
                    self._option("Add a step", lambda: self._add(draft)), self._option("It is good like this", lambda: self.show(draft)))

    def change_kept(self, card: Card) -> AppAnswer:
        """Change the plan of a project that has one."""
        return self.change(Draft(kind=card.kind or OTHER, name=card.name, project=card.number, goal=card.goal, steps=card.steps, is_kept=True))

    def _which_step(self, draft: Draft, then: Callable[[Draft, int], AppAnswer]) -> AppAnswer:
        return _ask(WHICH_STEP, *(self._option(one.what, lambda at=at: then(draft, at), PLACES.get(one.where, "Outside of KYRON")) for at, one in enumerate(draft.steps)))

    def _without(self, draft: Draft, at: int) -> AppAnswer:
        if len(draft.steps) == 1:
            shown = self.show(draft)
            return replace(shown, message=f"{LAST}\n{shown.message}")
        return self.show(replace(draft, steps=tuple(one for place, one in enumerate(draft.steps) if place != at)))

    def _where_to(self, draft: Draft, at: int) -> AppAnswer:
        step, others = draft.steps[at], tuple(one for place, one in enumerate(draft.steps) if place != at)
        ways = [self._option(f"Before: {one.what}", lambda place=place: self.show(replace(draft, steps=(*others[:place], step, *others[place:])))) for place, one in enumerate(others) if place != at]
        if at != len(draft.steps) - 1:
            ways.append(self._option("At the end", lambda: self.show(replace(draft, steps=(*others, step)))))
        return _ask(WHERE_TO.format(what=step.what), *ways) if ways else self.show(draft)

    def _add(self, draft: Draft) -> AppAnswer:
        if len(draft.steps) >= MOST_STEPS:
            shown = self.change(draft)
            return replace(shown, message=f"{TOO_MANY}\n{shown.message}")
        return _write(NEW_STEP, "The new step", lambda text: self._where_done(draft, " ".join(text.split())[:LONGEST_STEP]), any_text=True)

    def _where_done(self, draft: Draft, what: str) -> AppAnswer:
        return _ask(WHERE_DONE, *(self._option(PLACES.get(where, "Outside of KYRON"), lambda where=where: self.show(replace(draft, steps=(*draft.steps, PlanStep(what, where))))) for where in WHERE))

    def _keep(self, draft: Draft) -> Any:
        if not draft.project and self._projects.named(draft.name) is not None:  # made meanwhile, for example on the page
            return self._named(replace(draft, name=""), draft.name)
        told = self._plans.keep(draft)
        self.forget()
        return told

    def _drop(self, draft: Draft) -> AppAnswer:
        if not draft.is_kept:
            self.forget()
        return AppAnswer(ResultStatus.COMPLETED, AS_BEFORE if draft.is_kept else NOT_KEPT, "declined")

    # -- what is remembered --------------------------------------------------------------------------------------------

    def forget(self) -> None:
        """The plan is kept, or not wanted any more."""
        self._begun = None
        self._save(Begun())

    def _remember(self, draft: Draft) -> None:
        self._begun = draft if draft.kind else None
        self._save(Begun(draft.kind, tuple(word for _, word in draft.answers), draft.project) if draft.kind else Begun())

    def _save(self, begun: Begun) -> None:
        try:
            if begun != self._store.load():
                self._store.save(begun)
        except OSError as error:
            _LOGGER.error("What was chosen cannot be saved (%s).", type(error).__name__)

    @staticmethod
    def _option(label: str, do: Callable[[], Any], hint: str = "") -> Option:
        return Option(label, hint=hint, part="plan", do=do)


def listed(steps: tuple[PlanStep, ...]) -> str:
    """Return the steps as lines."""
    return "\n".join(f"{at}. {_MARKS[one.state]} {one.what} ({PLACES.get(one.where, 'outside of KYRON')})" for at, one in enumerate(steps, 1))


def _ask(text: str, *options: Option) -> AppAnswer:
    return AppAnswer(ResultStatus.COMPLETED, text, "options: plan", Menu(text, options, part="plan"))


def _write(text: str, what: str, take: Callable[[str], Any], *, any_text: bool = False) -> AppAnswer:
    return AppAnswer(ResultStatus.COMPLETED, text, "options: plan", Menu(text, write=what, part="plan", take=take, any_text=any_text))
