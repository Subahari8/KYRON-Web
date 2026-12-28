"""The user's projects (Web PR-1 to PR-6): what belongs to one, and what has happened to it.

A project only connects: a plan, EREN's programs, the user's own code folders and files of the workspaces. **Nothing here changes, moves or deletes a file.**
EREN's programs and the chosen code folders appear by themselves, unless the user has taken them off the list.
"""

from __future__ import annotations

import difflib
import logging
import os
import re
import threading
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from pathlib import Path

from eren.engines.code import CodeProblem, CodeProjects
from eren.engines.files import SystemFiles
from eren.engines.programs import Programs
from eren.files.finder import Found
from eren.files.kinds import category_of
from eren.files.knowledge import file_at
from shared.storage.plans import LONGEST_GOAL, LONGEST_NAME, PlanStep, PlanStore, UserPlan
from shared.storage.user_projects import LONGEST_EVENT, MOST_CARDS, MOST_EVENTS, MOST_LINKS, Card, Cards, CardStore, Event

_LOGGER = logging.getLogger(__name__)
MOST_MEASURED = 20_000  # files and folders of one project
MEASURE_AGAIN = 60.0  # seconds
STATE_EVENTS = {"done": "Project finished", "hold": "Put on hold", "active": "Opened again"}
STEP_EVENTS = {"done": "Step done", "skipped": "Step left out", "open": "Step opened again"}


class NotSaved(OSError):
    """The change could not be saved, so everything is as before."""


class TooMany(ValueError):
    """There is no room for more."""


@dataclass(frozen=True)
class Size:
    """How many bytes a project has: its code, and its files by their kind."""

    code: int = 0
    videos: int = 0
    images: int = 0
    other: int = 0
    complete: bool = True

    @property
    def total(self) -> int:
        """All of it."""
        return self.code + self.videos + self.images + self.other


