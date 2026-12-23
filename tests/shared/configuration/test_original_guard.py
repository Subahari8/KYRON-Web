"""KYRON Web V1, M1 step 1: the guard that keeps the experiment away from the original KYRON.

The original data folder is always a stand-in: ``tests/conftest.py`` points ``LOCALAPPDATA`` at a
temporary folder. Paths in the real original repository are only ever refused, never opened.
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
from pathlib import Path

import pytest

from shared.configuration import original_guard as guard

REPO_ROOT = Path(__file__).resolve().parents[3]
REAL_REPOSITORY = r"C:\Dev\KYRON_UNIFIED"


@pytest.fixture
def original() -> Path:
    """The stand-in for the original data folder, with one invented file."""
    folder = Path(os.environ["LOCALAPPDATA"]) / "KYRON"
    folder.mkdir()
    (folder / "memory.json").write_text("invented original", encoding="utf-8")
    return folder


def junction(link: Path, target: Path) -> None:
    subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)


def refused(path: object) -> bool:
    try:
        guard.refuse_original(path)  # type: ignore[arg-type]
    except guard.PathIsolationError:
        return True
    return False


# -- the original is refused, however it is written ------------------------------------------------


@pytest.mark.parametrize("path", [
    REAL_REPOSITORY,
    REAL_REPOSITORY + r"\main.py",
    r"c:\dev\kyron_unified\NEW\file.json",
    "C:/Dev/KYRON_UNIFIED/main.py",
    r"C:\Dev\other\..\KYRON_UNIFIED\main.py",
    "\\\\?\\C:\\Dev\\KYRON_UNIFIED\\main.py",
    "\\\\.\\C:\\Dev\\KYRON_UNIFIED\\main.py",
    REAL_REPOSITORY + r"\main.py:stream",
    REAL_REPOSITORY.encode(),
])
def test_the_original_repository_is_refused(path):
    assert refused(path)


def test_the_original_data_folder_is_refused(original):
    assert refused(original) and refused(original / "memory.json") and refused(original / "new" / "file.json")


def test_the_users_real_folder_is_refused_even_if_the_variable_points_elsewhere():
    assert refused(Path.home() / "AppData" / "Local" / "KYRON" / "memory" / "user_memory.json")


def test_a_relative_path_into_the_original_is_refused(original, monkeypatch):
    monkeypatch.chdir(original.parent)
    assert refused(r"KYRON\memory.json")


def test_a_junction_into_the_original_is_refused(original, tmp_path):
    junction(tmp_path / "looks_harmless", original)
    assert refused(tmp_path / "looks_harmless" / "memory.json")
    assert refused(tmp_path / "looks_harmless" / "not_there_yet.json")


def test_a_hard_link_to_an_original_file_is_refused(original, tmp_path):
    os.link(original / "memory.json", tmp_path / "copy.json")
    assert refused(tmp_path / "copy.json")


def test_a_short_name_of_the_original_is_refused(original, tmp_path):
    """Windows' old 8.3 names, such as ``LOCALA~1``."""
    buffer = ctypes.create_unicode_buffer(1024)
    assert ctypes.windll.kernel32.GetShortPathNameW(str(original), buffer, 1024)
    if "~" not in buffer.value:
        pytest.skip("this drive makes no short names")
    assert buffer.value.lower() != str(original).lower()
    assert refused(buffer.value) and refused(buffer.value + r"\memory.json") and refused(buffer.value + r"\new.json")


@pytest.mark.parametrize("ending", [".", "...", " ", ". "])
def test_trailing_dots_and_spaces_do_not_hide_the_original(original, ending):
    """Windows ignores them at the end of a name."""
    assert refused(f"{original}{ending}")
    assert refused(f"{original}{ending}\\memory.json") and refused(f"{original}{ending}\\new.json")
    assert refused(f"{original}\\memory.json{ending}")


def test_a_symbolic_link_into_the_original_is_refused(original, tmp_path):
    try:
        os.symlink(original, tmp_path / "folder", target_is_directory=True)
        os.symlink(original / "memory.json", tmp_path / "file")
    except OSError:
        pytest.skip("this Windows account may not create symbolic links")
    assert refused(tmp_path / "folder" / "memory.json") and refused(tmp_path / "file")


# -- other paths work ------------------------------------------------------------------------------


@pytest.mark.parametrize("path", ["nul", os.devnull, r"\\.\pipe", r"\\.\pipe\KYRON-test", sys.executable, 3])
def test_ordinary_paths_and_devices_are_allowed(path):
    assert not refused(path)


def test_similar_names_and_new_files_are_allowed(original, tmp_path):
    neighbour = original.with_name("KYRON_WEB")
    neighbour.mkdir()
    assert not refused(neighbour / "file.json") and not refused(tmp_path / "new" / "deep" / "file.json")


def test_a_hard_link_between_harmless_files_is_allowed(tmp_path):
    (tmp_path / "a").write_text("x")
    os.link(tmp_path / "a", tmp_path / "b")
    assert not refused(tmp_path / "b")


# -- what cannot be verified is refused ------------------------------------------------------------


