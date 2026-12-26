"""Turn one recording into text (Web VO1; Owner decisions VO-1 to VO-7).

The text is only returned, for the user to read. Nothing here gives it to EREN, and nothing logs, keeps or saves a recording or
a text. The speech program starts with the first recording and ends when it is not needed for a while.
"""

from __future__ import annotations

import array
import logging
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from eren.voice.words import with_digits
from integrations.speech.whisper import RATE, SpeechError, WhisperServer

_LOGGER = logging.getLogger(__name__)

MOST_SECONDS = 10.0
MOST_BYTES = int((MOST_SECONDS + 0.5) * RATE) * 2
LEAST_SECONDS = 0.3
QUIET = 900  # loudness below which nobody has spoken; the Owner's voice reached at least 6190, their silent room 470
IDLE_SECONDS, IDLE_IN_A_GAME = 300.0, 20.0  # until the program ends without use
MOST_TEXT = 500
_NOISE = re.compile(r"\[[^\]]*\]|\([^)]*\)|\*[^*]*\*|[♪♫]+")  # what the program writes for music, laughter and silence

NOTHING = "I heard nothing. Hold the button while you speak."
AGAIN = "I could not understand that. Please say it again."
BUSY = "I am still working on the last recording."
TOO_LONG = "That was too long. At most 10 seconds, please."
NOT_THERE = "Voice is not available: its files are missing in C:\\KYRON_WEB\\speech."
CHANGED = "Voice is not available: a file in C:\\KYRON_WEB\\speech is not the known one, so it was not started."


@dataclass(frozen=True)
class Heard:
    """What was said, or why nothing can be returned; exactly one of them is empty."""

    text: str = ""
    problem: str = ""


class Listening:
    """Understands one recording at a time. Safe to use from any thread."""

    def __init__(self, folder: Path, *, gaming: Callable[[], bool] = lambda: False, server: WhisperServer | None = None) -> None:
        """Nothing is started yet. ``gaming`` tells whether Gaming Mode is on."""
        self._server = server if server is not None else WhisperServer(folder)
        self._gaming = gaming
        self._at_work, self._guard = threading.Lock(), threading.Lock()
        self._timer: threading.Timer | None = None
        self._changed = self._closed = False

    def problem(self) -> str:
        """Return why voice cannot be used, or an empty text."""
        return CHANGED if self._changed else NOT_THERE if self._server.problem() else ""

    def hear(self, sound: bytes) -> Heard:
        """Return what was said in ``sound``: 16,000 samples a second, 16 bits, one channel."""
        if len(sound) > MOST_BYTES:
            return Heard(problem=TOO_LONG)
        loudness = _loudness(sound)
        if len(sound) < LEAST_SECONDS * RATE * 2 or loudness < QUIET:
            _LOGGER.info("Voice: nothing was said (loudness %d).", loudness)
            return Heard(problem=NOTHING)
        if not self._at_work.acquire(blocking=False):
            return Heard(problem=BUSY)
        try:
            began = time.monotonic()
            self._stop_timer()
            heard = self._understand(sound)
            _LOGGER.info("Voice: %s after %.1f s (loudness %d).", "understood" if heard.text else "not understood",
                         time.monotonic() - began, loudness)
            return heard
        finally:
            self._at_work.release()
            self._start_timer()

    def rest(self) -> None:
        """End the program unless it is needed right now, for example because a game begins."""
        if self._at_work.acquire(blocking=False):
            try:
                self._server.close()
            finally:
                self._at_work.release()

    def close(self) -> None:
        """KYRON stops: end the program at once, also during a recording."""
        self._closed = True
        self._stop_timer()
        self._server.close()

    # -- the parts -----------------------------------------------------------------------------------------------------------

    def _understand(self, sound: bytes) -> Heard:
        for _ in range(2):  # if the program has failed, it is started again once
            if self._closed:
                break
            try:
                if not self._server.alive():
                    self._server.start()
                text = " ".join(_NOISE.sub(" ", self._server.hear(sound)).split())[:MOST_TEXT]
                text = text.rstrip(" ,;:-\u2013\u2014")  # as in "set the volume to 40," (from the Owner's test)
                return Heard(with_digits(text)) if text.strip(" .!?,") else Heard(problem=NOTHING)
            except SpeechError as error:
                _LOGGER.warning("The speech program failed (%s).", error)
                self._server.close()
                if str(error) in ("missing", "changed"):
                    self._changed = str(error) == "changed"
                    return Heard(problem=self.problem() or AGAIN)
        return Heard(problem=AGAIN)

    def _start_timer(self) -> None:
        with self._guard:
            if self._closed:
                self._server.close()  # it may have been started during the stop
                return
            self._timer = threading.Timer(IDLE_IN_A_GAME if self._gaming() else IDLE_SECONDS, self.rest)
            self._timer.daemon, self._timer.name = True, "eren-voice-rest"
            self._timer.start()

    def _stop_timer(self) -> None:
        with self._guard:
            timer, self._timer = self._timer, None
        if timer is not None:
            timer.cancel()


def _loudness(sound: bytes) -> int:
    """Return the loudness of the loudest tenth of a second."""
    samples = array.array("h", sound[:len(sound) // 2 * 2])
    step = RATE // 10
    return int(max((sum(one * one for one in samples[at:at + step]) / step for at in range(0, len(samples), step)), default=0) ** 0.5)
