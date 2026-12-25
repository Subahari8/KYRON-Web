"""The M1 step 6 acceptance driver: it works, it notices faults, and it ends no process that is not its own.

Everything runs with a temporary runtime folder and invented data. The path and the search for the original
KYRON are redirected here, from outside, as in the startup tests: the driver itself has no such option.
"""

from __future__ import annotations

import ast
import ctypes
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from shared.configuration import experimental_paths
from tools import m1_acceptance as driver

REPO_ROOT = Path(__file__).resolve().parents[2]
POPEN = subprocess.Popen
REDIRECT = r'''
import runpy, sys
from pathlib import Path
from shared.configuration import experimental_paths
from webui import original_process, server, startup
server.PORT = PORT_HERE
experimental_paths.RUNTIME_ROOT = Path(sys.argv[1])
startup.APP_FOLDER = Path.cwd()
startup.check_program = lambda: None  # the rules of the real program folder have their own tests (M3)
from eren.core import web_composition
web_composition.create_ai = lambda: (None, None)  # no test reaches the Ollama of this computer (M4)
startup.check_folders = lambda _runtime: None  # so has the record of the data folders
original_process.running_programs = lambda: []
original_process.open_channels = lambda: []
FAULT
name, arguments = sys.argv[3], sys.argv[4:]
if name == "webui":
    sys.argv = ["webui"]
    runpy.run_module("webui", run_name="__main__")
from tools import m1_acceptance
sys.exit(m1_acceptance.main([name, *arguments]))
'''


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class Place:
    """A temporary stand-in for the folder that holds the runtime folders."""

    def __init__(self, root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.runtime, self.evidence = root / "web" / "runtime", root / "evidence"
        self.aside = self.runtime.with_name(driver.ASIDE)
        self.aside.mkdir(parents=True, exist_ok=True)
        self.evidence.mkdir(exist_ok=True)
        self.fault, self.port = "", free_port()  # not the real one, which a real KYRON Web may be using
        monkeypatch.setattr(driver, "HOST", f"127.0.0.1:{self.port}")
        monkeypatch.setattr(experimental_paths, "RUNTIME_ROOT", self.runtime)
        real = driver.command_line

        def redirected(name: str, *arguments: str) -> list[str]:
            if name == "press":
                return real(name, *arguments)
            return [sys.executable, "-B", "-c", REDIRECT.replace("FAULT", self.fault).replace("PORT_HERE", str(self.port)),
                    str(self.runtime), "m1_acceptance", name, *arguments]
        monkeypatch.setattr(driver, "command_line", redirected)

    def run(self, name: str) -> int:
        return driver.main([name, str(self.evidence)])

    def failed(self, name: str) -> str:
        checks = json.loads((self.evidence / f"run-{name}.json").read_text(encoding="utf-8"))["checks"]
        return next((check["check"] for check in checks if not check["passed"]), "")


@pytest.fixture(scope="module")
def after_a(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The folders after one successful run a."""
    root = tmp_path_factory.mktemp("after_a")
    with pytest.MonkeyPatch.context() as patch:
        assert Place(root, patch).run("a") == 0
    return root


@pytest.fixture
def empty(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Place:
    return Place(tmp_path, monkeypatch)


@pytest.fixture
def filled(after_a: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Place:
    shutil.copytree(after_a, tmp_path, dirs_exist_ok=True)
    return Place(tmp_path, monkeypatch)


@pytest.fixture(autouse=True)
def no_thread_is_left() -> Iterator[None]:
    """However a run ends, the tool ends its own threads too, above all those that watch the network."""
    before = set(threading.enumerate())
    yield
    new = set(threading.enumerate()) - before
    for thread in new:
        thread.join(2)
    assert [thread.name for thread in new if thread.is_alive()] == []


# -- the runs --------------------------------------------------------------------------------------------


def test_all_runs_pass_one_after_the_other(filled):
    for name in ("b", "c", "d", "recorded"):
        assert filled.run(name) == 0, (name, filled.failed(name))
    evidence = json.loads((filled.evidence / "run-c.json").read_text(encoding="utf-8"))
    ended = next(c["detail"] for c in evidence["checks"] if "certainly" in c["check"])
    assert ended["parent"] and "m1_acceptance" in ended["command"] and ended["program"].endswith("python.exe")


def test_three_normal_runs(empty):
    empty.aside.rename(empty.runtime)  # the user's own folder is back
    assert empty.run("normal") == 0, empty.failed("normal")
    assert not driver.holding(empty.runtime, driver.MARKER)


# -- faults must be noticed ------------------------------------------------------------------------------

ONE_PORT = "Windows showed one listening port, HOST, and no connection or UDP endpoint"
FAULTS = {
    "forget only says so": ("a", '''
from eren.memory import user_memory
user_memory.UserMemory._forget = lambda self, facts, key: user_memory.MemoryAnswer(
    user_memory.AnswerStatus.COMPLETED, "forgotten", f"I've forgotten your {key}.")
''', "EREN does not know the forgotten fact"),
    "an old value stays in a file": ("a", '''
from webui import recovery
real = recovery.keep_copies
def keep(paths):
    real(paths)
    (paths.backups / "old.txt").write_text("blue tea")
recovery.keep_copies = startup.keep_copies = keep
''', "no file holds 'blue tea'"),
    "one local connection attempt": ("b", '''
import socket
real_start = startup.start
def start(*arguments):
    core = real_start(*arguments)
    try:
        socket.create_connection(("127.0.0.1", 9), timeout=0.2)
    except OSError:
        pass
    return core
startup.start = start
''', "the recorder noted no socket and no name lookup"),
    "something is left behind": ("b", '''
from webui.recovery import Session
Session.close = lambda self: None
''', "no lock, marker, unfinished record or temporary file is left"),
    "a lock that does not lock": ("c", '''
from webui.instance_lock import InstanceLock
InstanceLock.acquire = lambda self: True
''', "a second start is refused with code 3"),
    "an abnormal end is not noticed": ("c", '''
from webui.recovery import Session
real_begin = Session.begin
def begin(self):
    real_begin(self)
    self.report.clear()
Session.begin = begin
''', "the next start reports the abnormal end"),
    "the damaged file is not kept": ("d", '''
from webui import recovery
real_restore = recovery._restore
def restore(copy, path):
    for old in (copy.parent / "damaged").iterdir():
        old.write_bytes(b"something else")
    real_restore(copy, path)
recovery._restore = restore
''', "the damaged file is kept byte for byte"),
    "the server listens on every address": ("recorded", 'server.ADDRESS = "0.0.0.0"', ONE_PORT),
    "a second listening port": ("recorded", '''
import socket
real_start, more = startup.start, []
def start(*arguments):
    more.append(socket.create_server(("127.0.0.1", 0)))
    return real_start(*arguments)
startup.start = start
''', ONE_PORT),
    "a name is looked up": ("recorded", '''
import socket
real_start = startup.start
def start(*arguments):
    socket.getaddrinfo("127.0.0.1", 80)
    return real_start(*arguments)
startup.start = start
''', "the recorder noted one listening port on this computer alone and no name lookup"),
}


@pytest.mark.parametrize("fault", list(FAULTS))
def test_a_fault_in_the_application_fails_the_run(fault, request):
    name, code, check = FAULTS[fault]
    place = request.getfixturevalue("empty" if name == "a" else "filled")
    place.fault = code
    assert place.run(name) == 1 and place.failed(name) == check.replace("HOST", driver.HOST)
    time.sleep(0.2)
    assert not list(place.runtime.glob("locks/*.lock")), "a process was left running"


# -- where it may run ------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", list(driver.RUNS))
def test_no_run_in_a_folder_that_could_be_the_users(empty, capsys, name):
    empty.runtime.mkdir()
    (empty.runtime / "data").mkdir()
    (empty.runtime / "data" / "user_memory.json").write_text('{"facts": "of the user"}')
    assert empty.run(name) == 2 and "REFUSED" in capsys.readouterr().err
    assert driver.files(empty.runtime) == ["data/user_memory.json"] and list(empty.evidence.iterdir()) == []


def test_no_destructive_run_while_the_users_folder_is_not_aside(filled):
    filled.aside.rmdir()
    assert [filled.run(name) for name in ("a", "b", "c", "d", "recorded")] == [2] * 5
    assert filled.run("normal") == 2  # invented data is still in place


def test_the_evidence_must_lie_outside_kyrons_folders(empty):
    inside = empty.runtime.parent / "evidence"
    inside.mkdir()
    assert driver.main(["a", str(inside)]) == 2 and driver.main(["a", str(empty.evidence / "missing")]) == 2
    assert driver.main(["x", str(empty.evidence)]) == 2 and not empty.runtime.exists()


def test_the_driver_replaces_nothing_and_moves_no_folder():
    """Production protections are neither named nor changed, and there is no way to give another path."""
    tree = ast.parse((REPO_ROOT / "tools" / "m1_acceptance.py").read_text(encoding="utf-8"))
    used = {getattr(n, "attr", None) or getattr(n, "id", None) for n in ast.walk(tree)}
    assert used.isdisjoint({"running_programs", "open_channels", "original_kyron_runs", "InstanceLock", "APP_FOLDER",
                            "install_original_guard", "check_location", "rmtree", "rename", "replace", "unlink",
                            "rmdir", "environ", "putenv", "kill", "taskkill", "GRACE_SECONDS", "protected_files"})
    assigned = {ast.unparse(t) for n in ast.walk(tree) if isinstance(n, ast.Assign) for t in n.targets}
    modules = {a.asname or a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))
               for a in n.names}
    assert {name for name in assigned if name.split(".")[0] in modules} == {"socket.socket.listen"}  # the recorder
    assert experimental_paths.RUNTIME_ROOT == Path(r"C:\KYRON_WEB\runtime")


# -- ending one exact process ----------------------------------------------------------------------------

SLEEPER = "import sys; sys.stdin.read()"


def good_identity(runtime: Path) -> dict[str, object]:
    (runtime / "data").mkdir(parents=True)
    (runtime / "data" / "user_memory.json").write_text(driver.MARKER)
    program = sys._base_executable  # type: ignore[attr-defined]
    return {"number": 10, "parent": 5, "started": time.time(), "program": program,
            "command": "python -m tools.m1_acceptance session abc123"}


@pytest.mark.parametrize("change", [
    {}, {"number": 11}, {"number": None}, {"program": r"C:\Windows\notepad.exe"}, {"program": ""}, {"parent": 6},
    {"command": "python -m tools.m1_acceptance session other"}, {"command": "python main.py abc123"}, {"command": ""},
    {"started": 1.0}, {"command": r"C:\Dev\KYRON_UNIFIED\main.py m1_acceptance abc123"},
    {"program": r"C:\Dev\KYRON_UNIFIED\.venv\Scripts\python.exe"}], ids=str)
def test_only_the_drivers_own_process_is_accepted(tmp_path, change):
    found = good_identity(tmp_path) | change
    problems = driver.identity_problems(found, number=10, run_code="abc123", starter=5, since=time.time() - 1,
                                        runtime=tmp_path)
    assert bool(problems) == bool(change), problems


def test_a_process_is_not_ended_beside_another_runtime_folder(tmp_path):
    found = good_identity(tmp_path)
    (tmp_path / "data" / "user_memory.json").write_text("facts of the user")
    for run_code in ("abc123", ""):
        assert driver.identity_problems(found, number=10, run_code=run_code, starter=5, since=time.time() - 1,
                                        runtime=tmp_path)


@pytest.mark.parametrize("failing_reads, error, found", [
    (3, PermissionError, True), (10**9, PermissionError, False), (3, FileNotFoundError, False)],
    ids=["busy for a moment", "busy for good", "missing"])
def test_the_marker_is_read_again_only_while_the_core_rewrites_its_file(tmp_path, monkeypatch, failing_reads, error,
                                                                        found):
    """Windows refuses to read a file in the moment in which it is replaced; that says nothing about the marker."""
    file, real, calls = tmp_path / "user_memory.json", Path.read_bytes, []
    file.write_text(driver.MARKER, encoding="utf-8")

    def read_bytes(path: Path) -> bytes:
        calls.append(path)
        if len(calls) <= failing_reads:
            raise error("invented")
        return real(path)
    monkeypatch.setattr(Path, "read_bytes", read_bytes)
    begin = time.monotonic()
    assert driver.marked(file, 0.3) is found and time.monotonic() - begin < 1


def test_the_identity_check_waits_for_a_file_that_is_being_replaced(tmp_path, monkeypatch):
    found, real, calls = good_identity(tmp_path), Path.read_bytes, []

    def read_bytes(path: Path) -> bytes:
        calls.append(path)
        if len(calls) == 1:
            raise PermissionError("invented")
        return real(path)
    monkeypatch.setattr(Path, "read_bytes", read_bytes)
    assert driver.identity_problems(found, number=10, run_code="abc123", starter=5, since=time.time() - 1,
                                    runtime=tmp_path) == [] and len(calls) == 2


def test_a_readable_file_without_the_marker_is_refused_at_once(tmp_path):
    file = tmp_path / "user_memory.json"
    file.write_text("something else", encoding="utf-8")
    begin = time.monotonic()
    assert not driver.marked(file, 5) and time.monotonic() - begin < 1


def test_a_wrong_identity_stops_run_c_without_ending_anything(filled, monkeypatch):
    ended: list[object] = []
    monkeypatch.setattr(driver.ExactProcess, "terminate", lambda self: ended.append(self))
    monkeypatch.setattr(driver, "identity_problems", lambda *a, **k: ["another program"])
    assert filled.run("c") == 1 and filled.failed("c") == "the process to end is certainly the driver's own"
    assert ended == [] and not list(filled.runtime.glob("locks/*"))  # the core was asked to stop, and did


def test_one_of_two_equal_processes_is_ended():
    program = sys._base_executable  # type: ignore[attr-defined]
    first, second = (subprocess.Popen([program, "-c", SLEEPER], stdin=subprocess.PIPE) for _ in range(2))
    try:
        exact = driver.ExactProcess(first.pid)
        found = exact.identity()
        assert found["number"] == first.pid and found["parent"] == os.getpid() and SLEEPER in str(found["command"])
        exact.terminate()
        exact.close()
        assert first.wait(10) == 9 and second.poll() is None
    finally:
        for process in (first, second):
            process.communicate(b"")
    assert second.returncode == 0


# -- nothing is left running, however a run ends -----------------------------------------------------------

SILENT = "import builtins\nbuiltins.print = lambda *_, **__: None\n"
DEAF = ("import ctypes, time\nctypes.WinDLL('kernel32').SetConsoleCtrlHandler(None, True)  # Ctrl+C does nothing here\n"
        "startup.start = lambda *_: time.sleep(600)\n")


def alive(place: Place) -> list[str]:
    """The processes that name the runtime folder of ``place``, as Windows lists them; used by the tests alone."""
    command = ("Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'python.exe' } | "
               "ForEach-Object { \"$($_.ProcessId) $($_.CommandLine)\".Replace(\"`n\", ' ') }")
    text = subprocess.run(["powershell", "-NoProfile", "-Command", command], capture_output=True, text=True,
        timeout=60).stdout
    return [line for line in text.splitlines() if str(place.runtime) in line and str(os.getpid()) != line.split()[0]]


def clean(place: Place, name: str, *, forced: bool = False) -> dict[str, object]:
    """Check that nothing is left and that the evidence says so; return the evidence."""
    assert alive(place) == []
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        probe.bind(("127.0.0.1", place.port))  # the port is free
    evidence = json.loads((place.evidence / f"run-{name}.json").read_text(encoding="utf-8"))
    last = evidence["checks"][-1]
    assert last["check"].startswith("no process of this run is left") and last["passed"], last
    assert any(entry["ended"] == "by force" for entry in evidence["cleanup"]) is forced, evidence["cleanup"]
    assert all(entry["left"] == 0 for entry in evidence["cleanup"])
    return evidence


def ready_for(name: str, request: pytest.FixtureRequest) -> Place:
    place = request.getfixturevalue("empty" if name == "normal" else "filled")
    if name == "normal":
        place.aside.rename(place.runtime)
    return place


def at_work(monkeypatch: pytest.MonkeyPatch, name: str, action: Callable[[], object]) -> None:
    """Let ``action`` happen while the program of the run is at work."""
    where = (driver.Run, "facts") if name == "b" else (driver, "_children")
    monkeypatch.setattr(*where, lambda *_: action())


def failing(error: BaseException) -> Callable[[], object]:
    def fail() -> object:
        raise error
    return fail


@pytest.mark.parametrize("name", ["normal", "recorded", "b", "c"])
def test_after_success_nothing_is_left_and_that_is_checked(request, name):
    place = ready_for(name, request)
    assert place.run(name) == 0, place.failed(name)
    evidence = clean(place, name)
    assert evidence["ended"] == "passed" and {entry["ended"] for entry in evidence["cleanup"]} == {"by itself"}


@pytest.mark.parametrize("name", ["normal", "recorded", "b"])
@pytest.mark.parametrize("error, code, words", [
    (driver.CheckFailed("invented check"), 1, "invented check"), (ZeroDivisionError("invented"), 1,
        "ZeroDivisionError"),
    (KeyboardInterrupt(), 130, "INTERRUPTED")], ids=["assertion", "unexpected", "interrupted"])
def test_after_a_failure_nothing_is_left_and_the_reason_stays(request, monkeypatch, capsys, name, error, code, words):
    place = ready_for(name, request)
    at_work(monkeypatch, name, failing(error))
    assert place.run(name) == code
    assert words in capsys.readouterr().err
    evidence = clean(place, name)
    assert words.lower() in str(evidence["ended"]).lower() and {e["ended"] for e
        in evidence["cleanup"]} == {"when asked"}
    assert driver.files(place.runtime) and not [f for f in driver.files(place.runtime) if f.startswith("locks/")]


@pytest.mark.parametrize("name", ["normal", "recorded", "b"])
def test_after_a_timeout_nothing_is_left(request, monkeypatch, capsys, name):
    place = ready_for(name, request)
    place.fault = SILENT
    monkeypatch.setattr(driver, "CHECK_SECONDS", 4.0)
    assert place.run(name) == 1 and "no answer in time" in capsys.readouterr().err
    clean(place, name)


@pytest.mark.parametrize("name", ["normal", "recorded", "b"])
def test_a_program_that_does_not_listen_is_ended_by_force(request, monkeypatch, name):
    place = ready_for(name, request)
    place.fault = DEAF
    monkeypatch.setattr(driver, "CHECK_SECONDS", 3.0)
    monkeypatch.setattr(driver, "POLITE_SECONDS", 1.0)
    begin = time.monotonic()
    assert place.run(name) == 1 and time.monotonic() - begin < 20
    clean(place, name, forced=True)


def test_a_program_below_the_program_is_ended_too(request, monkeypatch):
    place = ready_for("normal", request)
    place.fault = ("import subprocess\nif sys.argv[3] == 'webui':\n"
                   "    subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(600)', sys.argv[1]],\n"
                   "                     creationflags=subprocess.CREATE_NO_WINDOW)  # no Ctrl+C reaches it there\n")
    monkeypatch.setattr(driver, "POLITE_SECONDS", 3.0)
    monkeypatch.setattr(driver, "_children", lambda *_: 1 / 0)
    assert place.run("normal") == 1
    clean(place, "normal", forced=True)


def broken_once(monkeypatch: pytest.MonkeyPatch, owner: type, name: str) -> list[object]:
    """Let the next call of ``name`` fail with an unexpected error; the returned list then holds its object."""
    real, met = getattr(owner, name), []

    def sometimes(self, *arguments):
        if not met:
            met.append(self)
            raise LookupError("invented")
        return real(self, *arguments)
    monkeypatch.setattr(owner, name, sometimes)
    return met


@pytest.mark.parametrize("owner, broken", [
    (driver.Program, "clean_up"), (driver.Program, "ask_to_stop"), (driver.Program, "end_by_force"),
    (driver.OwnedProcess, "gone"), (driver.OwnedProcess, "numbers"), (driver.OwnedProcess, "end"),
    (driver.OwnedProcess, "close"), (driver.Program, "_errors")], ids=lambda value: getattr(value, "__name__", value))
def test_an_error_of_the_cleanup_hides_neither_the_reason_nor_the_other_programs(request, monkeypatch, capsys, owner,
                                                                                 broken):
    """Two programs run; one step of the cleanup of the first one fails."""
    place = ready_for("b", request)
    monkeypatch.setattr(driver, "POLITE_SECONDS", 1.0)
    met: list[object] = []

    def two(run) -> None:
        run.start("session", "one")
        last = run.start("session", "two")  # cleaned up first
        if broken == "_errors":
            last._errors.close()
            last._errors = type("Full", (), {"close": lambda self: met.append(self) or failing(LookupError())()})()
        else:
            met.append(broken_once(monkeypatch, owner, broken))
        run.check("the first reason", False)

    if broken in ("ask_to_stop", "end_by_force", "end"):
        place.fault = DEAF
    monkeypatch.setitem(driver.RUNS, "b", two)
    assert place.run("b") == 1 and "the first reason" in capsys.readouterr().err
    assert met and met[0]
    evidence = json.loads((place.evidence / "run-b.json").read_text(encoding="utf-8"))
    first, second = evidence["cleanup"]
    assert evidence["ended"] == "failed: the first reason" and evidence["checks"][0]["check"] == "the first reason"
    assert any("LookupError" in problem for problem in first["problems"])
    assert second["left"] == 0 and "problems" not in second and first["process"] != second["process"]
    if broken not in ("end_by_force", "end"):  # then the next step follows as usual
        assert first["left"] == 0 and evidence["checks"][-1]["passed"]
    if broken in ("clean_up", "ask_to_stop"):
        assert first["ended"] == "by force"
    assert until_gone(place)  # at the latest when its group is closed, Windows ends the program


def test_an_error_of_the_cleanup_fails_an_otherwise_good_run(request, monkeypatch, capsys):
    place = ready_for("b", request)

    def good(run) -> None:
        run.start("session", "one").end()
        broken_once(monkeypatch, driver.OwnedProcess, "close")
    monkeypatch.setitem(driver.RUNS, "b", good)
    assert place.run("b") == 1
    told = capsys.readouterr()
    assert "the cleanup met an error" in told.err and "PASSED" not in told.out
    evidence = json.loads((place.evidence / "run-b.json").read_text(encoding="utf-8"))
    assert evidence["ended"] == "failed: the cleanup met an error" and "LookupError" in str(evidence["checks"][-2])


def test_an_unexpected_error_of_the_port_list_keeps_the_reason(empty, monkeypatch, capsys):
    empty.aside.rename(empty.runtime)
    at_work(monkeypatch, "normal", failing(driver.CheckFailed("the first reason")))
    monkeypatch.setattr(driver, "_listeners", failing(LookupError("invented")))
    assert empty.run("normal") == 1 and "the first reason" in capsys.readouterr().err
    evidence = json.loads((empty.evidence / "run-normal.json").read_text(encoding="utf-8"))
    assert not evidence["checks"][-1]["passed"] and "LookupError" in str(evidence["checks"][-2]) and not alive(empty)


EVERY_RUN = ["normal", "recorded", "b", "c", "d"]


def watched(monkeypatch: pytest.MonkeyPatch, *, broken: bool = False) -> list[driver.WindowsMonitor]:
    """The monitors that are closed from now on; with ``broken`` closing ends each one and then reports an error."""
    real, closed = driver.WindowsMonitor.close, []

    def close(self: driver.WindowsMonitor) -> dict[str, object]:
        found = real(self)
        closed.append(self)
        if broken:
            raise LookupError("invented")
        return found
    monkeypatch.setattr(driver.WindowsMonitor, "close", close)
    return closed


@pytest.mark.parametrize("name", EVERY_RUN)
@pytest.mark.parametrize("broken", [False, True], ids=["closes", "close fails"])
def test_a_program_that_does_not_start_leaves_no_monitor(request, monkeypatch, capsys, name, broken):
    place, closed = ready_for(name, request), watched(monkeypatch, broken=broken)
    monkeypatch.setattr(driver.Run, "start", failing_with(PermissionError("the first reason")))
    assert place.run(name) == 1 and "PermissionError" in capsys.readouterr().err
    evidence = clean(place, name)
    assert evidence["ended"] == "stopped by an unexpected error: PermissionError" and len(closed) == 1
    assert ("closing the monitor failed (LookupError)" in evidence["error"]) is broken


@pytest.mark.parametrize("name", EVERY_RUN)
@pytest.mark.parametrize("kind, code", [(driver.CheckFailed, 1), (KeyboardInterrupt, 130)])
def test_an_error_of_the_network_monitor_keeps_the_reason(request, monkeypatch, name, kind, code):
    place, closed, reason = ready_for(name, request), watched(monkeypatch, broken=True), kind("the first reason")
    for step in ("answer", "ready"):
        monkeypatch.setattr(driver.Program, step, failing_with(reason))
    assert place.run(name) == code
    evidence = clean(place, name)
    assert evidence["ended"] == ("interrupted" if code == 130 else "failed: the first reason") and len(closed) == 1
    assert "closing the monitor failed (LookupError)" in evidence["error"]


@pytest.mark.parametrize("name", ["normal", "recorded"])
def test_a_monitor_at_work_is_closed_if_the_run_fails_later(request, monkeypatch, name):
    """It already watches the program; then Ctrl+C cannot be sent."""
    place, closed, real = ready_for(name, request), watched(monkeypatch), driver.press
    calls: list[driver.Program] = []
    monkeypatch.setattr(driver, "press", lambda program: calls.append(program) or (len(calls) > 1 and real(program)))
    assert place.run(name) == 1
    evidence = clean(place, name)
    assert evidence["ended"] == "failed: Ctrl+C was sent" and len(closed) == 1 and len(closed[0].numbers) >= 2
    assert evidence["network"][0]["readings"] >= 3  # what it saw is kept


@pytest.mark.parametrize("step", ["line", "end"])
def test_run_c_closes_its_monitor_if_it_fails_after_the_forced_end(filled, monkeypatch, step):
    closed, real = watched(monkeypatch), driver.end_by_force

    def end_by_force(*arguments: object) -> None:
        real(*arguments)
        monkeypatch.setattr(driver.Program, step, failing_with(driver.CheckFailed("the first reason")))
    monkeypatch.setattr(driver, "end_by_force", end_by_force)
    assert filled.run("c") == 1
    assert clean(filled, "c")["ended"] == "failed: the first reason" and len(closed) == 1


# -- the port ------------------------------------------------------------------------------------------------


def foreign_listener(port: int) -> tuple[subprocess.Popen, int]:
    """A process that the tool did not start; the number is that of the program itself, not of its starter."""
    process = subprocess.Popen([sys.executable, "-B", "-c", "import os, socket, time\n"
        f"s = socket.create_server(('127.0.0.1', {port}))\nprint(os.getpid(), flush=True)\ntime.sleep(600)"],
        stdout=subprocess.PIPE)
    return process, int(process.stdout.readline())


def served_and_ended(meanwhile: Callable[[], object]) -> Callable[[driver.Run], None]:
    """A good run of the real command; then ``meanwhile`` happens before the cleanup."""
    def run_it(run: driver.Run) -> None:
        driver._kernel32.SetConsoleCtrlHandler(None, False)
        program = run.start("webui")
        run.check("ready", program.ready())
        run.check("asked", driver.press(program))
        run.check("ended", program.end() == 0)
        meanwhile()
    return run_it


def test_a_foreign_listener_on_another_loopback_port_is_no_failure(empty, monkeypatch):
    empty.aside.rename(empty.runtime)
    foreign, number = foreign_listener(free_port())
    try:
        monkeypatch.setitem(driver.RUNS, "normal", served_and_ended(lambda: None))
        assert number in [process for _, _, process in driver._listeners()]  # it is really there
        assert empty.run("normal") == 0, empty.failed("normal")
        assert foreign.poll() is None
        assert f"port {empty.port} is closed" in clean(empty, "normal")["checks"][-1]["check"]
    finally:
        foreign.terminate()
        foreign.communicate()


def test_a_foreign_holder_of_the_exact_port_is_reported_and_left_alone(empty, monkeypatch, capsys):
    empty.aside.rename(empty.runtime)
    foreign = []
    monkeypatch.setitem(driver.RUNS, "normal", served_and_ended(lambda: foreign.append(foreign_listener(empty.port))))
    try:
        assert empty.run("normal") == 1 and f"port {empty.port} is still open" in capsys.readouterr().err
        process, number = foreign[0]
        time.sleep(0.5)
        assert process.poll() is None and number in [found for _, _, found in driver._listeners()]
        last = json.loads((empty.evidence / "run-normal.json").read_text(encoding="utf-8"))["checks"][-1]
        assert not last["passed"]
        assert last["detail"]["port held by"] == [{"address": "127.0.0.1", "port": empty.port, "process": number}]
        assert [entry["left"] for entry in last["detail"]["programs"]] == [0]  # the run's own program has ended
    finally:
        for process, _ in foreign:
            process.terminate()
            process.communicate()


def test_only_the_exact_port_counts_but_on_every_address(empty, monkeypatch):
    """Something that listens on all addresses holds the port too; Windows' list is invented here."""
    rows = [(f"{address}:{port}", "", 2, number) for number, (address, port) in enumerate([
        ("127.0.0.1", empty.port), ("0.0.0.0", empty.port), ("::", empty.port), ("127.0.0.1", empty.port + 1),
        ("127.0.0.1", int(f"{empty.port}"[:-1])), ("0.0.0.0", 445)])]
    monkeypatch.setattr(driver, "_rows", lambda kind, table, family, size: rows if family == 2 else [])
    run = driver.Run("normal", empty.evidence)
    run.programs = [type("Ended", (), {"name": "webui", "clean_up": lambda self: {"left": 0}})()]
    assert run.clean_up() == f"port {empty.port} is still open"
    held = run.checks[-1]["detail"]["port held by"]
    assert [(entry["address"], entry["process"]) for entry in held] == [("127.0.0.1", 0), ("0.0.0.0", 1), ("::", 2)]


# -- the evidence --------------------------------------------------------------------------------------------


@pytest.mark.parametrize("error", [PermissionError("invented"), TypeError("invented")])
def test_the_reason_is_told_even_if_the_evidence_cannot_be_written(request, monkeypatch, capsys, error):
    place = ready_for("b", request)
    at_work(monkeypatch, "b", failing(driver.CheckFailed("the first reason")))
    monkeypatch.setattr(driver.Run, "write", lambda self: failing(error)())
    assert place.run("b") == 1 and alive(place) == []
    told = capsys.readouterr().err
    assert "the first reason" in told and "evidence could not be written" in told


def test_a_run_without_evidence_has_not_passed(request, monkeypatch, capsys):
    place = ready_for("b", request)
    monkeypatch.setattr(driver.Run, "write", lambda self: failing(PermissionError("invented"))())
    assert place.run("b") == 1 and "PASSED" not in capsys.readouterr().out


def test_a_closed_window_does_not_break_the_cleanup(request, monkeypatch):
    place = ready_for("b", request)

    class Closed:
        def write(self, _text: str) -> int:
            raise OSError("invented")

        def flush(self) -> None:
            raise OSError("invented")

    at_work(monkeypatch, "b", failing(driver.CheckFailed("the first reason")))
    with monkeypatch.context() as patch:
        patch.setattr(sys, "stdout", Closed())
        patch.setattr(sys, "stderr", Closed())
        assert place.run("b") == 1
    assert "the first reason" in str(clean(place, "b")["ended"])


def test_a_program_that_cannot_be_ended_fails_an_otherwise_good_run(request, monkeypatch, capsys):
    place = ready_for("b", request)
    place.fault = DEAF
    monkeypatch.setattr(driver, "POLITE_SECONDS", 1.0)
    monkeypatch.setattr(driver.OwnedProcess, "end", lambda self: False)
    monkeypatch.setitem(driver.RUNS, "b", lambda run: run.start("session", "one"))
    assert place.run("b") == 1 and "something is left running" in capsys.readouterr().err
    evidence = json.loads((place.evidence / "run-b.json").read_text(encoding="utf-8"))
    assert not evidence["checks"][-1]["passed"] and evidence["cleanup"][0]["left"] >= 2
    assert until_gone(place)  # closing its group still ended it


def until_gone(place: Place, seconds: float = 10) -> bool:
    end = time.monotonic() + seconds
    while (left := alive(place)) and time.monotonic() < end:
        time.sleep(0.2)
    return not left


def test_run_c_ends_both_programs_if_the_second_start_hangs(filled, monkeypatch):
    filled.fault = "import time\nif sys.argv[3] == 'webui':\n    time.sleep(600)\n"
    monkeypatch.setattr(driver, "CHECK_SECONDS", 5.0)
    monkeypatch.setattr(driver, "POLITE_SECONDS", 2.0)
    assert filled.run("c") == 1
    assert len(clean(filled, "c")["cleanup"]) == 2


def test_foreign_processes_survive_every_case(request, monkeypatch):
    """They look like the tool's own, name its folder and one even holds the port, but the tool did not start them."""
    place = ready_for("normal", request)
    look = [sys.executable, "-B", "-c", "import time, sys\nprint(1, flush=True)\ntime.sleep(600)", str(place.runtime),
            "tools.m1_acceptance", "webui"]
    holds = [sys.executable, "-B", "-c", f"import socket, time\ns = socket.create_server(('127.0.0.1', {place.port}))\n"
             "print(1, flush=True)\ntime.sleep(600)", "m1_acceptance"]
    foreign = [subprocess.Popen(look, stdout=subprocess.PIPE)]
    try:
        foreign[0].stdout.readline()
        assert place.run("normal") == 0, place.failed("normal")
        for error in (driver.CheckFailed("x"), ZeroDivisionError(), KeyboardInterrupt()):
            with monkeypatch.context() as patch:
                at_work(patch, "normal", failing(error))
                assert place.run("normal") in (1, 130)
        foreign.append(subprocess.Popen(holds, stdout=subprocess.PIPE))
        foreign[1].stdout.readline()
        assert place.run("normal") == 1
        last = json.loads((place.evidence / "run-normal.json").read_text(encoding="utf-8"))["checks"][-1]
        assert not last["passed"] and len(last["detail"]["port held by"]) == 1  # told, but left alone
        time.sleep(0.5)
        assert [process.poll() for process in foreign] == [None, None]
        assert len(alive(place)) == 2  # the first one: starter and program
    finally:
        for process in foreign:
            process.terminate()
            process.wait(10)


# -- the tool itself is interrupted or ended -----------------------------------------------------------------

TOOL = '''
import sys
from pathlib import Path
import pytest
from tests.tools import test_m1_acceptance as tests
from tools import m1_acceptance as driver
patch = pytest.MonkeyPatch()
place = tests.Place(Path(sys.argv[1]), patch)
place.aside.rename(place.runtime)
place.fault, driver.POLITE_SECONDS = FAULT, 4.0
real = driver.Run.start
def start(self, *arguments):
    program = real(self, *arguments)
    print("STARTED", flush=True)
    return program
driver.Run.start = start
real_ask = driver.Program.ask_to_stop
def ask_to_stop(self):
    print("CLEANUP", flush=True)
    return real_ask(self)
driver.Program.ask_to_stop = ask_to_stop
sys.exit(place.run("normal"))
'''


class Tool:
    """The tool in a process and a hidden console of its own."""

    def __init__(self, place: Place, fault: str) -> None:
        self.place = place
        root = place.evidence.parent
        self.process = subprocess.Popen([sys.executable, "-B", "-c", TOOL.replace("FAULT", repr(fault)), str(root)],
                                        cwd=REPO_ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                        creationflags=subprocess.CREATE_NO_WINDOW)

    def until(self, word: str) -> None:
        assert any(word in line for line in iter(self.process.stdout.readline, "")), self.process.stderr.read()

    def ctrl_c(self) -> None:
        real = [sys.executable, "-B", "-m", "tools.m1_acceptance", "press", str(self.process.pid)]
        assert subprocess.run(real, cwd=REPO_ROOT, timeout=30,
            creationflags=subprocess.CREATE_NO_WINDOW).returncode == 0

    def left(self) -> list[str]:
        return [line for line in alive(self.place) if " m1_acceptance webui" in line]


@pytest.fixture
def ctrl_c_works() -> None:
    driver._kernel32.SetConsoleCtrlHandler(None, False)  # a parent may have switched Ctrl+C off for its children


@pytest.mark.parametrize("times", [1, 4])
def test_real_ctrl_c_ends_the_run_and_never_the_cleanup(empty, ctrl_c_works, times):
    """The program neither answers nor listens, so the cleanup takes its full time; more Ctrl+C come meanwhile."""
    tool = Tool(empty, SILENT + DEAF)
    tool.until("STARTED")
    time.sleep(1)
    assert len(tool.left()) == 2
    begin = time.monotonic()
    tool.ctrl_c()
    tool.until("CLEANUP")
    for _ in range(times - 1):
        tool.ctrl_c()
    errors = tool.process.communicate(timeout=40)[1]
    assert tool.process.returncode == 130 and "INTERRUPTED" in errors and "Traceback" not in errors, errors
    assert time.monotonic() - begin < 15 and tool.left() == []
    evidence = json.loads((empty.evidence / "run-normal.json").read_text(encoding="utf-8"))
    assert evidence["ended"] == "interrupted" and evidence["cleanup"][0]["ended"] == "by force"
    assert evidence["cleanup"][0]["left"] == 0 and evidence["checks"][-1]["passed"]


def test_if_the_tool_itself_is_ended_by_force_windows_ends_its_programs(empty):
    tool = Tool(empty, SILENT)
    tool.until("STARTED")
    time.sleep(1)
    assert len(tool.left()) == 2
    tool.process.terminate()
    tool.process.communicate(timeout=20)
    end = time.monotonic() + 10
    while tool.left() and time.monotonic() < end:
        time.sleep(0.1)
    assert tool.left() == []


# -- the group of a program ----------------------------------------------------------------------------------


def test_a_program_is_in_its_group_before_it_can_start_another_one():
    """Its first act is to start a process; that one must always be in the group."""
    child = ("import subprocess, sys; print(subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']).pid, "
             "flush=True)")
    for _ in range(8):
        group = driver.OwnedProcess([sys.executable, "-B", "-c", child + "; import time; time.sleep(60)"],
                                    stdout=subprocess.PIPE, text=True)
        try:
            number = int(group.process.stdout.readline())
            assert {number, group.process.pid} <= set(group.numbers()) and len(group.numbers()) >= 3
        finally:
            group.end()
            assert group.numbers() == [] and group.process.poll() is not None
            group.close()


def test_a_program_stays_frozen_until_it_is_in_its_group(monkeypatch, tmp_path):
    real, seen = driver._resume, []

    def later(number: int) -> None:
        time.sleep(1.5)  # long enough for its first act, if it were already running
        seen.append((tmp_path / "ran").exists())
        real(number)

    monkeypatch.setattr(driver, "_resume", later)
    group = driver.OwnedProcess([sys.executable, "-c", f"open({str(tmp_path / 'ran')!r}, 'w')"])
    assert group.gone(10) and seen == [False] and (tmp_path / "ran").exists()
    group.close()


@pytest.fixture
def started(monkeypatch) -> list[subprocess.Popen]:
    """Every process that is made during the test."""
    made: list[subprocess.Popen] = []
    real = subprocess.Popen
    monkeypatch.setattr(driver.subprocess, "Popen", lambda *a, **k: made.append(real(*a, **k)) or made[-1])
    return made


def refused(started: list[subprocess.Popen], tmp_path: Path) -> bool:
    """Whether a program is refused, has ended and has never run."""
    with pytest.raises(OSError):
        driver.OwnedProcess([sys.executable, "-c", f"open({str(tmp_path / 'ran')!r}, 'w')"])
    return all(process.wait(10) is not None for process in started) and not (tmp_path / "ran").exists()


@pytest.mark.parametrize("step", ["AssignProcessToJobObject", "SetInformationJobObject"])
@pytest.mark.parametrize("told", [0, 1])
def test_without_the_safety_net_no_program_runs(monkeypatch, tmp_path, started, step, told):
    """Windows reports an error (0), or reports success (1) although nothing was done."""
    real = getattr(driver._kernel32, step)
    monkeypatch.setattr(driver._kernel32, step, lambda *a: told if told else real(*a) and 0)
    assert refused(started, tmp_path)


@pytest.mark.parametrize("broken", ["terminate", "wait"])
def test_a_refused_program_keeps_its_reason_if_ending_it_fails_too(monkeypatch, tmp_path, started, broken):
    monkeypatch.setattr(driver, "_resume", failing_with(OSError("the first reason")))
    real, met = getattr(POPEN, broken), []

    def fails(self, *arguments):
        met.append(real(self, *arguments))
        raise LookupError("invented")
    with monkeypatch.context() as patch:
        patch.setattr(POPEN, broken, fails)
        broken_once(patch, driver.OwnedProcess, "close")
        with pytest.raises(OSError, match="the first reason") as caught:
            driver.OwnedProcess([sys.executable, "-c", f"open({str(tmp_path / 'ran')!r}, 'w')"])
    assert met and str(caught.value.__notes__).count("LookupError") == 2
    assert started[0].wait(10) is not None and not (tmp_path / "ran").exists()


def failing_with(error: BaseException) -> Callable[..., object]:
    return lambda *_: failing(error)()


def test_a_group_that_windows_does_not_close_is_an_error(monkeypatch):
    group = driver.OwnedProcess([sys.executable, "-c", "pass"])
    assert group.gone(10)
    with monkeypatch.context() as patch:
        patch.setattr(driver._kernel32, "CloseHandle", lambda handle: 0)
        with pytest.raises(OSError):
            group.close()


@pytest.mark.parametrize("broken", ["end", "close"])
def test_a_helper_keeps_its_reason_and_tells_an_error_of_its_end(monkeypatch, broken):
    monkeypatch.setattr(driver, "CHECK_SECONDS", 0.5)
    met = broken_once(monkeypatch, driver.OwnedProcess, broken)
    with pytest.raises(subprocess.TimeoutExpired) as caught:
        driver._helper([sys.executable, "-c", "import time; time.sleep(60)"])
    assert "LookupError" in str(caught.value.__notes__) and (broken == "close" or met[0].process.wait(10) is not None)
    monkeypatch.setattr(driver, "CHECK_SECONDS", 20.0)
    broken_once(monkeypatch, driver.OwnedProcess, broken)
    with pytest.raises(OSError, match="LookupError"):
        driver._helper([sys.executable, "-c", "pass"])


def test_a_program_that_cannot_be_watched_is_ended_at_once(empty, monkeypatch, started):
    empty.aside.rename(empty.runtime)
    with monkeypatch.context() as patch, pytest.raises(RuntimeError, match="the first reason"):
        patch.setattr(threading.Thread, "start", failing_with(RuntimeError("the first reason")))
        driver.Program(empty.evidence, "session", "one")
    assert started[0].wait(10) is not None and until_gone(empty)


@pytest.mark.parametrize("before", [0, 2, 0xFFFFFFFF])
def test_a_program_that_is_not_released_properly_is_ended(monkeypatch, tmp_path, started, before):
    """0: it was not frozen, 2: it still is, the last one: Windows reports an error."""
    monkeypatch.setattr(driver._kernel32, "ResumeThread", lambda _thread: before)
    assert refused(started, tmp_path) and started


@pytest.mark.parametrize("step", ["OpenThread", "GetProcessIdOfThread"])
def test_no_thread_is_released_that_is_not_certainly_the_programs_own(monkeypatch, tmp_path, started, step):
    released = []
    monkeypatch.setattr(driver._kernel32, step, lambda *_: 0)
    monkeypatch.setattr(driver._kernel32, "ResumeThread", lambda thread: released.append(thread) or 1)
    assert refused(started, tmp_path) and not released


def test_a_process_with_several_threads_is_not_a_frozen_new_one(monkeypatch):
    released, done = [], threading.Event()
    monkeypatch.setattr(driver._kernel32, "ResumeThread", lambda thread: released.append(thread) or 1)
    other = threading.Thread(target=done.wait)
    other.start()
    try:
        with pytest.raises(OSError, match="thread"):
            driver._resume(os.getpid())
    finally:
        done.set()
        other.join()
    assert not released


def test_every_program_is_made_frozen_then_grouped_then_released_with_documented_calls(monkeypatch):
    """The order of what is really asked of Windows, and the state of the group at the moment of the release."""
    calls: list[str] = []
    group = driver.OwnedProcess.__new__(driver.OwnedProcess)
    real_popen = subprocess.Popen

    def popen(*arguments, **options):
        calls.append("CREATE_SUSPENDED" if options["creationflags"] & 0x4 else "running")
        return real_popen(*arguments, **options)

    def noted(name: str):
        real = getattr(driver._kernel32, name)

        def call(*arguments):
            if name == "ResumeThread":
                limits = driver._Limits()
                assert driver._kernel32.QueryInformationJobObject(group._group, 9, ctypes.byref(limits),
                                                                  ctypes.sizeof(limits), None)
                assert limits.basic.flags == 0x2000 and group.numbers() == [group.process.pid]
            result = real(*arguments)
            calls.append(f"{name} {result}" if name == "ResumeThread" else name)
            return result
        monkeypatch.setattr(driver._kernel32, name, call)

    monkeypatch.setattr(driver.subprocess, "Popen", popen)
    for name in ("CreateJobObjectW", "SetInformationJobObject", "AssignProcessToJobObject", "ResumeThread"):
        noted(name)
    group.__init__([sys.executable, "-c", "pass"])
    try:
        assert calls == ["CreateJobObjectW", "SetInformationJobObject", "CREATE_SUSPENDED",
                         "AssignProcessToJobObject", "ResumeThread 1"]
        assert group.gone(10) and group.process.returncode == 0
    finally:
        group.close()
    assert "ntdll" not in Path(driver.__file__).read_text(encoding="utf-8").lower()  # its calls are not documented


# -- watching the network --------------------------------------------------------------------------------


def test_the_recorder_keeps_every_kind_of_event_with_its_target(monkeypatch):
    listened: list[object] = []
    hooks: list[Callable[..., None]] = []
    monkeypatch.setattr(socket.socket, "listen", lambda sock, *backlog: listened.append(backlog), raising=False)
    monkeypatch.setattr(sys, "addaudithook", hooks.append)
    recorder = driver.NetworkRecorder()
    recorder.install()
    for event, arguments in (("socket.__new__", (None, 2, 1, 0)), ("socket.connect", (None, ("127.0.0.1", 80))),
                             ("socket.connect", (None, ("192.0.2.1", 80))), ("socket.bind", (None, ("0.0.0.0", 0))),
                             ("socket.getaddrinfo", ("example.invalid", 80, 0, 0, 0)), ("open", ("x", "r", 0)),
                             ("socket.sendto", (None, ("::1", 9, 0, 0)))):
        hooks[0](event, arguments)
    socket.socket.listen(None, 5)  # type: ignore[arg-type]
    assert [(e["event"].split(".")[1], e["target"], e["scope"]) for e in recorder.events] == [
        ("__new__", "", ""), ("connect", "127.0.0.1", "local"), ("connect", "192.0.2.1", "external"),
        ("bind", "0.0.0.0", "every address"), ("getaddrinfo", "example.invalid", "external"),
        ("sendto", "::1", "local"), ("listen", "", "listening")]
    assert listened == [(5,)]  # and the real call was made


def test_the_windows_list_agrees_with_windows_own_tool():
    command = "Get-NetTCPConnection -State Listen | ForEach-Object { \"$($_.OwningProcess) $($_.LocalPort)\" }"
    text = subprocess.run(["powershell", "-NoProfile", "-Command", command],
                          capture_output=True, text=True, timeout=60).stdout
    theirs = {tuple(line.split()) for line in text.splitlines() if line.strip()}
    ours = {(entry["process"], entry["local"].rsplit(":", 1)[1]) for entry in
            driver.windows_endpoints({int(number) for number, _ in theirs}) if entry["kind"] == "listening"}
    assert theirs and len(theirs & ours) >= 0.9 * len(theirs)  # ports may open or close between the two readings
    assert driver.windows_endpoints({os.getpid()}) == []
