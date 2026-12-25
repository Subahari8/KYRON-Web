"""KYRON Web V1, M1 step 4: staying open and the controlled stop.

As in the startup tests, every start runs in its own process with a temporary runtime folder and
invented data. Real Ctrl+C events are sent inside a hidden console of the process under test.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from shared.configuration import experimental_paths
from tests.webui.test_startup import PRELUDE, REPO_ROOT, TRACE, passes, run
from webui import shutdown

HELPERS = r'''
import ctypes, runpy, signal, time
from eren.core.contracts import ErenRequest, ErenUnavailableError, RequestSource
from eren.core.facade import ErenFacade
from webui import shutdown
from webui.instance_lock import InstanceLock
LOCK = runtime / "locks" / experimental_paths.LOCK_NAME

class Slow:
    """EREN work that lasts until the gate opens."""
    def __init__(self):
        self.gate, self.busy = threading.Event(), threading.Event()
    def handle(self, text):
        self.busy.set()
        self.gate.wait(40)
        raise ValueError("invented")

def busy_core():
    core, slow = startup.start(), Slow()
    core.eren._handler = slow
    core.eren.submit(ErenRequest("invented", next(iter(RequestSource))))
    assert slow.busy.wait(10)
    return core, slow

def press(event, times=1, after=0.0, every=0.1):
    """Send a real console event to this process from another thread."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.SetConsoleCtrlHandler(None, False)  # a parent may have switched Ctrl+C off for its children
    def send():
        time.sleep(after)
        for _ in range(times):
            assert kernel.GenerateConsoleCtrlEvent(event, 0), ctypes.get_last_error()
            time.sleep(every)
    threading.Thread(target=send, daemon=True).start()

def when_started(action):
    """Run ``action(core)`` once the command has started the core."""
    real = startup.start
    def started(*arguments):
        core = real(*arguments)
        action(core)
        return core
    startup.start = started

def command():
    runpy.run_module("webui", run_name="__main__")

def eren_threads():
    return [t.name for t in threading.enumerate() if t.name.startswith("eren-")]
'''


def in_console(script: str, runtime: Path, timeout: float = 60) -> subprocess.CompletedProcess[str]:
    """Run ``script`` in a process with its own hidden console, so that its Ctrl+C reaches nobody else."""
    return subprocess.run([sys.executable, "-B", "-c", PRELUDE + HELPERS + script, str(runtime)], cwd=REPO_ROOT,
                          capture_output=True, text=True, timeout=timeout, creationflags=subprocess.CREATE_NO_WINDOW)


def log(runtime: Path) -> str:
    return (runtime / "logs" / "kyron.log").read_text(encoding="utf-8")


@pytest.fixture
def runtime(tmp_path: Path) -> Path:
    return tmp_path / "runtime"


def test_the_grace_period_covers_erens_own_limits():
    from eren.ai import runtime as ai_runtime
    from eren.core import facade
    from eren.execution import mission_manager
    from eren.files import service

    own = facade.DEFAULT_STOP_TIMEOUT + mission_manager.DEFAULT_STOP_TIMEOUT + service.DEFAULT_STOP_TIMEOUT
    own += ai_runtime.CLEANUP_LIMIT + 1  # the manager and its watch (M4)
    assert own < shutdown.GRACE_SECONDS <= 20


# -- asking for the stop -----------------------------------------------------------------------------


@pytest.mark.parametrize("event", [0, 1], ids=["ctrl+c", "ctrl+break"])
def test_the_command_stays_open_until_a_real_key_press_and_ends_with_0(runtime, event):
    result = in_console(f"when_started(lambda core: press({event}, after=1.0))\nbegan = time.monotonic()\n"
                        "try:\n    command()\nfinally:\n    print('OPEN', time.monotonic() - began)\n", runtime)
    assert result.returncode == 0, result.stderr
    assert "KYRON core ready" in result.stdout and "KYRON Web stopped." in result.stdout
    assert float(result.stdout.split("OPEN")[1]) >= 1.0
    assert "Traceback" not in result.stderr and "KeyboardInterrupt" not in result.stderr
    assert not (runtime / "locks" / experimental_paths.LOCK_NAME).exists()
    assert "KYRON Web core stopped." in log(runtime)


def test_many_key_presses_during_a_slow_stop_change_nothing(runtime):
    result = in_console(TRACE + r'''
