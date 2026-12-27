"""KYRON Web's notifications (Web M5-D): what the user could miss, kept for a while, and Quiet Mode.

* EREN's normal answers are no notifications. What becomes one is decided here and nowhere else.
* **Privacy.** A text says what kind of work it was and how it ended, never a file, a title, a message or a typed word.
* Kept: information for 7 days, warnings for 30 days, critical ones until the user clears them. At most ``MOST`` in all;
  then the oldest information goes first, then warnings, never a critical one.
* A disk that is full or a damaged file never stops anything: the notifications then live in memory, and one says so.
* Quiet Mode only means that the page shows no pop-ups, except for critical ones. Everything is still collected.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone

from eren.ai.runtime import FAILURES, RuntimeState, RuntimeStatus
from eren.conversation.notifications import understand
from eren.core.contracts import ErenResult, ResultStatus
from eren.core.web_apps import AppAnswer
from eren.engines.games import Short
from shared.storage.notifications import MOST_TEXT, History, Note, NotificationStore

_LOGGER = logging.getLogger(__name__)

INFORMATION, WARNING, CRITICAL = "information", "warning", "critical"
KEPT = {INFORMATION: timedelta(days=7), WARNING: timedelta(days=30)}
MOST = 500
LONG_SECONDS = 15.0  # work that takes longer may end while the user looks elsewhere
AGAIN = timedelta(minutes=10)  # the same text of the same source is not repeated within it
MOST_TOLD = 10

_SHORT = {
    Short.MEMORY: "During your game the memory was almost full. Closing other programs, for example the browser, can help.",
    Short.VIDEO: "During your game the video memory was almost full. Lower texture settings in the game can help.",
    Short.HEAT: "During your game the graphics card was very hot. Please check that air can flow, or lower the settings in the game.",
}
_WORK = {"chat": "The AI model's answer", "app": "Opening an application", "file": "Work with files", "window": "Work with a window",
         "sound": "Changing the sound", "typing": "Work in Notepad", "power": "Shutdown or sleep", "steps": "Several steps",
         "downloads": "Work with downloads", "mode": "Changing the mode"}
_SERIOUS = ("damaged", "restored", "missing", "switched off", "lost")  # words of the recovery report

NOT_SAVED = "Notifications cannot be saved now. They are kept only until KYRON ends."
SET_ASIDE = "The notification history could not be used. It was set aside, and a new one was started."
QUIET_ON = "Quiet Mode is on. I collect everything and show no pop-ups, except for critical notifications."
QUIET_ALREADY = "Quiet Mode is on already."
QUIET_OFF_ALREADY = "Quiet Mode is not on. Notifications appear normally."
NOTHING_NEW = "You have no unread notifications."
CLEAR = "Please open Notifications in the menu on the left and press Clear there."


@dataclass(frozen=True)
class News:
    """What a page needs to know all the time."""

    newest: int = 0
    unread: int = 0
    quiet: bool = False


class Notifications:
    """Collects, keeps and tells. Safe to use from any thread; listeners are called without a lock."""

    def __init__(self, store: NotificationStore, *, now: Callable[[], datetime] = lambda: datetime.now(timezone.utc)) -> None:
        """Nothing is read yet."""
        self._store, self._now = store, now
        self._lock = threading.RLock()
        self._history = History()
        self._saving_fails = False  # the next change tries again
        self._untouchable = False  # the file could not be read, so it is not overwritten
        self._model_problem: RuntimeState | None = None
        self._listeners: list[Callable[[], None]] = []

    def begin(self) -> None:
        """KYRON starts: load the history and remove what is too old."""
        aside = failed = False
        with self._lock:
            try:
                self._history, aside = self._store.load()
            except OSError as error:
                failed = True
                self._untouchable = self._saving_fails = True
                _LOGGER.error("The notification history cannot be read (%s).", type(error).__name__)
            self._change(self._history.notes, save=len(self._history.notes) != len(self._kept(self._history.notes)))
        if aside:
            _LOGGER.error("The notification history was unusable and was set aside.")
            self.add(WARNING, "KYRON", SET_ASIDE)
        if failed:
            self.add(WARNING, "KYRON", NOT_SAVED)

    def add_listener(self, listener: Callable[[], None]) -> None:
        """Call ``listener`` after every change, on the thread that made it."""
        with self._lock:
            self._listeners.append(listener)

    # -- what the page and the conversation need -----------------------------------------------------------------

    def news(self) -> News:
        """Return the newest number, how many are unread, and whether Quiet Mode is on."""
        with self._lock:
            notes = self._history.notes
            return News(self._history.last, sum(not note.read for note in notes), self._history.quiet_since is not None)

    def since(self, number: int) -> tuple[Note, ...]:
        """Return the notifications after ``number``, the oldest first."""
        with self._lock:
            return tuple(note for note in self._history.notes if note.number > number)

    def view(self) -> dict[str, object]:
        """Return everything for the page, the newest first."""
        with self._lock:
            self._change(self._history.notes, save=False)
            return {"notes": [{"number": note.number, "time": int(note.time.timestamp()), "level": note.level, "source": note.source,
                               "text": note.text, "read": note.read} for note in reversed(self._history.notes)],
                    "quiet": self._history.quiet_since is not None, "problem": NOT_SAVED if self._saving_fails else ""}

    def add(self, level: str, source: str, text: str, *, every_time: bool = False) -> None:
        """Keep one notification. ``text`` must hold nothing private. ``every_time``: also if the same was just told."""
        with self._lock:
            now, notes = self._now(), self._history.notes
            if not every_time and any(note.text == text and note.source == source and now - note.time < AGAIN for note in notes):
                return
            number = self._history.last + 1
            self._history = replace(self._history, last=number)
            self._change((*notes, Note(number, now, level, source, text[:MOST_TEXT])))
        self._tell()

    def mark_read(self, up_to: int) -> None:
        """The user has seen everything up to this number."""
        with self._lock:
            notes = tuple(replace(note, read=True) if note.number <= up_to else note for note in self._history.notes)
            if notes == self._history.notes:
                return
            self._change(notes)
        self._tell()

    def clear(self, up_to: int, critical: bool) -> None:
        """Remove everything up to this number: only the critical ones, or only all others."""
        with self._lock:
            notes = tuple(note for note in self._history.notes if note.number > up_to or (note.level == CRITICAL) != critical)
            if notes == self._history.notes:
                return
            self._change(notes)
        self._tell()

    def set_quiet(self, on: bool) -> str:
        """Begin or end Quiet Mode; return what to tell the user."""
        with self._lock:
            since = self._history.quiet_since
            if on == (since is not None):
                return QUIET_ALREADY if on else QUIET_OFF_ALREADY
            missed = tuple(note for note in self._history.notes if since is not None and note.time >= since and not note.read
                           and note.source != "Quiet Mode")
            self._history = replace(self._history, quiet_since=self._now() if on else None)
            self._change(self._history.notes)
        self.add(INFORMATION, "Quiet Mode", "Quiet Mode was turned on." if on else "Quiet Mode was turned off.")
        self._tell()  # also if the line above was not repeated
        return QUIET_ON if on else "Quiet Mode is off. " + (_summary(missed) if missed else "Nothing happened meanwhile.")

    def answer(self, text: str) -> AppAnswer | None:
        """Answer a request about notifications, or return ``None``."""
        wish = understand(text)
        if wish is None:
            return None
        if wish == "clear":
            return AppAnswer(ResultStatus.UNSUPPORTED, CLEAR, "clear")
        if wish in ("quiet", "normal"):
            return AppAnswer(ResultStatus.COMPLETED, self.set_quiet(wish == "quiet"), wish)
        with self._lock:
            self._change(self._history.notes, save=False)
            unread = tuple(note for note in self._history.notes if not note.read)
        return AppAnswer(ResultStatus.COMPLETED, _summary(unread) if unread else NOTHING_NEW, "show")

    # -- events ------------------------------------------------------------------------------------------------------

    def recovered(self, lines: tuple[str, ...]) -> None:
        """Keep the recovery report of this start; its lines are made for the user and hold no path."""
        for line in lines:
            self.add(CRITICAL if any(word in line for word in _SERIOUS) else WARNING, "Recovery", line)

    def interrupted(self) -> None:
        """This start has found work that was interrupted."""
        self.add(WARNING, "Recovery", "Work was interrupted when KYRON ended. Ask \"what was interrupted?\", and I tell you what to look at.")

    def finished(self, result: ErenResult, seconds: float) -> None:
        """Work has ended that the user did not stop. Only long work is worth a notification."""
        if seconds < LONG_SECONDS or result.kind not in _WORK:
            return
        work, time = _WORK[result.kind], _duration(seconds)
        if result.reason.startswith("question"):
            self.add(INFORMATION, "EREN", f"EREN has a question for you, after {time}.")
        elif result.status is ResultStatus.COMPLETED:
            self.add(INFORMATION, "EREN", f"{work} is ready, after {time}.")
        else:
            self.add(WARNING, "EREN", f"{work} did not succeed, after {time}. The conversation tells why.")

    def on_ai_status(self, status: RuntimeStatus) -> None:
        """The AI model's state has changed."""
        if status.state in (RuntimeState.AVAILABLE, RuntimeState.READY):
            self._model_problem = None
        elif status.state in FAILURES and status.state is not self._model_problem:
            self._model_problem = status.state
            self.add(WARNING, "AI model", status.text or "The AI model is not available.")

    def download_ready(self, waiting: int) -> None:
        """A download is finished; ``waiting``: how many finished ones are in the folder now. No name is kept."""
        many = f" {waiting} finished files are in E:\\Downloads now." if waiting > 1 else ""
        self.add(INFORMATION, "Downloads", f"A download is ready.{many}")

    def downloads_sorted(self, moved: int, stay: int) -> None:
        """Downloads were sorted by themselves; ``stay``: how many of them could not be sorted. No name is kept."""
        parts = [f"{moved} download{'s were' if moved > 1 else ' was'} sorted into your E workspace."] if moved else []
        if stay:
            parts.append(f"{stay} download{'s stay' if stay > 1 else ' stays'} in E:\\Downloads. Say \"organise my downloads\" to see why.")
        if parts:
            self.add(INFORMATION, "Downloads", " ".join(parts), every_time=True)

    def download_setting_unusable(self) -> None:
        """Whether downloads are sorted automatically could not be read."""
        self.add(WARNING, "Downloads", "The setting for automatic sorting could not be used, so downloads are not sorted automatically. An unreadable "
                 "file was kept, not deleted.")

    def shared_ready(self, count: int) -> None:
        """New files wait in the Shared Workspace."""
        files = "A new file is" if count == 1 else f"{count} new files are"
        self.add(INFORMATION, "Shared Workspace", f"{files} in the Shared Workspace. Say \"take my shared files\" when I shall copy them into my space.")

    def recording_told(self, text: str, good: bool) -> None:
        """What the key for recording has led to; without any name."""
        self.add(INFORMATION if good else WARNING, "Recording", text, every_time=True)

    def knowledge_unusable(self) -> None:
        """The descriptions of the references cannot be used."""
        self.add(WARNING, "Knowledge", "The descriptions of your references could not be used. An unreadable file was kept, nothing was overwritten. Your files are not affected.")

    def experience_unusable(self) -> None:
        """What EREN has learned cannot be used."""
        self.add(WARNING, "Experience", "What I have learned could not be used. An unreadable file was kept, nothing was overwritten. My own commands are not affected.")

    def voice_setting_unusable(self) -> None:
        """Whether EREN speaks could not be read."""
        self.add(WARNING, "Voice", "The setting for EREN's voice could not be used, so EREN does not speak. An unreadable file was kept, not deleted.")

    def alert_setting_unusable(self) -> None:
        """Whether alerts are spoken could not be read."""
        self.add(WARNING, "Voice", "The setting for spoken alerts could not be used, so alerts are not spoken. An unreadable file was kept, not deleted.")

    def download_unclear(self) -> None:
        """Defender did not clearly find a download clean."""
        self.add(CRITICAL, "Downloads", "Windows Defender did not clearly find a download clean. It stays in E:\\Downloads. Please do not open it "
                 "before you have checked it in Windows Security.")

    def game_began(self) -> None:
        """A game was recognised. Its name is not kept."""
        self.add(INFORMATION, "Gaming Mode", "A game was recognised, so Gaming Mode was turned on.")

    def game_ended(self) -> None:
        """The game is over, and the earlier mode is back."""
        self.add(INFORMATION, "Gaming Mode", "The game has ended, so the earlier mode is back.")

    def short_of(self, what: Short) -> None:
        """The computer was short of something for a while during a game."""
        self.add(WARNING, "Gaming Mode", _SHORT[what])

    def game_list_unusable(self) -> None:
        """The user's own list of games could not be used."""
        self.add(WARNING, "Gaming Mode", "Your own list of games could not be used. An unreadable file was kept, not deleted. Games from Epic and Steam "
                 "are recognised all the same.")

    def settings_unusable(self, why: str) -> None:
        """The application settings cannot be used."""
        self.add(WARNING, "Applications", why)

    # -- the parts ------------------------------------------------------------------------------------------------------

    def _kept(self, notes: tuple[Note, ...]) -> tuple[Note, ...]:
        now = self._now()
        kept = [note for note in notes if note.level not in KEPT or now - note.time < KEPT[note.level]]
        for level in (INFORMATION, WARNING):
            too_many = len(kept) - MOST
            if too_many <= 0:
                break
            going = {note.number for note in [note for note in kept if note.level == level][:too_many]}
            kept = [note for note in kept if note.number not in going]
        return tuple(kept)

    def _change(self, notes: tuple[Note, ...], save: bool = True) -> None:
        """Take over ``notes`` without what is too old or too much. Called with the lock."""
        self._history = replace(self._history, notes=self._kept(notes))
        if not save or self._untouchable:
            return
        try:
            self._store.save(self._history)
            self._saving_fails = False
        except OSError as error:
            _LOGGER.error("The notification history cannot be saved (%s).", type(error).__name__)
            self._saving_fails = True

    def _tell(self) -> None:
        with self._lock:
            listeners = tuple(self._listeners)
        for listener in listeners:
            try:
                listener()
            except Exception as error:  # noqa: BLE001 - one listener must not hold up the others
                _LOGGER.error("A listener for notifications failed (%s).", type(error).__name__)


def _summary(notes: tuple[Note, ...]) -> str:
    """Tell ``notes``: how many, and the most important ones first."""
    numbers = {level: sum(note.level == level for note in notes) for level in (CRITICAL, WARNING, INFORMATION)}
    counts = [f"{number} {level}{'s' if level == WARNING and number > 1 else ''}" for level, number in numbers.items() if number]
    order = sorted(notes, key=lambda note: ((CRITICAL, WARNING, INFORMATION).index(note.level), -note.number))
    lines = [f"{note.time.astimezone():%Y-%m-%d %H:%M} {note.level.upper()}: {note.text}" for note in order[:MOST_TOLD]]
    more = [f"and {len(notes) - MOST_TOLD} more in Notifications."] if len(notes) > MOST_TOLD else []
    return "\n".join((f"Unread: {', '.join(counts)}.", *lines, *more))


def _duration(seconds: float) -> str:
    return f"{seconds:.0f} seconds" if seconds < 90 else f"{seconds / 60:.0f} minutes"
