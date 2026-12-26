"""KYRON's own speech recognition: whisper.cpp's server, only on this computer (Web VO1; Owner decisions VO-3 to VO-5).

* Only the known files are started: every file in the folder must be one of ``FILES`` with exactly its checksum, and no other
  program part may lie there, because Windows would load it. KYRON never downloads or repairs one.
* The program listens on 127.0.0.1 only, on a port that changes, below an address that only KYRON knows. It runs on the
  processor, without a window, and in a Windows job, so that it ends with KYRON, even after a crash.
* A recording is sent from memory and kept nowhere. Nothing here logs what was said.
* Automated tests lock the start.
"""

from __future__ import annotations

import ctypes
import hashlib
import http.client
import io
import logging
import os
import secrets
import socket
import subprocess
import threading
import time
import wave
from collections.abc import Callable
from ctypes import wintypes
from pathlib import Path

from integrations.ollama import server as jobs  # the same Windows job as for KYRON's own Ollama

_LOGGER = logging.getLogger(__name__)

PROGRAM, MODEL = "whisper-server.exe", "ggml-small.en-q5_1.bin"
FILES = {  # whisper.cpp build b5907 for Windows x64, and the model from huggingface.co/ggerganov/whisper.cpp
    PROGRAM: "214418f6705775f8a10fa21f9e4c76f1cd64b3446253cb4d6d9ce0d7c54e9292",
    MODEL: "bfdff4894dcb76bbf647d56263ea2a96645423f1669176f4844a1bf8e478ad30",
    "whisper.dll": "9b97c86cc0980bf630c673916b2ab7a3f8f591bc8ed59361210d21d111b61e79",
    "ggml.dll": "854b3c776bf7b5dfe12dc64206a81fece241582d49adff87346b934e1f006361",
    "ggml-base.dll": "8d39c07aa87336605b9f635a620dca54717a05ee469a0a8360a98548c13f79f0",
    "ggml-cpu-alderlake.dll": "ad8f82b0844638d32ae3430164253c2959c6ced3df91dfe537bf4a4659a78192",
    "ggml-cpu-cannonlake.dll": "ee77279108cabd969f343d59e1b276cd4865e253fd9a95ff2964a3ffc8deb1e1",
    "ggml-cpu-cascadelake.dll": "5fc36128c3fd4bdd9695a15a6fb107f0ddae8dfdfff5ebeb2c164cb86fab6c44",
    "ggml-cpu-haswell.dll": "4f73242546d21ac9d969d7f0b65b59425b6735f200a282217e4bcdb1241b7412",
    "ggml-cpu-icelake.dll": "0c81fb0c1eb667d16704db6769746452204765948e0acccf5a4ac0c24d48de87",
    "ggml-cpu-sandybridge.dll": "7359322839c10611644a5f4905ae2bf94727f0d75199f7952c0156bbc07428a4",
    "ggml-cpu-skylakex.dll": "1677c24c9dfc47e78af1a23151c39d7275198bc6195c6d3c6b303ab845527d48",
    "ggml-cpu-sse42.dll": "12750ca1f363f89aac65897eec07e263f529fd4935d0ee12922663c7904b95e2",
    "ggml-cpu-x64.dll": "c693e520294a5c4c664676d32a5adbd4dd4afc737abd7f722299833d46807ad1",
}
RATE = 16000  # samples a second, 16 bits, one channel
START_SECONDS, HEAR_SECONDS = 20.0, 20.0
TEST_LOCK = "KYRON_TEST_NO_PROGRAMS"
HINT = ("Commands for EREN: open Notepad, close Brave, minimise this window, mute, unmute, set volume to 40, organise my downloads, "
        "undo that, gaming mode, show notifications, shut down my PC.")
_CREATE_NO_WINDOW = 0x08000000


class SpeechError(Exception):
    """The program cannot be used now. The message names the kind of problem only: ``missing``, ``changed`` or another word."""


def _launch(arguments: list[str], folder: str) -> subprocess.Popen[bytes]:
    if os.environ.get(TEST_LOCK):
        raise SpeechError("locked")
    kept = {name: value for name, value in os.environ.items() if not name.upper().startswith(("GGML_", "WHISPER_"))}
    return subprocess.Popen(  # noqa: S603 - a known program and fixed arguments, never a shell
        arguments, cwd=folder, env=kept, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=_CREATE_NO_WINDOW, close_fds=True)


