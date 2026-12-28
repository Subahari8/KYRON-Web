"""The user's notes and collections in the conversation and on the page (Web NO-1 to NO-5). ``eren.engines.notes`` keeps them.

What the user tells to be written is written at once. **An existing note is changed or removed only after a yes, with the new text shown**; on the page
the user changes it alone. Answers come only from the notes, with the names of those that were used; the local AI reads them and nothing leaves the PC.
Titles and texts are in the answers only, and in no log and no mission.
"""

from __future__ import annotations

import json
import logging
import re
import threading
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Protocol

from eren.ai import notes as ai_words
from eren.ai.web import Asked
from eren.conversation.notes import NoteWish, understand
from eren.core.contracts import ResultStatus
from eren.core.web_apps import NO, TO_EREN, YES, AppAnswer
from eren.core.web_places import PlaceControl
from eren.engines.files import SystemFiles
from eren.engines.notes import Note, NoteProblem, Notes, NoteText
from eren.files.finder import Found
from eren.files.kinds import category_of
from eren.files.knowledge import file_at
from shared.storage.collections import Collection

_LOGGER = logging.getLogger(__name__)
QUESTION_SECONDS = 1800.0
THINK_SECONDS = 120.0
TRIES = 3
MOST_NAMED = 8
MOST_SHOWN = 500  # notes on the page
MOST_TOLD = 1500  # characters of a new text in the conversation

WRITTEN = "I have written it down as \"{title}\". Say \"open the note {title}\" to see it."
NOTHING_SAID = "I have not said anything yet that I could write down."
BEGIN = "Here is an empty note. Write in it, and press Save. Or tell me: \"write this down: ...\"."
LISTED = "Your notes:\n{names}\nSay for example \"open the note {first}\"."
NONE_YET = "You have no notes yet. Tell me for example: write this down: use big yellow captions for reels."
FOUND = "These notes fit:\n{names}\nSay for example \"open the note {first}\"."
NOT_FOUND = "Your notes say nothing about this."
NOT_ANSWERED = "Your notes do not answer this. These come nearest:\n{names}"
ANSWERED = "{answer}\nFrom your notes: {names}."
OPENED = "Here is \"{title}\"."
NO_SUCH = "You have no note with the name \"{name}\". Say \"show my notes\" for a list."
WHICH = "Which note do you mean? {names}."
WHICH_OPEN = "Which note do you mean? Open one first, or tell me its name."
APPEND = "Shall I add this to \"{title}\"?\n{text}\nPlease answer yes or no."
NEW_TEXT = "This would be the new text of \"{title}\":\n{text}\nShall I save it? The text before is kept. Please answer yes or no."
CHANGED = "I have changed \"{title}\". To have the text before again, say \"undo the last change of the note {title}\"."
SAME = "There is nothing to change in \"{title}\"."
KEPT = "All right, it stays as it is."
REMOVE = "Shall I remove the note \"{title}\"? I keep it, so you can say \"bring back the note {title}\". Please answer yes or no."
REMOVED = "I have removed \"{title}\". To have it again, say \"bring back the note {name}\"."
IS_BACK = "\"{title}\" is there again."
UNDONE = "\"{title}\" has its text from before again."
FIRST = "\"{title}\" has no version before this one."
RENAMED = "The note is called \"{title}\" now."
IN_COLLECTION = "\"{what}\" is in the collection \"{name}\" now."
IN_IT_ALREADY = "\"{what}\" is in the collection \"{name}\" already."
OUT = "\"{what}\" is no longer in the collection \"{name}\". The note itself stays."
MADE = "The collection \"{name}\" is there now. Put something into it, for example: put this note into the collection {name}."
NAME_IT = "How shall it be called? Say for example: new collection Editing."
COLLECTIONS = "Your collections:\n{names}"
NO_COLLECTIONS = "You have no collections yet. Say for example: new collection Editing."
NO_COLLECTION = "You have no collection with the name \"{name}\"."
HOLDS = "The collection \"{name}\" holds:\n{things}"
HOLDS_NOTHING = "The collection \"{name}\" is still empty."
FORGET = "Shall I remove the collection \"{name}\"? Its notes and files stay. Please answer yes or no."
FORGOTTEN = "The collection \"{name}\" is removed. Its notes and files are still there."
NO_FILE = "No file is chosen now. Say \"go to learn\", press the three dots at a file, and say it again."
REMOVED_LIST = "Removed notes:\n{names}\nSay for example \"bring back the note {first}\"."
NOTHING_REMOVED = "No note was removed."
NO_AI = "The local AI cannot be used now."
NO_USE = "I could not do this with your note. Please say it in another way."
TOO_LONG = "This note is too long for the free AI on this computer. You can change it yourself in Learn, under Notes."
GAMING = "My AI model rests now, so that your game or editing program has the graphics card, and I need it for this. Say \"normal mode\" first."
STOPPED = "I stopped. Nothing was changed."

