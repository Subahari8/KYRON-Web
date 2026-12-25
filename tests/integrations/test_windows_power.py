"""Web M5-B5: the requests to Windows are locked, and the end of Windows is heard. No test ends or suspends anything."""

from __future__ import annotations

import ctypes
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from integrations.windows import power
from integrations.windows.power import SIGNAL_NAME, EndSignal, WindowsPower

REPO_ROOT = Path(__file__).resolve().parents[2]
_send = ctypes.WinDLL("user32").SendMessageTimeoutW
_send.argtypes = (ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t, ctypes.c_uint, ctypes.c_uint,
                  ctypes.c_void_p)


def tell(signal: EndSignal, message: int, first: int) -> int:
    """Send to this one invisible window what Windows would send; return its answer."""
    answer = ctypes.c_size_t(99)
    assert _send(signal._window, message, first, 0, 0, 8000, ctypes.byref(answer))
    return answer.value


def test_both_requests_are_locked_also_in_child_processes():
    for ask in (WindowsPower().shut_down, WindowsPower().sleep):
        with pytest.raises(RuntimeError, match="automated test"):
            ask()
    script = ("from integrations.windows.power import WindowsPower\n"
              "for ask in (WindowsPower().shut_down, WindowsPower().sleep):\n"
              "    try:\n        ask()\n    except RuntimeError:\n        print('LOCKED')")
    result = subprocess.run([sys.executable, "-B", "-c", script], cwd=REPO_ROOT, capture_output=True, text=True, timeout=60)
    assert result.stdout.split() == ["LOCKED", "LOCKED"], result.stderr


def test_the_source_asks_for_nothing_else_and_never_with_force():
    source = Path(power.__file__).read_text(encoding="utf-8").split('"""', 2)[2]
    assert source.count("_user32.ExitWindowsEx(") == 1 and "ExitWindowsEx(0x1 | 0x8 | 0x00400000, 0x80000000)" in source
    assert source.count("_powrprof.SetSuspendState(") == 1 and "SetSuspendState(False, False, False)" in source
    for word in ("InitiateSystemShutdown", "InitiateShutdown", "LockWorkStation", "subprocess", "shutdown.exe", "os.system",
                 "TerminateProcess", "NtShutdownSystem", "BlockReason"):
        assert word not in source
    for name in ("shut_down", "sleep"):
        body = re.split(r"\n    def |\n@", source.split(f"def {name}(")[1])[0]
        assert body.index("base._refuse_in_tests()") < body.index("_right_to_shut_down()")
    flags = int("0x1", 16) | 0x8 | 0x00400000
    assert not flags & (0x2 | 0x4 | 0x10 | 0x40)  # restart, force, force if hung, restart programs


def test_the_right_can_be_switched_on_and_off_again():
    """It changes only this process, and asks Windows for nothing."""
    with power._right_to_shut_down():
        pass


def test_the_end_of_windows_is_told_once():
    signal, heard = EndSignal(), []
    signal.start(lambda: heard.append(threading.current_thread().name))
    try:
        assert tell(signal, 0x11, 0) == 1 and heard == []  # WM_QUERYENDSESSION: no objection, and nothing is stopped yet
        assert tell(signal, 0x16, 0) == 0 and heard == []  # WM_ENDSESSION: another program has held it up
        assert tell(signal, 0x16, 1) == 0 and heard == [SIGNAL_NAME]
        tell(signal, 0x16, 1)
        assert len(heard) == 1
    finally:
        signal.close()


def test_windows_waits_until_the_work_is_done():
    signal = EndSignal()
    signal.start(lambda: time.sleep(0.4))
    began = time.monotonic()
    tell(signal, 0x16, 1)
    assert time.monotonic() - began >= 0.37  # Windows' clock goes in steps of 0.016 seconds
    signal.close()


def test_closing_it_while_the_end_is_told_waits_for_nobody():
    signal, inside, go = EndSignal(), threading.Event(), threading.Event()
    signal.start(lambda: (inside.set(), go.wait(8)))
    sender = threading.Thread(target=tell, args=(signal, 0x16, 1))
    sender.start()
    assert inside.wait(5)
    began = time.monotonic()
    signal.close()  # KYRON's stop comes here, and the signal waits for exactly that stop
    assert time.monotonic() - began < 0.5
    go.set()
    sender.join(5)
    assert not sender.is_alive()


def test_an_error_in_the_work_does_not_hold_up_windows(caplog):
    def broken() -> None:
        raise ValueError("zebrafinch")
    signal = EndSignal()
    signal.start(broken)
    assert tell(signal, 0x16, 1) == 0 and "ValueError" in caplog.text and "zebrafinch" not in caplog.text
    signal.close()


def test_only_the_closed_window_counts_and_everything_is_told_once():
    signal, heard = EndSignal(), []
    signal.start(lambda: heard.append(1))
    try:
        assert not signal._console_event(0) and not signal._console_event(1) and heard == []  # Ctrl+C and Ctrl+Break
        assert signal._console_event(2) and signal._console_event(2) and heard == [1]
        assert tell(signal, 0x16, 1) == 0 and heard == [1]
    finally:
        signal.close()


def test_it_ends_completely_and_can_be_used_again():
    for _ in range(3):
        signal = EndSignal()
        signal.start(lambda: None)
        thread = signal._thread
        signal.start(lambda: None)  # a second time changes nothing
        assert signal._thread is thread and thread.is_alive() and thread.name == SIGNAL_NAME
        signal.close()
        signal.close()
        assert not thread.is_alive()
