"""Web M5-B5: Windows ends while KYRON Web runs. Only an own copy with invented data gets the message, never Windows."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from shared.configuration import experimental_paths
from tests.webui.test_shutdown import HELPERS, in_console
from tests.webui.test_startup import PRELUDE, REPO_ROOT, runtime  # noqa: F401 - the fixture
from webui.instance_lock import InstanceLock

END = r'''
send = ctypes.WinDLL("user32").SendMessageTimeoutW
send.argtypes = (ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t, ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p)
took = []
def end_windows(core, really=1, before=lambda core: None):
    """As Windows does it, but to the one invisible window of this process."""
    def tell():
        signal = core.eren._power._power._signal
        while not signal._window:
            time.sleep(0.05)
        time.sleep(0.5)
        before(core)
        answer, began = ctypes.c_size_t(), time.monotonic()
        assert send(signal._window, 0x11, 0, 0, 0, 8000, ctypes.byref(answer)) and answer.value == 1
        assert not core.stop_requested
        send(signal._window, 0x16, really, 0, 0, 8000, ctypes.byref(answer))
        waited = time.monotonic() - began
        if not really:
            time.sleep(0.5)
            assert not core.stop_requested
            core.request_stop()
        took.append(waited)  # only now: whatever was wrong before leaves it empty
    threading.Thread(target=tell, daemon=True).start()
'''


def passes(script: str, folder: Path) -> None:
    result = in_console(END + script + "\nprint('PASSED')\n", folder)
    assert result.returncode == 0 and result.stdout.rstrip().endswith("PASSED"), result.stdout + result.stderr


def test_everything_is_saved_and_given_back_before_windows_goes_on(runtime):  # noqa: F811
    passes(r'''
when_started(end_windows)
try:
    command()
except SystemExit as end:
    assert end.code == ExitCode.OK, end.code
time.sleep(0.3)
assert len(took) == 1 and took[0] < 4, took
log = (runtime / "logs" / "kyron.log").read_text(encoding="utf-8")
assert "KYRON's window was closed." in log and "KYRON Web core stopped." in log
lock = InstanceLock(LOCK)
assert lock.acquire()
lock.release()
''', runtime)


def test_a_shutdown_that_was_called_off_stops_nothing(runtime):  # noqa: F811
    passes(r'''
when_started(lambda core: end_windows(core, really=0))
try:
    command()
except SystemExit as end:
    assert end.code == ExitCode.OK, end.code
assert len(took) == 1
assert "KYRON's window was closed." not in (runtime / "logs" / "kyron.log").read_text(encoding="utf-8")
''', runtime)


def test_windows_is_never_held_up_longer_than_it_allows(runtime):  # noqa: F811
    passes(r'''
slow = Slow()
def busy(core):
    core.eren._handler = slow
    core.eren.submit(ErenRequest("invented", next(iter(RequestSource))))
    assert slow.busy.wait(10)
when_started(lambda core: end_windows(core, before=busy))
def go_on():
    while not took:
        time.sleep(0.05)
    slow.gate.set()
threading.Thread(target=go_on, daemon=True).start()
try:
    command()
except SystemExit:
    pass
assert len(took) == 1 and 4 < took[0] < 5, took
''', runtime)


def test_the_window_closed_with_its_x_button(tmp_path):
    """In an own hidden console window, which gets the message that its X button sends."""
    script = PRELUDE + HELPERS + r'''
def close_window(core):
    def go():
        while not core.eren._power._power._signal._window:
            time.sleep(0.05)
        time.sleep(0.5)
        kernel, user = ctypes.WinDLL("kernel32"), ctypes.WinDLL("user32")
        kernel.GetConsoleWindow.restype = ctypes.c_void_p
        user.PostMessageW.argtypes = (ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t)
        (runtime.parent / "asked").write_text(str(bool(user.PostMessageW(kernel.GetConsoleWindow(), 0x10, 0, 0))))
    threading.Thread(target=go, daemon=True).start()
when_started(close_window)
command()
'''
    hidden = subprocess.STARTUPINFO(dwFlags=subprocess.STARTF_USESHOWWINDOW, wShowWindow=0)
    process = subprocess.Popen([sys.executable, "-B", "-c", script, str(tmp_path / "runtime")], cwd=REPO_ROOT,
                               creationflags=subprocess.CREATE_NEW_CONSOLE, startupinfo=hidden)
    try:
        process.wait(40)
    finally:
        process.kill()
    assert (tmp_path / "asked").read_text() == "True"
    log = (tmp_path / "runtime" / "logs" / "kyron.log").read_text(encoding="utf-8")
    assert "KYRON's window was closed." in log and "KYRON Web core stopped." in log
    lock = InstanceLock(tmp_path / "runtime" / "locks" / experimental_paths.LOCK_NAME)
    assert lock.acquire()
    lock.release()
