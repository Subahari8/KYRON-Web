"""Start the Python of a project with one of its files, or its tests, and ask Git (Web V2).

* Only fixed recipes: a file of the project, or KYRON's own test runner. No free command, no shell, no words of an AI model.
* Every program runs in a Windows job: Stop ends it with everything that it has started, and it never outlives KYRON.
* It does not get KYRON's own variables, nor any that looks like a key.
* **A program that EREN has written runs only in the lock** (``integrations.code.lock``), also when it is tried for the first time.
* Git only reads here, without the project's own hooks and helpers.
* Automated tests lock the start.
"""

from __future__ import annotations

import ctypes
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from ctypes import wintypes
from pathlib import Path

from integrations.code.lock import Lock, LockedProcess, LockError
from integrations.ollama import server as jobs  # the same Windows job as for KYRON's own Ollama

_LOGGER = logging.getLogger(__name__)

TEST_LOCK = "KYRON_TEST_NO_PROGRAMS"
MOST_OUTPUT = 200_000  # characters that are kept, the newest
GIT_SECONDS = 8.0
_TESTS = Path(__file__).with_name("tests_runner.py")
_TRY = Path(__file__).with_name("try_out.py")
TRY_NAME = "_kyron_try.py"  # in the throw-away folder
_GIT = (r"C:\Program Files\Git\cmd\git.exe",)
_NOT_PASSED = re.compile(r"^(KYRON|PYTHON|PYTEST|VIRTUAL_ENV|ANTHROPIC|CLAUDE|GIT_|OLLAMA)|KEY|TOKEN|SECRET|PASSW|CREDENTIAL", re.IGNORECASE)
_ASLEEP = 0x00000004
_HIDDEN = 0x08000000  # no console window; a window of the program itself is shown


class RunError(Exception):
    """It could not be started; the message is a fixed word."""


def _launch(arguments: list[str], folder: str, environment: dict[str, str], asleep: bool) -> subprocess.Popen[bytes]:
    if os.environ.get(TEST_LOCK):
        raise RunError("locked")
    return really_launch(arguments, folder, environment, asleep)


def really_launch(arguments: list[str], folder: str, environment: dict[str, str], asleep: bool) -> subprocess.Popen[bytes]:
    """Start a program. ``asleep``: it does nothing before it is in its job, so that nothing it starts can escape."""
    return subprocess.Popen(  # noqa: S603 - a fixed recipe with full paths, never a shell
        arguments, cwd=folder, env=environment, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        creationflags=_HIDDEN | (_ASLEEP if asleep else 0), close_fds=True)


Launch = Callable[[list[str], str, dict[str, str], bool], "subprocess.Popen[bytes]"]


class Program:
    """One started program. ``stop`` may be called by any thread."""

    def __init__(self, process: subprocess.Popen[bytes] | LockedProcess, job: int, changed: Callable[[], None]) -> None:
        self._process, self._job, self._changed = process, job, changed
        self._guard, self._parts, self._length = threading.Lock(), [], 0
        self._began, self._ended = time.monotonic(), 0.0
        self.cut, self.stopped = False, False
        self._over = threading.Event()
        threading.Thread(target=self._read, name="code-output", daemon=True).start()

    @property
    def seconds(self) -> float:
        """How long it runs, or has run."""
        return (self._ended or time.monotonic()) - self._began

    @property
    def code(self) -> int | None:
        """What it has ended with, or ``None``."""
        return self._process.returncode if self._over.is_set() else None

    def output(self) -> str:
        """Return the newest part of what it has written."""
        with self._guard:
            return b"".join(self._parts).decode("utf-8", "replace").replace("\r\n", "\n")[-MOST_OUTPUT:]

    def wait(self, seconds: float) -> bool:
        """Wait for its end; return whether it has ended."""
        return self._over.wait(seconds)

    def stop(self) -> None:
        """End it and everything that it has started."""
        with self._guard:
            if self._over.is_set() or self._job is None:
                return
            self.stopped = True
            jobs._kernel32().TerminateJobObject(self._job, 1)

    def _read(self) -> None:
        stream = self._process.stdout
        assert stream is not None
        while data := os.read(stream.fileno(), 65536):
            with self._guard:
                self._parts.append(data)
                self._length += len(data)
                while self._length > 2 * MOST_OUTPUT and len(self._parts) > 1:
                    self._length -= len(self._parts.pop(0))
                    self.cut = True
            self._changed()
        self._process.wait()
        stream.close()
        with self._guard:
            self._ended = time.monotonic()
            jobs._kernel32().TerminateJobObject(self._job, 1)  # what it has left behind
            jobs._kernel32().CloseHandle(self._job)
            self._job = None
            self._over.set()
        self._changed()