def action(core):
    slow = Slow()
    core.eren._handler = slow
    core.eren.submit(ErenRequest("invented", next(iter(RequestSource))))
    assert slow.busy.wait(10)
    press(0, times=25)
    threading.Timer(2.7, slow.gate.set).start()
when_started(action)
trace.clear()
try:
    command()
finally:
    print("TRACE", trace[-4:], trace.count("stop eren"))
''', runtime)
    assert result.returncode == 0, result.stderr
    assert "TRACE ['stop eren', 'close logs', 'free folders', 'free lock'] 1" in result.stdout, result.stdout
    assert "Traceback (most recent call last):\n  File \"<string>\"" not in result.stderr
    assert "KeyboardInterrupt" not in result.stderr


def test_a_key_press_during_the_start_stops_right_after_it(runtime):
    result = in_console(r'''
real = startup.create_web_facade
def slow_start(paths):
    press(0, times=3)
    time.sleep(0.6)
    return real(paths)
startup.create_web_facade = slow_start
command()
''', runtime)
    assert result.returncode == 0 and "KYRON Web stopped." in result.stdout, result.stderr
    assert "KeyboardInterrupt" not in result.stderr


def test_the_application_can_ask_for_the_stop_from_any_thread_and_repeatedly(runtime):
    result = in_console(r'''
def action(core):
    assert not core.stop_requested
    for _ in range(5):
        threading.Timer(0.3, core.request_stop).start()
when_started(action)
command()
''', runtime)
    assert result.returncode == 0 and "KYRON Web stopped." in result.stdout, result.stderr


def test_the_command_stops_also_when_nobody_can_read_its_messages(runtime):
    result = in_console("class Closed:\n    def write(self, text): raise OSError\n    def flush(self): raise OSError\n"
                        "when_started(lambda core: core.request_stop())\nreal, sys.stdout = sys.stdout, Closed()\n"
                        "try:\n    command()\nexcept SystemExit as end:\n    sys.stdout = real\n    raise\n", runtime)
    assert result.returncode == 0, result.stderr
    assert not (runtime / "locks" / experimental_paths.LOCK_NAME).exists()


# -- one stop only -----------------------------------------------------------------------------------


def test_the_stop_runs_once_for_many_callers_at_the_same_time(runtime):
    passes(TRACE + HELPERS + r'''
core = startup.start()
trace.clear()
reports = []
callers = [threading.Thread(target=lambda: reports.append(core.stop())) for _ in range(8)]
[c.start() for c in callers]; [c.join() for c in callers]
assert trace == ["stop eren", "close logs", "free folders", "free lock"], trace
assert len(reports) == 8 and all(r is reports[0] for r in reports) and core.stop() is reports[0]
assert reports[0].eren_finished and reports[0].failures == ()
everything_released()
''', runtime)


def test_erens_own_threads_may_only_ask_for_the_stop(runtime):
    """They would wait for themselves."""
    passes(HELPERS + r'''
core, answers = startup.start(), []
class Observer:
    def on_status(self, status): pass
    def on_result(self, result):
        try:
            core.stop()
        except RuntimeError as error:
            answers.append(str(error))
        core.request_stop()
core.eren.add_observer(Observer())
core.eren.submit(ErenRequest("invented", next(iter(RequestSource))))
core.wait()
assert core.stop().eren_finished and len(answers) == 1 and "request_stop" in answers[0], answers
everything_released()
''', runtime)


# -- EREN's work -------------------------------------------------------------------------------------


def test_active_work_may_finish_and_no_new_work_is_accepted(runtime, tmp_path):
    (tmp_path / "invented").mkdir()
    passes(HELPERS + r'''
from desktop.system.log_manager import LogManager
core, slow = busy_core()
at_close, real = [], LogManager.shutdown
def close(self):
    at_close.append(eren_threads())
    real(self)
