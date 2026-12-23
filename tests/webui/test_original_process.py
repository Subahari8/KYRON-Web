"""KYRON Web V1, M1 step 3: noticing a running original KYRON. The original itself is never started."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from webui import original_process
from webui.original_process import original_kyron_runs

REPO_ROOT = Path(__file__).resolve().parents[2]
ORIGINAL = original_process.ORIGINAL_REPOSITORY


@pytest.fixture
def quiet(monkeypatch: pytest.MonkeyPatch) -> None:
    """No program and no channel, whatever runs on this computer during the tests."""
    monkeypatch.setattr(original_process, "running_programs", lambda: [])
    monkeypatch.setattr(original_process, "open_channels", lambda: [])


def test_nothing_running(quiet):
    assert not original_kyron_runs()


@pytest.mark.parametrize("program", [
    str(ORIGINAL / ".venv" / "Scripts" / "pythonw.exe"), str(ORIGINAL).upper() + r"\.VENV\SCRIPTS\PYTHON.EXE"])
def test_a_program_from_the_original_folder_counts(quiet, monkeypatch, program):
    monkeypatch.setattr(original_process, "running_programs", lambda: [r"C:\Windows\explorer.exe", program])
    assert original_kyron_runs()


@pytest.mark.parametrize("program", [
    r"C:\KYRON_WEB\app\.venv\Scripts\python.exe", str(ORIGINAL) + r"_OLD\python.exe", r"C:\Other\KYRON.exe",
    r"C:\Python312\pythonw.exe"])
def test_a_similar_name_does_not_count(quiet, monkeypatch, program):
    monkeypatch.setattr(original_process, "running_programs", lambda: [program])
    assert not original_kyron_runs()


@pytest.mark.parametrize("name, counts", [("KYRON-" + "0a" * 16, True), ("KYRON-" + "0a" * 15, False),
                                          ("KYRON-other", False), ("xKYRON-" + "0a" * 16, False)])
def test_only_kyrons_own_channel_name_counts(quiet, monkeypatch, name, counts):
    monkeypatch.setattr(original_process, "open_channels", lambda: ["InitShutdown", name])
    assert original_kyron_runs() is counts


@pytest.mark.parametrize("source", ["running_programs", "open_channels"])
def test_if_windows_does_not_answer_there_is_no_guess(quiet, monkeypatch, source):
    def no_answer() -> list[str]:
        raise OSError("no answer")

    monkeypatch.setattr(original_process, source, no_answer)
    with pytest.raises(OSError):
        original_kyron_runs()


def test_a_real_program_is_found_by_its_full_location():
    """This very test runs from the KYRON Web environment, so that must be in the list."""
    folder = str(Path(sys.prefix) / "Scripts").lower()
    assert any(program.lower().startswith(folder) for program in original_process.running_programs())


def test_the_channel_of_a_real_single_instance_is_found():
    """KYRON Desktop's own code opens the channel, for a stand-in data folder (``tests/conftest.py``)."""
    script = ("import sys\nfrom PyQt6.QtCore import QCoreApplication\n"
              "from desktop.system.single_instance import SingleInstance\n"
              "application = QCoreApplication([])\ninstance = SingleInstance()\n"
              "print(instance.acquire() and instance.serve(lambda: None) and instance.channel_name, flush=True)\n"
              "sys.stdin.read()\n")
    kyron = subprocess.Popen([sys.executable, "-B", "-c", script], cwd=REPO_ROOT, stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, text=True)
    try:
        assert kyron.stdout is not None
        name = kyron.stdout.readline().strip()
        assert name in original_process.open_channels() and original_process.CHANNEL_NAME.fullmatch(name)
    finally:
        kyron.kill()
        kyron.communicate()
