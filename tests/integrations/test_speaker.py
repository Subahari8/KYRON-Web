"""Web VO2: the connection to the voice program, with a small stand-in program that is really started and ended."""

from __future__ import annotations

import ast
import subprocess
import sys
import time
from pathlib import Path

import pytest

from integrations.speech import speaker
from integrations.speech.speaker import MODEL, Speaker, SpeechError, digest_of

ROOT = Path(__file__).resolve().parents[2]
STAND_IN = """
import json, struct, sys, time
how, out = sys.argv[1], sys.stdout.buffer
def say(sound): out.write(struct.pack("<I", len(sound)) + sound); out.flush()
if how == "ends": sys.exit(3)
if how == "silent": time.sleep(60)
say(b"")
for line in sys.stdin.buffer:
    text = json.loads(line)
    if how == "dies": sys.exit(3)
    if how == "hangs": time.sleep(60)
    if how == "odd": out.write(struct.pack("<I", 2**31)); out.flush(); continue
    say(b"" if text == "..." else text.encode("utf-16-le"))
"""


class Place:
    def __init__(self, folder: Path, how: str = "works") -> None:
        self.folder, self.how, self.started = folder, how, 0
        (folder / "model").mkdir(exist_ok=True)
        (folder / "lib").mkdir(exist_ok=True)
        (folder / MODEL).write_bytes(b"voice")
        (folder / "lib" / "part.py").write_bytes(b"part")
        self.speaker = Speaker(folder, digest=digest_of(folder), launch=self.launch)

    def launch(self, folder: Path) -> subprocess.Popen[bytes]:
        assert folder == self.folder
        self.started += 1
        self.process = subprocess.Popen([sys.executable, "-I", "-c", STAND_IN, self.how], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, creationflags=0x08000000)
        return self.process


@pytest.fixture
def make(tmp_path):
    made: list[Place] = []

    def one(how: str = "works") -> Place:
        made.append(Place(tmp_path, how))
        return made[-1]
    yield one
    for place in made:
        place.speaker.close()


def test_sentences_one_after_another_and_the_end(make):
    place = make()
    assert not place.speaker.alive() and place.speaker.problem() == ""
    place.speaker.start()
    for text in ("Good morning.", "two\nlines \u00fc \u65e5 \"x\"", "..."):
        assert place.speaker.speak(text) == (b"" if text == "..." else text.encode("utf-16-le"))
    place.speaker.close()
    place.speaker.close()
    assert place.process.poll() is not None and not place.speaker.alive()
    with pytest.raises(SpeechError):
        place.speaker.speak("x")


@pytest.mark.parametrize("change", ["changed", "one more", "one less", "renamed"])
def test_other_files_than_the_known_ones_start_nothing(make, change):
    place = make()
    part = place.folder / "lib" / "part.py"
    if change == "changed":
        part.write_bytes(b"other")
    elif change == "one more":
        (place.folder / "lib" / "extra.pth").write_bytes(b"")
    elif change == "one less":
        part.unlink()
    else:
        part.rename(part.with_name("other.py"))
    with pytest.raises(SpeechError, match="changed"):
        place.speaker.start()
    (place.folder / MODEL).unlink()
    assert place.speaker.problem() == "missing"
    with pytest.raises(SpeechError, match="missing"):
        place.speaker.start()
    assert place.started == 0


def test_a_program_that_ends_or_never_begins(make, monkeypatch):
    monkeypatch.setattr(speaker, "START_SECONDS", 1.0)
    for how in ("ends", "silent"):
        place = make(how)
        began = time.monotonic()
        with pytest.raises(SpeechError):
            place.speaker.start()
        place.speaker.close()
        assert time.monotonic() - began < 5 and place.process.poll() is not None


@pytest.mark.parametrize("how", ["dies", "hangs", "odd"])
def test_a_failure_during_a_sentence_is_told(make, monkeypatch, how):
    monkeypatch.setattr(speaker, "SPEAK_SECONDS", 0.5)
    place = make(how)
    place.speaker.start()
    with pytest.raises(SpeechError):
        place.speaker.speak("x")


def test_it_ends_with_kyron(make):
    place = make()
    place.speaker.start()
    assert place.speaker._job


def test_it_ends_with_kyron_even_after_a_crash():
    script = ("import os, subprocess, sys\nfrom integrations.speech import speaker\n"
              "process = subprocess.Popen([sys.executable, '-I', '-c', 'import time; time.sleep(60)'])\n"
              "speaker._own_job(process)\nprint(process.pid, flush=True)\nos._exit(9)\n")
    ended = subprocess.run([sys.executable, "-B", "-c", script], cwd=ROOT, capture_output=True, text=True, timeout=60)
    number = int(ended.stdout)
    end = time.monotonic() + 5
    while time.monotonic() < end and f'"{number}"' in subprocess.run(
            ["tasklist", "/fi", f"PID eq {number}", "/fo", "csv", "/nh"], capture_output=True, text=True, timeout=30).stdout:
        time.sleep(0.1)
    assert ended.returncode == 9 and time.monotonic() < end


def test_automated_tests_start_no_real_program(monkeypatch, tmp_path):
    monkeypatch.setenv(speaker.TEST_LOCK, "1")
    with pytest.raises(SpeechError, match="locked"):
        speaker._launch(tmp_path)


def test_kyron_itself_never_loads_the_parts_of_the_voice():
    """They are imported inside the separate program only, after it was started."""
    tree = ast.parse((ROOT / "integrations" / "speech" / "speaker_program.py").read_text(encoding="utf-8"))
    at_the_top = {alias.name for node in tree.body if isinstance(node, ast.Import) for alias in node.names}
    assert at_the_top <= set(sys.stdlib_module_names)
    script = ("import sys, eren.core.web_composition, webui.server\n"
              "assert not {'numpy', 'onnxruntime', 'espeakng_loader', 'integrations.speech.speaker_program'} & set(sys.modules)")
    assert subprocess.run([sys.executable, "-B", "-c", script], cwd=ROOT, timeout=60).returncode == 0


def test_the_document_names_the_same_files():
    assert speaker.DIGEST in (ROOT / "docs" / "speech" / "README.md").read_text(encoding="utf-8")
