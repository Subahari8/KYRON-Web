"""Web M5-F1: reading how busy the computer is. Only the last test asks the real Windows, and it only reads."""

from __future__ import annotations

import sys

import pytest

from integrations.windows import system
from integrations.windows.system import Reading, WindowsSystem


class Calls:
    """Invented answers; an exception is raised."""

    def __init__(self, **answers) -> None:
        self.answers = {"processor": [(0, 0), (75, 100)], "memory": [(6, 16)], "graphics": [(40, 5, 6, 61)],
                        "disks": [{"C": (0, 0), "E": (0, 0)}, {"C": (90, 100), "E": (30, 100)}], **answers}

    def __getattr__(self, name):
        def call():
            found = self.answers[name]
            value = found.pop(0) if len(found) > 1 else found[0]
            if isinstance(value, Exception):
                raise value
            return value
        return call


class Time:
    def __init__(self) -> None:
        self.now, self.slept = 0.0, []

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds


def made(**answers) -> tuple[WindowsSystem, Time]:
    time = Time()
    return WindowsSystem(Calls(**answers), clock=lambda: time.now, sleep=time.sleep), time


def test_all_values_and_the_busiest_disk():
    reader, time = made()
    assert reader.read() == Reading(25.0, 6, 16, pytest.approx(70.0), 40, 5, 6, 61)
    assert time.slept == [system.SHORT_LOOK]


def test_the_last_look_is_used_unless_it_is_too_old():
    reader, time = made(processor=[(0, 0), (75, 100), (85, 200), (95, 300), (195, 400)])
    reader.read()
    time.now += 5
    assert reader.read().processor == pytest.approx(90.0) and len(time.slept) == 1
    time.now += system.OLD + 1
    assert reader.read().processor == pytest.approx(0.0) and len(time.slept) == 2


@pytest.mark.parametrize("name, gone", [
    ("processor", ["processor"]), ("memory", ["memory_used", "memory_total"]), ("disks", ["disk"]),
    ("graphics", ["graphics", "video_used", "video_total", "graphics_temperature"])])
@pytest.mark.parametrize("answer", [None, OSError("x"), AttributeError("x")])
def test_what_cannot_be_read_is_none_and_leaves_the_rest_alone(name, gone, answer):
    found = made(**{name: [answer]})[0].read()
    assert {key for key, value in vars(found).items() if value is None} == set(gone)


def test_no_time_between_two_looks_and_a_new_disk_are_no_zero():
    assert made(processor=[(5, 10)])[0].read().processor is None
    assert made(disks=[{}, {"E": (1, 2)}])[0].read().disk is None


def test_only_the_driver_in_the_system_folder_is_loaded(monkeypatch, tmp_path):
    loaded = []
    monkeypatch.setattr(system.ctypes, "CDLL", loaded.append)
    monkeypatch.setenv("SystemRoot", str(tmp_path))
    (tmp_path / "nvml.dll").write_bytes(b"")
    monkeypatch.chdir(tmp_path)
    assert system.WindowsCalls().graphics() == (None, None, None, None) and loaded == []


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_the_real_windows_answers():
    found = WindowsSystem().read()
    assert found.processor is not None and 0 <= found.processor <= 100
    assert found.memory_used and found.memory_total and found.memory_used < found.memory_total
    assert found.disk is None or 0 <= found.disk <= 100
