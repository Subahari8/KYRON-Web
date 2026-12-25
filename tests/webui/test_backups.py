"""KYRON Web V1, M3: backups that are compared, restored and cleaned. Everything lies in temporary folders on C:."""

from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from eren.core.web_backups import ManagedBackups
from shared.configuration import folder_permissions as fp
from shared.configuration.experimental_paths import ExperimentalPaths
from shared.storage import backup
from tests.webui.test_shutdown import log
from tests.webui.test_startup import PRELUDE, passes, run
from tests.webui.test_versions import facts, session, store, tool

HIDDEN = b"zebrafinch"
KEY = bytes(range(32))  # of the backups that a test makes itself
REAL = "startup.check_folders = check_folders\n"  # the real check of the data folders


# -- one folder: make, compare, restore ----------------------------------------------------------------


@pytest.fixture
def source(tmp_path: Path) -> Path:
    root = tmp_path / "source"
    (root / "a" / "deep").mkdir(parents=True)
    (root / "empty folder").mkdir()
    (root / "left out").mkdir()
    (root / "left out" / "x.txt").write_text("never copied")
    (root / "a" / "one.txt").write_text("invented one")
    (root / "a" / "deep" / "read only.bin").write_bytes(bytes(range(256)) * 9000)
    (root / "\u00e4 \u4e2d.txt").write_text("invented name")
    (root / "nothing.txt").write_bytes(b"")
    os.utime(root / "a" / "one.txt", ns=(10**18, 10**18))
    os.utime(root / "empty folder", ns=(2 * 10**18, 2 * 10**18))
    os.chmod(root / "a" / "deep" / "read only.bin", stat.S_IREAD)
    subprocess.run(["attrib", "+h", str(root / "a")], check=True)
    return root


@pytest.fixture
def place(tmp_path: Path) -> Path:
    """A private backup folder on something that, like a second drive, is open to other accounts."""
    drive = tmp_path / "drive"
    drive.mkdir()
    subprocess.run(["icacls", str(drive), "/grant", "*S-1-5-11:(OI)(CI)(M)"], check=True, capture_output=True)
    fp.make_private_folder(drive / "kyron")
    return drive / "kyron"


def without(name: str) -> bool:
    return name == "left out"


def picture(root: Path) -> dict[str, tuple]:
    """Everything that a copy must have as well."""
    found = {}
    for path in [root, *root.rglob("*")]:
        info, name = path.stat(), path.relative_to(root).as_posix()
        if not name.startswith("left out"):
            found[name] = (path.read_bytes() if path.is_file() else None, info.st_mtime_ns,
                           info.st_file_attributes & (stat.FILE_ATTRIBUTE_READONLY | stat.FILE_ATTRIBUTE_HIDDEN))
    return found


def test_a_backup_and_its_restore_are_exact_and_private(source, place, tmp_path):
    made = backup.create(source, place, without, KEY)
    assert backup.verify(made, KEY) == [] and backup.find(place) == [made]
    fp.check_private(made)  # although the folder above is open
    backup.restore(made, tmp_path / "back", KEY)
    fp.check_private(tmp_path / "back")
    wanted = picture(source)
    back = picture(tmp_path / "back")
    assert back == wanted and picture(made / "files") == wanted


@pytest.mark.parametrize("damage", ["changed", "same length", "missing", "added", "list", "no list", "folder", "leads out"])
def test_every_kind_of_damage_is_found_and_never_restored(source, place, tmp_path, damage):
    made = backup.create(source, place, without, KEY)
    one, listing = made / "files" / "a" / "one.txt", made / "manifest.json"
    if damage == "changed":
        one.write_text("other")
    elif damage == "same length":
        one.write_text("invented 0ne")
    elif damage == "missing":
        one.unlink()
    elif damage == "added":
        (made / "files" / "new.txt").write_text("x")
    elif damage == "folder":
        (made / "files" / "empty folder").rmdir()
    elif damage == "no list":
        listing.unlink()
    elif damage == "leads out":
        body = json.loads(json.loads(listing.read_text())["list"])
        body["files"]["../outside.txt"] = body["files"]["a/one.txt"]
        backup._write_manifest(made, body, KEY)
    else:
        listing.write_bytes(listing.read_bytes().replace(b"one.txt", b"two.txt"))
    assert backup.verify(made, KEY)
    with pytest.raises(backup.BackupError):
        backup.restore(made, tmp_path / "back", KEY)
    assert not list(tmp_path.glob("back*"))


