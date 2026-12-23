"""The M1 step 6 acceptance driver: it works, it notices faults, and it ends no process that is not its own.

Everything runs with a temporary runtime folder and invented data. The path and the search for the original
KYRON are redirected here, from outside, as in the startup tests: the driver itself has no such option.
"""

from __future__ import annotations

import ast
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from shared.configuration import experimental_paths
from tools import m1_acceptance as driver

REPO_ROOT = Path(__file__).resolve().parents[2]
REDIRECT = r'''
import runpy, sys
from pathlib import Path
from shared.configuration import experimental_paths
from webui import original_process, server, startup
server.PORT = PORT_HERE
experimental_paths.RUNTIME_ROOT = Path(sys.argv[1])
startup.APP_FOLDER = Path.cwd()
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
