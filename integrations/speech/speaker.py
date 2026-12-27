"""EREN's voice: KittenTTS in a program of its own, only on this computer (Web VO2; Owner decisions VO-9, VO-15, VO-16).

* KYRON talks to it through a direct line between two programs. It opens no port and needs no internet.
* Only the known files are used: all files in the folder together must have exactly ``DIGEST``. One more, one less or a changed
  one, and nothing is started. KYRON never downloads or repairs one.
* The parts for the voice are loaded only there, so KYRON's own packages stay as they are. The program ends with KYRON.
* A sentence and its sound are kept nowhere and logged nowhere. Automated tests lock the start.
"""

from __future__ import annotations

import ctypes
import hashlib
import json
import logging
import os
import struct
import subprocess
import sys
import threading
from collections.abc import Callable
from ctypes import wintypes
from pathlib import Path

from integrations.ollama import server as jobs  # the same Windows job as for KYRON's own Ollama

_LOGGER = logging.getLogger(__name__)

DIGEST = "f20ee7da63261310fdfeb04914daf5cddb4868addf8ec13f02ebae07b794843b"  # see docs/speech/README.md
MODEL = Path("model") / "kitten_tts_mini_v0_8.onnx"
RATE = 24000  # samples a second, 16 bits, one channel
START_SECONDS, SPEAK_SECONDS = 30.0, 20.0
MOST_BYTES = RATE * 2 * 60
TEST_LOCK = "KYRON_TEST_NO_PROGRAMS"
_PROGRAM = Path(__file__).with_name("speaker_program.py")
_CREATE_NO_WINDOW = 0x08000000


class SpeechError(Exception):
    """The program cannot be used now. The message names the kind of problem only: ``missing``, ``changed`` or another word."""


def _launch(folder: Path) -> subprocess.Popen[bytes]:
    if os.environ.get(TEST_LOCK):
        raise SpeechError("locked")
    python = getattr(sys, "_base_executable", "") or sys.executable  # one program, without the small starter of an environment
    return subprocess.Popen(  # noqa: S603 - a known program and fixed arguments, never a shell
        [python, "-I", "-S", "-B", "-X", "utf8", str(_PROGRAM), str(folder / "lib"), str(folder / "model")], cwd=str(folder),
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=_CREATE_NO_WINDOW, close_fds=True)


class Speaker:
    """The one voice program. ``start`` and ``speak`` are called by one thread at a time, ``close`` by any."""

    def __init__(self, folder: Path, *, digest: str = DIGEST, launch: Callable[[Path], subprocess.Popen[bytes]] = _launch) -> None:
        """Nothing is read or started yet. A test hands over another ``digest`` and ``launch``."""
        self._folder, self._digest, self._launch = folder, digest, launch
        self._process: subprocess.Popen[bytes] | None = None
        self._job: int | None = None
        self._guard = threading.Lock()

    def problem(self) -> str:
        """Return ``missing`` if the voice is not there, otherwise an empty text. A quick look; ``start`` checks everything."""
        return "" if (self._folder / MODEL).is_file() else "missing"

    def alive(self) -> bool:
        """Whether the program is running."""
        process = self._process
        return process is not None and process.poll() is None

    def start(self) -> None:
        """Check the files, start the program and wait until it is ready.

        Raises:
            SpeechError: If a file is missing or changed, or the program does not start.
        """
        self.close()
        if self.problem():
            raise SpeechError("missing")
        try:
            right = digest_of(self._folder) == self._digest
        except OSError as error:
            raise SpeechError(type(error).__name__) from None
        if not right:
            raise SpeechError("changed")
        try:
            process = self._launch(self._folder)
        except OSError as error:
            raise SpeechError(type(error).__name__) from None
        with self._guard:
            self._process, self._job = process, _own_job(process)
        self._read(START_SECONDS)
        _LOGGER.info("The voice program was started.")

    def speak(self, sentence: str) -> bytes:
        """Return the sound of ``sentence``; empty if there is nothing to say.

        Raises:
            SpeechError: If the program does not answer properly.
        """
        process = self._process
        try:
            assert process is not None and process.stdin is not None
            process.stdin.write(json.dumps(sentence).encode("ascii") + b"\n")
            process.stdin.flush()
        except (AssertionError, OSError, ValueError) as error:
            raise SpeechError(type(error).__name__) from None
        return self._read(SPEAK_SECONDS)

    def close(self) -> None:
        """End the program that was started here, and nothing else. Never raises; may be called again."""
        with self._guard:
            process, job, self._process, self._job = self._process, self._job, None, None
        if process is None:
            return
        try:
            if job is not None:
                kernel = jobs._kernel32()
                kernel.TerminateJobObject(job, 1)
                kernel.CloseHandle(job)
            elif process.poll() is None:
                process.kill()
            process.wait(jobs.TERMINATE_LIMIT)
        except (OSError, subprocess.TimeoutExpired) as error:
            _LOGGER.warning("The end of the voice program was not confirmed (%s).", type(error).__name__)
        else:
            _LOGGER.info("The voice program was ended.")

    def _read(self, seconds: float) -> bytes:
        """Read one answer: its length and then its bytes. A program that takes too long is ended, which also ends the reading."""
        process = self._process
        if process is None or process.stdout is None:
            raise SpeechError("ended")
        late = threading.Timer(seconds, process.kill)
        late.daemon = True
        late.start()
        try:
            head = process.stdout.read(4)
            length = struct.unpack("<I", head)[0] if len(head) == 4 else -1
            if not 0 <= length <= MOST_BYTES:
                raise SpeechError("no answer")
            sound = process.stdout.read(length)
        except (OSError, ValueError) as error:
            raise SpeechError(type(error).__name__) from None
        finally:
            late.cancel()
        if len(sound) != length or length % 2:
            raise SpeechError("no answer")
        return sound


def digest_of(folder: Path) -> str:
    """Return one checksum for the names and contents of all files in ``folder``."""
    files = {path.relative_to(folder).as_posix(): path for path in folder.rglob("*") if not path.is_dir()}
    whole = hashlib.sha256()
    for name in sorted(files):
        with open(files[name], "rb") as file:
            whole.update(f"{name}\n{hashlib.file_digest(file, 'sha256').hexdigest()}\n".encode())
    return whole.hexdigest()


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
    raise SpeechError("no job")