def test_a_failed_backup_leaves_nothing_and_touches_no_earlier_one(source, place, monkeypatch):
    good = backup.create(source, place, without, KEY)
    before = picture(good)
    real, count = os.fsync, 0

    def full(file: int) -> None:
        nonlocal count
        count += 1
        if count == 3:
            raise OSError(28, "invented: the drive is full")
        real(file)
    monkeypatch.setattr(os, "fsync", full)
    with pytest.raises(backup.BackupError):
        backup.create(source, place, without, KEY)
    assert list(place.iterdir()) == [good] and picture(good) == before


def test_a_copy_that_is_not_exact_is_not_accepted(source, place, monkeypatch):
    real = backup._copy

    def careless(*arguments):
        entries = real(*arguments)
        (arguments[1] / "nothing.txt").write_text("not what was read")
        return entries
    monkeypatch.setattr(backup, "_copy", careless)
    with pytest.raises(backup.BackupError, match="not exact"):
        backup.create(source, place, without, KEY)
    assert list(place.iterdir()) == []


def test_a_restore_that_is_not_exact_leaves_nothing(source, place, tmp_path, monkeypatch):
    made = backup.create(source, place, without, KEY)
    real = backup._copy

    def careless(*arguments):
        real(*arguments)
        (arguments[1] / "nothing.txt").write_text("not what was read")
    monkeypatch.setattr(backup, "_copy", careless)
    with pytest.raises(backup.BackupError, match="not exact"):
        backup.restore(made, tmp_path / "back", KEY)
    assert not list(tmp_path.glob("back*"))


def test_a_restore_never_writes_over_anything(source, place, tmp_path):
    made = backup.create(source, place, without, KEY)
    (tmp_path / "back").mkdir()
    with pytest.raises(backup.BackupError, match="exists"):
        backup.restore(made, tmp_path / "back", KEY)
    assert list((tmp_path / "back").iterdir()) == []


def test_a_file_that_changes_meanwhile_stops_the_backup(source, place, monkeypatch):
    real = os.fsync

    def change(file: int) -> None:
        real(file)
        (source / "a" / "one.txt").write_text("changed meanwhile and longer")
    monkeypatch.setattr(os, "fsync", change)
    monkeypatch.setattr(backup, "write_safely", lambda *_: None)
    with pytest.raises(backup.BackupError, match="changed while"):
        backup.create(source, place, lambda name: name not in ("a", "a/one.txt"), KEY)
    assert list(place.iterdir()) == []


@pytest.mark.parametrize("where", ["missing", "inside", "around", "itself"])
def test_a_wrong_backup_folder_is_refused(source, tmp_path, where):
    folder = {"missing": tmp_path / "none", "inside": source / "a", "around": tmp_path, "itself": source}[where]
    with pytest.raises(backup.BackupError):
        backup.create(source, folder, without, KEY)


def test_a_link_is_refused_and_not_followed(source, place, tmp_path):
    subprocess.run(["cmd", "/c", "mklink", "/J", str(source / "link"), str(tmp_path)], check=True, capture_output=True)
    with pytest.raises(backup.BackupError, match="link"):
        backup.create(source, place, without, KEY)
    assert list(place.iterdir()) == []


def test_only_kyron_webs_own_backups_are_found_or_removed(source, place):
    for name in ("KYRON_WEB_SEVEN_WORKSPACES_2026-12-25", "KYRON_WEB_BACKUP_other", "holiday.incomplete",
                 "KYRON_WEB_BACKUP_20260101-000000 (2)"):
        (place / name).mkdir()
        (place / name / "keep.txt").write_text("keep")
    (place / "KYRON_WEB_BACKUP_20260101-000000.incomplete").mkdir()
    made = backup.create(source, place, without, KEY)
    assert backup.find(place) == [made]
    assert len(list(place.glob("*/keep.txt"))) == 4 and not list(place.glob("*000000.incomplete"))


