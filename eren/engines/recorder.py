"""Recording with OBS on this computer (Web CR-10 to CR-18).

KYRON starts a recording only for a yes of the user that counts once. Pause, stop and marks are done at once and never wait behind another task. What OBS is
doing is looked at again and again, also when the user works in OBS itself, so that EREN is silent during every recording. OBS keeps its own folder and settings;
no recording is deleted, and only ``recording_files`` gives one the name of its project. While OBS is OFF under Applications, it is not even asked. Names and notes never go into the log or a mission.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from pathlib import Path

from eren.engines.apps import Applications, Now
from eren.execution.registry import ActionResult, ExecutorMetadata, completed, outcome_unknown, refused
from eren.planning.plan import Action
from eren.engines.recording_files import VIDEOS, RecordingFiles
from integrations.obs.line import (SETUP_COMMAND, ObsAuthFailed, ObsConnectionLost, ObsCredentialMissing, ObsError, ObsLine, ObsRequestFailed, Keys, Status)
from integrations.windows.hotkey import NAME, HotKey
from shared.storage.recordings import DONE, LONGEST_NOTE, MARK, MOST_MARKS, PRIVATE, PUBLIC, RUNNING, UNKNOWN, Mark, Recording, RecordingStore

__all__ = ["DONE", "ENGINE", "MARK", "PRIVATE", "PUBLIC", "START", "Mark", "Recorder", "RecorderProblem", "Recording", "Status"]
_LOGGER = logging.getLogger(__name__)
ENGINE, START, OBS = "RECORDER", "START", "obs"
KEY = NAME  # the key that sets a mark
NOT_AGREED = "A recording starts only when you say so, so nothing was started."
NOT_REACHED = "I cannot reach OBS. It may still be starting, or a question is open in its window. Please look at OBS."
NO_PASSWORD = "I do not have the password of OBS. Please store it once with this command, which does not show it: " + SETUP_COMMAND
WRONG_PASSWORD = "OBS does not accept the stored password. Please store the right one with this command, which does not show it: " + SETUP_COMMAND
REFUSED = "OBS did not do it. Please look at OBS."
PERHAPS = "I am not sure whether OBS is recording now. Please look at OBS."
NOT_RECORDING = "OBS is not recording now."
ALREADY = "OBS is recording already."
NOT_KEPT = "I could not save this mark."
NONE_FINISHED = "There is no finished recording yet."
HAS_NAME = "The last recording has the name \"{name}\" already."
FILE_GONE = "I do not find the file of the last recording any more."
NOT_NAMED = "I could not give it this name, so it is as before. It may lie on another drive, or another program uses it now."
TOO_MANY = "This recording has the largest number of marks already."
READY_SECONDS, BUSY_SECONDS, CALM_SECONDS, LOOKED_SECONDS = 0.3, 1.0, 5.0, 10.0  # between two looks, the first while the user is about to start; so long after the page has asked it is "busy"
CONFIRM_SECONDS, FILE_SECONDS = 5.0, 5.0
PREVIEW_SIDE = 960  # pixels of the longer side
AGAIN_SECONDS = 60.0  # after a wrong password
NEAR_SECONDS = 10.0  # so far a file's birth may be from the start of its recording


class RecorderProblem(Exception):
    """Something did not work; the text is for the user."""


@dataclass(frozen=True)
class Look:
    """What is known now. ``status`` is ``None`` while OBS cannot be reached; ``problem`` says why, if it is known."""

    status: Status | None = None
    problem: str = ""


class RecorderExecutor:
    """Starts a recording, on the mission worker."""

    def __init__(self, start: Callable[[], ActionResult]) -> None:
        self._start, self._guard = start, threading.Lock()
        self._agreed = self._closed = False

    @property
    def metadata(self) -> ExecutorMetadata:
        return ExecutorMetadata(engine=ENGINE, name="Recorder", contract_version="1", action_timeout=30.0)

    @property
    def capabilities(self) -> frozenset[str]:
        return frozenset({START})

    def agree(self) -> None:
        """The user has said that a recording shall start; it counts once."""
        with self._guard:
            self._agreed = True

    def forget(self) -> None:
        """The start did not happen: what was said does not count later."""
        with self._guard:
            self._agreed = False

    def execute(self, action: Action) -> ActionResult:
        with self._guard:
            agreed, self._agreed = self._agreed, False
        if action.action != START or action.details or not agreed or self._closed:
            return refused(NOT_AGREED)
        return self._start()

    def shutdown(self) -> None:
        """KYRON stops. A recording goes on in OBS."""
        self._closed = True


class Recorder:
    """What EREN and the page may do with OBS. Safe to use from several threads."""

    def __init__(self, applications: Applications, store: RecordingStore, line: ObsLine | None = None, key: HotKey | None = None, files: RecordingFiles | None = None, *, clock: Callable[[], float] = time.monotonic,
                 now: Callable[[], datetime] = lambda: datetime.now().astimezone(), sleep: Callable[[float], None] = time.sleep) -> None:
        """Nothing is read or connected yet."""
        self._applications, self._store = applications, store
        self._line = line if line is not None else ObsLine()
        self._files = files if files is not None else RecordingFiles(None)
        self.key = key if key is not None else HotKey()
        self._clock, self._now, self._sleep = clock, now, sleep
        self.executor = RecorderExecutor(self._start)
        self._work = threading.RLock()  # one look or change at a time
        self._keep = threading.RLock()  # the list
        self._look = Look()
        self._list: tuple[Recording, ...] | None = None
        self._asked = self._wait_until = float("-inf")
        self._length = 0  # of the recording that runs, in milliseconds
        self._wake, self._closing = threading.Event(), threading.Event()
        self._thread: threading.Thread | None = None
        self.project: Callable[[], int] = lambda: 0  # the number of the user's present project
        self.project_name: Callable[[int], str] = lambda _: ""
        self.changed: Callable[[], None] = lambda: None
        self.expecting: Callable[[], bool] = lambda: False  # whether the user is about to start with their own key of OBS
        self.over: Callable[[Recording], None] = lambda _: None  # a recording was ended in OBS, not by KYRON
        self.keys = Keys()
        self.news = 0

    # -- the life of KYRON ---------------------------------------------------------------------------------------------

    def begin(self) -> None:
        """KYRON starts: look at OBS from now on."""
        self.key.begin()
        self._thread = threading.Thread(target=self._watch, name="eren-recorder", daemon=True)
        self._thread.start()

    def close(self) -> None:
        """KYRON stops. A recording goes on in OBS, and the next start of KYRON finds it."""
        self._closing.set()
        self.key.close()
        self._wake.set()
        if self._thread is not None:
            self._thread.join(timeout=5.0)
        self._line.close()

    def _watch(self) -> None:
        while not self._closing.is_set():
            try:
                self.look()
            except Exception as error:  # noqa: BLE001 - looking must go on, whatever happens
                _LOGGER.error("Looking at OBS failed (%s).", type(error).__name__)
            busy = self._line.connected or self.recording or self._clock() - self._asked < LOOKED_SECONDS
            self._wake.wait(READY_SECONDS if self.expecting() else BUSY_SECONDS if busy else CALM_SECONDS)
            self._wake.clear()

    # -- looking -------------------------------------------------------------------------------------------------------

    @property
    def recording(self) -> bool:
        """Whether OBS records or pauses now, as far as is known: EREN is silent then."""
        status = self._look.status
        return status is not None and status.active

    @property
    def idle(self) -> bool:
        """Whether OBS surely records nothing now; ``False`` also while it cannot be reached."""
        status = self._look.status
        return status is not None and not status.active

    def wanted(self) -> Look:
        """The page looks: return what is known, and look more often for a while."""
        fresh = self._clock() - self._asked < LOOKED_SECONDS
        self._asked = self._clock()
        if not fresh:
            self._wake.set()
        return self._look

    def look(self, *, now: bool = False) -> Look:
        """Look at OBS and keep the list right. ``now``: the user waits, so ask even after a wrong password."""
        done = None
        with self._work:
            before, self._look = self._look, self._ask(now)
            was, status = before.status is not None and before.status.active, self._look.status
            if status is not None:
                if status.active:
                    self._follow(status)
                    self._length = status.milliseconds
                elif self._running() is not None:
                    done = self._ended(self._folder())
            changed = was != (status is not None and status.active) or (before.status is None) != (status is None) or before.problem != self._look.problem or (
                before.status is not None and status is not None and before.status.paused != status.paused)
        if changed:
            self._tell()
        if done is not None:
            self.over(done)
        return self._look

    def _ask(self, now: bool) -> Look:
        if not self._applications.is_on(OBS):
            self._line.close()
            return Look()
        if not self._line.connected:
            if not now and self._clock() < self._wait_until:
                return Look(problem=self._look.problem)
            if self._applications.now(OBS)[0] is Now.CLOSED:
                return Look()
        try:
            if not self._line.connected:
                self.keys = self._line.keys()
            return Look(self._line.status())
        except (ObsCredentialMissing, ObsAuthFailed) as error:
            self._wait_until = self._clock() + AGAIN_SECONDS
            return Look(problem=NO_PASSWORD if isinstance(error, ObsCredentialMissing) else WRONG_PASSWORD)
        except ObsError:
            return Look(problem=NOT_REACHED)

    def picture(self) -> bytes:
        """Return a small picture of what OBS shows now, or nothing; it is kept nowhere."""
        status = self._look.status
        if status is None or not status.scene or not status.width or not status.height:
            return b""
        share = PREVIEW_SIDE / max(status.width, status.height)
        try:
            return self._line.preview(status.scene, max(8, round(status.width * share)), max(8, round(status.height * share)))
        except ObsError:
            return b""

    # -- starting, pausing, stopping -----------------------------------------------------------------------------------

    def _start(self) -> ActionResult:
        """On the mission worker, after the user's word."""
        with self._work:
            seen = self.look(now=True)
            if seen.status is None:
                return refused(seen.problem or NOT_REACHED)
            if seen.status.active:
                return refused(ALREADY)
            try:
                self._line.start()
            except ObsRequestFailed:
                return refused(REFUSED)
            except ObsError:
                return outcome_unknown(PERHAPS)
            end = self._clock() + CONFIRM_SECONDS
            while not self.look(now=True).status or not self.recording:  # OBS answers before it records
                if self._clock() >= end:
                    return outcome_unknown(PERHAPS)
                self._sleep(0.2)
        _LOGGER.info("A recording was started.")
        return completed("Recording.")

    def pause(self, on: bool) -> None:
        """Pause or go on. Raises ``RecorderProblem``."""
        with self._work:
            status = self._active()
            if status.paused is on:
                raise RecorderProblem("The recording is paused already." if on else "The recording is running already.")
            self._do(lambda: self._line.pause(on))
            if on and (running := self._running()) is not None:
                self._replace(replace(running, paused=True))
            end = self._clock() + CONFIRM_SECONDS
            while (seen := self.look(now=True).status) is None or seen.paused is not on:
                if self._clock() >= end:
                    raise RecorderProblem(PERHAPS)
                self._sleep(0.1)

    def stop(self) -> Recording:
        """End the recording; return it with its file. Raises ``RecorderProblem``."""
        with self._work:
            self._active()
            file = self._do(self._line.stop)
            end = self._clock() + CONFIRM_SECONDS
            while (seen := self._ask(True)).status is None or seen.status.active:
                if self._clock() >= end:
                    raise RecorderProblem(PERHAPS)
                self._sleep(0.1)
            done = self._ended(self._folder(), file)
            self._look = seen
        _LOGGER.info("A recording was ended.")
        self._tell()
        if done is None:
            raise RecorderProblem(NOT_RECORDING)
        return done

    def mark(self, kind: str = MARK, note: str = "") -> Mark:
        """Set a mark at the present time of the recording. Raises ``RecorderProblem``."""
        with self._work:
            status = self.look(now=True).status
            if status is None or not status.active:
                raise RecorderProblem(self._look.problem or NOT_RECORDING)
            running = self._running()
            if running is None:
                raise RecorderProblem(NOT_KEPT)
            if len(running.marks) >= MOST_MARKS:
                raise RecorderProblem(TOO_MANY)
            mark = Mark(status.milliseconds, kind, " ".join("".join(sign if sign.isprintable() else " " for sign in note).split())[:LONGEST_NOTE])
            if not self._replace(replace(running, marks=(*running.marks, mark))):
                raise RecorderProblem(NOT_KEPT)
        self._tell()
        return mark

    def _active(self) -> Status:
        seen = self.look(now=True)
        if seen.status is None or not seen.status.active:
            raise RecorderProblem(seen.problem or NOT_RECORDING)
        return seen.status

    @staticmethod
    def _do(what: Callable[[], object]) -> str:
        try:
            done = what()
        except ObsRequestFailed:
            raise RecorderProblem(REFUSED) from None
        except ObsConnectionLost:
            raise RecorderProblem(PERHAPS) from None
        except ObsError:
            raise RecorderProblem(NOT_REACHED) from None
        return done if isinstance(done, str) else ""

    # -- the list ------------------------------------------------------------------------------------------------------

    def recordings(self) -> tuple[Recording, ...]:
        """Return what is remembered, the newest first."""
        with self._keep:
            return self._load()[::-1]

    def present(self) -> Recording | None:
        """Return the recording that runs now."""
        return self._running() if self.recording else None

    def _load(self) -> tuple[Recording, ...]:
        if self._list is None:
            try:
                self._list = self._store.load()
            except OSError as error:
                _LOGGER.error("The list of recordings cannot be read (%s).", type(error).__name__)
                return ()  # and it is not overwritten
        return self._list

    def _save(self, recordings: tuple[Recording, ...]) -> bool:
        with self._keep:
            if self._list is None:
                return False
            try:
                self._store.save(recordings)
            except OSError as error:
                _LOGGER.error("The list of recordings cannot be saved (%s).", type(error).__name__)
                return False
            self._list = recordings
            return True

    def _running(self) -> Recording | None:
        with self._keep:
            return next((one for one in reversed(self._load()) if one.state == RUNNING), None)

    def _replace(self, new: Recording) -> bool:
        with self._keep:
            return self._save(tuple(new if one.number == new.number else one for one in self._load()))

    def _follow(self, status: Status) -> None:
        """OBS records: make sure that exactly this recording is in the list as the running one."""
        began, running = self._now() - timedelta(milliseconds=status.milliseconds), self._running()
        if running is not None:
            behind = (began - datetime.fromisoformat(running.started)).total_seconds()
            last = max((mark.at for mark in running.marks), default=0)
            if -NEAR_SECONDS <= behind <= NEAR_SECONDS or behind > 0 and (running.paused or status.paused) and status.milliseconds >= last:
                if status.paused and not running.paused:
                    self._replace(replace(running, paused=True))
                return
            self._ended(self._folder())  # that was another one, which ended while KYRON did not look
        with self._keep:
            known = self._load()
            self._save((*known, Recording(max((one.number for one in known), default=0) + 1, began.isoformat(timespec="seconds"), project=self.project(), paused=status.paused)))

    def _ended(self, folder: str, file: str = "") -> Recording | None:
        """The running recording is over: find its file and keep what is known."""
        running = self._running()
        if running is None:
            return None
        path = Path(file) if file else _born(Path(folder), datetime.fromisoformat(running.started)) if folder else None
        size = self._size(path) if path is not None else 0
        last, self._length = self._length, 0
        done = replace(running, state=DONE if size else UNKNOWN, file=str(path) if size else "", size=size, milliseconds=max(last, *(mark.at for mark in running.marks), 0))
        self._replace(done)
        return self._named(done) if done.project else done

    def _named(self, one: Recording) -> Recording:
        """Give a finished recording the name of its project; it stays as it is if that does not work."""
        project = self.project_name(one.project)
        if not one.file or one.name or not project:
            return one
        with self._keep:
            others = [other for other in self._load() if other.project == one.project and other.number != one.number and other.file and other.name]
        try:
            place, moved = self._files.give_name(Path(one.file), project, [Path(other.file) for other in others], one.marks, one.milliseconds)
        except OSError as error:
            _LOGGER.warning("A recording keeps the name that OBS gave it (%s).", type(error).__name__)
            return one
        new = replace(one, file=str(place), name=place.stem)
        with self._keep:
            self._save(tuple(new if other.number == one.number else replace(other, file=str(moved[Path(other.file)])) if other.file and Path(other.file) in moved else other for other in self._load()))
        return new

    def name_last(self, project: int) -> Recording:
        """Give the newest recording, which has no project's name yet, to ``project``. Raises ``RecorderProblem``."""
        with self._work:
            last = next((one for one in self.recordings() if one.state != RUNNING), None)
            if last is None:
                raise RecorderProblem(NONE_FINISHED)
            if last.name:
                raise RecorderProblem(HAS_NAME.format(name=last.name))
            if not last.file or not Path(last.file).is_file():
                raise RecorderProblem(FILE_GONE)
            new = self._named(replace(last, project=project))
            if not new.name:
                raise RecorderProblem(NOT_NAMED)
        self._tell()
        return new

    def _size(self, path: Path) -> int:
        """Return the size of a recording that is there and does not grow any more, or 0."""
        end, last = self._clock() + FILE_SECONDS, -1
        while True:
            try:
                size = path.stat().st_size
            except OSError:
                size = 0
            if size and (size == last or self._clock() >= end):
                return size
            if self._clock() >= end:
                return 0
            last = size
            self._sleep(0.2)

    def _folder(self) -> str:
        try:
            return self._line.folder()
        except ObsError:
            return ""

    def _tell(self) -> None:
        self.news += 1
        self.changed()


def _born(folder: Path, started: datetime) -> Path | None:
    """Return the video in ``folder`` that was made when the recording started."""
    try:
        videos = [(abs(path.stat().st_birthtime - started.timestamp()), path) for path in folder.iterdir() if path.suffix.casefold() in VIDEOS and path.is_file()]
    except OSError:
        return None
    near = min(videos, default=None)
    return near[1] if near is not None and near[0] <= NEAR_SECONDS else None