LogManager.shutdown = close
stopping = threading.Thread(target=core.stop)
stopping.start()
time.sleep(0.5)
for refused in (lambda: core.eren.submit(ErenRequest("late", next(iter(RequestSource)))),
                lambda: core.eren.search_files("late")):
    try:
        refused()
    except ErenUnavailableError:
        continue
    raise AssertionError("new work was accepted")
assert not core.eren.add_index_folder(sys.argv[2]) and not core.eren.reindex_files()
assert not core.eren.remove_index_folder(sys.argv[2]) and core.eren.start_briefing() is None
time.sleep(2.2)  # longer than EREN's own limit of 2 seconds
assert stopping.is_alive() and not InstanceLock(LOCK).acquire()  # still working: still locked
slow.gate.set()
stopping.join(10)
report = core.stop()
assert report.eren_finished and report.failures == () and at_close == [[]], (report, at_close)
assert not (runtime / "data" / "files" / "folders.json").exists()
everything_released()
''', runtime, tmp_path / "invented")


def test_an_index_write_in_progress_is_finished_before_anything_is_released(runtime, tmp_path):
    (tmp_path / "invented").mkdir()
    (tmp_path / "invented" / "one.txt").write_text("invented")
    passes(TRACE + HELPERS + r"""
from shared.storage.file_index import FileIndex
core = startup.start()
core.eren._files._stop_timeout = 0.3  # EREN itself gives up long before the write ends
writing, real = threading.Event(), FileIndex.replace_all
def slow_write(self, records):
    writing.set()
    time.sleep(1.5)
    assert not InstanceLock(LOCK).acquire() and core.paths.held and logging.getLogger().handlers
    count = real(self, records)
    trace.append("written")
    return count
FileIndex.replace_all = slow_write
core.eren.add_index_folder(sys.argv[2])
core.eren.reindex_files()
assert writing.wait(5)
trace.clear()
report = core.stop()
trace.remove("lock")  # the attempt above
assert report.eren_finished and trace == ["stop eren", "written", "close logs", "free folders", "free lock"], trace
assert FileIndex(runtime / "data" / "files" / "index.sqlite3").count() == 1
everything_released()
""", runtime, tmp_path / "invented")


@pytest.mark.parametrize("hang", ["a request", "the stop itself"])
def test_work_that_does_not_end_keeps_the_lock_the_folders_and_the_log(runtime, hang):
    passes(HELPERS + f"hang = {hang!r}\n" + r'''
shutdown.GRACE_SECONDS = 2.5
core, slow = busy_core()
if hang == "the stop itself":
    ErenFacade.stop = lambda self: time.sleep(40)
began = time.monotonic()
report = core.stop()
assert 2.4 < time.monotonic() - began < 4 and not report.eren_finished, report
assert not InstanceLock(LOCK).acquire() and core.paths.held and logging.getLogger().handlers
try:
    runtime.rename(runtime.with_name("moved"))
except OSError:
    pass
else:
    raise AssertionError("the runtime folder was free")
slow.gate.set()
assert core.stop() is report and not InstanceLock(LOCK).acquire()  # decided once
''', runtime)
    assert "EREN did not finish" in log(runtime) and "core stopped" not in log(runtime)


def test_the_command_ends_with_its_own_code_when_eren_does_not_finish(runtime):
    result = in_console(r'''
shutdown.GRACE_SECONDS = 2.5
def action(core):
    core.eren._handler = Slow()
    core.eren.submit(ErenRequest("invented", next(iter(RequestSource))))
    assert core.eren._handler.busy.wait(10)
    core.request_stop()
when_started(action)
command()
''', runtime)
    assert result.returncode == 5 and "did not finish" in result.stderr, result.stderr
    passes("startup.start().stop()\neverything_released()", runtime)  # ending the program freed the lock


def test_a_failed_start_also_keeps_the_lock_while_eren_works(runtime):
    result = run(HELPERS + r'''
shutdown.GRACE_SECONDS = 2.5
real = ErenFacade.start
def start(self):
    real(self)
    self._handler = Slow()
    self.submit(ErenRequest("invented", next(iter(RequestSource))))
    assert self._handler.busy.wait(10)
    raise RuntimeError("private words")
ErenFacade.start = start
try:
    startup.start()
