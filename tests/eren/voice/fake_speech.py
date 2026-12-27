"""A stand-in for the voice program (tests of Web VO2)."""

from __future__ import annotations

import threading

from integrations.speech.speaker import SpeechError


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