def test_two_backups_at_once_get_their_own_names(source, place):
    names = {backup.create(source, place, without, KEY).name for _ in range(3)}
    assert len(names) == 3 and [p.name for p in backup.find(place)][0] == max(names, key=backup._order)


# -- KYRON Web's own data ------------------------------------------------------------------------------


@pytest.fixture
def runtime(tmp_path: Path) -> Path:
    home = tmp_path / "home"
    (home / "app" / ".venv").mkdir(parents=True)
    (home / "app" / ".venv" / "big.txt").write_text("can be made again")
    (home / "app" / "code.py").write_text("invented")
    return home / "runtime"


@pytest.fixture
def used(runtime: Path, place: Path) -> Path:
    """Two facts and a chosen backup folder."""
    session(runtime, 'ask(core.eren, "remember my hidden pet is zebrafinch")\n'
                     'ask(core.eren, "remember my other word is kept")')
    assert "CODE 0" in tool(runtime, "backup", "folder", str(place))
    return runtime


def made(used: Path, place: Path) -> Path:
    assert "CODE 0" in tool(used, "backup", "create")
    return backup.find(place)[0]


def holding(place: Path) -> list[str]:
    return [p.as_posix() for p in place.rglob("*") if p.is_file() and HIDDEN in p.read_bytes()]


def problems(runtime: Path, one: Path) -> list[str]:
    """What is wrong with a backup that KYRON Web has made, by its own key."""
    return backup.verify(one, ManagedBackups(ExperimentalPaths(runtime)).key())


def memory_in(one: Path) -> Path:
    return one / "files" / "runtime" / "data" / "user_memory.json"


def test_a_backup_holds_the_program_and_the_data_but_no_recovery_files_or_logs(used, place):
    one = made(used, place)
    names = {p.relative_to(one / "files").as_posix() for p in (one / "files").rglob("*") if p.is_file()}
    assert {"app/code.py", "runtime/data/user_memory.json", "runtime/data/missions.json",
            "runtime/config/settings.json"} <= names
    assert not [n for n in names if ".venv" in n or n.startswith(("runtime/logs", "runtime/backups", "runtime/locks"))]
    assert "good" in tool(used, "backup", "list")


def test_nothing_is_backed_up_before_a_folder_is_chosen(runtime, place):
    session(runtime)
    assert "CODE 1" in tool(runtime, "backup", "create") and list(place.iterdir()) == []


def test_a_restored_copy_has_the_same_facts(used, place, tmp_path):
    one = made(used, place)
    assert "CODE 0" in tool(used, "backup", "restore", one.name, str(tmp_path / "back"))
    assert facts(tmp_path / "back" / "runtime" / "data" / "user_memory.json") == {"hidden pet": "zebrafinch",
                                                                                    "other word": "kept"}
    assert (tmp_path / "back" / "app" / "code.py").read_text() == "invented"


def test_forgetting_reaches_every_backup_and_leaves_the_rest(used, place):
    first, second = made(used, place), made(used, place)
    assert first != second and len(holding(place)) == 2
    said = session(used, 'print(ask(core.eren, "forget my hidden pet").message)')
    assert "I've forgotten your hidden pet." in said and "may still" not in said
    assert holding(place) == [] and holding(used) == []
    for one in (first, second):
        assert facts(memory_in(one)) == {"other word": "kept"} and problems(used, one) == []
        assert (one / "files" / "app" / "code.py").read_text() == "invented"
    for text in [p.read_bytes() for p in (*used.rglob("*"), *place.rglob("*")) if p.is_file()]:
        assert b"hidden pet" not in text  # not even its name, also not in the list of what was forgotten


def test_an_unreachable_backup_is_admitted_and_cleaned_when_it_is_back(used, place):
    one = made(used, place)
    away = place.rename(place.with_name("unplugged"))
    said = session(used, 'print(ask(core.eren, "forget my hidden pet").message)')
    assert "I've forgotten" not in said and "not everywhere yet. A backup may still hold it" in said
    assert "may still hold forgotten data" in session(used) and "CODE 1" in tool(used, "backup", "clean")
    away.rename(place)
    assert holding(place) != []
    assert "removed from backups" in session(used)
    assert holding(place) == [] and problems(used, one) == [] and "backup" not in session(used)


