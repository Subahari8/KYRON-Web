"""EREN's answers aloud, sentence by sentence (Web VO2; Owner decisions VO-10 to VO-16), and the one voice program for alerts too
(``eren.voice.alerts``, VO3).

A page asks for the sound of one sentence of one answer by its number, so nothing but EREN's own answers can be spoken. Only the
last few answers are kept, in memory, and only while the voice is on. Nothing here logs or saves a text or a sound.
"""

from __future__ import annotations

import logging
import threading
from collections import OrderedDict
from collections.abc import Callable
from pathlib import Path

from eren.core.contracts import ErenResult
from eren.voice.aloud import aloud
from eren.voice.idle import Idle
from integrations.speech.speaker import Speaker, SpeechError
from shared.storage.voice import VoiceSettingStore

_LOGGER = logging.getLogger(__name__)

KEPT = 10  # answers
IDLE_SECONDS = 300.0
WAIT_SECONDS = 30.0  # for another sentence, or for the start

ON = "I speak my answers from now on."
ON_ALREADY = "I speak my answers already."
OFF = "I do not speak my answers any more."
OFF_ALREADY = "I do not speak my answers now. Say \"speak to me\" to turn my voice on."
NOT_SAVED = "I could not save this setting, so nothing was changed."
NOT_THERE = "My voice is not available: its files are missing in C:\\KYRON_WEB\\speaker."
CHANGED = "My voice is not available: the files in C:\\KYRON_WEB\\speaker are not the known ones, so nothing was started."


class Speaking:
    """The voice, on or off. Safe to use from any thread."""

    def __init__(self, folder: Path, setting: VoiceSettingStore, *, gaming: Callable[[], bool] = lambda: False,
                 speaker: Speaker | None = None) -> None:
        """Nothing is read or started yet. ``gaming`` tells whether Gaming Mode is on."""
        self._speaker = speaker if speaker is not None else Speaker(folder)
        self._setting, self._gaming = setting, gaming
        self._at_work, self._guard = threading.Lock(), threading.Lock()
        self._idle = Idle(self.rest, lambda: IDLE_SECONDS, "eren-speaker-rest")
        self._answers: OrderedDict[int, tuple[str, ...]] = OrderedDict()
        self._before: dict[int, tuple[str, ...]] = {}
        self.also: Callable[[], bool] = lambda: False  # whether the voice is needed for something else, too
        self._open = self._wanted = False  # KYRON's start is complete; the voice was wanted before that
        self._on = self._changed = self._closed = self._unreadable = False

    def begin(self) -> bool:
        """KYRON starts: load the setting; return ``False`` if it could not be used, which means off."""
        try:
            self._on, unusable = self._setting.load()
        except OSError as error:
            _LOGGER.error("The setting for the voice cannot be read (%s).", type(error).__name__)
            self._unreadable = unusable = True  # it is not overwritten
        return not unusable

    def open(self) -> None:
        """KYRON's start is complete: from now on the program may be started, and if it is wanted already, now.

        Not before: KYRON takes every thread that begins during its start for a lasting part of EREN and stops itself if one ends.
        """
        self._open = True
        if self._on or self._wanted:
            self.prepare(alert=True)

    @property
    def on(self) -> bool:
        """Whether EREN speaks its answers."""
        return self._on

    def problem(self) -> str:
        """Return why the voice cannot be used, or an empty text."""
        return CHANGED if self._changed else NOT_THERE if self._speaker.problem() else ""

    def turn(self, on: bool) -> tuple[bool, str]:
        """Turn the voice on or off; return whether that worked, and what to tell."""
        if on and self.problem():
            return False, self.problem()
        if on == self._on:
            return True, ON_ALREADY if on else OFF_ALREADY
        try:
            if self._unreadable:
                raise OSError("unreadable")
            self._setting.save(on)
        except OSError as error:
            _LOGGER.error("The setting for the voice cannot be saved (%s).", type(error).__name__)
            return False, NOT_SAVED
        with self._guard:
            self._on = on
            self._answers.clear()
            self._before.clear()
        if on:
            self.prepare()
        else:
            self.rest()
        return True, ON if on else OFF

    def prepare(self, *, alert: bool = False) -> None:
        """An answer or an alert will be spoken soon: start the program now, without waiting."""
        if not self._open:
            self._wanted = True
        elif (self._needed() if alert else self._may_speak()) and not self._speaker.alive():
            threading.Thread(target=self._start_early, name="eren-speaker-start", daemon=True).start()

    def keep(self, result: ErenResult) -> None:
        """Remember what to say for an answer."""
        if self._may_speak():
            with self._guard:
                self._answers[result.request_id] = (*self._before.pop(result.request_id, ()), *aloud(result))
                while len(self._answers) > KEPT:
                    self._answers.popitem(last=False)

    def keep_before(self, result: ErenResult) -> None:
        """Remember what to say before the answer to the same message: a card from EREN's experience."""
        if self._may_speak():
            with self._guard:
                self._before = {result.request_id: aloud(result)}

    def sound(self, request: int, piece: int) -> bytes:
        """Return the sound of sentence number ``piece``, counted from 0, of one answer; empty if there is none."""
        with self._guard:
            sentences = self._answers.get(request, ())
        return self._make(sentences[piece], self._may_speak) if piece < len(sentences) else b""

    def say(self, sentence: str) -> bytes:
        """Return the sound of a sentence of an alert, also while the voice for answers is off."""
        return self._make(sentence, self._needed)

    def _make(self, sentence: str, may: Callable[[], bool]) -> bytes:
        if not may() or not self._at_work.acquire(timeout=WAIT_SECONDS):
            return b""
        try:
            self._idle.cancel()
            for _ in range(2):  # if the program has failed, it is started again once
                if not may():
                    break
                try:
                    if not self._speaker.alive():
                        self._speaker.start()
                    return self._speaker.speak(sentence)
                except SpeechError as error:
                    if self._failed(error):
                        break
            return b""
        finally:
            self._at_work.release()
            self._begin_idle()

    def rest(self) -> None:
        """End the program, for example because a game begins. EREN is silent then."""
        self._idle.cancel()
        self._speaker.close()

    def close(self) -> None:
        """KYRON stops."""
        self._closed = True
        self._idle.close()
        self._speaker.close()
        with self._guard:
            self._answers.clear()
            self._before.clear()

    # -- the parts -----------------------------------------------------------------------------------------------------------

    def _may_speak(self) -> bool:
        return self._on and not self._closed and not self._gaming()

    def _start_early(self) -> None:
        if not self._at_work.acquire(blocking=False):
            return
        try:
            if self._needed() and not self._speaker.alive():
                self._speaker.start()
        except SpeechError as error:
            self._failed(error)
        finally:
            self._at_work.release()
            self._begin_idle()

    def _needed(self) -> bool:
        return self._may_speak() or (self.also() and not self._closed and not self._gaming())

    def _begin_idle(self) -> None:
        if not self._needed():
            self._speaker.close()  # it may have been started meanwhile
        else:
            self._idle.begin()

    def _failed(self, error: SpeechError) -> bool:
        """Note the failure; return whether trying again is useless."""
        if not self._closed:
            _LOGGER.warning("The voice program failed (%s).", error)
        self._speaker.close()
        self._changed = self._changed or str(error) == "changed"
        return str(error) in ("missing", "changed", "locked")