@pytest.mark.parametrize("path", [
    r"\\localhost\C$\Windows\win.ini",
    r"\\server\share\file.json",
    "\\\\?\\UNC\\server\\share\\file.json",
    "\\\\?\\GLOBALROOT\\Device\\HarddiskVolume1\\file",
    "\\\\?\\Volume{00000000-0000-0000-0000-000000000000}\\file",
    r"C:\folder\file.json:stream",
    "C:\\bad\0name",
    "",
    None,
    object(),
])
def test_paths_that_cannot_be_verified_are_refused(path):
    assert refused(path)


def test_a_link_without_a_target_is_refused(tmp_path):
    (tmp_path / "gone").mkdir()
    junction(tmp_path / "link", tmp_path / "gone")
    (tmp_path / "gone").rmdir()
    assert refused(tmp_path / "link") and refused(tmp_path / "link" / "file.json")


def test_a_path_windows_will_not_resolve_is_refused(tmp_path, monkeypatch):
    (tmp_path / "file").write_text("x")

    def no_answer(*args: object, **kwargs: object) -> str:
        raise PermissionError("no answer")

    monkeypatch.setattr(guard.os.path, "realpath", no_answer)
    assert refused(tmp_path / "file")


def test_a_linked_file_whose_names_cannot_be_read_is_refused(tmp_path, monkeypatch):
    (tmp_path / "a").write_text("x")
    os.link(tmp_path / "a", tmp_path / "b")
    monkeypatch.setattr(guard, "_file_names", lambda path: None)
    assert refused(tmp_path / "b")


def test_messages_never_contain_the_path(original):
    with pytest.raises(guard.PathIsolationError) as caught:
        guard.refuse_original(original / "Private Name.json")
    assert "Private" not in str(caught.value) and "KYRON\\" not in str(caught.value)


# -- folders for file search -----------------------------------------------------------------------


def test_folders_inside_or_around_the_original_are_refused(original, tmp_path):
    (original / "files").mkdir()
    for folder in (original, original / "files", original.parent, r"C:\Dev", REAL_REPOSITORY):
        with pytest.raises(guard.PathIsolationError):
            guard.refuse_original_folder(folder)
    guard.refuse_original_folder(tmp_path)


def test_a_link_to_a_folder_around_the_original_counts_as_that_folder(original, tmp_path):
    junction(tmp_path / "link", original.parent)
    with pytest.raises(guard.PathIsolationError):
        guard.refuse_original_folder(tmp_path / "link")


# -- the installed guard (own process: it can never be turned off again) ---------------------------

INSTALLED = r'''
import _winapi, os, shutil, sqlite3, subprocess, sys
from pathlib import Path
from shared.configuration import original_guard as guard
original, free = Path(os.environ["LOCALAPPDATA"]) / "KYRON", Path(sys.argv[1])
(original.parent / "neighbour.txt").write_text("stays")
assert not guard.guard_is_active()
guard.install_original_guard()
guard.install_original_guard()
assert guard.guard_is_active()
target, above = original / "memory.json", original.parent
(free / "own.json").write_text("own")
(free / "plain").mkdir()
_winapi.CreateJunction(str(above), str(free / "link"))
tries = {
    "read": lambda: open(target), "write": lambda: open(original / "new.json", "w"),
    "os.open": lambda: os.open(target, os.O_RDONLY), "repository": lambda: open(r"C:\Dev\KYRON_UNIFIED\main.py"),
    "list": lambda: os.listdir(original), "scan": lambda: os.scandir(original), "walk": lambda: list(os.walk(original)),
    "mkdir": lambda: os.mkdir(original / "x"), "remove": lambda: os.remove(target), "rmtree": lambda: shutil.rmtree(original),
    "rename out": lambda: os.rename(target, free / "taken"), "replace in": lambda: os.replace(free / "own.json", target),
    "copy out": lambda: shutil.copy2(target, free / "taken"), "copy in": lambda: shutil.copy2(free / "own.json", target),
    "copyfile": lambda: shutil.copyfile(target, free / "taken"), "move": lambda: shutil.move(str(target), str(free / "taken")),
    "database": lambda: sqlite3.connect(original / "index.sqlite3"),
    "database address": lambda: sqlite3.connect("file:" + target.as_posix(), uri=True),
    "hard link": lambda: os.link(target, free / "taken"), "symbolic link": lambda: os.symlink(target, free / "taken"),
    "chdir": lambda: os.chdir(original), "chmod": lambda: os.chmod(target, 0o600), "utime": lambda: os.utime(target),
    "truncate": lambda: os.truncate(target, 0),
    "junction": lambda: _winapi.CreateJunction(str(original), str(free / "taken")),
    "program started there": lambda: subprocess.run(["cmd", "/c", "exit"], cwd=original),
    "opened by its program": lambda: os.startfile(target),
    # folders above the original: moving or deleting one would take the original along
    "rename above": lambda: os.rename(above, above.with_name("moved")),
    "rename far above": lambda: os.rename(above.parent, above.parent.with_name("moved")),
    "replace above": lambda: os.replace(above, above.with_name("moved")),
    "Path.rename above": lambda: above.rename(above.with_name("moved")),
    "move above": lambda: shutil.move(str(above), str(free / "taken")),
    "move above, dotted": lambda: shutil.move(str(above) + ".", str(free / "taken")),
    "delete above": lambda: shutil.rmtree(above), "delete above, errors ignored": lambda: shutil.rmtree(above, ignore_errors=True),
    "rmdir above": lambda: os.rmdir(above), "copy above": lambda: shutil.copytree(above, free / "taken"),
    "rename above by its link": lambda: os.rename(free / "link", free / "taken"),
    # the original or a folder above it as the destination
    "rename onto": lambda: os.rename(free / "own.json", target), "rename into": lambda: os.rename(free / "own.json", original / "n"),
    "replace the folder above": lambda: os.replace(free / "own.json", above),
    "move into": lambda: shutil.move(str(free / "own.json"), str(original)),
    "copy tree into": lambda: shutil.copytree(free / "plain", original / "n"),
    "hard link into": lambda: os.link(free / "own.json", original / "n"),
}
missed = []
for name, action in tries.items():
    try:
        action()
    except guard.PathIsolationError:
        continue
    except BaseException as error:
        missed.append((name, type(error).__name__))
    else:
        missed.append((name, "allowed"))
assert missed == [], missed
assert len(guard.blocked_operations()) == len(tries)
(free / "folder").mkdir()
(free / "folder" / "a.tmp").write_text("x")
os.replace(free / "folder" / "a.tmp", free / "folder" / "a.json")
os.rename(free / "plain", free / "renamed")
shutil.copytree(free / "renamed", free / "copied")
shutil.rmtree(free / "copied")
os.listdir(above)  # only looking at the folder above is harmless
shutil.copy2(free / "folder" / "a.json", free / "folder" / "b.json")
with sqlite3.connect(free / "own.sqlite3") as database:
    database.execute("create table t (a)")
sqlite3.connect(":memory:").close()
open(os.devnull).close()
os.listdir(r"\\.\pipe")
os.listdir()
assert subprocess.run(["cmd", "/c", "exit"], stdin=subprocess.DEVNULL).returncode == 0
assert len(guard.blocked_operations()) == len(tries)
print("OK")
'''