class UserProjects:
    """All projects. Safe to use from several threads. Everything may raise ``OSError`` if the list cannot be read, and ``NotSaved``."""

    def __init__(self, store: CardStore, programs: Programs, code: CodeProjects, files: SystemFiles, *, old: PlanStore | None = None, now: Callable[[], float] = time.time) -> None:
        """``old`` holds the one plan from before there were projects; it is taken over once."""
        self._store, self._programs, self._code, self._files, self._old, self._now = store, programs, code, files, old, now
        self._guard = threading.RLock()
        self._known: Cards | None = None
        self._sizes: dict[int, tuple[float, Size]] = {}
        self._measuring = False
        self._closed = threading.Event()
        self.changed: Callable[[], None] = lambda: None
        self.news = 0

    def close(self) -> None:
        """KYRON stops."""
        self._closed.set()

    # -- looking -------------------------------------------------------------------------------------------------------

    def cards(self) -> tuple[Card, ...]:
        """Return the projects, the one used last first. A card that is only a program or folder that has gone is left out."""
        with self._guard:
            all_ = self._synced()
            there = self._there()
        return tuple(sorted((one for one in all_.cards if one.steps or one.goal or one.files or not (one.programs or one.folders) or
                             there & {*(f"program:{name}" for name in one.programs), *(f"folder:{folder}" for folder in one.folders)}), key=lambda one: -one.used))

    def kept(self) -> int:
        """Return how many projects are kept; looks for nothing new and saves nothing."""
        with self._guard:
            return len(self._load().cards)

    def present(self) -> Card | None:
        """Return the project on which the user works."""
        with self._guard:
            all_ = self._load()
            return next((one for one in all_.cards if one.number == all_.present), None)

    def card(self, number: int) -> Card | None:
        """Return one project."""
        with self._guard:
            return next((one for one in self._load().cards if one.number == number), None)

    def plan(self) -> UserPlan | None:
        """Return the plan of the present project, unless it is finished or has none."""
        card = self.present()
        return UserPlan(card.name, card.goal, card.steps) if card is not None and card.steps and card.state != "done" else None

    def find(self, words: str) -> tuple[Card, ...]:
        """Return the project with this name, or all whose name holds every word."""
        cards, wanted = self.cards(), " ".join(words.split()).casefold()
        exact = tuple(one for one in cards if one.name.casefold() == wanted)
        words = _words(wanted)
        return exact or tuple(one for one in cards if words and words <= _words(one.name))

    def named(self, name: str) -> Card | None:
        """Return the kept project with exactly this name; looks for no new programs."""
        with self._guard:
            return next((one for one in self._load().cards if one.name.casefold() == name.casefold()), None)

    def nearly(self, words: str) -> tuple[Card, ...]:
        """Return the projects whose names are most like this, also with typing mistakes, the best first."""
        wanted = _words(words)
        found = []
        for card in self.cards():
            name = _words(card.name)
            same = sum(bool(difflib.get_close_matches(one, name, 1, 0.75)) for one in wanted)
            if same:
                found.append((-same / max(len(wanted), len(name)), card))
        found.sort(key=lambda one: one[0])
        whole = [card for much, card in found if much <= -1.0]  # every word, only written differently
        return tuple(whole) or tuple(card for _, card in found)

    def found(self, card: Card) -> tuple[tuple[str, str, Found | None], ...]:
        """Return every file of a project as (letter, way, the file), or ``None`` if it is not there now."""
        spaces = {one.letter: one for one in self._files.workspaces}
        return tuple((letter, way, file_at(spaces[letter], way) if letter in spaces else None) for letter, way in card.files)

    def size(self, number: int) -> Size | None:
        """Return the size of a project if it was measured."""
        known = self._sizes.get(number)
        return known[1] if known is not None else None

    # -- changing ------------------------------------------------------------------------------------------------------

    def add(self, name: str, goal: str = "", steps: tuple[PlanStep, ...] = (), *, kind: str = "", footage: tuple[str, ...] = ()) -> Card:
        """Make a project; it is the present one then."""
        with self._guard:
            all_ = self._synced()
            made = self._new(all_, self._free_name(all_, name), goal=goal[:LONGEST_GOAL], steps=steps, kind=kind, footage=footage, history=(Event(self._now(), "Project begun"),))
            self._save(replace(all_, cards=(*all_.cards, made), present=made.number, last=made.number))
            return made

    def use(self, number: int) -> Card | None:
        """Make this project the present one; return it, or ``None`` if there is none."""
        with self._guard:
            all_ = self._load()
            if not any(one.number == number for one in all_.cards):
                return None
            self._save(replace(all_, present=number, cards=tuple(replace(one, used=self._now()) if one.number == number else one for one in all_.cards)))
            return self.card(number)

    def rename(self, number: int, name: str) -> Card | None:
        """Give a project another name."""
        with self._guard:
            card = self.card(number)
            if card is None or not _name(name):
                return None
            new = _name(name) if _name(name).casefold() == card.name.casefold() else self._free_name(self._load(), name)
            return self._change(number, f"Renamed from {card.name}", name=new)

    def set_state(self, number: int, state: str) -> Card | None:
        """The user says that a project is finished, on hold or active again."""
        card = self.card(number)
        return card if card is None or card.state == state else self._change(number, STATE_EVENTS[state], state=state)

    def set_favourite(self, number: int, yes: bool) -> Card | None:
        """Mark a project, or take the mark away."""
        return self._change(number, "", favourite=yes)

    def set_plan(self, number: int, steps: tuple[PlanStep, ...], goal: str | None = None, *, kind: str | None = None, footage: tuple[str, ...] | None = None) -> Card | None:
        """Give a project another plan, or none."""
        card = self.card(number)
        return self._change(number, ("Plan changed" if card is not None and card.steps else "Plan made") if steps else "Plan deleted", steps=steps, goal=goal[:LONGEST_GOAL] if goal is not None else card.goal if card is not None else "",
                            **({"kind": kind} if kind is not None else {}), **({"footage": footage} if footage is not None else {}))

    def set_step(self, number: int, step: int, state: str) -> Card | None:
        """The user says that a step is done, left out or open; ``step`` counts from 1."""
        card = self.card(number)
        if card is None or not 0 < step <= len(card.steps):
            return None
        steps = tuple(replace(one, state=state) if at == step else one for at, one in enumerate(card.steps, 1))
        return self._change(number, f"{STEP_EVENTS[state]}: {card.steps[step - 1].what}", steps=steps)

    def remove(self, number: int) -> bool:
        """Take a project off the list; its programs, folders and files stay."""
        with self._guard:
            all_, card = self._load(), self.card(number)
            if card is None:
                return False
            still = {name for one in all_.cards if one.number != number for name in _marks(one)}
            removed = tuple(dict.fromkeys((*all_.removed, *(one for one in _marks(card) if one not in still))))[-1000:]
            self._save(replace(all_, cards=tuple(one for one in all_.cards if one.number != number), present=0 if all_.present == number else all_.present, removed=removed))
            self._sizes.pop(number, None)
            return True

    def link_file(self, number: int, found: Found) -> bool:
        """Connect a file of a workspace; return ``False`` if it is connected already."""
        card = self.card(number)
        way = os.path.relpath(found.record.path, found.workspace.path)
        if card is None or not any(one == found.workspace for one in self._files.workspaces):
            raise ValueError("no file of a workspace")
        if (found.workspace.letter, way) in card.files:
            return False
        if len(card.files) >= MOST_LINKS:
            raise TooMany
        self._change(number, f"File added: {found.record.name}", files=(*card.files, (found.workspace.letter, way)))
        return True

    def unlink_file(self, number: int, at: int) -> Card | None:
        """Take a file out of a project, by its place in the list; the file stays."""
        card = self.card(number)
        if card is None or not 0 <= at < len(card.files):
            return card
        name = card.files[at][1].rpartition(os.sep)[2]
        return self._change(number, f"File taken out: {name}", files=tuple(one for place, one in enumerate(card.files) if place != at))

    def put_back(self, number: int, file: tuple[str, str]) -> Card | None:
        """Connect a file again that was taken out."""
        card = self.card(number)
        return card if card is None or file in card.files else self._change(number, f"File added: {file[1].rpartition(os.sep)[2]}", files=(*card.files, file))

    def link_work(self, number: int, *, program: str = "", folder: str = "") -> bool:
        """Connect a program of EREN or a code folder. A card that held only this goes, because it is a part of a larger project now."""
        with self._guard:
            all_, card = self._synced(), self.card(number)
            mark = f"program:{program}" if program else f"folder:{folder}"
            if card is None or mark in _marks(card):
                return False
            if len(card.programs) >= MOST_LINKS or len(card.folders) >= MOST_LINKS:
                raise TooMany
            others = tuple(one for one in all_.cards if one.number == number or _marks(one) != (mark,) or one.steps or one.goal or one.files)
            self._save(replace(all_, cards=others, removed=tuple(one for one in all_.removed if one != mark)))
            self._change(number, f"Program added: {program}" if program else f"Folder added: {Path(folder).name}", programs=(*card.programs, *([program] if program else [])),
                         folders=(*card.folders, *([folder] if folder else [])))
            return True

    def worked(self, *, program: str = "", folder: str = "", what: str = "", into: int = 0) -> None:
        """EREN has written a program, or changed one or a code folder (``what``). ``into``: the project whose step this was."""
        with self._guard:
            if into and self.card(into) is not None:
                self.link_work(into, program=program, folder=folder)
            mark = f"program:{program}" if program else f"folder:{folder}"
            all_ = self._load()
            if mark in all_.removed:
                self._save(replace(all_, removed=tuple(one for one in all_.removed if one != mark)))
            for card in self._synced().cards:
                if mark in _marks(card):
                    self._change(card.number, f"Changed: {what}" if what else "Program written" if card.number != into else "", used=self._now())

    # -- how large -----------------------------------------------------------------------------------------------------

    def measure(self) -> None:
        """Measure what was not measured lately, on a thread of its own; ``changed`` is called at the end."""
        with self._guard:
            wanted = [one for one in self.cards() if one.number not in self._sizes or time.monotonic() - self._sizes[one.number][0] > MEASURE_AGAIN]
            if self._measuring or not wanted or self._closed.is_set():
                return
            self._measuring = True

        def work() -> None:
            try:
                for card in wanted:
                    if self._closed.is_set():
                        return
                    self._sizes[card.number] = (time.monotonic(), self._size_of(card))
            except OSError as error:
                _LOGGER.warning("A project could not be measured (%s).", type(error).__name__)
            finally:
                self._measuring = False
                self._tell()
        threading.Thread(target=work, name="eren-project-size", daemon=True).start()

    def places(self, card: Card) -> tuple[Path, ...]:
        """Return the folders of the code of a project that are there now."""
        found = []
        for name in card.programs:
            try:
                found.append(self._programs.folder(name))
            except CodeProblem:
                continue
        for folder in card.folders:
            try:
                found.append(self._code.behind(self._code.number(folder))[0])
            except CodeProblem:
                continue
        return tuple(one for one in found if one.is_dir())

    def _size_of(self, card: Card) -> Size:
        code, left = 0, MOST_MEASURED
        for folder in self.places(card):
            size, left = _measured(folder, left, self._closed.is_set)
            code += size
        kinds = {"Videos": 0, "Images": 0, "": 0}
        for _, _, file in self.found(card):
            if file is not None:
                kind = category_of(file.record.extension.lower())
                kinds[kind if kind in kinds else ""] += file.record.size
        return Size(code, kinds["Videos"], kinds["Images"], kinds[""], left > 0)

    # -- inside --------------------------------------------------------------------------------------------------------

    def _load(self) -> Cards:
        if self._known is None:
            first = not self._store.exists()
            known = self._store.load()
            old = self._old.load() if first and self._old is not None else None
            self._known = known
            if old is not None and old.plan is not None and self._old is not None:
                self.add(old.plan.name, old.plan.goal, old.plan.steps)
                self._old.save(replace(old, plan=None))
        return self._known

    def _there(self) -> frozenset[str]:
        """What exists now: EREN's programs and the chosen code folders."""
        try:
            place = self._code.programs_place(make=False)
            return frozenset((*(f"program:{name}" for name in self._programs.names()),
                              *(f"folder:{one.folder}" for one in self._code.projects() if place is None or Path(one.folder) != place)))
        except CodeProblem:
            return frozenset()

    def _synced(self) -> Cards:
        """Give every program and code folder that is in no project a card of its own."""
        all_ = self._load()
        known = {name for one in all_.cards for name in _marks(one)} | set(all_.removed)
        new = sorted(self._there() - known)
        if not new:
            return all_
        for mark in new:
            if len(all_.cards) >= MOST_CARDS:
                break
            kind, _, what = mark.partition(":")
            name = what if kind == "program" else Path(what).name
            made = self._new(all_, self._free_name(all_, name), programs=(what,) if kind == "program" else (), folders=(what,) if kind == "folder" else ())
            all_ = replace(all_, cards=(*all_.cards, made), last=made.number)
        self._save(all_)
        return all_

    def _new(self, all_: Cards, name: str, **fields: object) -> Card:
        if len(all_.cards) >= MOST_CARDS:
            raise TooMany
        return Card(all_.last + 1, name, made=self._now(), used=self._now(), **fields)  # type: ignore[arg-type]

    @staticmethod
    def _free_name(all_: Cards, wanted: str) -> str:
        used, name = {one.name.casefold() for one in all_.cards}, _name(wanted) or "My project"
        for number in range(1, MOST_CARDS + 2):
            one = name if number == 1 else f"{name[:LONGEST_NAME - 3]} {number}"
            if one.casefold() not in used:
                return one
        raise TooMany

    def _change(self, number: int, event: str, **fields: object) -> Card | None:
        with self._guard:
            all_, card = self._load(), self.card(number)
            if card is None:
                return None
            history = (*card.history, Event(self._now(), " ".join(event.split())[:LONGEST_EVENT]))[-MOST_EVENTS:] if event else card.history
            new = replace(card, history=history, **{"used": self._now(), **fields})  # type: ignore[arg-type]
            self._save(replace(all_, cards=tuple(new if one.number == number else one for one in all_.cards)))
            self._sizes.pop(number, None)
            return new

    def _save(self, cards: Cards) -> None:
        try:
            self._store.save(cards)
        except OSError as error:
            _LOGGER.error("The projects cannot be saved (%s).", type(error).__name__)
            raise NotSaved("not saved") from None
        self._known = cards
        self._tell()

    def _tell(self) -> None:
        self.news += 1
        self.changed()


