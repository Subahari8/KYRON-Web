"""Start, own and end a local ``ollama.exe serve`` (AI-011 FR-RM-04, FR-RM-05, FR-RM-21, FR-RM-28).

The only place in KYRON that starts or ends an Ollama process. Rules:

* only ``%LOCALAPPDATA%\\Programs\\Ollama\\ollama.exe`` (Q-7), started with the
  argument list ``[exe, "serve"]``, never through a shell, with no console
  window, in the executable's folder, with KYRON's environment unchanged;
* never started when ``OLLAMA_HOST`` names a host other than this computer (Q-10);
* the started process is placed in a new Windows job object with
  kill-on-close and no breakaway, and membership is confirmed with
  ``IsProcessInJob`` before the caller may send any request. The job handle is
  not inheritable and is held until ``terminate()`` or the end of KYRON, so
  Windows ends the owned tree even if KYRON crashes (FR-RM-17);
* processes are ended only with ``TerminateJobObject`` on this job, or with
  ``TerminateProcess`` on the handle of the process this object created when
  the job could not be set up. Never by name, never another process.

Imports the standard library only (ADR-011 D4; validator V-4). Logs outcome
kinds only, never paths (D16).
"""

from __future__ import annotations

import ctypes
import logging
import os
import subprocess
import sys
from ctypes import wintypes
from pathlib import Path
from urllib.parse import urlsplit

_LOGGER = logging.getLogger(__name__)

EXECUTABLE_NAME = "ollama.exe"
TERMINATE_LIMIT = 2.0  # seconds to wait for the owned processes after TerminateJobObject (FR-RM-28)
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
_CREATE_NO_WINDOW = 0x08000000
_KILL_ON_JOB_CLOSE = 0x00002000
_EXTENDED_LIMIT_INFORMATION = 9
_PROCESS_ID_LIST = 3
_SYNCHRONIZE = 0x00100000
_WAIT_OBJECT_0 = 0


class OllamaStartError(Exception):
    """The owned server could not be started or placed in its job; the message names the problem type only."""


def default_executable() -> Path:
    """Return the default install location of ``ollama.exe`` (Q-7: the only one used)."""
    base = os.environ.get("LOCALAPPDATA")
    root = Path(base) if base else Path.home() / "AppData" / "Local"
    return root / "Programs" / "Ollama" / EXECUTABLE_NAME


def host_is_local(value: str | None) -> bool:
    """Whether an ``OLLAMA_HOST`` value keeps Ollama on this computer (an unset value does)."""
    if value is None or not value.strip():
        return True
    text = value.strip()
    if "://" not in text:
        text = "http://" + text
    try:
        host = urlsplit(text).hostname
    except ValueError:
        return False
    return host in LOCAL_HOSTS


def _launch(args: list[str], cwd: str) -> subprocess.Popen:
    """Create the process (separate function so tests can replace it)."""
    return subprocess.Popen(  # noqa: S603 - an argument list, never a shell
        args, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=_CREATE_NO_WINDOW, close_fds=True,
    )


class _BasicLimits(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong), ("PerJobUserTimeLimit", ctypes.c_longlong),
                ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]


class _IoCounters(ctypes.Structure):
    _fields_ = [(name, ctypes.c_ulonglong) for name in ("r", "w", "o", "rb", "wb", "ob")]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [("BasicLimitInformation", _BasicLimits), ("IoInfo", _IoCounters),
                ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]


class _ProcessIdList(ctypes.Structure):
    _fields_ = [("assigned", wintypes.DWORD), ("in_list", wintypes.DWORD), ("ids", ctypes.c_size_t * 64)]


def _kernel32() -> ctypes.WinDLL:
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    signatures = {
        "CreateJobObjectW": ([ctypes.c_void_p, wintypes.LPCWSTR], wintypes.HANDLE),
        "SetInformationJobObject": ([wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD], wintypes.BOOL),
        "AssignProcessToJobObject": ([wintypes.HANDLE, wintypes.HANDLE], wintypes.BOOL),
        "IsProcessInJob": ([wintypes.HANDLE, wintypes.HANDLE, ctypes.POINTER(wintypes.BOOL)], wintypes.BOOL),
        "TerminateJobObject": ([wintypes.HANDLE, wintypes.UINT], wintypes.BOOL),
        "QueryInformationJobObject": ([wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                       ctypes.c_void_p], wintypes.BOOL),
        "OpenProcess": ([wintypes.DWORD, wintypes.BOOL, wintypes.DWORD], wintypes.HANDLE),
        "WaitForSingleObject": ([wintypes.HANDLE, wintypes.DWORD], wintypes.DWORD),
        "CloseHandle": ([wintypes.HANDLE], wintypes.BOOL),
    }
    for name, (args, result) in signatures.items():
        function = getattr(k32, name)
        function.argtypes, function.restype = args, result
    return k32