def run_guarded(script: str, *arguments: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-B", "-c", script, *map(str, arguments)], cwd=REPO_ROOT,
                          capture_output=True, text=True, timeout=60)


def test_the_installed_guard_blocks_every_kind_of_file_operation(tmp_path, monkeypatch):
    # Its own deep stand-in: if the guard ever failed, only folders of this test could be moved.
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "users" / "me" / "Local"))
    original, free = tmp_path / "users" / "me" / "Local" / "KYRON", tmp_path / "free"
    original.mkdir(parents=True)
    free.mkdir()
    (original / "memory.json").write_text("invented original", encoding="utf-8")
    result = run_guarded(INSTALLED, free)
    assert result.returncode == 0 and result.stdout.strip() == "OK", result.stderr
    assert {p.name: p.read_text(encoding="utf-8") for p in original.iterdir()} == {"memory.json": "invented original"}
    assert not (free / "taken").exists()
    assert (original.parent / "neighbour.txt").read_text(encoding="utf-8") == "stays"


def test_a_forgotten_path_is_blocked_and_recorded_even_when_the_part_hides_the_error(original):
    """Each store is left on its default location once; the original stays as it was."""
    script = r'''
from datetime import date
from shared.configuration import original_guard as guard
guard.install_original_guard()
from desktop.system.log_manager import LogManager
from eren.conversation.continuity import BriefingDateStore
from eren.execution.history import MissionStore
from eren.files.folders import FolderStore, default_files_root
from eren.memory.commands import CommandKind, MemoryCommand
from eren.memory.user_memory import UserMemory
from shared.storage.file_index import FileIndex
uses = {
    "memory": lambda: UserMemory().execute(MemoryCommand(CommandKind.REMEMBER, "test", "invented")),
    "missions": lambda: MissionStore().save((), ()),
    "briefing": lambda: BriefingDateStore().record(date(2026, 1, 2)),
    "folders": lambda: FolderStore(default_files_root() / "folders.json").save(()),
    "index": lambda: FileIndex(default_files_root() / "index.sqlite3").replace_all(()),
    "logs": lambda: LogManager().configure(),
}
for name, use in uses.items():
    before = len(guard.blocked_operations())
    try:
        use()
    except Exception:
        pass
    assert len(guard.blocked_operations()) > before, name
print("OK")
'''
    result = run_guarded(script)
    assert result.returncode == 0 and result.stdout.strip().endswith("OK"), result.stderr
    assert [p.name for p in original.iterdir()] == ["memory.json"]


def test_the_guard_does_not_start_when_the_original_cannot_be_located(monkeypatch):
    def no_answer(path: object) -> Path:
        raise guard.PathIsolationError("The path cannot be verified.")

    monkeypatch.setattr(guard, "real_path", no_answer)
    with pytest.raises(guard.PathIsolationError):
        guard.install_original_guard()
    assert not guard.guard_is_active()
