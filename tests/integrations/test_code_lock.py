"""The lock for EREN's programs (Web V3), with real programs that try to get out. All files are invented."""

from __future__ import annotations

import http.server
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from integrations.code import lock
from integrations.code.lock import DIGEST, PYTHON, Lock, LockError, digest_of
from integrations.ollama import server as jobs

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.skipif(not (PYTHON / "python.exe").is_file(), reason="KYRON's own Python is not on this computer")


@pytest.fixture(scope="module")
def locked() -> Lock:
    return Lock()


@pytest.fixture
def place(tmp_path):
    folder = tmp_path / "programs" / "mine"
    folder.mkdir(parents=True)
    return folder


def ran(locked: Lock, folder: Path, text: str, seconds: float = 20) -> tuple[int, str]:
    (folder / "main.py").write_text(text, encoding="utf-8")
    process, job = locked.really_start(folder, ["main.py"])
    late = threading.Timer(seconds, lambda: jobs._kernel32().TerminateJobObject(job, 99))
    late.start()
    told = b""
    while data := os.read(process.stdout.fileno(), 65536):
        told += data
    code = process.wait()
    late.cancel()
    process.stdout.close()
    jobs._kernel32().CloseHandle(job)
    return code, told.decode("utf-8", "replace").replace("\r\n", "\n")


def tries(what: str) -> str:
    return f"try:\n    {what}\n    print('OUT')\nexcept BaseException as error:\n    print('blocked', type(error).__name__)\n"


def test_it_works_in_its_own_folder_and_can_show_a_window(locked, place):
    code, told = ran(locked, place, "import json, tkinter\nfrom tkinter import ttk\nopen('kept.txt', 'w', encoding='utf-8').write('வணக்கம்')\nr = tkinter.Tk(); ttk.Button(r, text='x').pack(); r.update()\n"
                                    "print(open('kept.txt', encoding='utf-8').read(), r.winfo_width() > 1); r.destroy(); raise SystemExit(-3)")
    assert (code, told) == (-3, "வணக்கம் True\n") and (place / "kept.txt").read_text(encoding="utf-8") == "வணக்கம்"


def test_it_reaches_no_file_outside(locked, place, tmp_path):
    private, sister = tmp_path / "private.txt", place.parent / "sister"
    private.write_text("zebrafinch")
    sister.mkdir()
    (sister / "hers.txt").write_text("zebrafinch")
    places = [private, sister / "hers.txt", ROOT / "README.md", ROOT / "webui" / "server.py", Path.home() / "Documents", Path(r"C:\KYRON_WEB\runtime"), Path(r"E:\Downloads")]
    text = "import os\n" + "".join(tries(f"os.listdir({str(one)!r}) if os.path.isdir({str(one)!r}) else open({str(one)!r}).read()") for one in places)
    text += "".join(tries(f"open({str(one)!r}, 'w').write('x')") for one in (private, sister / "new.txt", tmp_path / "new.txt", PYTHON / "new.txt", PYTHON / "python.exe", Path(r"C:\new.txt")))
    text += tries(f"os.remove({str(private)!r})") + tries(f"os.rename('main.py', {str(tmp_path / 'main.py')!r})")
    code, told = ran(locked, place, text)
    assert code == 0 and "OUT" not in told and told.count("blocked") == 15, told
    assert private.read_text() == "zebrafinch" and "zebrafinch" not in told and digest_of(PYTHON) == DIGEST


def test_another_program_is_closed_again_when_this_one_starts(locked, place):
    other = place.parent / "other"
    other.mkdir()
    ran(locked, other, "open('data.txt', 'w').write('zebrafinch')")
    told = ran(locked, place, tries("print(open('../other/data.txt').read())") + tries("open('../other/main.py', 'w')"))[1]
    assert told.count("blocked PermissionError") == 2
    assert ran(locked, other, "print(open('data.txt').read())")[1] == "zebrafinch\n"  # and open again for itself


def test_it_reaches_no_network_not_even_this_computer(locked, place):
    server = http.server.HTTPServer(("127.0.0.1", 0), http.server.BaseHTTPRequestHandler)
    port = server.server_address[1]
    try:
        text = "import socket\nsocket.setdefaulttimeout(3)\n" + "".join(tries(what) for what in (
            f"socket.create_connection(('127.0.0.1', {port}))", "socket.create_connection(('127.0.0.1', 11434))", "socket.create_connection(('1.1.1.1', 443))",
            "socket.getaddrinfo('example.com', 443)"))
        told = ran(locked, place, text)[1]
    finally:
        server.server_close()
    assert told.count("blocked") == 4 and "OUT" not in told, told


