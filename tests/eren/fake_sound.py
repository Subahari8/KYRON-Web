"""A stand-in for Windows' playback devices in the tests of Web M5-B4. It changes no real sound."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field

from eren.engines.sound import SystemSound
from integrations.windows.sound import NoDevice, Sound
from tests.eren.fake_windows import Clock


@dataclass
class FakeDevice:
    """One invented device; everything may be changed by a test."""

    number: str
    name: str
    level: float = 50.0
    silent: bool = False
    obeys: bool = True  # it takes a request but changes nothing, if not
    off_by: float = 0.0  # what is read back differs by it
    unmutes: bool = False  # a driver that unmutes with every change of the volume
    error: int = 0  # Windows gives it for every change
    lost: bool = False  # every use fails from now on
    lost_after_change: bool = False
    asked: list[tuple[str, object]] = field(default_factory=list)

    def _use(self) -> None:
        if self.lost:
            raise OSError(None, "invented", None, -2004287484)  # 0x88890004

    def percent(self) -> float:
        self._use()
        return self.level

    def muted(self) -> bool:
        self._use()
        return self.silent

    def _change(self, what: str, value: object) -> bool:
        self._use()
        self.asked.append((what, value))
        if self.error:
            raise OSError(None, "invented", None, self.error)
        self.lost = self.lost or self.lost_after_change
        return self.obeys

    def set_percent(self, percent: int) -> None:
        if self._change("volume", percent):
            self.level = percent + self.off_by
            self.silent = self.silent and not self.unmutes

    def set_muted(self, muted: bool) -> None:
        if self._change("muted", muted):
            self.silent = muted


class FakeSound:
    """The functions of ``WindowsSound``: a default device, and another one for calls that must never be used."""

    def __init__(self) -> None:
        self.device: FakeDevice | None = FakeDevice("speakers-1", "Zebrafinch Speakers")
        self.calls = FakeDevice("calls-2", "Calls output", level=80.0)
        self.switches_to: FakeDevice | None = None  # Windows chooses it after the first look
        self.looks = 0

    @contextmanager
    def default(self) -> Iterator[FakeDevice]:
        self.looks += 1
        if self.device is None:
            raise NoDevice
        used = self.device
        if self.switches_to is not None:
            self.device, self.switches_to = self.switches_to, None
        yield used

    def default_number(self) -> str:
        return self.device.number if self.device is not None else ""


def sound() -> tuple[Sound, FakeSound]:
    """Return the real ``Sound`` over a stand-in, with a clock that only sleeping moves."""
    windows, clock = FakeSound(), Clock()
    return Sound(windows, clock=clock, sleep=clock.sleep), windows  # type: ignore[arg-type]


def system_sound() -> tuple[SystemSound, FakeSound]:
    """Return the engine's part over a stand-in."""
    made, windows = sound()
    return SystemSound(made), windows
