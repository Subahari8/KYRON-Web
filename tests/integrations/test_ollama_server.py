"""AI-011 owned-server tests with a real job object and a harmless helper (T-06, T-07, T-27).

Only ``_launch`` is replaced: it starts ``tests/integrations/ollama_helper.py`` (a Python
process with one child) instead of the configured executable, which is an empty file
named ``ollama.exe`` in a temporary folder. The job object, assignment check and
termination are the real code. Never the real Ollama, never port 11434.
"""

from __future__ import annotations

import ctypes
import socket
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

import pytest

from integrations.ollama import server
from integrations.ollama.server import OllamaServer, OllamaStartError
from tests.eren.ai.fake_ollama_server import FakeOllama, wait_for

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows job objects")

HELPER = Path(__file__).with_name("ollama_helper.py")
REPO_ROOT = Path(__file__).resolve().parents[2]
_SYNCHRONIZE = 0x00100000


def exited(pid: int, within: float) -> bool:
    """Whether process ``pid`` has ended (or ends within ``within`` seconds)."""
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = wintypes.HANDLE
    handle = k32.OpenProcess(_SYNCHRONIZE, False, pid)
    if not handle:
        return True  # no such process any more
    try:
        return k32.WaitForSingleObject(wintypes.HANDLE(handle), int(within * 1000)) == 0
    finally:
        k32.CloseHandle(wintypes.HANDLE(handle))


def free_port() -> int:
    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()
    return port