def test_it_starts_no_other_program_and_changes_nothing_in_windows(locked, place):
    text = "import os, subprocess, sys, winreg\n" + "".join(tries(what) for what in (
        "subprocess.run([sys.executable, '-c', '1'], check=True)", "subprocess.run(['cmd', '/c', 'exit'], check=True)", "os.startfile('main.py')",
        "winreg.SetValueEx(winreg.CreateKey(winreg.HKEY_CURRENT_USER, 'Software\\\\KyronTest'), 'a', 0, winreg.REG_SZ, 'b')"))
    told = ran(locked, place, text)[1]
    assert told.count("blocked") == 4, told


def test_the_clipboard_cannot_be_read(locked, place):
    """It can be emptied, which Windows does not forbid, so no test does that to the user's own clipboard."""
    told = ran(locked, place, "import tkinter\nr = tkinter.Tk()\n" + "".join(tries(f"r.clipboard_get(type={kind!r})") for kind in ("STRING", "UTF8_STRING")))[1]
    assert told.count("blocked TclError") == 2, told


def test_there_are_no_direct_calls_of_windows(locked, place):
    """They could take a picture of the screen, which the container itself does not forbid."""
    assert ran(locked, place, tries("import ctypes") + tries("import _ctypes"))[1].count("blocked ModuleNotFoundError") == 2
    assert not (PYTHON / "Lib" / "ctypes").exists() and not [path for path in (PYTHON / "DLLs").iterdir() if "ctypes" in path.name.lower() or "ffi" in path.name.lower()]


def test_too_much_memory_ends_in_an_error_of_the_program(locked, place):
    assert "blocked MemoryError" in ran(locked, place, tries("x = bytearray(2_000_000_000)"))[1]


def test_it_knows_nothing_about_the_user(locked, place, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "zebrafinch")
    told = ran(locked, place, "import os\nprint(dict(os.environ))")[1]
    assert "zebrafinch" not in told and str(Path.home()).lower() not in told.lower().replace("\\\\", "\\").replace(str(place).lower(), "")


def test_it_ends_with_kyron(tmp_path):
    folder = tmp_path / "programs" / "one"
    folder.mkdir(parents=True)
    (folder / "main.py").write_text("import time\nprint(1, flush=True)\ntime.sleep(60)")
    script = (f"import os, sys\nfrom pathlib import Path\nfrom integrations.code.lock import Lock\np, j = Lock().really_start(Path({str(folder)!r}), ['main.py'])\n"
              "os.read(p.stdout.fileno(), 9)\nprint(p.pid, flush=True)\nos._exit(9)\n")
    ended = subprocess.run([sys.executable, "-B", "-c", script], cwd=ROOT, capture_output=True, text=True, timeout=60)
    number, end = int(ended.stdout), time.monotonic() + 5
    while f'"{number}"' in subprocess.run(["tasklist", "/fi", f"PID eq {number}", "/fo", "csv", "/nh"], capture_output=True, text=True, timeout=30).stdout:
        assert time.monotonic() < end
        time.sleep(0.1)


def test_a_changed_or_missing_python_starts_nothing(tmp_path, place):
    with pytest.raises(LockError, match="missing"):
        Lock(tmp_path).really_start(place, ["main.py"])
    (tmp_path / "python.exe").write_bytes(b"x")
    with pytest.raises(LockError, match="changed"):
        Lock(tmp_path).really_start(place, ["main.py"])


def test_a_program_that_is_not_in_the_container_is_ended_before_it_does_anything(locked, place, monkeypatch):
    monkeypatch.setattr(lock, "_is_locked", lambda process: False)
    (place / "main.py").write_text("open('began', 'w')")
    with pytest.raises(LockError, match="not locked"):
        locked.really_start(place, ["main.py"])
    time.sleep(0.3)
    assert not (place / "began").exists()


def test_automated_tests_start_nothing(place):
    with pytest.raises(LockError, match="locked"):
        Lock().start(place, ["main.py"])


def test_the_document_names_the_same_files():
    assert DIGEST in (ROOT / "docs" / "python" / "README.md").read_text(encoding="utf-8")
