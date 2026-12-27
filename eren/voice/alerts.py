"""Alerts that EREN says by itself (Web VO3; Owner decisions VO-17 to VO-23): fixed rules, no AI model.

Notifications hold no name of a file, a window or a game (NT-1), so an alert holds none either. An alert is offered to the pages as
a number; the first page that asks for its sound gets it, and no other. Nothing is saved or logged here beyond the switch.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import OrderedDict, deque
from collections.abc import Callable
from dataclasses import dataclass

from eren.core.web_notifications import CRITICAL, WARNING, Notifications
from eren.voice.aloud import sentences_of
from eren.voice.speaking import NOT_SAVED, Speaking
from shared.storage.notifications import Note
from shared.storage.voice import VoiceSettingStore

_LOGGER = logging.getLogger(__name__)

SPOKEN_WITHIN = 60.0  # seconds; an older alert is on the page only
AT_ONCE = 3  # alerts within that time; then one sentence for the others
KEPT = 10
_SILENT = ("EREN", "Quiet Mode")  # EREN's own answer is spoken or read anyway, and the user has just changed Quiet Mode

SEVERAL = "There are several new notifications."
RECOVERY = "KYRON found a problem at the start. You see it under Notifications."
ON = "I say important alerts and downloads aloud from now on, also while my voice for answers is off. In Gaming Mode I stay silent."
ON_ALREADY = "I say alerts aloud already."
OFF = "I do not say alerts aloud any more. You find them under Notifications."
OFF_ALREADY = "I do not say alerts aloud now. Say \"speak alerts\" to turn it on."


@dataclass
class _Alert:
    sentences: tuple[str, ...]
    since: float
    given: bool = False  # to one page


class Alerts:
    """Decides what is said, and gives each alert to one page. Safe to use from any thread."""

    def __init__(self, centre: Notifications, setting: VoiceSettingStore, speaking: Speaking, *, gaming: Callable[[], bool] = lambda: False,
                 changed: Callable[[], None] = lambda: None, clock: Callable[[], float] = time.monotonic) -> None:
        """Nothing is read yet. ``changed`` is called when there is a new alert for the pages."""
        self._centre, self._setting, self._speaking, self._gaming, self._clock = centre, setting, speaking, gaming, clock
        self.changed = changed
        self._guard = threading.Lock()
        self._on = self._unreadable = self._closed = False
        self._last = 0  # the number of the last notification that was looked at
        self._missed = 0  # important ones during a game
        self._times: deque[float] = deque()
        self._alerts: OrderedDict[int, _Alert] = OrderedDict()
        self._newest = 0
        speaking.also = lambda: self._on

    def begin(self) -> bool:
        """KYRON starts; return ``False`` if the setting could not be used, which means off."""
        try:
            self._on, unusable = self._setting.load()
        except OSError as error:
            _LOGGER.error("The setting for alerts cannot be read (%s).", type(error).__name__)
            self._unreadable = unusable = True  # it is not overwritten
        self._last = self._centre.news().newest
        self._centre.add_listener(self._look)
        return not unusable

    @property
    def on(self) -> bool:
        """Whether alerts are said aloud."""
        return self._on

    @property
    def newest(self) -> int:
        """The number of the newest alert for the pages, counted from 1 in this run."""
        return self._newest

    def turn(self, on: bool) -> tuple[bool, str]:
        """Turn spoken alerts on or off; return whether that worked, and what to tell."""
        if on and (problem := self._speaking.problem()):
            return False, problem
        if on == self._on:
            return True, ON_ALREADY if on else OFF_ALREADY
        try:
            if self._unreadable:
                raise OSError("unreadable")
            self._setting.save(on)
        except OSError as error:
            _LOGGER.error("The setting for alerts cannot be saved (%s).", type(error).__name__)
            return False, NOT_SAVED
        with self._guard:
            self._on = on
            self._alerts.clear()
            self._missed = 0
        return True, ON if on else OFF

    def game_is_over(self, what: str = "game") -> None:
        """Gaming Mode or a recording has ended: say in one sentence whether something important happened."""
        with self._guard:
            missed, self._missed = self._missed, 0
        if missed:
            many = f"{missed} important notifications came" if missed > 1 else "one important notification came"
            self._offer((f"During your {what}, {many}.", "You see it under Notifications." if missed == 1 else "You see them under Notifications."))

    def sound(self, number: int, piece: int) -> bytes:
        """Return the sound of sentence number ``piece``, counted from 0, of one alert, or nothing.

        The first sentence is given once and only within a minute, so that one page speaks and nothing old is said.
        """
        with self._guard:
            alert = self._alerts.get(number)
            if alert is None or not self._on or self._closed or piece >= len(alert.sentences) or alert.given != (piece > 0):
                return b""
            if not piece and self._clock() - alert.since > SPOKEN_WITHIN:
                return b""
            alert.given = True
        return self._speaking.say(alert.sentences[piece])

    def close(self) -> None:
        """KYRON stops."""
        self._closed = True
        with self._guard:
            self._alerts.clear()

    # -- the parts -----------------------------------------------------------------------------------------------------------

    def _look(self) -> None:
        """Something has changed about the notifications; on the thread that changed it."""
        with self._guard:
            new = self._centre.since(self._last)
            if not new:
                return
            self._last = new[-1].number
            if not self._on or self._closed:
                return
            if self._gaming():
                self._missed += sum(note.level in (WARNING, CRITICAL) and note.source not in _SILENT for note in new)
                return
        quiet = self._centre.news().quiet
        for note in new:
            if sentences := spoken(note, quiet=quiet):
                self._offer(sentences)

    def _offer(self, sentences: tuple[str, ...]) -> None:
        now = self._clock()
        with self._guard:
            if not self._on or self._closed:
                return
            while self._times and now - self._times[0] > SPOKEN_WITHIN:
                self._times.popleft()
            self._times.append(now)
            if len(self._times) > AT_ONCE:
                if len(self._times) > AT_ONCE + 1:
                    return  # that has just been said
                sentences = (SEVERAL,)
            self._newest += 1
            self._alerts[self._newest] = _Alert(sentences, now)
            while len(self._alerts) > KEPT:
                self._alerts.popitem(last=False)
        self._speaking.prepare(alert=True)
        self.changed()


def spoken(note: Note, *, quiet: bool) -> tuple[str, ...]:
    """Return what to say for a notification, or nothing."""
    if note.source in _SILENT or (quiet and note.level != CRITICAL):
        return ()
    if note.level not in (WARNING, CRITICAL) and note.source not in ("Downloads", "Recording"):
        return ()
    if note.source == "Recovery":
        return sentences_of(RECOVERY)  # its lines tell places of files
    return sentences_of(note.text)
