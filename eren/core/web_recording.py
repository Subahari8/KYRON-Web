"""Recording in the conversation and on the page (Web CR-10 to CR-18).

"Start recording" makes everything ready: OBS is ON and runs in the background, and there is room. Then the user presses their own key of OBS, in whatever program
they are (CR-26); saying it once more or the button on the page start it as well. KYRON takes no key for this, because OBS hears its keys at the same time: the
Owner's test showed that a key of KYRON can mean "go live" there. KYRON reads the keys of OBS, names the right one, and warns of the one for streaming. Only F7, which
sets a mark, is taken, and only while something is recorded and OBS does not use it itself. While OBS records, EREN is silent and answers as text. A mark's note and the name of a file are in the answers only.
"""

from __future__ import annotations

import re
import threading
import time
from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from eren.conversation.recording import RecordingWish, understand
from eren.core.contracts import ResultStatus
from eren.core.web_apps import NO, TO_EREN, YES, AppAnswer, AppControl, AppNow
from eren.core.web_choices import Menu, Option
from eren.core.web_missions import result_of
from eren.core.web_offers import is_command
from eren.engines.projects import NotSaved, UserProjects
from eren.engines.recorder import ALREADY, DONE, ENGINE, KEY, MARK, NOT_REACHED, PRIVATE, PUBLIC, START, Recorder, RecorderProblem, Recording
from eren.engines.recording_files import LONGEST_NAME, safe_name
from eren.execution.mission_manager import MissionManager, MissionUnavailableError
from eren.execution.models import ActionStatus
from eren.planning.plan import Action, Plan, Step

QUESTION_SECONDS = 300.0
MISSION_SECONDS = 30.0
OPEN_SECONDS = 30.0  # for OBS to answer after it was opened
GOAL = "Start a recording"
OBS = "obs"
LITTLE = 10 * 2 ** 30
READY_SECONDS = 900.0  # so long the next "start recording" starts
MOST_NAMED, MOST_SHOWN = 5, 20
MOST_WAYS = 3
MOST_OFFERED = 6
_CALLED = re.compile(r"(?:(?:the )?(?:name|project) is|it is|it's|call it|(?:the )?project)\s+(?=\S)", re.IGNORECASE)

ASK_ON = "OBS Studio is OFF for me. Shall I turn it ON{open} and make it ready for recording? Please answer yes or no."
ASK_OPEN = "OBS Studio is not open. Shall I start it in the background and make it ready for recording? Please answer yes or no."
ASK_LITTLE = "Only {free} are free on the drive for recordings. Shall I start all the same? Please answer yes or no."
READY = "Ready for recording{project}{scene}. {how}"
PRESS = "Press {start} to start{again}. It works in every program."
NO_KEY = "OBS has no key for it, so please say \"start recording\" once more or press the button on the page."
MARK_KEY = " {key} sets a mark."
LIVE = " Careful: {key} starts a live stream in OBS."
NOT_READY = "All right, nothing is recorded."
STARTED = "Recording now{scene}. I am silent until it ends."
PAUSED = "The recording is paused. Say \"resume recording\" to go on."
GOES_ON = "The recording goes on."
SAVED = "The recording is saved: {time}, {size}{marks}. "
AS = "Its name is \"{name}\"."
AS_OBS = "It has the name that OBS gave it. Say \"save the last recording as\" and the name of a project to change that."
WHICH = "What is the name of the project?{known} To record without one, say \"record without a project\"."
KNOWN = " Tell me a name, or say {names}."
NEW_NAME = " Just tell me a name, and I make the project."
FOR_WHICH = "For which project shall it be? Choose one, or write a new name."
NO_NAME = "I cannot use this as a name. Please tell me another one."
SAVED_AS = "The last recording is \"{name}\" now."
NOT_FOUND = "The recording has ended after {time}, but I do not find its file. Please look at OBS."
MARKED = "Marked at {time}{note}."
IS_PRIVATE = "Private from {time}. Say \"private end\" when others may see it again. It is only a mark: the recording goes on."
IS_PUBLIC = "The private part ends at {time}."
RECORDS = "Yes, OBS has been recording for {time}{scene}."
PAUSES = "The recording is paused at {time}."
NOT_NOW_RECORDING = "No, nothing is being recorded now."
NONE_YET = "I know of no recordings yet. Say \"start recording\" to make one."
LIST = "Your newest recordings:\n{names}"
FOLDER = "The folder of this recording is open now."
FOLDER_BEHIND = "The folder is open, but behind this window: Windows did not let me put it in front. Please click it in the taskbar."
NO_FOLDER = "I do not find the folder of this recording any more."
FOLDER_OF = "The folder with your files is open now. Bring them into your editing program."
FILES_GONE = "I do not find these files any more."
SEVERAL_FOLDERS = "Your files lie in several folders. Which one shall I open?"
KEPT = "All right, nothing is recorded."
NOT_NOW = "This is not possible now, because KYRON is starting or stopping."
STILL = "I am still waiting for OBS. Please look at OBS."


