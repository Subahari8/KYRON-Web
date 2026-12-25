"""Web M5-F1: the measurements for the core and the page."""

from __future__ import annotations

import threading
import time

from eren.engines.system import SystemState, SystemValues
from integrations.windows.system import Reading
from tests.eren.fake_system import GB, FakeSystem


def test_percent_and_gigabytes():
    assert FakeSystem().state.values() == SystemValues(12, 41, 50, 3, 8.0, 16.0, 5.0, 6.0, 61)


def test_what_is_not_available_stays_none_and_zero_stays_zero():
    assert FakeSystem(Reading()).state.values() == SystemValues()
    values = FakeSystem(Reading(processor=0.0, memory_used=0, memory_total=GB)).state.values()
    assert (values.processor, values.memory, values.graphics) == (0, 0, None)


def test_a_driver_that_does_not_answer_holds_up_nobody_and_is_asked_only_once():
    gate, asked = threading.Event(), []

    def read() -> Reading:
        asked.append(1)
        gate.wait(10)
        return Reading(processor=7.0)
    state = SystemState(read, wait=0.1)
    began = time.monotonic()
    assert state.values() == state.values() == SystemValues() and time.monotonic() - began < 2
    assert asked == [1]
    gate.set()
    end = time.monotonic() + 5
    while state.values().processor is None and time.monotonic() < end:
        time.sleep(0.01)
    assert state.values().processor == 7


def test_an_error_is_not_available_and_names_nothing(caplog):
    def read() -> Reading:
        raise RuntimeError("zebrafinch")
    assert SystemState(read).values() == SystemValues()
    assert "RuntimeError" in caplog.text and "zebrafinch" not in caplog.text


def test_questions_at_the_same_moment_share_one_look():
    looks = []
    state = SystemState(lambda: looks.append(1) or Reading(), clock=lambda: 5.0)
    state.values(), state.values()
    assert looks == [1]