def test_a_backup_in_use_is_admitted_too(used, place):
    one = made(used, place)
    with memory_in(one).open("rb"):
        assert "may still hold it" in session(used, 'print(ask(core.eren, "forget my hidden pet").message)')
    assert "CODE 0" in tool(used, "backup", "clean") and holding(place) == [] and problems(used, one) == []


def test_what_the_user_tells_eren_again_is_kept_in_later_backups(used, place):
    first = made(used, place)
    session(used, 'ask(core.eren, "forget my hidden pet")\nask(core.eren, "remember my hidden pet is goldfish")')
    second = made(used, place)
    session(used, 'ask(core.eren, "forget my other word")')
    assert facts(memory_in(first)) == {} and facts(memory_in(second)) == {"hidden pet": "goldfish"}


def test_a_fact_that_only_a_backup_holds_can_be_forgotten(used, place, tmp_path):
    one = made(used, place)
    memory, copy = used / "data" / "user_memory.json", used / "backups" / "user_memory.json"
    for path in (memory, copy):
        path.write_bytes(store(other_word="kept"))
    shutil.rmtree(used / "backups" / "versions")
    said = session(used, 'print(ask(core.eren, "forget my hidden pet").message)')
    assert "It was still in a backup and has been removed there." in said and holding(place) == []
    assert facts(memory_in(one)) == {"other word": "kept"}


def test_a_damaged_memory_in_a_backup_is_cleaned_and_stays_recognisable_as_damaged(used, place):
    one = made(used, place)
    memory_in(one).write_bytes(memory_in(one).read_bytes()[:-9])
    said = session(used, 'print(ask(core.eren, "forget my hidden pet").message)')
    assert "may still" not in said and holding(place) == [] and b"kept" in memory_in(one).read_bytes()
    assert problems(used, one)


def test_an_old_copy_from_elsewhere_is_cleaned_when_it_is_restored(used, place, tmp_path):
    one = made(used, place)
    shutil.copytree(one, tmp_path / "old copy")
    session(used, 'ask(core.eren, "forget my hidden pet")')
    shutil.rmtree(one)
    shutil.copytree(tmp_path / "old copy", one)  # put back by hand, with the forgotten fact
    assert holding(place) != []
    assert "CODE 0" in tool(used, "backup", "restore", one.name, str(tmp_path / "back"))
    assert holding(tmp_path / "back") == []
    assert facts(tmp_path / "back" / "runtime" / "data" / "user_memory.json") == {"other word": "kept"}


def test_an_interrupted_backup_is_removed_when_something_is_forgotten(used, place):
    one = made(used, place)
    one.rename(place / "KYRON_WEB_BACKUP_20260101-000000.incomplete")
    session(used, 'ask(core.eren, "forget my hidden pet")')
    assert list(place.iterdir()) == []


def test_a_forget_that_cannot_be_saved_leaves_the_backups_alone(used, place):
    made(used, place)
    with (used / "data" / "user_memory.json").open("rb"):
        said = session(used, 'print(ask(core.eren, "forget my hidden pet").message)')
    assert "nothing was changed" in said and len(holding(place)) == 1
    session(used)
    assert len(holding(place)) == 1


def test_a_damaged_list_of_forgotten_facts_is_admitted(used, place):
    made(used, place)
    (used / "data" / "forgotten.json").write_text("{damaged")
    assert "list of forgotten facts was damaged" in session(used)
    # nothing in the backup is unknown to EREN now, so there is no doubt that nothing forgotten is left in it
    assert "damaged" not in session(used) and "CODE 0" in tool(used, "backup", "clean")


def test_nothing_personal_reaches_the_log(used, place):
    made(used, place)
    session(used, 'ask(core.eren, "forget my hidden pet")')
    text = log(used)
    assert "zebrafinch" not in text and "hidden pet" not in text and str(place) not in text