class WhisperServer:
    """The one speech program. ``start`` and ``hear`` are called by one thread at a time, ``close`` by any."""

    def __init__(self, folder: Path, *, files: dict[str, str] | None = None,
                 launch: Callable[[list[str], str], subprocess.Popen[bytes]] = _launch) -> None:
        """Nothing is read or started yet. A test hands over other ``files`` and another ``launch``."""
        self._folder, self._files, self._launch = folder, files or FILES, launch
        self._process: subprocess.Popen[bytes] | None = None
        self._job: int | None = None
        self._port, self._path = 0, ""
        self._guard = threading.Lock()

    def problem(self) -> str:
        """Return ``missing`` if a file is not there, otherwise an empty text. A quick look; ``start`` checks everything."""
        return "" if all((self._folder / name).is_file() for name in self._files) else "missing"

    def alive(self) -> bool:
        """Whether the program is running."""
        process = self._process
        return process is not None and process.poll() is None

    def start(self) -> None:
        """Check the files, start the program and wait until it answers.

        Raises:
            SpeechError: If a file is missing or changed, or the program does not start.
        """
        self.close()
        self._check()
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            self._port = free.getsockname()[1]
        self._path = "/" + secrets.token_hex(16)
        try:
            process = self._launch([
                str(self._folder / PROGRAM), "-m", str(self._folder / MODEL), "-t", "6", "-ng", "-l", "en", "-nt", "-sns", "-ac", "512",
                "--host", "127.0.0.1", "--port", str(self._port), "--request-path", self._path], str(self._folder))
        except OSError as error:
            raise SpeechError(type(error).__name__) from None
        with self._guard:
            self._process, self._job = process, _own_job(process)
        end = time.monotonic() + START_SECONDS
        while self.alive() and time.monotonic() < end:
            try:
                if self._ask("GET", "/", b"", {}, 2.0)[0] == 200:
                    _LOGGER.info("The speech program was started.")
                    return
            except (OSError, http.client.HTTPException):
                time.sleep(0.05)
        self.close()
        raise SpeechError("no answer")

    def hear(self, sound: bytes) -> str:
        """Return what was said in ``sound``.

        Raises:
            SpeechError: If the program does not answer properly.
        """
        file = io.BytesIO()
        with wave.open(file, "wb") as writer:
            writer.setnchannels(1)
            writer.setsampwidth(2)
            writer.setframerate(RATE)
            writer.writeframes(sound)
        border = secrets.token_hex(16)
        fields = {"temperature": "0", "response_format": "text", "prompt": HINT}
        body = b"".join(f"--{border}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}\r\n".encode()
                        for name, value in fields.items())
        body += (f"--{border}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"sound.wav\"\r\n"
                 "Content-Type: audio/wav\r\n\r\n").encode() + file.getvalue() + f"\r\n--{border}--\r\n".encode()
        try:
            status, answer = self._ask("POST", "/inference", body, {"Content-Type": f"multipart/form-data; boundary={border}"}, HEAR_SECONDS)
        except (OSError, http.client.HTTPException) as error:
            raise SpeechError(type(error).__name__) from None
        if status != 200:
            raise SpeechError(f"answer {status}")
        return answer.decode("utf-8", "replace")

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
            _LOGGER.warning("The end of the speech program was not confirmed (%s).", type(error).__name__)
        else:
            _LOGGER.info("The speech program was ended.")

    # -- the parts ---------------------------------------------------------------------------------------------------------

    def _check(self) -> None:
        if self.problem():
            raise SpeechError("missing")
        try:
            others = [one.name for one in os.scandir(self._folder) if one.name not in self._files
                      and one.name.lower().endswith((".dll", ".exe"))]
            right = not others and all(_checksum(self._folder / name) == known for name, known in self._files.items())
        except OSError as error:
            raise SpeechError(type(error).__name__) from None
        if not right:
            raise SpeechError("changed")

    def _ask(self, method: str, target: str, body: bytes, headers: dict[str, str], seconds: float) -> tuple[int, bytes]:
        connection = http.client.HTTPConnection("127.0.0.1", self._port, timeout=seconds)
        try:
            connection.request(method, self._path + target, body or None, headers)
            answer = connection.getresponse()
            return answer.status, answer.read(65536)
        finally:
            connection.close()


def _checksum(path: Path) -> str:
    with open(path, "rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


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
