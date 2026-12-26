"""Starting and testing the user's code (Web V2), with the real Python and invented projects only."""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

import pytest

from integrations.code import runner
from integrations.code.runner import RunError, Runner


@pytest.fixture
def folder(tmp_path):
    made = tmp_path / "my game"
    made.mkdir()
    return made


def write(folder: Path, name: str, text: str) -> Path:
    path = folder / name
    path.parent.mkdir(exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def ran(folder: Path, text: str, seconds: float = 20):
    program = Runner(runner.really_launch).run(folder, write(folder, "main.py", text), lambda: None)
    assert program.wait(seconds)
    return program


def alive(number: int) -> bool:
    told = subprocess.run(["tasklist", "/FI", f"PID eq {number}", "/NH"], capture_output=True, text=True).stdout
    return str(number) in told


def test_a_program_runs_in_its_project_and_its_words_come_back(folder):
    program = ran(folder, "import os, sys\nprint('வணக்கம்', os.path.basename(os.getcwd()))\nprint('to stderr', file=sys.stderr)\nsys.exit(3)")
    assert program.code == 3 and program.output() == "வணக்கம் my game\nto stderr\n" and 0 < program.seconds < 20 and not program.stopped


def test_a_program_is_asleep_until_it_is_in_its_job(folder):
    seen = []

    def launch(arguments, where, environment, asleep):
        seen.append(asleep)
        return runner.really_launch(arguments, where, environment, asleep)
    program = Runner(launch).run(folder, write(folder, "main.py", "print(1)"), lambda: None)
    assert program.wait(20) and program.code == 0 and seen == [True]


def test_a_program_that_waits_for_typing_ends_at_once(folder):
    assert "EOFError" in ran(folder, "input('name? ')").output()


def test_stop_ends_the_program_and_everything_it_has_started(folder):
    write(folder, "child.py", "import time\ntime.sleep(60)")
    text = "import subprocess, sys, time\nprint(subprocess.Popen([sys.executable, 'child.py']).pid, flush=True)\ntime.sleep(60)"
    program = Runner(runner.really_launch).run(folder, write(folder, "main.py", text), lambda: None)
    end = time.monotonic() + 15
    while not program.output().strip() and time.monotonic() < end:
        time.sleep(0.05)
    child = int(program.output())
    assert alive(child) and program.code is None
    program.stop()
    assert program.wait(5) and program.stopped and program.code not in (None, 0)
    time.sleep(0.3)
    assert not alive(child)
    program.stop()  # once more does nothing


def test_what_a_program_leaves_behind_ends_with_it(folder):
    write(folder, "child.py", "import time\ntime.sleep(60)")
    program = ran(folder, "import subprocess, sys\nprint(subprocess.Popen([sys.executable, 'child.py'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).pid)")
    time.sleep(0.3)
    assert program.code == 0 and not alive(int(program.output()))


def test_only_the_newest_part_of_much_output_is_kept(folder):
    program = ran(folder, "for number in range(200000):\n    print(number)")
    assert program.output().endswith("199999\n") and len(program.output()) <= runner.MOST_OUTPUT


def test_no_key_of_kyron_or_the_user_is_passed_on(folder, monkeypatch):
    for name in ("KYRON_PIPE", "ANTHROPIC_API_KEY", "GEMINI_TOKEN", "MY_PASSWORD", "PYTHONPATH", "OLLAMA_HOST"):
        monkeypatch.setenv(name, "invented")
    monkeypatch.setenv("HARMLESS", "yes")
    told = ran(folder, "import os\nprint(sorted(name for name, value in os.environ.items() if value == 'invented'), os.environ['HARMLESS'])").output()
    assert told == "[] yes\n"


def test_the_projects_own_python_comes_first_and_never_kyrons(folder):
    assert Runner().python(folder) == Path(sys.base_prefix) / "python.exe" and ".venv" not in str(Runner().python(folder))
    own = folder / ".venv" / "Scripts" / "python.exe"
    own.parent.mkdir(parents=True)
    own.write_bytes(b"MZ")
    assert Runner().python(folder) == own


def test_automated_tests_lock_the_start(folder):
    with pytest.raises(RunError):
        Runner().run(folder, write(folder, "main.py", ""), lambda: None)
    assert Runner().git(folder, "status") is None


def result_of(folder: Path) -> tuple[dict, str]:
    program, read = Runner(runner.really_launch).test(folder, lambda: None)
    assert program.wait(30)
    found = read()
    assert found is not None, program.output()
    return found, program.output()


def test_tests_run_without_anything_installed(folder):
    write(folder, "sums.py", "def add(a, b):\n    return a - b\n")
    write(folder, "test_sums.py", "import unittest\nfrom sums import add\n\ndef test_zero():\n    assert add(2, 0) == 2\n\ndef test_add():\n    assert add(2, 3) == 5, 'வணக்கம்'\n\n"
          "def test_fixture(tmp_path):\n    pass\n\nclass Old(unittest.TestCase):\n    def test_good(self):\n        self.assertEqual(add(1, 0), 1)\n"
          "    def test_bad(self):\n        self.assertEqual(add(1, 1), 2)\n")
    write(folder, "tests/test_broken.py", "import nothing_like_that\n")
    write(folder, ".venv/test_foreign.py", "raise SystemExit(5)")
    found, output = result_of(folder)
    assert (found["tool"], found["passed"], found["failed"], found["skipped"]) == ("KYRON", 2, 3, 1)
    by_name = {one["name"]: one for one in found["failures"]}
    assert by_name["test_sums.py: test_add"]["line"] == 8 and "வணக்கம்" in by_name["test_sums.py: test_add"]["text"]
    assert by_name["tests\\test_broken.py"] == {"name": "tests\\test_broken.py", "file": "tests\\test_broken.py", "line": 1, "text": "ModuleNotFoundError: No module named 'nothing_like_that'"}
    assert "tests_runner" not in output and "pytest'" not in output and "passed test_sums.py: test_zero" in output  # only what concerns the user
    assert "test_sums.py: test_bad" in by_name


def test_pytest_is_used_where_the_project_has_it(folder, monkeypatch):
    monkeypatch.setattr(Runner, "python", lambda self, folder: Path(sys.executable))  # this one has pytest
    write(folder, "test_sums.py", "import pytest\n\ndef test_good(tmp_path):\n    assert tmp_path\n\ndef test_bad():\n    assert 1 == 2\n\n@pytest.mark.skip\ndef test_later():\n    pass\n")
    found, _ = result_of(folder)
    assert (found["tool"], found["passed"], found["failed"], found["skipped"]) == ("pytest", 1, 1, 1)
    assert found["failures"][0]["file"] == "test_sums.py" and found["failures"][0]["line"] == 7


def test_git_is_only_asked_and_starts_nothing_of_the_project(folder):
    git = lambda *what: subprocess.run([runner._GIT[0], "-C", str(folder), *what], check=True, capture_output=True)  # noqa: E731
    git("init", "-b", "main")
    write(folder, "a.py", "1")
    made = folder.parent / "ran.txt"
    write(folder, "hook.sh", f"#!/bin/sh\necho ran > '{made.as_posix()}'\n")
    git("config", "core.fsmonitor", f"'{(folder / 'hook.sh').as_posix()}'")
    git("status")
    assert made.exists()  # an unprotected Git does carry it out
    made.unlink()
    asked = Runner(runner.really_launch)
    told = asked.git(folder, "status", "--porcelain=v1", "--branch", "-z")
    assert told is not None and "main" in told and "?? a.py" in told
    assert not (folder.parent / "ran.txt").exists()
    assert asked.git(folder.parent, "status") is None  # no repository


def test_asleep_means_that_nothing_happens_yet(folder):
    made = folder / "made.txt"
    process = runner.really_launch([sys.executable, "-c", f"open(r'{made}', 'w')"], str(folder), dict(runner.os.environ), True)
    try:
        time.sleep(0.7)
        assert process.poll() is None and not made.exists()
    finally:
        process.kill()
        process.communicate(timeout=10)
