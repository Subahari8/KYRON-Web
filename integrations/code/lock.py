"""Start a program that EREN has written inside a Windows AppContainer (Web V3; Owner decision CD-9).

The container has no capability at all. Windows itself then keeps the program out of everything but its own folder and KYRON's own copy
of Python: the user's files, KYRON, the registry, the internet and other servers on this computer. Besides:

* It can start no other program, and it lies in a Windows job that ends with KYRON, may use at most ``MOST_MEMORY``, and cannot read
  the clipboard or end Windows. It could empty the clipboard; Windows has no rule against that.
* It gets a few harmless variables only, and nothing to type.
* **Only the folder of the program that starts now is open to the lock**: before every start the others beside it are closed.
* Python itself is a copy of its own (``C:\\KYRON_WEB\\python``) that is compared with its known checksum before its first use.
  ``ctypes`` is left out of it: with direct calls of Windows a program could take a picture of the screen, which the container allows.
* Automated tests lock the start; a test of the lock itself calls ``really_start``.
"""

from __future__ import annotations

import ctypes
import hashlib
import logging
import msvcrt
import os
import subprocess
import threading
from collections.abc import Callable
from ctypes import wintypes
from pathlib import Path

from integrations.ollama import server as jobs  # the same Windows job as for KYRON's own Ollama

_LOGGER = logging.getLogger(__name__)

NAME = "KYRON.Programs"  # the name of the container in Windows
PYTHON = Path(r"C:\KYRON_WEB\python")
DIGEST = "02c74c1664b4cbf59bc17eccd4794ed132c280f6f1cabc8f9037a467525c94e2"  # see docs/python/README.md
TEST_LOCK = "KYRON_TEST_NO_PROGRAMS"
MOST_MEMORY = 1_500_000_000
_SYSTEM = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
_ICACLS = str(_SYSTEM / "icacls.exe")
_EXISTS = 0x800700B7
_ALONE = 0x00080000 | 0x00000400 | 0x00000008 | 0x00000004  # extended start, Unicode variables, no console, asleep
_HIDDEN = 0x08000000
_CAPABILITIES, _CHILDREN, _HANDLES = 0x20009, 0x2000E, 0x20002  # attributes of a new process
_UI_LIMITS, _EXTENDED = 4, 9  # kinds of limits of a job
_NO_UI = 0xFF  # other programs' windows and the clipboard, settings of the system and the screen, atoms, desktops, the end of Windows
_MEMORY_LIMIT, _KILL_ON_CLOSE, _CRASH_QUIETLY = 0x100, 0x2000, 0x400
_UNFINISHED = 259


class LockError(Exception):
    """The program was not started; the message is a fixed word."""


class _Start(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("reserved", wintypes.LPWSTR), ("desktop", wintypes.LPWSTR), ("title", wintypes.LPWSTR), ("sizes", wintypes.DWORD * 7),
                ("flags", wintypes.DWORD), ("show", wintypes.WORD), ("more", wintypes.WORD), ("bytes", ctypes.c_void_p), ("stdin", wintypes.HANDLE),
                ("stdout", wintypes.HANDLE), ("stderr", wintypes.HANDLE), ("attributes", ctypes.c_void_p)]


class _Made(ctypes.Structure):
    _fields_ = [("process", wintypes.HANDLE), ("thread", wintypes.HANDLE), ("number", wintypes.DWORD), ("thread_number", wintypes.DWORD)]


class _Container(ctypes.Structure):
    _fields_ = [("sid", ctypes.c_void_p), ("capabilities", ctypes.c_void_p), ("count", wintypes.DWORD), ("reserved", wintypes.DWORD)]


class LockedProcess:
    """What ``integrations.code.runner.Program`` needs of a process."""

    def __init__(self, handle: int, number: int, output: int) -> None:
        self._handle, self.pid = handle, number
        self.stdout = os.fdopen(output, "rb", buffering=0)
        self.returncode: int | None = None

    def wait(self) -> int:
        """Wait for its end and return its number."""
        if self.returncode is None:
            code = wintypes.DWORD(_UNFINISHED)
            _kernel().WaitForSingleObject(self._handle, 0xFFFFFFFF)
            _kernel().GetExitCodeProcess(self._handle, ctypes.byref(code))
            _kernel().CloseHandle(self._handle)
            self.returncode = ctypes.c_int32(code.value).value
        return self.returncode


