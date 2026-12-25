"""Web M5-E1: what Windows tells about a file. Real files, but invented and in a temporary folder; Defender is not asked."""

from __future__ import annotations

import ctypes
import subprocess
import sys
from pathlib import Path

import pytest

from integrations.windows import downloads
from integrations.windows.downloads import Scan, WindowsDownloads

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def file(tmp_path: Path) -> Path:
    path = tmp_path / "invented \u00e4.bin"
    path.write_bytes(b"invented")
    return path


def test_a_file_that_somebody_writes_to_is_busy(file):
    real = WindowsDownloads()
    assert not real.is_busy(str(file))
    with open(file, "ab"):
        assert real.is_busy(str(file))
    with open(file, "rb"):
        assert not real.is_busy(str(file))  # reading does no harm
    with pytest.raises(OSError):
        real.is_busy(str(file) + "x")


def test_the_mark_is_added_once_never_replaced_and_moves_along(file):
    real = WindowsDownloads()
    before = file.read_bytes()
    assert not real.has_mark(str(file)) and real.add_mark(str(file)) and real.has_mark(str(file))

    def mark(path: Path) -> str:
        with open(f"{path}:Zone.Identifier", encoding="ascii") as stream:
            return stream.read()
    assert "ZoneId=3" in mark(file) and file.read_bytes() == before
    with open(f"{file}:Zone.Identifier", "w", encoding="ascii") as stream:
        stream.write("ZoneId=4")
    assert real.add_mark(str(file)) and "ZoneId=4" in mark(file)  # what is there stays
    moved = file.with_name("moved.bin")
    file.rename(moved)
    assert "ZoneId=4" in mark(moved)


def test_the_scan_is_locked_also_in_child_processes(file):
    with pytest.raises(RuntimeError, match="automated test"):
        WindowsDownloads().scan(str(file), lambda: False)
    script = ("from integrations.windows.downloads import WindowsDownloads\nfrom eren.engines.downloads import Downloads\n"
              "try:\n    WindowsDownloads().scan('x', lambda: False)\nexcept RuntimeError:\n    print('LOCKED')\n"
              "assert not Downloads().look().there\nprint('NO FOLDER')")
    result = subprocess.run([sys.executable, "-B", "-c", script], cwd=REPO_ROOT, capture_output=True, text=True, timeout=60)
    assert result.stdout.split("\n")[:2] == ["LOCKED", "NO FOLDER"], result.stderr


class Process:
    """What the scan tool would be; it never runs."""

    def __init__(self, code: int | None) -> None:
        self.returncode, self.killed = code, False

    def poll(self) -> int | None:
        return self.returncode

    def kill(self) -> None:
        self.killed, self.returncode = True, 1

    def wait(self) -> None:
        pass


@pytest.mark.parametrize("code, says", [(0, Scan.NOTHING_FOUND), (2, Scan.NOT_CLEAR), (1, Scan.NOT_CLEAR), (-1, Scan.NOT_CLEAR)])
def test_only_code_zero_is_clean_and_the_arguments_are_fixed(file, monkeypatch, code, says):
    calls = []
    monkeypatch.setattr(downloads.base, "_refuse_in_tests", lambda: None)
    monkeypatch.setattr(downloads.subprocess, "Popen", lambda command, **more: calls.append((command, more)) or Process(code))
    assert WindowsDownloads().scan(str(file), lambda: False) is says
    command, more = calls[0]
    assert command[0].endswith(r"Windows Defender\MpCmdRun.exe") and command[1:] == [
        "-Scan", "-ScanType", "3", "-File", str(file), "-DisableRemediation"] and more["shell"] is False


def test_without_the_tool_or_when_stopped_or_too_slow(file, monkeypatch):
    monkeypatch.setattr(downloads.base, "_refuse_in_tests", lambda: None)
    process = Process(None)
    monkeypatch.setattr(downloads.subprocess, "Popen", lambda *_, **__: process)
    assert WindowsDownloads().scan(str(file), lambda: True) is Scan.STOPPED and process.killed
    process = Process(None)
    monkeypatch.setattr(downloads, "SCAN_SECONDS", 0.1)
    assert WindowsDownloads().scan(str(file), lambda: False) is Scan.NOT_CLEAR and process.killed

    def refused(*_: object, **__: object) -> None:
        raise OSError("invented")
    monkeypatch.setattr(downloads.subprocess, "Popen", refused)
    assert WindowsDownloads().scan(str(file), lambda: False) is Scan.NOT_CLEAR
    monkeypatch.setattr(downloads, "_TOOL", "missing.exe")
    assert WindowsDownloads().scan(str(file), lambda: False) is Scan.NOT_CLEAR


def test_the_source_starts_one_program_and_deletes_nothing():
    source = Path(downloads.__file__).read_text(encoding="utf-8").split('"""', 2)[2]
    assert source.count("Popen(") == 1 and source.count("subprocess.") == 5  # Popen, three times DEVNULL, no window
    for word in ("os.remove", "unlink", "DeleteFile", "os.system", "shell=True", "startfile", "-Restore", "-RemoveDefinitions", "taskkill"):
        assert word not in source
    assert ctypes.sizeof(ctypes.c_void_p) == 8
