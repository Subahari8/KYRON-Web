"""A stand-in for shutdown and sleep in the tests of Web M5-B5. It only writes down what Windows would be asked."""

from __future__ import annotations

from eren.engines.power import SystemPower
from tests.eren.fake_windows import Clock


class FakePower:
    """The functions of ``WindowsPower``."""

    def __init__(self) -> None:
        self.asked: list[str] = []
        self.takes = True
        self.error = False
        self.clock = Clock()
        self.sleeps_for = 0.0  # seconds that the clock goes on while the computer sleeps

    def _ask(self, what: str) -> bool:
        self.asked.append(what)
        if self.error:
            raise OSError("invented")
        return self.takes

    def shut_down(self) -> bool:
        return self._ask("shut down")

    def sleep(self) -> bool:
        taken = self._ask("sleep")
        self.clock.sleep(self.sleeps_for)
        return taken


def system_power() -> tuple[SystemPower, FakePower]:
    """Return the engine's part over a stand-in, with a clock that only sleeping moves."""
    fake = FakePower()
    return SystemPower(fake, clock=fake.clock, sleep=fake.clock.sleep), fake
