"""KYRON Web V1, M1 step 3: one running KYRON Web, decided by a Windows file lock without Qt."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from webui.instance_lock import InstanceLock

REPO_ROOT = Path(__file__).resolve().parents[2]
HOLD = ("import sys\nfrom pathlib import Path\nfrom webui.instance_lock import InstanceLock\n"
        "lock = InstanceLock(Path(sys.argv[1]))\nprint(lock.acquire(), flush=True)\nsys.stdin.read()\n")


def holder(path: Path) -> subprocess.Popen[str]:
    return subprocess.Popen([sys.executable, "-B", "-c", HOLD, str(path)], cwd=REPO_ROOT, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, text=True)


def answer(process: subprocess.Popen[str]) -> str:
    assert process.stdout is not None
    return process.stdout.readline().strip()


def test_the_second_is_refused_until_the_first_lets_go(tmp_path):
    first, second = InstanceLock(tmp_path / "x.lock"), InstanceLock(tmp_path / "x.lock")
    assert first.acquire() and not second.acquire()
    first.release()
    first.release()  # harmless
    assert not (tmp_path / "x.lock").exists()
    assert second.acquire()
    second.release()


def test_eight_starts_at_once_give_exactly_one(tmp_path):
    starts = [holder(tmp_path / "x.lock") for _ in range(8)]
    try:
        assert sorted(answer(process) for process in starts) == ["False"] * 7 + ["True"]
    finally:
        for process in starts:
            process.kill()
            process.communicate()


def test_a_crash_frees_the_lock_and_damaged_content_does_not_matter(tmp_path):
    crashed = holder(tmp_path / "x.lock")
    assert answer(crashed) == "True"
    lock = InstanceLock(tmp_path / "x.lock")
    assert not lock.acquire()
    crashed.kill()
    crashed.communicate()
    assert (tmp_path / "x.lock").exists()
    (tmp_path / "x.lock").write_bytes(b"damaged")
    assert lock.acquire()
    lock.release()


def test_a_lock_that_cannot_be_made_is_an_error_not_a_running_kyron(tmp_path):
    (tmp_path / "x.lock").mkdir()
    with pytest.raises(OSError):
        InstanceLock(tmp_path / "x.lock").acquire()