Job = Callable[[], AppAnswer]


class Thinks(Protocol):
    """What is needed of the AI service."""

    def think(self, question: str, form: dict[str, object], coding: bool, may_ask: Callable[[], bool], limit: float) -> tuple[Asked, str]: ...

    def stop_check(self) -> None: ...


@dataclass(frozen=True)
class _Question:
    """What a yes does: ``save`` a new text, ``remove`` a note, or ``forget`` a collection."""

    what: str
    asked: float
    key: int
    mark: str = ""
    text: str = ""
    why: str = ""


class NoteControl:
    """``answer`` is called on EREN's request worker, ``do`` on the threads of the page's server."""

    def __init__(self, notes: Notes, places: PlaceControl, files: SystemFiles, ai: Thinks | None, gaming: Callable[[], bool], *, clock: Callable[[], float] = time.monotonic) -> None:
        self._notes, self._places, self._files, self._ai, self._gaming, self._clock = notes, places, files, ai, gaming, clock
        self._guard = threading.Lock()
        self._question: _Question | None = None
        self._stop = threading.Event()
        self._working = False
        self.step = ""  # for the page
        self.last_answer: Callable[[], str] = lambda: ""  # what EREN has said last

    @property
    def news(self) -> int:
        """A number that changes with everything that the page should show."""
        return self._notes.news

    def begin(self, changed: Callable[[], None]) -> None:
        """KYRON starts; ``changed`` is called after every change."""
        self._notes.changed = changed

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

    def forget_job(self) -> None:
        """A job that was given is not done any more, or it is done."""
        self._working, self.step = False, ""

    def open_note(self) -> NoteText | None:
        """Return the note that is open on the page, or ``None``."""
        at = self._places.at
        if at.place != "learn" or at.tab != "notes" or not at.item:
            return None
        try:
            return self._notes.read(at.item)
        except NoteProblem:
            return None

    def text_of(self, name: str) -> str:
        """Return the text of the note with this name, or of the open one; an empty text if it is not clear which."""
        try:
            found = self._meant(name)
        except NoteProblem:
            return ""
        return found.text if isinstance(found, NoteText) else ""

    def about_open(self) -> AppAnswer | None:
        """Say what "this" is while the notes are shown."""
        note = self.open_note()
        if note is None:
            return None
        words = len(note.text.split())
        names = [one.name for one in self._notes.collections() if note.title in one.notes]
        return _said(f"This is your note \"{note.title}\" with {words} word{'s' if words != 1 else ''}." + (f" It is in the collection{'s' if len(names) > 1 else ''} {', '.join(names)}." if names else ""), "about a note")

    def file_of_open(self) -> Found | None:
        """Return the file of the open note, so that it can belong to a project."""
        note = self.open_note()
        space = next((one for one in self._files.workspaces if one.letter == "C"), None)
        return file_at(space, f"Notes\\{note.title}.md") if note is not None and space is not None else None

    # -- the conversation ----------------------------------------------------------------------------------------------

    def answer(self, text: str) -> AppAnswer | Job | None:
        """Answer ``text``, return what has to be done for it beside everything else, or ``None`` if it is about no note."""
        with self._guard:
            question, self._question = self._question, None
        try:
            if question is not None and self._clock() - question.asked < QUESTION_SECONDS:
                short = TO_EREN.sub("", " ".join(text.split())).strip(" .!?")
                if NO.fullmatch(short):
                    return _said(KEPT, "declined")
                if YES.fullmatch(short):
                    return self._agreed(question)
            wish = understand(text)
            if wish is None or wish.only_note and self.open_note() is None:
                return None
            return self._wish(wish)
        except NoteProblem as problem:
            return _no(str(problem), "problem")

    def _agreed(self, question: _Question) -> AppAnswer:
        if question.what == "forget":
            name = next((one.name for one in self._notes.collections() if one.number == question.key), "")
            self._notes.forget_collection(question.key)
            return _said(FORGOTTEN.format(name=name), "collection removed")
        title = self._notes.title(question.key)
        if question.what == "remove":
            return _said(REMOVED.format(title=title, name=self._notes.remove(question.key)), "removed")
        self._notes.save(question.key, question.mark, question.text, question.why)
        return _said(CHANGED.format(title=title), "changed")

    def _wish(self, wish: NoteWish) -> AppAnswer | Job | None:
        what = wish.what
        if what in ("write", "keep answer"):
            words = wish.text if what == "write" else self.last_answer()
            if not words:
                return _no(NOTHING_SAID, "nothing said")
            return _said(WRITTEN.format(title=self._notes.title(self._notes.write(words, wish.title))), "written")
        if what == "new":
            key = self._notes.write("", wish.title or "New note")
            self._places.go(f"learn/notes/{key}")
            return _said(BEGIN, "new")
        if what in ("list", "find"):
            return self._list(self._notes.all() if what == "list" else self._notes.find(wish.text), LISTED if what == "list" else FOUND, NONE_YET if what == "list" else NOT_FOUND)
        if what == "list removed":
            names = self._notes.removed()
            return _said(REMOVED_LIST.format(names=_numbered(names), first=names[0]) if names else NOTHING_REMOVED, "list")
        if what == "ask":
            return self._ask(wish.text.strip(" ?.!"))
        if what == "bring back":
            title = self._notes.title(self._notes.bring_back(wish.name))
            return _said(IS_BACK.format(title=title), "brought back")
        if "collect" in what or what == "take out":
            return self._about_collection(wish)
        found = self._meant(wish.name)
        return found if isinstance(found, AppAnswer) else self._with(wish, found)

    def _with(self, wish: NoteWish, note: NoteText) -> AppAnswer | Job:
        """Do something with one note."""
        if wish.what == "open":
            self._places.go(f"learn/notes/{note.key}")
            return _said(OPENED.format(title=note.title), "opened")
        if wish.what == "undo":
            return _said((UNDONE if self._notes.undo(note.key) else FIRST).format(title=note.title), "undone")
        if wish.what == "rename":
            return _said(RENAMED.format(title=self._notes.rename(note.key, wish.title)), "renamed")
        if wish.what == "remove":
            return self._asked(_Question("remove", self._clock(), note.key), REMOVE.format(title=note.title))
        if wish.what == "append":
            text = f"{note.text.rstrip()}\n\n{wish.text}\n" if note.text.strip() else wish.text
            return self._asked(_Question("save", self._clock(), note.key, note.mark, text, "Added"), APPEND.format(title=note.title, text=_short(wish.text)))
        if len(note.text) > ai_words.MOST_READ:
            return _no(TOO_LONG, "too long")
        return self._begin(lambda: self._changed(note, wish.text), "Changing a note")

    def _asked(self, question: _Question, told: str) -> AppAnswer:
        with self._guard:
            self._question = question
        return _said(told, f"question: {question.what}")

    def _meant(self, name: str) -> NoteText | AppAnswer:
        if not name:
            return self.open_note() or _no(WHICH_OPEN, "which note")
        found = self._notes.named(name) or self._notes.find(name, 3)
        exact = [one for one in found if one.title.casefold() == name.casefold()]
        if not found:
            return _no(NO_SUCH.format(name=name), "no such note")
        if len(found) > 1 and not exact:
            return _no(WHICH.format(names=", or ".join(f"\"{one.title}\"" for one in found[:MOST_NAMED])), "which note")
        return self._notes.read((exact or list(found))[0].key)

    def _list(self, notes: tuple[Note, ...], words: str, none: str) -> AppAnswer:
        if not notes:
            return _said(none, "none")
        self._places.go("learn/notes")
        return _said(words.format(names=_numbered([one.title for one in notes]), first=notes[0].title), "list")

    def _about_collection(self, wish: NoteWish) -> AppAnswer:
        notes = self._notes
        if wish.what == "list collections":
            all_ = notes.collections()
            if all_:
                self._places.go("learn/notes")
            return _said(COLLECTIONS.format(names=_numbered([f"{one.name} ({len(one.notes) + len(one.files)})" for one in all_])) if all_ else NO_COLLECTIONS, "collections")
        if wish.what == "new collection":
            return _said(MADE.format(name=notes.collect(wish.collection).name) if wish.collection else NAME_IT, "collection")
        if wish.what in ("collect", "collect file"):
            if wish.what == "collect file":
                at = self._places.at
                file = self._files.behind(at.item) if at.place == "learn" and at.tab == "galaxy" and at.item else None
                if file is None or file.record.is_directory or file.workspace not in self._files.workspaces or not self._files.is_unchanged(file):
                    return _no(NO_FILE, "no file")
                into = notes.collect(wish.collection)
                new, what = notes.put(into.number, file=file), file.record.name
            else:
                note = self._meant(wish.name)
                if isinstance(note, AppAnswer):
                    return note
                into = notes.collect(wish.collection)
                new, what = notes.put(into.number, note=note.title), note.title
            return _said((IN_COLLECTION if new else IN_IT_ALREADY).format(what=what, name=into.name), "collected")
        found = notes.collection(wish.collection)
        if len(found) != 1:
            return _no(NO_COLLECTION.format(name=wish.collection) if not found else WHICH.replace("note", "collection").format(names=", or ".join(f"\"{one.name}\"" for one in found)), "which collection")
        one = found[0]
        if wish.what == "take out":
            note = self._meant(wish.name)
            if isinstance(note, AppAnswer):
                return note
            notes.take_out(one.number, note=note.title)
            return _said(OUT.format(what=note.title, name=one.name), "taken out")
        if wish.what == "rename collection":
            notes.rename_collection(one.number, wish.title)
            return _said(f"The collection is called \"{wish.title}\" now.", "renamed")
        if wish.what == "forget collection":
            return self._asked(_Question("forget", self._clock(), one.number), FORGET.format(name=one.name))
        things = [*one.notes, *(way.rpartition("\\")[2] for _, way in one.files)]
        self._places.go("learn/notes")
        return _said(HOLDS.format(name=one.name, things=_numbered(things)) if things else HOLDS_NOTHING.format(name=one.name), "collection")

    # -- with the AI, on the thread of its answers -----------------------------------------------------------------------

    def _begin(self, job: Job, step: str) -> AppAnswer | Job:
        if self._gaming():
            return _no(GAMING, "gaming mode")
        if self._ai is None:
            return _no(NO_AI, "no ai")
        self._stop = threading.Event()
        self._working, self.step = True, step

        def work() -> AppAnswer:
            try:
                return job()
            except NoteProblem as problem:
                return _no(str(problem), "problem")
            finally:
                self.forget_job()
        return work

    def _think(self, question: str, form: dict[str, object]) -> tuple[Asked, str]:
        assert self._ai is not None
        asked, said = Asked.BUSY, ""
        for _ in range(TRIES):
            if self._stop.is_set():
                return Asked.STOPPED, ""
            asked, said = self._ai.think(question, form, False, lambda: not self._gaming(), THINK_SECONDS)
            if asked is not Asked.BUSY:
                break
            self._stop.wait(1.0)
        return (Asked.STOPPED, "") if self._stop.is_set() else (asked, said)

    def _ask(self, about: str) -> AppAnswer | Job:
        """Answer from the notes. Without the AI, name those that fit."""
        found = self._notes.find(about, ai_words.MOST_NOTES)
        if not found:
            return _said(NOT_FOUND, "not found")
        texts = [(one.title, self._notes.read(one.key).text) for one in found]

        def job() -> AppAnswer:
            asked, said = self._think(ai_words.question(about, texts), ai_words.ANSWER)
            if asked is Asked.STOPPED:
                return AppAnswer(ResultStatus.UNSUPPORTED, STOPPED, "stopped")
            answer = ai_words.answer_in(said, len(texts)) if asked is Asked.ANSWERED else None
            if answer is None:
                return _said(FOUND.format(names=_numbered([one.title for one in found]), first=found[0].title), "found")
            if not answer[0]:
                return _said(NOT_ANSWERED.format(names=_numbered([one.title for one in found])), "not answered")
            return _said(ANSWERED.format(answer=answer[0], names=", ".join(f"\"{texts[at - 1][0]}\"" for at in answer[1])), "answered")
        begun = self._begin(job, "Reading your notes")
        return _or_list(begun, found)

    def _changed(self, note: NoteText, wish: str) -> AppAnswer:
        """Let the AI write another text, and show it with a question."""
        if not note.text.strip():
            return _no(SAME.format(title=note.title), "empty")
        asked, said = self._think(ai_words.change(note.text, wish), ai_words.CHANGED)
        if asked is Asked.STOPPED:
            return AppAnswer(ResultStatus.UNSUPPORTED, STOPPED, "stopped")
        if asked is not Asked.ANSWERED:
            return _no(NO_AI, "no ai")
        text = ai_words.text_in(said)
        if not text:
            return _no(NO_USE, "not usable")
        if text == note.text.strip():
            return _said(SAME.format(title=note.title), "the same")
        return self._asked(_Question("save", self._clock(), note.key, note.mark, text + "\n", wish), NEW_TEXT.format(title=note.title, text=_short(text)))

    # -- the page ------------------------------------------------------------------------------------------------------

    def do(self, what: str) -> dict[str, object]:
        """Do what the user does on the page; return everything that it shows, and what to ``told``.

        ``show``; ``new``; ``save`` and JSON with ``key``, ``mark`` and ``text``; ``find`` and words; ``back`` and the title of a removed note; a word and the number of a note: ``open``, ``remove``,
        ``undo``, ``rename`` and a title, ``collect`` and the name of a collection, ``out`` and the number of one; a word and the number of a collection: ``forget``, ``drop`` and the place of a file;
        ``collection`` and a name.

        Raises:
            ValueError: If ``what`` is nothing of that.
        """
        word, _, rest = what.partition(" ")
        try:
            return {**self._done(word, rest), **self._view()}
        except NoteProblem as problem:
            try:
                view = self._view()
            except NoteProblem:
                view = {"notes": [], "collections": [], "removed": []}
            return {"told": str(problem), "problem": True, **view}

    def _done(self, word: str, rest: str) -> dict[str, object]:
        notes = self._notes
        if word == "show" and not rest:
            return {"told": ""}
        if word == "new" and not rest:
            return {"told": "", "open": self._shown(notes.write("", "New note"))}
        if word == "save":
            data = json.loads(rest)
            if not isinstance(data, dict) or set(data) != {"key", "mark", "text"} or type(data["key"]) is not int or not isinstance(data["mark"], str) or not isinstance(data["text"], str):
                raise ValueError("not understood")
            notes.save(data["key"], data["mark"], data["text"])
            return {"told": "Saved.", "open": self._shown(data["key"])}
        if word == "find" and rest.strip():
            return {"told": "", "found": [one.key for one in notes.find(rest)]}
        if word == "back" and rest.strip():
            return {"told": "It is there again.", "open": self._shown(notes.bring_back(rest))}
        if word == "collection" and rest.strip():
            notes.collect(rest)
            return {"told": ""}
        number, _, more = rest.partition(" ")
        if not re.fullmatch(r"\d{1,15}", number):
            raise ValueError("not understood")
        key = int(number)
        if word in ("open", "remove", "undo") and not more:
            if word == "open":
                return {"told": "", "open": self._shown(key)}
            if word == "remove":
                return {"told": f"\"{notes.remove(key)}\" is removed. You can bring it back below the list.", "open": None}
            return {"told": "This is the text from before." if notes.undo(key) else "There is no version before this one.", "open": self._shown(key)}
        if word == "rename" and more.strip():
            notes.rename(key, more)
            return {"told": "", "open": self._shown(key)}
        if word == "collect" and more.strip():
            notes.put(notes.collect(more).number, note=notes.title(key))
            return {"told": "", "open": self._shown(key)}
        if word == "out" and re.fullmatch(r"\d{1,9}", more):
            notes.take_out(int(more), note=notes.title(key))
            return {"told": "", "open": self._shown(key)}
        if word == "forget" and not more:
            notes.forget_collection(key)
            return {"told": "The collection is removed. Its notes and files are still there."}
        if word == "drop" and re.fullmatch(r"\d{1,3}", more):
            notes.take_out(key, file=int(more))
            return {"told": ""}
        raise ValueError("not understood")

    def _shown(self, key: int) -> dict[str, object]:
        note = self._notes.read(key)
        return {**asdict(note), "related": [one.key for one in self._notes.related(key)]}

    def _view(self) -> dict[str, object]:
        notes = self._notes.all()
        keys = {one.title: one.key for one in notes}
        return {"notes": [asdict(one) for one in notes[:MOST_SHOWN]], "removed": list(self._notes.removed()), "collections": [self._collection(one, keys) for one in self._notes.collections()]}

    def _collection(self, one: Collection, keys: dict[str, int]) -> dict[str, object]:
        spaces = {space.letter: space for space in self._files.workspaces}
        files = []
        for letter, way in one.files:
            found = file_at(spaces[letter], way) if letter in spaces else None
            name = way.rpartition("\\")[2]
            files.append({"key": self._files.offer(found).key if found is not None else 0, "name": name, "kind": category_of(Path(name).suffix.lower())})
        return {"number": one.number, "name": one.name, "notes": [keys[title] for title in one.notes if title in keys], "files": files}


def _or_list(begun: AppAnswer | Job, found: tuple[Note, ...]) -> AppAnswer | Job:
    """Without the AI, or while a game runs, the notes that fit are named."""
    if not isinstance(begun, AppAnswer):
        return begun
    return _said(FOUND.format(names=_numbered([one.title for one in found]), first=found[0].title), "found")


def _numbered(names: list[str] | tuple[str, ...]) -> str:
    more = [f"and {len(names) - MOST_NAMED} more"] if len(names) > MOST_NAMED else []
    return "\n".join((*(f"{at}. {name}" for at, name in enumerate(names[:MOST_NAMED], 1)), *more))


def _short(text: str) -> str:
    return text if len(text) <= MOST_TOLD else text[:MOST_TOLD].rstrip() + " ..."


def _said(message: str, reason: str) -> AppAnswer:
    return AppAnswer(ResultStatus.COMPLETED, message, reason)


def _no(message: str, reason: str) -> AppAnswer:
    return AppAnswer(ResultStatus.UNSUPPORTED, message, reason)
