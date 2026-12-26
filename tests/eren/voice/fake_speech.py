"""A stand-in for the speech program (tests of Web VO1)."""

from __future__ import annotations

import threading
from pathlib import Path

from eren.voice.listening import Listening
from integrations.speech.whisper import SpeechError

SPOKEN = b"\x00\x20" * 16000  # one second, loud
SILENT = b"\x64\x00" * 16000


class FakeSpeech:
    """The functions of ``WhisperServer``; a test may change everything."""

    def __init__(self) -> None:
        self.says: list[str | SpeechError] = []  # the next answers; then always "Mute."
        self.running, self.starts, self.ends, self.heard = False, 0, 0, []
        self.missing, self.start_fails = "", ""
        self.gate: threading.Event | None = None

    def problem(self) -> str:
        return self.missing

    def alive(self) -> bool:
        return self.running

    def start(self) -> None:
        if self.start_fails:
            raise SpeechError(self.start_fails)
        self.running, self.starts = True, self.starts + 1

    def hear(self, sound: bytes) -> str:
        self.heard.append(len(sound))
        if self.gate is not None:
            self.gate.wait(10)
            if not self.running:
                raise SpeechError("ended")
        said = self.says.pop(0) if self.says else "Mute."
        if isinstance(said, SpeechError):
            raise said
        return said

    def close(self) -> None:
        self.ends += self.running
        self.running = False
        if self.gate is not None:
            self.gate.set()


def listening(**more: object) -> tuple[Listening, FakeSpeech]:
    """Return the real part over the stand-in."""
    fake = FakeSpeech()
    return Listening(Path("."), server=fake, **more), fake  # type: ignore[arg-type]


class FakeSpeaker:
    """The functions of ``Speaker``; a test may change everything."""

    def __init__(self) -> None:
        self.running, self.starts, self.said = False, 0, []
        self.fails: list[str] = []  # the next failures of a sentence
        self.missing, self.start_fails = "", ""
        self.gate: threading.Event | None = None

    def problem(self) -> str:
        return self.missing

    def alive(self) -> bool:
        return self.running

    def start(self) -> None:
        if self.start_fails:
            raise SpeechError(self.start_fails)
        self.running, self.starts = True, self.starts + 1

    def speak(self, sentence: str) -> bytes:
        self.said.append(sentence)
        if self.gate is not None:
            self.gate.wait(10)
            if not self.running:
                raise SpeechError("ended")
        if self.fails:
            raise SpeechError(self.fails.pop(0))
        return sentence.encode("utf-16-le")

    def close(self) -> None:
        self.running = False
        if self.gate is not None:
            self.gate.set()