except StartupError as error:
    assert error.work_left and error.code is ExitCode.FAILED and not InstanceLock(LOCK).acquire()
    print("REFUSED", flush=True)
''', runtime)
    assert "REFUSED" in result.stdout, result.stderr


def test_the_command_ends_at_once_after_a_failed_start_with_work_left(runtime):
    result = in_console(r'''
import atexit
atexit.register(print, "ENDED SLOWLY")
error = StartupError("starting EREN", ExitCode.FAILED, "invented reason")
error.work_left = True
def start(*_):
    raise error
startup.start = start
command()
''', runtime)
    assert result.returncode == 1 and "invented reason" in result.stderr and "SLOWLY" not in result.stdout


# -- a cleanup that fails ----------------------------------------------------------------------------

BREAK = r'''
from desktop.system.log_manager import LogManager
from shared.configuration.experimental_paths import ExperimentalPaths
OWNERS = {"stop eren": (ErenFacade, "stop"), "close logs": (LogManager, "shutdown"),
          "free folders": (ExperimentalPaths, "release"), "free lock": (InstanceLock, "release")}
owner, name = OWNERS[failing]
done = getattr(owner, name)
def broken(self):
    done(self)
    raise OSError("private words")
setattr(owner, name, broken)
'''
STEPS = ["stop eren", "close logs", "free folders", "free lock"]


@pytest.mark.parametrize("failing", STEPS)
def test_a_failing_cleanup_is_recorded_and_the_rest_still_runs(runtime, failing):
    passes(TRACE + HELPERS + f"failing = {failing!r}\n" + BREAK + r'''
core = startup.start()
trace.clear()
report = core.stop()
assert trace == ["stop eren", "close logs", "free folders", "free lock"], trace
assert report.eren_finished and len(report.failures) == 1 and "OSError" in report.failures[0], report
assert "private" not in report.failures[0]
setattr(owner, name, done)
everything_released()
''', runtime)
    assert ("cleanup failed" in log(runtime)) == (failing == "stop eren")  # afterwards no log is open
    assert "private words" not in log(runtime)


@pytest.mark.parametrize("failing", STEPS)
def test_the_command_reports_a_failed_cleanup(runtime, failing):
    result = in_console(f"failing = {failing!r}\n" + BREAK + "when_started(lambda core: core.request_stop())\ncommand()",
                        runtime)
    assert result.returncode == 6 and "cleanup" in result.stderr and "private" not in result.stderr, result.stderr


def test_eren_that_was_never_told_to_stop_keeps_the_lock(runtime):
    passes(HELPERS + r'''
shutdown.GRACE_SECONDS = 1.0
def broken(self):
    raise RuntimeError("private words")
ErenFacade.stop = broken
core = startup.start()
report = core.stop()
assert not report.eren_finished and len(report.failures) == 1 and len(eren_threads()) == 3
assert not InstanceLock(LOCK).acquire() and core.paths.held
''', runtime)


# -- the next start ----------------------------------------------------------------------------------


def test_three_starts_in_one_program(runtime):
    passes("for _ in range(3):\n    assert startup.start().stop().eren_finished\n    everything_released()", runtime)


def test_what_eren_remembered_is_there_after_a_restart(runtime):
    passes('from tests.eren.core.test_web_composition import ask\ncore = startup.start()\n'
           'ask(core.eren, "remember my test word is invented")\ncore.stop()', runtime)
    passes('from tests.eren.core.test_web_composition import ask\ncore = startup.start()\n'
           'assert "invented" in ask(core.eren, "what is my test word").message\ncore.stop()', runtime)


@pytest.mark.parametrize("moment", ["while EREN works", "during the stop"])
def test_a_crash_does_not_block_the_next_start(runtime, moment):
    crash = run(HELPERS + "core, slow = busy_core()\n"
                + ("" if moment == "while EREN works" else "threading.Thread(target=core.stop).start()\ntime.sleep(0.5)\n")
                + "os._exit(9)", runtime)
    assert crash.returncode == 9 and (runtime / "locks" / experimental_paths.LOCK_NAME).exists()
    passes("startup.start().stop()\neverything_released()", runtime)