class OllamaServer:
    """One owned ``ollama.exe serve`` process tree in its own job object."""

    def __init__(self, executable: Path | None = None) -> None:
        """Use ``executable`` (default: the default install location); nothing starts here."""
        self._executable = executable if executable is not None else default_executable()
        self._process: subprocess.Popen | None = None
        self._job: int | None = None

    @property
    def executable(self) -> Path:
        return self._executable

    def installed(self) -> bool:
        """Whether the executable exists at the configured location."""
        return self._executable.is_file() and self._executable.name.lower() == EXECUTABLE_NAME

    def start(self) -> None:
        """Start ``serve`` and confirm it is in a new kill-on-close job.

        Raises:
            OllamaStartError: If the executable is missing, ``OLLAMA_HOST`` is not
                local, the process cannot start, or the job cannot be set up (the
                started process is then ended through its own handle).
        """
        if self._process is not None:
            raise OllamaStartError("AlreadyStarted")
        if not self.installed():
            raise OllamaStartError("NotInstalled")
        if not host_is_local(os.environ.get("OLLAMA_HOST")):
            raise OllamaStartError("HostNotLocal")
        if sys.platform != "win32":
            raise OllamaStartError("UnsupportedPlatform")
        k32 = _kernel32()
        job = k32.CreateJobObjectW(None, None)
        if not job:
            raise OllamaStartError("JobCreateFailed")
        info = _ExtendedLimits()
        info.BasicLimitInformation.LimitFlags = _KILL_ON_JOB_CLOSE
        if not k32.SetInformationJobObject(job, _EXTENDED_LIMIT_INFORMATION, ctypes.byref(info), ctypes.sizeof(info)):
            k32.CloseHandle(job)
            raise OllamaStartError("JobSetupFailed")
        try:
            process = _launch([str(self._executable), "serve"], str(self._executable.parent))
        except OSError as error:
            k32.CloseHandle(job)
            raise OllamaStartError(type(error).__name__) from None
        handle = wintypes.HANDLE(int(process._handle))  # noqa: SLF001 - the handle of the process we created
        inside = wintypes.BOOL()
        if not (k32.AssignProcessToJobObject(job, handle) and k32.IsProcessInJob(handle, job, ctypes.byref(inside))
                and inside.value):
            process.kill()  # TerminateProcess on our own handle (FR-RM-05)
            process.wait(TERMINATE_LIMIT)
            k32.CloseHandle(job)
            raise OllamaStartError("JobAssignFailed")
        self._process, self._job = process, job
        _LOGGER.info("Ollama started by KYRON (owned, in its job).")

    def alive(self) -> bool:
        """Whether the process this object started is still running."""
        return self._process is not None and self._process.poll() is None

    def job_process_ids(self) -> list[int]:
        """The IDs of the processes currently in the owned job (empty without a job)."""
        if self._job is None:
            return []
        k32 = _kernel32()
        ids = _ProcessIdList()
        if not k32.QueryInformationJobObject(self._job, _PROCESS_ID_LIST, ctypes.byref(ids), ctypes.sizeof(ids), None):
            return []
        return [int(ids.ids[i]) for i in range(min(ids.in_list, 64))]

    def terminate(self, timeout: float = TERMINATE_LIMIT) -> bool:
        """End the owned tree through the job; return whether every process exited within ``timeout``.

        Does nothing when nothing is owned. Never raises.
        """
        if self._job is None:
            return True
        k32 = _kernel32()
        handles = [k32.OpenProcess(_SYNCHRONIZE, False, pid) for pid in self.job_process_ids()]
        exited = True
        try:
            k32.TerminateJobObject(self._job, 1)
            for handle in handles:
                if handle and k32.WaitForSingleObject(handle, int(max(timeout, 0) * 1000)) != _WAIT_OBJECT_0:
                    exited = False
        finally:
            for handle in handles:
                if handle:
                    k32.CloseHandle(handle)
            k32.CloseHandle(self._job)
            self._job = None
            self._process = None
        _LOGGER.info("Ollama owned by KYRON ended%s.", "" if exited else " (not confirmed within the limit)")
        return exited