@pytest.fixture
def exe(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.delenv("OLLAMA_HOST", raising=False)
    path = tmp_path / "bin" / "ollama.exe"
    path.parent.mkdir()
    path.write_bytes(b"")  # exists, so installed(); never run
    return path


@pytest.fixture
def helper(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    """Make ``_launch`` start the helper; return (pid_file, launched list, set_port)."""
    guarded = server._launch  # the suite guard (refuses any ollama.exe)
    launched: list[subprocess.Popen] = []
    pid_file = tmp_path / "pids.txt"
    options: dict[str, int | None] = {"port": None}

    def launch(args: list[str], cwd: str) -> subprocess.Popen:
        assert args[1:] == ["serve"] and Path(args[0]).name == "ollama.exe"  # what KYRON asks for (FR-RM-04)
        extra = [str(options["port"])] if options["port"] is not None else []
        process = guarded([sys.executable, str(HELPER), str(pid_file), *extra], cwd)
        launched.append(process)
        return process

    monkeypatch.setattr(server, "_launch", launch)

    def set_port(port: int | None) -> None:
        options["port"] = port

    yield pid_file, launched, set_port
    for process in launched:
        if process.poll() is None:
            process.kill()


def pids(pid_file: Path) -> tuple[int, int]:
    assert wait_for(lambda: pid_file.exists() and len(pid_file.read_text().split()) == 2, 20)
    own, child = pid_file.read_text().split()
    return int(own), int(child)


# -- T-06 job ----------------------------------------------------------------------------------------------------

def test_t06_helper_and_child_are_in_the_job_and_terminate_ends_both_within_2_s(exe, helper) -> None:
    pid_file, launched, _ = helper
    owned = OllamaServer(exe)
    owned.start()
    own, child = pids(pid_file)
    started = launched[0].pid  # the process KYRON created (in a venv, a launcher whose child is the helper)
    assert owned.alive()
    assert {started, own, child} <= set(owned.job_process_ids())
    began = time.monotonic()
    assert owned.terminate(2.0) is True
    assert time.monotonic() - began <= 2.0
    assert exited(started, 0.1) and exited(own, 0.1) and exited(child, 0.1) and not owned.alive()
    assert owned.job_process_ids() == []


def test_t06_assignment_failure_ends_the_started_process_through_its_handle(exe, helper, monkeypatch) -> None:
    _, launched, _ = helper
    real = server._kernel32

    class NoAssign:
        def __init__(self) -> None:
            self._k32 = real()

        def __getattr__(self, name: str):  # type: ignore[no-untyped-def]
            if name == "AssignProcessToJobObject":
                return lambda *args: 0
            return getattr(self._k32, name)

    monkeypatch.setattr(server, "_kernel32", NoAssign)
    with pytest.raises(OllamaStartError, match="JobAssignFailed"):
        OllamaServer(exe).start()
    assert launched and launched[0].poll() is not None


def test_t06_start_is_refused_without_the_executable_or_with_a_non_local_host(tmp_path, helper, monkeypatch) -> None:
    _, launched, _ = helper
    with pytest.raises(OllamaStartError, match="NotInstalled"):
        OllamaServer(tmp_path / "missing" / "ollama.exe").start()
    path = tmp_path / "ollama.exe"
    path.write_bytes(b"")
    monkeypatch.setenv("OLLAMA_HOST", "0.0.0.0")
    with pytest.raises(OllamaStartError, match="HostNotLocal"):
        OllamaServer(path).start()
    assert launched == []


def test_t06_terminate_without_a_start_does_nothing(exe) -> None:
    assert OllamaServer(exe).terminate() is True


# -- T-07 crash ----------------------------------------------------------------------------------------------------

OWNER = """
import sys, time
from pathlib import Path
sys.path.insert(0, {root!r})
from integrations.ollama import server
from integrations.ollama.server import OllamaServer
real = server._launch
server._launch = lambda args, cwd: real([sys.executable, {helper!r}, {pids!r}], cwd)
owned = OllamaServer(Path({exe!r}))
owned.start()
print("started", flush=True)
time.sleep(600)
"""


def test_t07_an_owner_that_is_killed_takes_its_owned_tree_with_it(exe, tmp_path) -> None:
    pid_file = tmp_path / "owner_pids.txt"
    script = OWNER.format(root=str(REPO_ROOT), helper=str(HELPER), pids=str(pid_file), exe=str(exe))
    owner = subprocess.Popen([sys.executable, "-c", script], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True, cwd=str(tmp_path))
    try:
        own, child = pids(pid_file)
        assert not exited(own, 0) and not exited(child, 0)
        owner.kill()  # KYRON ends abnormally (our own handle on the owner we started)
        owner.wait(5)
        assert exited(own, 2.0) and exited(child, 2.0)  # FR-RM-17: Windows ends the job's tree
    finally:
        if owner.poll() is None:
            owner.kill()


# -- T-27 hide with an owned (helper) server --------------------------------------------------------------------------

def _runtime(exe: Path, port: int, **limits: float):  # type: ignore[no-untyped-def]
    from eren.ai.config import AIConfig
    from eren.ai.runtime import AIRuntime
    return AIRuntime(config_loader=lambda: AIConfig(base_url=f"http://127.0.0.1:{port}"),
                     server_factory=lambda: OllamaServer(exe), **limits)


@pytest.mark.parametrize("phase", ["starting", "loading"])
def test_t27_hide_during_preparation_ends_the_owned_helper_and_its_child_within_2_s(exe, helper, phase) -> None:
    from eren.ai.runtime import RuntimeState
    pid_file, _, set_port = helper
    port = free_port()
    set_port(port if phase == "loading" else None)  # "starting": the helper never answers
    rt = _runtime(exe, port, wait_step=0.05)
    try:
        rt.start()
        own, child = pids(pid_file)
        target = RuntimeState.LOADING if phase == "loading" else RuntimeState.STARTING
        assert wait_for(lambda: rt.status().state is target, 20)
        began = time.monotonic()
        rt.set_visible(False)
        assert exited(own, 2.0) and exited(child, 2.0)
        assert time.monotonic() - began <= 2.2
        assert wait_for(lambda: rt.status().state is RuntimeState.DEFERRED and rt._server is None)  # noqa: SLF001
    finally:
        rt.stop()


def test_t27_hide_never_ends_an_external_server(exe, helper) -> None:
    from eren.ai.runtime import RuntimeState
    _, launched, _ = helper
    external = FakeOllama()
    external.hang_all = True  # held in identification
    rt = _runtime(exe, external.port, request_limit=1.0)
    try:
        rt.start()
        assert wait_for(lambda: rt.status().state is RuntimeState.CHECKING)
        rt.set_visible(False)
        assert wait_for(lambda: rt.status().state is RuntimeState.DEFERRED)
        external.hang_all = False
        time.sleep(0.2)
        with socket.create_connection(("127.0.0.1", external.port), timeout=1):
            pass  # still listening: nothing ended it
        assert launched == []
    finally:
        rt.stop()
        external.stop()