STEPS = r'''
count, stop_at, place = 0, int(sys.argv[2]), sys.argv[3]
def watch(name):
    real = getattr(os, name)
    def step(*args, **kwargs):
        global count
        if armed and (isinstance(args[0], int) or str(runtime) in str(args[-1]) or place in str(args[-1])):
            count += 1
            if count == stop_at:
                os._exit(9)
        return real(*args, **kwargs)
    setattr(os, name, step)
armed = False
for name in ("replace", "rename", "unlink", "remove", "fsync"):
    watch(name)
from tests.eren.core.test_web_composition import ask
core = startup.start()
armed = True
assert "forgotten" in ask(core.eren, "forget my hidden pet").message
armed = False
core.stop()
'''


def test_the_program_may_end_at_any_step_of_forgetting_and_the_next_start_finishes(used, place, tmp_path):
    made(used, place)

    def die_at(number: int) -> int:
        here = tmp_path / f"at {number}"
        shutil.copytree(used, here / "runtime", ignore=shutil.ignore_patterns("*.lock"))
        shutil.copytree(place, here / "drive")
        shutil.copytree(used.parent / "protection", here / "protection")
        setting = here / "runtime" / "config" / "backup.json"
        setting.write_text(json.dumps({"folders": [str(here / "drive")]}))
        result = run(STEPS, here / "runtime", number, here / "drive")
        assert result.returncode in (0, 9), result.stderr
        session(here / "runtime")
        left = holding(here / "runtime"), holding(here / "drive")
        remembered = facts(here / "runtime" / "data" / "user_memory.json")
        assert remembered["other word"] == "kept"
        one = backup.find(here / "drive")[0]
        assert facts(memory_in(one))["other word"] == "kept" and problems(used, one) == [], number
        if "hidden pet" not in remembered:
            assert left == ([], []), number
        return result.returncode

    with ThreadPoolExecutor(6) as pool:  # every step, until the program reaches the end
        codes, first = [], 1
        while not codes or codes[-1] == 9:
            codes += pool.map(die_at, range(first, first + 6))
            first += 6
    assert codes[0] == 9 and codes.count(9) >= 20


def test_the_program_may_end_at_any_step_of_a_backup(used, place, tmp_path):
    good, key = made(used, place), ManagedBackups(ExperimentalPaths(used)).key().hex()

    def die_at(number: int) -> int:
        here = tmp_path / f"at {number}"
        shutil.copytree(place, here)
        script = STEPS.split("armed = False\nfor")[0] + "armed = True\nfor" + STEPS.split("armed = False\nfor")[1].split(
            "from tests")[0] + "from shared.storage import backup\nbackup.create(Path(sys.argv[4]), Path(place), lambda n: False, "
        script += "bytes.fromhex(sys.argv[5]))"
        result = run(script, tmp_path / "unused", number, here, used / "data", key)
        assert result.returncode in (0, 9), result.stderr
        found = backup.find(here)
        assert here / good.name in found and all(problems(used, one) == [] for one in found), number
        return result.returncode

    with ThreadPoolExecutor(4) as pool:
        codes = list(pool.map(die_at, range(1, 25)))
    assert codes[0] == 9 and codes[-1] == 0


def test_another_copy_of_the_program_cannot_use_the_maintenance(used):
    script = PRELUDE.replace("startup.APP_FOLDER = Path.cwd()", "startup.APP_FOLDER = Path(r'C:\\invented')")
    result = subprocess.run([sys.executable, "-B", "-c", script + "from webui import maintenance\n"
                             "sys.exit(maintenance.main(['memory', 'accept']))", str(used)], capture_output=True, text=True)
    assert result.returncode == 2 and "own folder" in result.stderr


def test_replaced_data_folders_are_used_only_after_the_user_accepts_them(used):
    assert "CODE 0" in tool(used, "folders", "accept")
    data = used / "data"
    shutil.copytree(data, used.parent / "aside")
    shutil.rmtree(data)
    shutil.copytree(used.parent / "aside", data)
    shutil.rmtree(used.parent / "aside")
    passes(REAL + "error = failed()\nassert 'not the one' in str(error), error", used)
    assert "CODE 0" in tool(used, "folders", "accept")
    passes(REAL + "startup.start().stop()", used)
