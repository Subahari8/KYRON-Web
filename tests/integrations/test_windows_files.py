"""Web M5-B3: handing a file to Windows, on a stand-in. Nothing is really opened."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from integrations.windows.files import SHOWN_SECONDS, WINDOW_SECONDS, Did, Files, Opener, WindowsFiles
from shared.configuration.original_guard import PathIsolationError
from tests.eren.fake_desk import desk
from tests.eren.fake_files import NOTEPAD, PHOTOS, VLC, FakeOpening
from tests.eren.fake_windows import Clock

REPO_ROOT = Path(__file__).resolve().parents[2]
FILE = r"C:\space\holiday notes.txt"


def never() -> bool:
    return False


@pytest.fixture
def made(tmp_path):
    real, windows = desk(tmp_path)
    opening, clock = FakeOpening(windows), Clock()
    return Files(opening, real, clock=clock, sleep=clock.sleep), opening, windows, clock  # type: ignore[arg-type]


def test_a_new_window_of_the_program_counts(made):
    files, opening, _, _ = made
    assert files.open_file(FILE, NOTEPAD, never) is Did.OPENED and opening.started == [FILE]
    assert files.open_file(r"C:\space\beach.png", PHOTOS, never) is Did.OPENED  # by its Store identity


def test_an_old_window_that_shows_the_file_now(made):
    files, opening, windows, _ = made
    windows.add(title="Untitled - Notepad", program=r"C:\Tools\notepad.exe")
    opening.shows = "title"
    assert files.open_file(FILE, NOTEPAD, never) is Did.OPENED


def test_a_file_that_was_open_already_and_comes_to_the_front(made):
    files, opening, windows, _ = made
    shown = windows.add(title="holiday notes.txt - Notepad", program=r"C:\Tools\notepad.exe")
    windows.add("brave", "KYRON - Brave")
    opening.shows = "nothing"
    real = opening.start
    opening.start = lambda path: (real(path), windows.user_works_in(shown))
    assert files.open_file(FILE, NOTEPAD, never) is Did.OPENED


def test_a_file_that_is_open_in_front_already(made):
    files, opening, windows, clock = made
    shown = windows.add(title="holiday notes.txt - Notepad", program=r"C:\Tools\notepad.exe")
    opening.shows = "nothing"
    began = clock()
    assert files.open_file(FILE, NOTEPAD, never) is Did.ALREADY and SHOWN_SECONDS <= clock() - began < WINDOW_SECONDS
    real = opening.start
    opening.start = lambda path: (real(path), windows.remove(shown))  # closed meanwhile
    assert files.open_file(FILE, NOTEPAD, never) is Did.HANDED


@pytest.mark.parametrize("program, title", [(r"C:\Tools\chat.exe", "holiday notes.txt"), (r"C:\Tools\notepad.exe", "other")])
def test_only_this_name_in_this_program_is_already_open(made, program, title):
    files, opening, windows, _ = made
    windows.add(title=title, program=program)
    opening.shows = "nothing"
    assert files.open_file(FILE, NOTEPAD, never) is Did.HANDED


def test_the_question_of_windows_is_told_at_once(made):
    files, opening, _, clock = made
    opening.shows, opening.asks_after = "nothing", 3
    began = clock()
    assert files.open_file(FILE, NOTEPAD, never) is Did.ASKS and clock() - began < 1


@pytest.mark.parametrize("other", ["another program", "another title", "nothing"])
def test_anything_else_is_not_confirmed(made, other):
    files, opening, windows, clock = made
    old = windows.add(title="Untitled - Notepad", program=r"C:\Tools\notepad.exe")
    opening.shows = "nothing"
    real = opening.start

    def start(path):
        real(path)
        if other == "another program":  # its window even names the file
            windows.add(title="holiday notes.txt", program=r"C:\Tools\chat.exe")
        elif other == "another title":
            from dataclasses import replace
            old.facts = replace(old.facts, title="shopping - Notepad")
    opening.start = start
    began = clock()
    assert files.open_file(FILE, NOTEPAD, never) is Did.HANDED and clock() - began >= WINDOW_SECONDS


@pytest.mark.parametrize("code, did", [(1155, Did.NO_PROGRAM), (1223, Did.CANCELLED), (5, Did.REFUSED), (2, Did.REFUSED)])
def test_an_error_of_windows(made, code, did):
    files, opening, _, _ = made
    opening.error = code
    assert files.open_file(FILE, NOTEPAD, never) is did


def test_the_guard_for_the_original_refuses(made):
    files, opening, _, _ = made

    def start(path):
        raise PathIsolationError("invented")
    opening.start = start
    assert files.open_file(FILE, NOTEPAD, never) is Did.REFUSED


def test_a_folder_is_opened_as_a_folder(made):
    """Beside "photos" may lie "photos.exe": without the separator Windows could start that."""
    files, opening, _, _ = made
    assert files.open_folder(r"C:\space\photos", never) is Did.OPENED
    assert opening.started == ["C:\\space\\photos\\"]


def test_a_folder_that_windows_left_behind_is_brought_to_the_front(made):
    files, _, windows, _ = made
    files.open_folder(r"C:\space\photos", never)
    folder = windows.order[0]
    brave = windows.add(title="KYRON - Brave", program=r"C:\Tools\brave.exe")
    assert files.bring_folder(r"C:\space\photos") and windows.front == folder.facts.identity.window  # as after a press on KYRON's page
    windows.user_works_in(brave)
    windows.keeps_front = True
    assert not files.bring_folder(r"C:\space\photos")  # and that is told
    assert not files.bring_folder(r"C:\space\elsewhere")


def test_stopped_before_and_after(made):
    files, opening, _, _ = made
    assert files.open_file(FILE, VLC, lambda: True) is Did.STOPPED and opening.started == []
    opening.shows = "nothing"
    assert files.open_file(FILE, VLC, lambda: bool(opening.started)) is Did.STOPPED_LATER


def test_the_real_opening_is_locked_also_in_child_processes(tmp_path):
    with pytest.raises(RuntimeError, match="automated test"):
        WindowsFiles().start(str(tmp_path / "x.txt"))
    script = ("from integrations.windows.files import WindowsFiles\n"
              "assert WindowsFiles().asks() is False\n"
              "try:\n    WindowsFiles().start('x.txt')\nexcept RuntimeError:\n    print('LOCKED')\n"
              "from eren.engines.files import SystemFiles\n"
              "view = SystemFiles().search()\nassert view.files == () and view.missing == ()\n"
              "assert SystemFiles().workspace('C') is None\nprint('NO WORKSPACE')")
    result = subprocess.run([sys.executable, "-B", "-c", script], cwd=REPO_ROOT, capture_output=True, text=True, timeout=60)
    assert result.stdout.split("\n")[:2] == ["LOCKED", "NO WORKSPACE"], result.stderr


def test_the_source_opens_only_in_one_way_and_behind_the_lock():
    source = (REPO_ROOT / "integrations" / "windows" / "files.py").read_text(encoding="utf-8")
    code = source.split('"""', 2)[2]
    assert code.count("startfile(") == 1 and "os.startfile(path)\n" in code  # without a verb or arguments
    body = code.split("def start(")[1].split("def _ask(")[0]
    assert body.index("base._refuse_in_tests()") < body.index("os.startfile(")
    for word in ("subprocess", "ShellExecute", "os.system", "winreg", "os.remove", "os.rename", "shutil", "AssocSet", "open("):
        assert word not in code.replace("_open(", "").replace("self._desk.open(", ""), word


def test_the_real_assignment_of_an_invented_type():
    """Read only: Windows has no program for it, and does not offer its "Pick an app" window."""
    assert WindowsFiles().opener(".kyroninvented") is None


@pytest.mark.skipif(not os.environ.get("KYRON_REAL_WINDOWS"), reason="reads from the real Windows, only on request")
def test_the_real_assignment_of_text_files():
    opener = WindowsFiles().opener(".txt")
    assert isinstance(opener, Opener) and opener.name and (opener.file or opener.store)