class Lock:
    """The one lock for all programs of EREN. Safe to use from several threads."""

    def __init__(self, python: Path = PYTHON, *, digest: str = DIGEST) -> None:
        """Nothing is looked at yet."""
        self._python, self._digest = python, digest
        self._guard = threading.Lock()
        self._sid = ""  # as text, once everything is ready

    def problem(self) -> str:
        """Return ``missing`` if KYRON's Python is not there, otherwise an empty text. A quick look only."""
        return "" if (self._python / "python.exe").is_file() else "missing"

    def start(self, folder: Path, arguments: list[str], environment: dict[str, str] | None = None) -> tuple[LockedProcess, int]:
        """Start KYRON's Python with ``arguments`` in ``folder``, the only one that it may change; return the process and its job.

        Raises:
            LockError: If the lock is not complete. Then nothing was started.
        """
        if os.environ.get(TEST_LOCK):
            raise LockError("locked")
        return self.really_start(folder, arguments, environment)

    def really_start(self, folder: Path, arguments: list[str], environment: dict[str, str] | None = None) -> tuple[LockedProcess, int]:
        """As ``start``, also in a test."""
        with self._guard:
            self._prepare()
            _icacls(str(folder.parent / "*"), "/remove:g", f"*{self._sid}")
            _icacls(str(folder), "/grant", f"*{self._sid}:(OI)(CI)M")
            return _begin([str(self._python / "python.exe"), "-B", *arguments], folder, {**_variables(folder), **(environment or {})})

    def _prepare(self) -> None:
        """Compare KYRON's Python with its checksum, make the container known to Windows, and let it read that Python."""
        if self._sid:
            return
        if self.problem():
            raise LockError("missing")
        try:
            right = digest_of(self._python) == self._digest
        except OSError as error:
            raise LockError(type(error).__name__) from None
        if not right:
            raise LockError("changed")
        sid = ctypes.c_void_p()
        result = _userenv().CreateAppContainerProfile(NAME, "KYRON programs", "Programs that EREN has written, locked in", None, 0, ctypes.byref(sid)) & 0xFFFFFFFF
        if result not in (0, _EXISTS):
            _LOGGER.error("Windows did not make the lock (%08X).", result)
            raise LockError("no container")
        text = _sid()[1]
        if text not in _icacls(str(self._python)):
            _icacls(str(self._python), "/grant", f"*{text}:(OI)(CI)RX")
        self._sid = text
        _LOGGER.info("The lock for programs is ready.")


def digest_of(folder: Path) -> str:
    """Return one checksum for the names and contents of all files in ``folder``."""
    whole = hashlib.sha256()
    for path in sorted((path for path in folder.rglob("*") if path.is_file()), key=lambda one: one.relative_to(folder).as_posix()):
        with open(path, "rb") as file:
            whole.update(path.relative_to(folder).as_posix().encode() + b"\0" + hashlib.file_digest(file, "sha256").digest())
    return whole.hexdigest()