class Runner:
    """Starts programs and asks Git. A test hands over ``launch``."""

    def __init__(self, launch: Launch = _launch, lock: Lock | None = None) -> None:
        self._launch, self._lock = launch, lock if lock is not None else Lock()

    def locked(self, folder: Path, file: Path, changed: Callable[[], None], *more: str) -> Program:
        """Start a program of EREN in the lock, where it reaches nothing but ``folder``. Raises ``RunError``."""
        try:
            process, job = self._lock.start(folder, [str(file), *more])
        except LockError as error:
            raise RunError(f"lock: {error}") from None
        return Program(process, job, changed)

    def tried(self, folder: Path, changed: Callable[[], None], start: str = "main.py") -> Program:
        """Try the program in the throw-away ``folder``, in the lock too; ``start`` is its file. Raises ``RunError``."""
        try:
            shutil.copyfile(_TRY, folder / TRY_NAME)
        except OSError as error:
            raise RunError(type(error).__name__) from None
        return self.locked(folder, folder / TRY_NAME, changed, start)

    def python(self, folder: Path) -> Path | None:
        """Return the project's own Python, otherwise the one of this computer; never KYRON's own environment."""
        for one in (folder / ".venv" / "Scripts" / "python.exe", folder / "venv" / "Scripts" / "python.exe", Path(sys.base_prefix) / "python.exe"):
            if one.is_file():
                return one
        return None

    def run(self, folder: Path, file: Path, changed: Callable[[], None]) -> Program:
        """Start a Python file of the project. Raises ``RunError``."""
        return self._start(folder, [str(file)], changed)

    def test(self, folder: Path, changed: Callable[[], None]) -> tuple[Program, Callable[[], dict[str, object] | None]]:
        """Start the project's tests; also return what reads their result after the end. Raises ``RunError``."""
        number, name = tempfile.mkstemp(prefix="kyron-tests-", suffix=".json")
        os.close(number)
        result = Path(name)
        try:
            program = self._start(folder, [str(_TESTS), str(result), str(folder)], changed)
        except RunError:
            result.unlink(missing_ok=True)
            raise
        return program, lambda: _result(result)

    def git(self, folder: Path, *arguments: str) -> str | None:
        """Return what Git says about the project, or ``None``. Only for commands that read."""
        program = next((one for one in _GIT if Path(one).is_file()), None)
        if program is None or not (folder / ".git").exists():
            return None
        quiet = ["--no-optional-locks", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=NUL", "-c", "core.quotePath=false", "-C", str(folder)]
        try:
            process = self._launch([program, *quiet, *arguments], str(folder), {**_environment(), "GIT_TERMINAL_PROMPT": "0"}, False)
        except (OSError, RunError):
            return None
        try:
            told, _ = process.communicate(timeout=GIT_SECONDS)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()
            return None
        return told.decode("utf-8", "replace") if process.returncode == 0 else None

    def _start(self, folder: Path, arguments: list[str], changed: Callable[[], None]) -> Program:
        python = self.python(folder)
        if python is None:
            raise RunError("no python")
        environment = {**_environment(), "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1"}
        try:
            process = self._launch([str(python), "-B", *arguments], str(folder), environment, True)
        except OSError as error:
            raise RunError(type(error).__name__) from None
        job = _own_job(process)
        if ctypes.WinDLL("ntdll").NtResumeProcess(wintypes.HANDLE(int(process._handle))) < 0:  # type: ignore[attr-defined]
            jobs._kernel32().TerminateJobObject(job, 1)
            raise RunError("not woken")
        return Program(process, job, changed)


def _own_job(process: subprocess.Popen[bytes]) -> int:
    """Put ``process`` into a Windows job that ends with KYRON; end it if that is not possible."""
    kernel = jobs._kernel32()
    job, info = kernel.CreateJobObjectW(None, None), jobs._ExtendedLimits()
    info.BasicLimitInformation.LimitFlags = jobs._KILL_ON_JOB_CLOSE
    handle = wintypes.HANDLE(int(process._handle))  # type: ignore[attr-defined]  # of the process that was just started
    if job and kernel.SetInformationJobObject(job, jobs._EXTENDED_LIMIT_INFORMATION, ctypes.byref(info), ctypes.sizeof(info)) and (
            kernel.AssignProcessToJobObject(job, handle)):
        return job
    process.kill()
    process.wait(jobs.TERMINATE_LIMIT)
    if job:
        kernel.CloseHandle(job)
    raise RunError("no job")


def _environment() -> dict[str, str]:
    return {name: value for name, value in os.environ.items() if not _NOT_PASSED.search(name)}


def _result(path: Path) -> dict[str, object] | None:
    try:
        content = path.read_text(encoding="utf-8")
        found = json.loads(content) if content else None
    except (OSError, ValueError):
        found = None
    try:
        path.unlink(missing_ok=True)
    except OSError as error:
        _LOGGER.warning("A result of tests could not be removed (%s).", type(error).__name__)
    return found if isinstance(found, dict) else None
