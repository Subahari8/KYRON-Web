"""Web VO1: the connection to the speech program, with a small stand-in program that is really started and ended."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

from integrations.speech import whisper
from integrations.speech.whisper import FILES, MODEL, PROGRAM, SpeechError, WhisperServer

STAND_IN = """
import http.server, os, sys, wave, io
port, path, how = int(sys.argv[1]), sys.argv[2], sys.argv[3]
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def say(self, status, text):
        self.send_response(status); self.send_header("Content-Length", str(len(text))); self.end_headers(); self.wfile.write(text)
    def do_GET(self): self.say(200 if self.path == path + "/" else 404, b"ready")
    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if how == "dies": os._exit(3)
        if how == "refuses": return self.say(500, b"no")
        sound = wave.open(io.BytesIO(body[body.index(b"RIFF"):]))
        self.say(200, f" {self.path == path + '/inference'} {sound.getframerate()} {sound.getnchannels()} {sound.getsampwidth()} {sound.getnframes()}\\n".encode())
if how != "silent": http.server.HTTPServer(("127.0.0.1", port), H).serve_forever()
"""


class Place:
    """A folder with invented files, and what was started."""

    def __init__(self, folder: Path, how: str = "works") -> None:
        self.folder, self.how, self.started = folder, how, []
        for name in (PROGRAM, MODEL, "whisper.dll"):
            (folder / name).write_bytes(name.encode())
        files = {name: hashlib.sha256(name.encode()).hexdigest() for name in (PROGRAM, MODEL, "whisper.dll")}
        self.server = WhisperServer(folder, files=files, launch=self.launch)

    def launch(self, arguments: list[str], folder: str) -> subprocess.Popen[bytes]:
        port, path = arguments[arguments.index("--port") + 1], arguments[arguments.index("--request-path") + 1]
        self.started.append((arguments, folder, port, path))
        self.process = subprocess.Popen([sys.executable, "-I", "-c", STAND_IN, port, path, self.how], creationflags=0x08000000)
        return self.process


@pytest.fixture
def make(tmp_path):
    made: list[Place] = []

    def one(how: str = "works") -> Place:
        made.append(Place(tmp_path, how))
        return made[-1]
    yield one
    for place in made:
        place.server.close()


def test_one_recording_and_the_end(make):
    place = make()
    assert not place.server.alive() and place.server.problem() == ""
    place.server.start()
    assert place.server.alive() and place.server.hear(b"\1\0" * 8000) == " True 16000 1 2 8000\n"
    place.server.close()
    assert place.process.poll() is not None and not place.server.alive()
    place.server.close()


def test_it_listens_here_only_on_the_processor_and_below_a_new_secret(make):
    place = make()
    for _ in range(2):
        place.server.start()
        place.server.close()
    (first, folder, _, one), (_, _, _, other) = place.started
    assert first[0] == str(place.folder / PROGRAM) and folder == str(place.folder) and "-ng" in first
    assert first[first.index("--host") + 1] == "127.0.0.1" and one != other and len(one) == 33
    assert not {"--convert", "--public"} & set(first)


@pytest.mark.parametrize("name", [PROGRAM, MODEL, "whisper.dll"])
def test_a_missing_or_changed_file_starts_nothing(make, name):
    place = make()
    (place.folder / name).write_bytes(b"something else")
    with pytest.raises(SpeechError, match="changed"):
        place.server.start()
    (place.folder / name).unlink()
    assert place.server.problem() == "missing"
    with pytest.raises(SpeechError, match="missing"):
        place.server.start()
    assert place.started == []


@pytest.mark.parametrize("name", ["version.dll", "OTHER.EXE"])
def test_a_program_part_that_does_not_belong_there_starts_nothing(make, name):
    place = make()
    (place.folder / "readme.txt").write_text("fine")
    (place.folder / name).write_bytes(b"MZ")
    with pytest.raises(SpeechError, match="changed"):
        place.server.start()
    assert place.started == []


@pytest.mark.parametrize("how", ["dies", "refuses"])
def test_a_failure_is_told(make, how):
    place = make(how)
    place.server.start()
    with pytest.raises(SpeechError):
        place.server.hear(b"\1\0" * 8000)


def test_a_program_that_never_answers_is_ended(make, monkeypatch):
    monkeypatch.setattr(whisper, "START_SECONDS", 1.0)
    place = make("silent")
    with pytest.raises(SpeechError, match="no answer"):
        place.server.start()
    assert place.process.poll() is not None


def test_it_ends_with_kyron_even_after_a_crash(tmp_path):
    script = (
        "import os, subprocess, sys\nfrom integrations.speech import whisper\n"
        "process = subprocess.Popen([sys.executable, '-I', '-c', 'import time; time.sleep(60)'])\n"
        "whisper._own_job(process)\nprint(process.pid, flush=True)\nos._exit(9)\n")
    ended = subprocess.run([sys.executable, "-B", "-c", script], cwd=Path(__file__).resolve().parents[2], capture_output=True, text=True, timeout=60)
    number = int(ended.stdout)
    end = time.monotonic() + 5
    while time.monotonic() < end and f'"{number}"' in subprocess.run(
            ["tasklist", "/fi", f"PID eq {number}", "/fo", "csv", "/nh"], capture_output=True, text=True, timeout=30).stdout:
        time.sleep(0.1)
    assert ended.returncode == 9 and time.monotonic() < end


def test_automated_tests_start_no_real_program(monkeypatch, tmp_path):
    monkeypatch.setenv(whisper.TEST_LOCK, "1")
    with pytest.raises(SpeechError, match="locked"):
        whisper._launch(["invented.exe"], str(tmp_path))


def test_the_document_names_the_same_model():
    text = (Path(__file__).resolve().parents[2] / "docs" / "speech" / "README.md").read_text(encoding="utf-8")
    assert FILES[MODEL] in text and MODEL in text and len(FILES) == 14 and json.dumps(FILES)