class RecordControl:
    """``answer`` is called on EREN's request worker, ``do`` on the threads of the page's server."""

    def __init__(self, recorder: Recorder, apps: AppControl, missions: MissionManager, *, projects: UserProjects | None = None, explorer: Callable[[Path], str] = lambda _: "",
                 clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep) -> None:
        self._recorder, self._apps, self._missions, self._projects, self._explorer = recorder, apps, missions, projects, explorer
        self._clock, self._sleep = clock, sleep
        self._question: tuple[str, float] | None = None  # what a yes allows ("open" or "all"), and when it was asked
        self._closing = threading.Event()
        self._one = threading.Lock()  # one start at a time
        self._until = float("-inf")  # so long it is ready
        self._without = float("-inf")  # so long the user wants to record without a project
        self._room = False  # the user has agreed to little room
        self._changed: Callable[[], None] = lambda: None
        self.tell: Callable[[str, bool], None] = lambda _text, _good: None  # what a key has led to, for a notification

    @property
    def news(self) -> int:
        """A number that changes with everything that the page should show."""
        return self._recorder.news

    @property
    def recording(self) -> bool:
        """Whether something is being recorded: EREN is silent then."""
        return self._recorder.recording

    def begin(self, changed: Callable[[], None]) -> None:
        """KYRON starts; ``changed`` is called after every change."""
        self._changed, self._recorder.changed = changed, self._look_changed
        self._recorder.key.pressed = self._key
        self._recorder.project, self._recorder.project_name = self._project, self._project_name
        self._recorder.expecting, self._recorder.over = lambda: self.ready, self._over
        self._recorder.begin()

    def close(self) -> None:
        """KYRON stops. A recording goes on in OBS."""
        self._closing.set()
        self._recorder.close()

    def drop_question(self) -> None:
        """Another part of EREN has taken the message."""
        self._question = None

    # -- the conversation ----------------------------------------------------------------------------------------------

    def answer(self, text: str) -> AppAnswer | None:
        """Answer ``text``, or return ``None`` if it is about none of this."""
        question, self._question = self._question, None
        if question is not None and self._clock() - question[1] < QUESTION_SECONDS:
            short = TO_EREN.sub("", " ".join(text.split())).strip(" .!?")
            if NO.fullmatch(short):
                return _said(KEPT, "declined")
            if question[0] == "name" and not is_command(text) and understand(text) is None and not short.endswith("?") and "?" not in text:
                return self._take(_CALLED.sub("", short, count=1))
            if question[0] != "name" and YES.fullmatch(short):
                return self._begin(question[0])
        wish = understand(text)
        if wish is None:
            return None
        if wish.what == "start":
            return self._begin("")
        if wish.what == "for":
            return self._take(wish.note)
        if wish.what == "without":
            self._without = self._clock() + READY_SECONDS
            return self._begin("")
        if wish.what == "save as":
            return self._save_as(wish.note)
        if wish.what == "cancel":
            if not self.ready:
                return None
            self._not_ready()
            return _said(NOT_READY, "not ready")
        if wish.what == "state":
            return self._state()
        if wish.what == "list":
            return self._list()
        if wish.what == "folder":
            told, worked = self._folder(0)
            return _said(told, "folder") if worked else _no(told, "no folder")
        try:
            return _said(self._change(wish), wish.what)
        except RecorderProblem as problem:
            return _no(str(problem), f"{wish.what}: not done")

    def _begin(self, allowed: str) -> AppAnswer:
        told, ask = self._start(allowed)
        if ask:
            self._question = (ask, self._clock())
            return AppAnswer(ResultStatus.COMPLETED, told, "question: recording", self._names(told) if ask == "name" else None)
        return _said(told, "started") if self._recorder.recording else _said(told, "ready") if self.ready else _no(told, "not started")

    def _start(self, allowed: str) -> tuple[str, str]:
        """Make everything ready or, if it is, start; return what to tell, and what a yes would allow if something must be asked first."""
        with self._one:
            if self._closing.is_set():
                return NOT_NOW, ""
            if self._recorder.recording:
                return ALREADY, ""
            state = self._apps.state(OBS)
            if state.obstacle:
                return state.obstacle, ""
            if not self.ready and not self._project() and not self._nameless and self._projects is not None:
                return self._which(), "name"
            if not state.on or state.closed:
                if not allowed:
                    return (ASK_OPEN if state.on else ASK_ON.format(open=", start it in the background" if state.closed else "")), "open"
                if (problem := self._apps.turn_on_and_start(OBS)):
                    return problem, ""
                end = self._clock() + OPEN_SECONDS
                while (seen := self._recorder.look(now=True)).status is None and self._clock() < end and not self._closing.is_set() and "password" not in seen.problem:
                    self._sleep(0.5)
            seen = self._recorder.look(now=True)
            if seen.status is not None and seen.status.free is not None and seen.status.free < LITTLE and allowed != "all" and not (self._room and self.ready):
                return ASK_LITTLE.format(free=_amount(seen.status.free)), "all"
            if seen.status is None:
                self._not_ready()
                return seen.problem or NOT_REACHED, ""
            if seen.status.active:
                return ALREADY, ""
            if not self.ready:
                return self._make_ready(allowed == "all"), ""
            self._recorder.executor.agree()
            try:
                number = self._missions.submit(Plan(GOAL, (Step(GOAL, (Action(ENGINE, START),)),)))
            except MissionUnavailableError:
                self._recorder.executor.forget()
                return NOT_NOW, ""
            mission = result_of(self._missions, number, threading.Event(), self._closing, self._clock, MISSION_SECONDS)
            done = mission.actions[0] if mission is not None else None
            if done is None or done.status is not ActionStatus.COMPLETED:
                self._recorder.executor.forget()  # nothing begins later, when nobody expects it
                return (done.message if done is not None and done.message else STILL), ""
            self._until = float("-inf")
        return STARTED.format(scene=self._scene()), ""

    # -- the project ---------------------------------------------------------------------------------------------------

    @property
    def _nameless(self) -> bool:
        return self._clock() < self._without

    def _project(self) -> int:
        """Return the number of the project to which a recording belongs now, or 0."""
        present = self._projects.present() if self._projects is not None and not self._nameless else None
        return present.number if present is not None else 0

    def _project_name(self, number: int) -> str:
        card = self._projects.card(number) if self._projects is not None and number else None
        return card.name if card is not None else ""

    def recordings_of(self, project: int) -> int:
        """Return how many finished recordings a project has whose file was found."""
        return sum(one.project == project and one.state == DONE for one in self._recorder.recordings())

    def _which(self) -> str:
        names = [f"\"record for {card.name}\"" for card in self._projects.cards()[:MOST_WAYS]] if self._projects is not None else []
        return WHICH.format(known=KNOWN.format(names=", or ".join(names)) if names else NEW_NAME)

    def _names(self, told: str) -> Menu:
        """Offer the newest projects; another name can be written."""
        cards = self._projects.cards()[:MOST_OFFERED] if self._projects is not None else ()
        return Menu(told, (*(Option(card.name, hint="Project", part="recording", do=lambda name=card.name: self.record_for(name)) for card in cards),
                           Option("Without a project", "record without a project", "It keeps the name that OBS gives it")), write="The name of a new project", part="recording", take=self.record_for)

    def record_for(self, name: str) -> AppAnswer:
        """Make everything ready for a recording of this project, which is a new one if there is none with this name."""
        return self._take(_CALLED.sub("", name.strip(" .!"), count=1))

    def options(self) -> tuple[Option, ...]:
        """Return what the user can do with recordings now."""
        present = self._recorder.present()
        if present is not None:
            private = present.marks and any(mark.kind == PRIVATE for mark in present.marks) and [mark.kind for mark in present.marks if mark.kind != MARK][-1] == PRIVATE
            return (Option("Set a mark", "mark this", f"Or press {KEY}"), Option("Private part ends", "private end") if private else Option("Private part begins", "private from here", "Only a mark: the recording goes on"),
                    Option("Go on", "resume recording") if self._paused() else Option("Pause", "pause recording"), Option("Stop the recording", "stop recording"))
        name = self._project_name(self._project())
        ways = [Option("Start now", "start recording", f"For {name}" if name else ""), Option("Not now", "cancel recording")] if self.ready else [Option("Get ready for recording", "start recording", f"For {name}" if name else "I ask for the project")]
        if self._projects is not None:
            ways.append(Option("Record for another project" if name else "Record for a project", part="recording", do=self._for_another))
        last = next(iter(self._finished()), None)
        if last is not None:
            ways += [Option("Show my recordings", "show my recordings"), Option("Open the folder of the last one", "open the last recording", last.name)]
            if not last.name and last.state == DONE and name:
                ways.append(Option("Give the last one its name", part="recording", do=lambda: self._save_as(name), hint=f"For {name}"))
        return tuple(ways)

    def _paused(self) -> bool:
        status = self._recorder.look().status
        return status is not None and status.paused

    def _for_another(self) -> AppAnswer:
        return AppAnswer(ResultStatus.COMPLETED, FOR_WHICH, "options: recording", self._names(FOR_WHICH))

    def newest(self) -> tuple[Recording, ...]:
        """Return the finished recordings whose files were found, the newest first."""
        return tuple(one for one in self._finished() if one.file and one.state == DONE)

    def about(self, one: Recording) -> str:
        """Return the length and the marks of a recording in a few words."""
        marks = sum(mark.kind == MARK for mark in one.marks)
        return ", ".join(filter(None, (_time(one.milliseconds), f"{marks} mark{'s' if marks != 1 else ''}" if marks else "")))

    def show_files(self, footage: tuple[str, ...]) -> AppAnswer:
        """Open the folder in which the files of a project lie. ``footage`` as in ``Card``."""
        files = [self.file_of(int(mark.partition(":")[2])) if re.fullmatch(r"recording:\d{1,9}", mark) else Path(mark) for mark in footage]
        folders = list(dict.fromkeys(one.parent for one in files if one is not None and one.is_file()))
        if not folders:
            return _no(FILES_GONE, "no files")
        if len(folders) > 1:
            return AppAnswer(ResultStatus.COMPLETED, SEVERAL_FOLDERS, "options: recording", Menu(SEVERAL_FOLDERS, tuple(Option(one.name, hint=str(one), part="recording", do=lambda one=one: self._shown(one)) for one in folders), part="recording"))
        return self._shown(folders[0])

    def _shown(self, folder: Path) -> AppAnswer:
        shown = self._explorer(folder)
        return _said(FOLDER_OF if shown == "front" else FOLDER_BEHIND, "folder") if shown else _no(FILES_GONE, "no folder")

    def file_of(self, number: int) -> Path | None:
        """Return where a recording lies now."""
        return next((Path(one.file) for one in self._finished() if one.number == number and one.file), None)

    def _open(self, name: str) -> str:
        """Make the project with this name the present one, or a new one; return why that did not work, or an empty text."""
        name = " ".join(name.strip(" \"'").split())
        if self._projects is None or not safe_name(name) or len(name) > LONGEST_NAME:
            return NO_NAME
        try:
            if (card := self._projects.named(name)) is not None:
                self._projects.use(card.number)
            else:
                self._projects.add(name)
        except (NotSaved, OSError):
            return NO_NAME
        self._without = float("-inf")
        return ""

    def _take(self, name: str) -> AppAnswer:
        """The user has named the project: go on with the start."""
        if problem := self._open(name):
            self._question = ("name", self._clock())
            return _no(problem, "no name")
        return self._begin("")

    def _save_as(self, name: str) -> AppAnswer:
        """Give the last recording to a project, which becomes the present one."""
        if problem := self._open(name):
            return _no(problem, "no name")
        try:
            return _said(SAVED_AS.format(name=self._recorder.name_last(self._project()).name), "named")
        except RecorderProblem as problem:
            return _no(str(problem), "not named")

    # -- the keys ------------------------------------------------------------------------------------------------------

    @property
    def ready(self) -> bool:
        """Whether everything is prepared, so that saying it once more starts the recording."""
        return self._clock() < self._until and not self._recorder.recording

    def _make_ready(self, little_room: bool) -> str:
        self._until, self._room = self._clock() + READY_SECONDS, little_room
        self._changed_too()
        keys = self._recorder.keys
        how = PRESS.format(start=keys.start, again=f", and {keys.stop} again to stop" if keys.stop == keys.start else f", and {keys.stop} to stop" if keys.stop else "") if keys.start else NO_KEY
        name = self._project_name(self._project())
        return READY.format(project=f" \"{name}\"" if name else "", scene=self._scene(), how=how) + (MARK_KEY.format(key=KEY) if KEY not in keys.used else "") + (LIVE.format(key=keys.stream) if keys.stream else "")

    def _not_ready(self) -> None:
        self._until = self._without = float("-inf")
        self._changed_too()

    def _look_changed(self) -> None:
        """Something about recording has changed: the key for marks belongs to KYRON exactly while something is recorded."""
        recording = self._recorder.recording
        if recording:
            self._until = self._without = float("-inf")  # it was for this one recording, whose project is noted now
        self._recorder.key.turn(recording and KEY not in self._recorder.keys.used)
        self._changed_too()

    def _changed_too(self) -> None:
        self._recorder.news += 1
        self._changed()

    def _over(self, done: Recording) -> None:
        """A recording was ended with the user's own key of OBS."""
        self.tell(self._saved(done), done.state == DONE)

    def _key(self) -> None:
        """The key for marks was pressed; on its own thread, which must not wait."""
        threading.Thread(target=self.press, name="eren-mark-press", daemon=True).start()

    def press(self) -> None:
        """Set a mark without a note."""
        try:
            self._recorder.mark()
        except RecorderProblem as problem:
            self.tell(str(problem), False)

    def picture(self) -> bytes:
        """Return a small picture of what OBS shows now, or nothing."""
        return self._recorder.picture()

    def _change(self, wish: RecordingWish) -> str:
        """Pause, go on, stop or mark. Raises ``RecorderProblem``."""
        if wish.what in ("pause", "go on"):
            self._recorder.pause(wish.what == "pause")
            return PAUSED if wish.what == "pause" else GOES_ON
        if wish.what == "stop":
            return self._saved(self._recorder.stop())
        mark = self._recorder.mark({"mark": MARK, "private": PRIVATE, "public": PUBLIC}[wish.what], wish.note)
        if mark.kind == MARK:
            return MARKED.format(time=_clock(mark.at), note=f": {mark.note}" if mark.note else "")
        return (IS_PRIVATE if mark.kind == PRIVATE else IS_PUBLIC).format(time=_clock(mark.at))

    @staticmethod
    def _saved(done: Recording) -> str:
        marks = sum(mark.kind == MARK for mark in done.marks)
        return SAVED.format(time=_time(done.milliseconds), size=_amount(done.size), marks=f", {marks} mark{'s' if marks != 1 else ''}" if marks else "") + (AS.format(name=done.name) if done.name else AS_OBS) if done.state == DONE else NOT_FOUND.format(time=_time(done.milliseconds))

    def _state(self) -> AppAnswer:
        seen = self._recorder.look(now=True)
        if seen.problem:
            return _no(seen.problem, "not known")
        if seen.status is None or not seen.status.active:
            return _said(NOT_NOW_RECORDING, "not recording")
        time_ = _time(seen.status.milliseconds)
        return _said(PAUSES.format(time=time_) if seen.status.paused else RECORDS.format(time=time_, scene=self._scene()), "recording")

    def _scene(self) -> str:
        status = self._recorder.look().status
        return f", scene \"{status.scene}\"" if status is not None and status.scene else ""

    def _finished(self) -> list[Recording]:
        present = self._recorder.present()
        return [one for one in self._recorder.recordings() if present is None or one.number != present.number]

    def _list(self) -> AppAnswer:
        known = self._finished()[:MOST_NAMED]
        if not known:
            return _said(NONE_YET, "none")
        return _said(LIST.format(names="\n".join(f"{at}. {self._line(one)}" for at, one in enumerate(known, 1))), "list")

    def _line(self, one: Recording) -> str:
        day, project, marks = datetime.fromisoformat(one.started), self._project_name(one.project) if one.project else "", sum(mark.kind == MARK for mark in one.marks)
        if one.name:
            project = ""
        return ", ".join(filter(None, (f"\"{one.name}\"" if one.name else "", f"{day.day} {day:%B, %H:%M}", _time(one.milliseconds), f"project \"{project}\"" if project else "", f"{marks} mark{'s' if marks != 1 else ''}" if marks else "",
                                       "" if one.state == DONE else "file not found")))

    def _folder(self, number: int) -> tuple[str, bool]:
        one = next((one for one in self._finished() if one.file and number in (0, one.number)), None)
        if one is None:
            return NONE_YET if not number else NO_FOLDER, False
        shown = self._explorer(Path(one.file).parent)
        return (FOLDER if shown == "front" else FOLDER_BEHIND if shown else NO_FOLDER), bool(shown)

    # -- the page ------------------------------------------------------------------------------------------------------

    def do(self, what: str) -> dict[str, object]:
        """``show``; ``cancel`` what was made ready; ``start`` with what the user has allowed (nothing, ``open`` or ``all``); ``pause``, ``go on``, ``stop``, ``mark`` with a note, ``private``,
        ``public``; ``for`` and the name of a project or ``without`` one; ``folder`` and the number of a recording.

        Raises:
            ValueError: If ``what`` is nothing of that.
        """
        word, _, rest = what.partition(" ")
        told = ask = ""
        if word == "for" and rest.strip() and len(rest) <= 200:
            told = self._open(rest)
            told, ask = (told, "name") if told else self._start("")
        elif what == "without":
            self._without = self._clock() + READY_SECONDS
            told, ask = self._start("")
        elif word == "start" and rest in ("", "open", "all"):
            told, ask = self._start(rest)
        elif what in ("pause", "go on", "stop", "private", "public") or word == "mark" and len(rest) <= 200:
            try:
                told = self._change(RecordingWish("mark", rest) if word == "mark" else RecordingWish(what))
            except RecorderProblem as problem:
                told = str(problem)
        elif word == "folder" and rest.isascii() and rest.isdigit() and len(rest) < 10:
            told = self._folder(int(rest))[0]
        elif what == "cancel":
            self._not_ready()
            told = NOT_READY
        elif what != "show":
            raise ValueError("not understood")
        seen, present, keys = self._recorder.wanted(), self._recorder.present(), self._recorder.keys
        state = self._apps.state(OBS) if seen.status is None else AppNow(on=True, closed=False)  # with an answer of OBS it is clear
        return {"told": told, "ask": ask, "ready": self.ready, "keys": {"start": keys.start, "stop": keys.stop, "stream": keys.stream, "mark": KEY if KEY not in keys.used else ""}, "on": state.on, "open": not state.closed, "problem": seen.problem or state.obstacle, "status": asdict(seen.status) if seen.status is not None else None,
                "project": self._project_name(present.project if present is not None else self._project()), "marks": [asdict(mark) for mark in present.marks] if present is not None else [],
                "recordings": [{"number": one.number, "name": one.name, "started": one.started, "milliseconds": one.milliseconds, "size": one.size, "found": one.state == DONE, "project": self._project_name(one.project) if one.project else "",
                                "marks": sum(mark.kind == MARK for mark in one.marks)} for one in self._finished()[:MOST_SHOWN]]}


def _clock(milliseconds: int) -> str:
    seconds = milliseconds // 1000
    return f"{seconds // 3600}:{seconds % 3600 // 60:02}:{seconds % 60:02}" if seconds >= 3600 else f"{seconds // 60}:{seconds % 60:02}"


def _time(milliseconds: int) -> str:
    seconds = milliseconds // 1000
    parts = [f"{number} {what}{'s' if number != 1 else ''}" for number, what in ((seconds // 3600, "hour"), (seconds % 3600 // 60, "minute"), (seconds % 60, "second")) if number]
    return " and ".join(parts[:2]) or "less than a second"


def _amount(size: int) -> str:
    return f"{size / 2 ** 30:.0f} GB" if size >= 10 * 2 ** 30 else f"{size / 2 ** 30:.1f} GB" if size >= 2 ** 30 else f"{max(size / 2 ** 20, 0.1):.0f} MB" if size >= 2 ** 20 else "less than 1 MB"


def _said(message: str, reason: str) -> AppAnswer:
    return AppAnswer(ResultStatus.COMPLETED, message, reason)


def _no(message: str, reason: str) -> AppAnswer:
    return AppAnswer(ResultStatus.UNSUPPORTED, message, reason)