def _variables(folder: Path) -> dict[str, str]:
    """Only what Windows and Python need. The user's own folders are named nowhere."""
    kept = {name: os.environ[name] for name in ("SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "NUMBER_OF_PROCESSORS") if name in os.environ}
    here = str(folder)
    return {**kept, "PATH": str(_SYSTEM), "TEMP": here, "TMP": here, "USERPROFILE": here, "LOCALAPPDATA": here, "APPDATA": here, "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1"}


def _icacls(*arguments: str) -> str:
    """Read or change who may use a folder. Raises ``LockError`` if Windows refuses."""
    try:
        done = subprocess.run([_ICACLS, *arguments, "/C", "/Q"] if len(arguments) > 1 else [_ICACLS, *arguments], capture_output=True, timeout=60,  # noqa: S603 - fixed arguments, never a shell
                              creationflags=_HIDDEN, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise LockError(type(error).__name__) from None
    if done.returncode:
        raise LockError("no permission")
    return done.stdout.decode("oem", "replace")


def _begin(arguments: list[str], folder: Path, environment: dict[str, str]) -> tuple[LockedProcess, int]:
    kernel, sid = _kernel(), _sid()[0]
    container, no_children = _Container(sid.value, None, 0, 0), wintypes.DWORD(1)
    size = ctypes.c_size_t()
    kernel.InitializeProcThreadAttributeList(None, 3, 0, ctypes.byref(size))
    listed = ctypes.create_string_buffer(size.value)
    reader, writer = os.pipe()
    nothing = os.open(os.devnull, os.O_RDONLY)
    job = 0
    made = _Made()
    try:
        handles = (wintypes.HANDLE * 2)(msvcrt.get_osfhandle(writer), msvcrt.get_osfhandle(nothing))
        for number in (writer, nothing):
            os.set_inheritable(number, True)
        good = kernel.InitializeProcThreadAttributeList(listed, 3, 0, ctypes.byref(size)) and all(
            kernel.UpdateProcThreadAttribute(listed, 0, kind, ctypes.byref(value), ctypes.sizeof(value), None, None)
            for kind, value in ((_CAPABILITIES, container), (_CHILDREN, no_children), (_HANDLES, handles)))
        if not good:
            raise LockError("no attributes")
        job = _job()
        start = _Start(cb=ctypes.sizeof(_Start), flags=0x100, stdin=handles[1], stdout=handles[0], stderr=handles[0], attributes=ctypes.addressof(listed))
        variables = ctypes.create_unicode_buffer("".join(f"{name}={value}\0" for name, value in sorted(environment.items(), key=lambda one: one[0].upper())) + "\0")
        if not kernel.CreateProcessW(arguments[0], ctypes.create_unicode_buffer(subprocess.list2cmdline(arguments)), None, None, True, _ALONE, variables, str(folder),
                                     ctypes.byref(start), ctypes.byref(made)):
            _LOGGER.error("Windows did not start a program in the lock (%d).", ctypes.get_last_error())
            raise LockError("not started")
        if not kernel.AssignProcessToJobObject(job, made.process) or not _is_locked(made.process):
            kernel.TerminateProcess(made.process, 1)
            kernel.CloseHandle(made.process)
            raise LockError("not locked")
        kernel.ResumeThread(made.thread)
        process, reader = LockedProcess(made.process, made.number, reader), -1
        kept, job = job, 0
        return process, kept
    finally:
        os.close(writer)
        os.close(nothing)
        if reader >= 0:
            os.close(reader)
        if made.thread:
            kernel.CloseHandle(made.thread)
        if job:
            kernel.CloseHandle(job)


def _job() -> int:
    """Return a new job with all limits, which ends its programs when KYRON ends."""
    kernel = _kernel()
    job, screen, limits = kernel.CreateJobObjectW(None, None), wintypes.DWORD(_NO_UI), jobs._ExtendedLimits()
    limits.BasicLimitInformation.LimitFlags = _KILL_ON_CLOSE | _MEMORY_LIMIT | _CRASH_QUIETLY
    limits.ProcessMemoryLimit = MOST_MEMORY
    if job and kernel.SetInformationJobObject(job, _UI_LIMITS, ctypes.byref(screen), ctypes.sizeof(screen)) and (
            kernel.SetInformationJobObject(job, _EXTENDED, ctypes.byref(limits), ctypes.sizeof(limits))):
        return job
    if job:
        kernel.CloseHandle(job)
    raise LockError("no job")


def _is_locked(process: int) -> bool:
    """Ask Windows itself whether the process, which is still asleep, really is in the container."""
    advapi, token, answer, length = ctypes.WinDLL("advapi32"), wintypes.HANDLE(), wintypes.DWORD(), wintypes.DWORD()
    advapi.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    advapi.GetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p]
    if not advapi.OpenProcessToken(process, 0x8, ctypes.byref(token)):
        return False
    try:
        return bool(advapi.GetTokenInformation(token, 29, ctypes.byref(answer), 4, ctypes.byref(length))) and answer.value == 1  # 29: TokenIsAppContainer
    finally:
        _kernel().CloseHandle(token)


_known: tuple[ctypes.c_void_p, str] | None = None


def _sid() -> tuple[ctypes.c_void_p, str]:
    """Return who the container is, for Windows and as text. It is kept for the life of KYRON."""
    global _known
    if _known is None:
        sid, text = ctypes.c_void_p(), wintypes.LPWSTR()
        if _userenv().DeriveAppContainerSidFromAppContainerName(NAME, ctypes.byref(sid)) or not ctypes.WinDLL("advapi32").ConvertSidToStringSidW(sid, ctypes.byref(text)):
            raise LockError("no container")
        _known = sid, str(text.value)
        _kernel().LocalFree(ctypes.cast(text, ctypes.c_void_p))
    return _known


def _userenv() -> ctypes.WinDLL:
    dll = ctypes.WinDLL("userenv", use_last_error=True)
    dll.CreateAppContainerProfile.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p]
    dll.DeriveAppContainerSidFromAppContainerName.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p]
    for name in ("CreateAppContainerProfile", "DeriveAppContainerSidFromAppContainerName"):
        getattr(dll, name).restype = ctypes.c_long
    return dll


def _kernel() -> ctypes.WinDLL:
    dll = jobs._kernel32()
    signatures: dict[str, tuple[list[object], object]] = {
        "InitializeProcThreadAttributeList": ([ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p], wintypes.BOOL),
        "UpdateProcThreadAttribute": ([ctypes.c_void_p, wintypes.DWORD, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_void_p], wintypes.BOOL),
        "CreateProcessW": ([wintypes.LPCWSTR, wintypes.LPWSTR, ctypes.c_void_p, ctypes.c_void_p, wintypes.BOOL, wintypes.DWORD, ctypes.c_void_p, wintypes.LPCWSTR,
                            ctypes.c_void_p, ctypes.c_void_p], wintypes.BOOL),
        "ResumeThread": ([wintypes.HANDLE], wintypes.DWORD), "TerminateProcess": ([wintypes.HANDLE, wintypes.UINT], wintypes.BOOL),
        "GetExitCodeProcess": ([wintypes.HANDLE, ctypes.c_void_p], wintypes.BOOL), "LocalFree": ([ctypes.c_void_p], ctypes.c_void_p)}
    for name, (arguments, result) in signatures.items():
        function = getattr(dll, name)
        function.argtypes, function.restype = arguments, result
    return dll


Starts = Callable[[Path, list[str], "dict[str, str] | None"], "tuple[LockedProcess, int]"]