def _marks(card: Card) -> tuple[str, ...]:
    return (*(f"program:{name}" for name in card.programs), *(f"folder:{folder}" for folder in card.folders))


def _words(text: str) -> set[str]:
    """Return the words that matter in a name."""
    words = set(re.findall(r"\w+", text.casefold()))
    return words - {"a", "an", "and", "the", "my", "of", "for", "to", "in", "project"} or words


def _name(text: str) -> str:
    return " ".join(re.sub(r"[\x00-\x1f\"<>|]+", " ", text).split()).strip(" .")[:LONGEST_NAME].strip()


def _measured(folder: Path, left: int, stopped: Callable[[], bool]) -> tuple[int, int]:
    """Return the bytes below ``folder`` and how many entries may still be looked at. Links are not followed."""
    size, waiting = 0, [str(folder)]
    while waiting and left > 0 and not stopped():
        try:
            with os.scandir(waiting.pop()) as entries:
                for entry in entries:
                    left -= 1
                    if left <= 0:
                        break
                    if entry.is_symlink() or entry.is_junction():
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        waiting.append(entry.path)
                    else:
                        size += entry.stat(follow_symlinks=False).st_size
        except OSError:
            continue
    return size, left


def kind_of(card: Card, names: Iterable[str] = ()) -> str:
    """Return what sort of project this is, from its steps and what belongs to it; ``names`` are its files."""
    where = {one.where for one in card.steps}
    kinds = {category_of(os.path.splitext(name)[1].lower()) for name in names}
    if "create" in where or "Videos" in kinds:
        return "Video"
    if "record" in where:
        return "Recording"
    if card.programs or card.folders or "develop" in where:
        return "Code"
    return "Learning" if "learn" in where else "Other"
