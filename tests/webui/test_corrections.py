"""KYRON Web V1, M3 corrections: five weaknesses that the final review found, each reproduced from outside.

Everything lies in temporary folders on C:, all data is invented, and every command runs in its own process.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from shared.configuration import folder_permissions as fp
from tests.webui.test_shutdown import log
from tests.webui.test_startup import passes, run
from tests.webui.test_versions import copy, facts, memory, refused, session, store, tool, versions

REAL = "startup.check_folders = check_folders\n"  # the real check of the data folders
TOOL = REAL + "from webui import maintenance\ncode = maintenance.main(sys.argv[2:])\nprint('CODE', code)\neverything_released()"
START = REAL + '''try:
    core = startup.start()
    core.stop()
    print("STARTED")
except StartupError as error:
    assert str(runtime) not in str(error)
    print("REFUSED", error)
everything_released()'''


def command(runtime: Path, *arguments: str) -> str:
    """A maintenance command with every real check; its errors are part of the answer."""
    result = passes(TOOL, runtime, *arguments)
    return result.stdout + result.stderr


def start(runtime: Path) -> str:
    return passes(START, runtime).stdout


def picture(folder: Path) -> dict[str, bytes]:
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*")
            if p.is_file() and "logs" not in p.parts}


@pytest.fixture
def home(tmp_path: Path) -> Path:
    folder = tmp_path / "home"
    (folder / "app").mkdir(parents=True)
    (folder / "app" / "code.py").write_text("invented")
    return folder


@pytest.fixture
def used(home: Path) -> Path:
    """Two facts, and the data folders accepted by the user."""
    runtime = home / "runtime"
    session(runtime, 'ask(core.eren, "remember my hidden pet is zebrafinch")\n'
                     'ask(core.eren, "remember my other word is kept")')
    assert "CODE 0" in command(runtime, "folders", "accept")
    return runtime


@pytest.fixture
def place(tmp_path: Path, used: Path) -> Path:
    """A private backup folder with one real backup."""
    folder = tmp_path / "backups of kyron"
    fp.make_private_folder(folder)
    assert "CODE 0" in command(used, "backup", "folder", str(folder))
    assert "CODE 0" in command(used, "backup", "create")
    return folder


def real_one(place: Path) -> Path:
    return next(p for p in place.iterdir() if "20991231" not in p.name)


# -- 1: only what KYRON Web itself has made is a backup ------------------------------------------------


def fabricated(place: Path, listing: str = "own") -> Path:
    """A complete and consistent backup made by somebody else, with a planted program file."""
    fake = place / "KYRON_WEB_BACKUP_20991231-235959"
    shutil.copytree(real_one(place), fake)
    (fake / "files" / "app" / "planted.py").write_text("planted")
    if listing == "own":
        data = json.loads((fake / "manifest.json").read_bytes())
        body = json.loads(data["list"])
        body["files"]["app/planted.py"] = {"size": 7, "sha256": hashlib.sha256(b"planted").hexdigest(), "mtime": 0,
                                           "marks": 0}
        text = json.dumps(body, sort_keys=True)
        (fake / "manifest.json").write_text(json.dumps({**data, "sha256": hashlib.sha256(text.encode()).hexdigest(),
                                                        "list": text}))
    elif listing == "none":
        (fake / "manifest.json").unlink()
    return fake


@pytest.mark.parametrize("listing", ["own", "that of a real backup", "none"])
def test_a_fabricated_backup_is_never_good_and_never_restored(used, place, tmp_path, listing):
    fake, before = fabricated(place, listing), picture(real_one(place))
    said = command(used, "backup", "list")
    assert "CODE 1" in said and "DAMAGED OR NOT AUTHENTIC" in said and said.count("good") == 1, said
    said = command(used, "backup", "restore", fake.name, str(tmp_path / "back"))
    assert "CODE 1" in said and "Nothing was restored" in said, said
    assert not list(tmp_path.glob("back")) and not list(tmp_path.glob("back.*"))
    assert picture(real_one(place)) == before  # the last good one is as it was, and can still be restored
    assert "CODE 0" in command(used, "backup", "restore", real_one(place).name, str(tmp_path / "back"))


def test_a_backup_that_others_can_change_is_not_trusted(used, place, tmp_path):
    subprocess.run(["icacls", str(real_one(place) / "files" / "app"), "/grant", "*S-1-5-11:(M)"], check=True,
                   capture_output=True)
    assert "CODE 1" in command(used, "backup", "restore", real_one(place).name, str(tmp_path / "back"))
    assert "DAMAGED OR NOT AUTHENTIC" in command(used, "backup", "list")


def test_a_backup_folder_that_others_can_use_is_refused(used, tmp_path):
    folder = tmp_path / "open drive"
    folder.mkdir()
    subprocess.run(["icacls", str(folder), "/grant", "*S-1-5-11:(OI)(CI)(M)"], check=True, capture_output=True)
    said = command(used, "backup", "folder", str(folder))
    assert "CODE 1" in said and "Other accounts" in said
    assert "CODE 0" in command(used, "backup", "folder", str(folder / "kyron"))  # it makes a private one there
    fp.check_private(folder / "kyron")
    assert "CODE 0" in command(used, "backup", "create")
    subprocess.run(["icacls", str(folder / "kyron"), "/grant", "*S-1-5-11:(R)"], check=True, capture_output=True)
    assert "CODE 1" in command(used, "backup", "create") and len(list((folder / "kyron").iterdir())) == 1


def test_a_real_backup_stays_real_under_another_name(used, place, tmp_path):
    one = real_one(place).rename(place / "KYRON_WEB_BACKUP_20200101-000000")
    assert "good" in command(used, "backup", "list")
    assert "CODE 0" in command(used, "backup", "restore", one.name, str(tmp_path / "back"))


def test_the_secret_is_in_no_backup_and_not_readable_in_its_own_file(used, place, home, tmp_path):
    out = tmp_path / "key for the safe.txt"
    assert "CODE 0" in command(used, "backup", "export-key", str(out))
    secret = next(word for word in out.read_text().split() if len(word) == 64)
    for file in (*place.rglob("*"), *home.rglob("*")):
        if file.is_file():
            content = file.read_bytes()
            assert secret.encode() not in content and bytes.fromhex(secret) not in content, file
    assert not [n for n in picture(real_one(place)) if "protection" in n]
    assert secret not in log(used)


def test_without_the_key_nothing_is_trusted_and_the_exported_key_brings_it_back(used, place, home, tmp_path):
    out = tmp_path / "key.txt"
    assert "CODE 0" in command(used, "backup", "export-key", str(out))
    (home / "protection" / "backup-key.sealed").rename(tmp_path / "lost")
    for words in (("restore", real_one(place).name, str(tmp_path / "back")), ("create",), ("folder", str(place))):
        said = command(used, "backup", *words)
        assert "CODE 1" in said and "key" in said, said
    assert len(list(place.iterdir())) == 1  # no new key was made in silence
    assert "CODE 0" in command(used, "backup", "import-key", str(out))
    assert "CODE 0" in command(used, "backup", "restore", real_one(place).name, str(tmp_path / "back"))


@pytest.mark.parametrize("content", [b"", b"{damaged", bytes(300)])
def test_a_damaged_key_file_is_noticed(used, place, home, tmp_path, content):
    (home / "protection" / "backup-key.sealed").write_bytes(content)
    said = command(used, "backup", "create")
    assert "CODE 1" in said and "key" in said and len(list(place.iterdir())) == 1


def test_forgetting_never_writes_into_a_fabricated_backup(used, place):
    fake = fabricated(place)
    before = picture(fake)
    said = session(used, 'print(ask(core.eren, "forget my hidden pet").message)')
    assert "not everywhere" in said and picture(fake) == before
    assert b"zebrafinch" not in b"".join(picture(real_one(place)).values())


# -- 2: a damaged list of forgotten facts --------------------------------------------------------------

DAMAGE = {"cut off": b'{"format": "kyron-forg', "empty": b"", "no text": b"\xff\xfe\x00", "wrong shape": b"[1, 2]"}
FORGET = 'print("ANSWER", ask(core.eren, "forget my hidden pet").message)'


def forgotten(runtime: Path) -> Path:
    return runtime / "data" / "forgotten.json"


def kept_damage(runtime: Path) -> list[bytes]:
    return [p.read_bytes() for p in (runtime / "backups" / "damaged").glob("forgotten-*")]


@pytest.mark.parametrize("damage", list(DAMAGE))
def test_forget_works_with_a_damaged_list_which_is_kept_apart(used, place, damage):
    forgotten(used).write_bytes(DAMAGE[damage])
    said = session(used, FORGET)
    assert "could not save" not in said and "damaged" in said
    assert facts(memory(used)) == {"other word": "kept"}
    assert DAMAGE[damage] in kept_damage(used)
    assert b"zebrafinch" not in b"".join([*picture(used).values(), *picture(place).values()])


def test_a_damaged_list_loses_nothing_while_its_copy_is_good(used, place, tmp_path):
    away = place.rename(tmp_path / "unplugged")
    assert "not everywhere" in session(used, FORGET)
    forgotten(used).write_bytes(b"{damaged")
    away.rename(place)
    session(used)
    assert b"zebrafinch" not in b"".join(picture(place).values()) and kept_damage(used) == [b"{damaged"]


def test_if_the_list_and_its_copy_are_lost_the_doubt_is_said_until_it_is_settled(used, place, tmp_path):
    away = place.rename(tmp_path / "unplugged")
    session(used, FORGET)
    for path in (forgotten(used), used / "backups" / "forgotten.json"):
        path.write_bytes(b"{damaged")
    away.rename(place)
    for _ in range(2):
        assert "may still hold" in session(used)
    said = session(used, 'print("ANSWER", ask(core.eren, "forget my other word").message)')
    assert "not everywhere" in said and facts(memory(used)) == {}
    assert "CODE 1" in tool(used, "backup", "clean")
    assert "CODE 0" in tool(used, "backup", "clean", "unremembered")
    assert "may still hold" not in session(used) and b"zebrafinch" not in b"".join(picture(place).values())


def test_an_incomplete_forget_is_never_called_done(used, place):
    with (real_one(place) / "files" / "runtime" / "data" / "user_memory.json").open("rb"):
        said = session(used, FORGET)
    assert "I've forgotten" not in said and "not everywhere" in said and "tries again" in said
    assert "I've forgotten" not in session(used)
    assert b"zebrafinch" not in b"".join(picture(place).values())


STEPS = r'''
count, stop_at, home = 0, int(sys.argv[2]), str(runtime.parent.parent)
def watch(name):
    real = getattr(os, name)
    def step(*args, **kwargs):
        global count
        if armed and (isinstance(args[0], int) or home in str(args[-1])):
            count += 1
            if count == stop_at:
                os._exit(9)
        return real(*args, **kwargs)
    setattr(os, name, step)
armed = False
for name in ("replace", "rename", "unlink", "remove", "fsync"):
    watch(name)
'''


@pytest.mark.parametrize("before", ["damaged list", "damaged list and copy", "good list"])
def test_forget_may_end_at_any_step_also_with_a_damaged_list(used, place, tmp_path, before):
    if before != "good list":
        session(used, 'ask(core.eren, "forget my unknown word")')
        forgotten(used).write_bytes(b"{damaged")
        if before == "damaged list and copy":
            (used / "backups" / "forgotten.json").write_bytes(b"{damaged")
    script = STEPS + '''from tests.eren.core.test_web_composition import ask
armed = "damaged" in sys.argv[3]
core = startup.start()
armed = True
print(ask(core.eren, "forget my hidden pet").message, flush=True)
armed = False
core.stop()'''

    def die_at(number: int) -> int:
        here = tmp_path / f"at {number}"
        shutil.copytree(used.parent, here / "home", ignore=shutil.ignore_patterns("*.lock"))
        shutil.copytree(place, here / "drive")
        runtime = here / "home" / "runtime"
        (runtime / "config" / "backup.json").write_text(json.dumps({"folders": [str(here / "drive")]}))
        result = run(script, runtime, number, before)
        assert result.returncode in (0, 9), result.stderr
        session(runtime)
        session(runtime)
        held = facts(memory(runtime))
        saved = facts(real_one(here / "drive") / "files" / "runtime" / "data" / "user_memory.json")
        assert held["other word"] == "kept" and saved["other word"] == "kept", number
        assert ("hidden pet" in held) == ("hidden pet" in saved), number  # everywhere, or not begun
        assert "hidden pet" not in held or "forgotten your" not in result.stdout, number
        if "hidden pet" not in held:
            assert b"zebrafinch" not in b"".join(picture(here).values()), number
        assert before == "good list" or b"{damaged" in kept_damage(runtime), number
        return result.returncode

    with ThreadPoolExecutor(6) as pool:  # every step, until the program reaches the end
        codes, first = [], 1
        while not codes or codes[-1] == 9:
            codes += pool.map(die_at, range(first, first + 6))
            first += 6
    assert codes[0] == 9 and codes.count(9) >= 20


# -- 3: the memory and its copy are lost together ------------------------------------------------------


def lose(runtime: Path, how: str) -> None:
    for path in (memory(runtime), copy(runtime)):
        if how == "emptied":
            path.write_bytes(store())
        elif how == "fewer":
            path.write_bytes(store(other_word="kept"))
        elif how == "deleted" or path == copy(runtime):
            path.unlink()
        else:
            path.write_bytes(store())


HOW = ["emptied", "fewer", "deleted", "emptied and the copy deleted"]


@pytest.mark.parametrize("how", HOW)
def test_a_loss_of_memory_and_copy_together_stops_the_start(used, how):
    lose(used, how)
    before = picture(used)
    for _ in range(2):
        said = refused(used)
        assert "missing or changed" in said and "memory restore" in said and "memory accept" in said
        assert picture(used) == before


@pytest.mark.parametrize("how", HOW)
def test_after_the_users_decision_the_facts_are_back(used, how):
    lose(used, how)
    assert "CODE 0" in tool(used, "memory", "restore")
    assert facts(memory(used)) == facts(copy(used)) == {"hidden pet": "zebrafinch", "other word": "kept"}
    assert "missing" not in session(used)


@pytest.mark.parametrize("how", HOW)
def test_an_accepted_loss_is_not_asked_about_again_and_can_still_be_undone(used, how):
    lose(used, how)
    assert "CODE 0" in tool(used, "memory", "accept")
    for _ in range(2):
        assert "missing" not in session(used)
    assert "hidden pet" not in facts(memory(used))
    full = next(p for p in versions(used) if len(facts(p)) == 2)
    assert "CODE 0" in tool(used, "memory", "restore", full.name)
    assert "missing" not in session(used) and len(facts(memory(used))) == 2


def test_new_facts_after_an_accepted_loss_are_protected_again(used):
    lose(used, "emptied")
    tool(used, "memory", "accept")
    session(used, 'ask(core.eren, "remember my late word is newer")')
    lose(used, "emptied")
    assert "missing or changed" in refused(used)


def test_a_memory_that_the_user_has_emptied_is_no_loss(used):
    session(used, 'ask(core.eren, "forget my hidden pet")\nask(core.eren, "forget my other word")')
    for _ in range(2):
        assert "missing" not in session(used)
    assert facts(memory(used)) == {} and versions(used) == []


def test_a_loss_of_both_while_running_is_refused_at_the_next_command(used):
    said = session(used, f'''
for path in ("data", "backups"):
    (runtime / path / "user_memory.json").write_bytes({store()!r})
print(ask(core.eren, "remember my new word is new").message)''')
    assert "missing or changed" in said and "missing or changed" in refused(used)


def test_a_damaged_newest_version_does_not_hide_the_loss(used):
    session(used, 'ask(core.eren, "remember my late word is newer")')
    versions(used)[-1].write_bytes(b"{damaged")
    lose(used, "emptied")
    assert "missing or changed" in refused(used)


# -- 4: the record of the data folders -----------------------------------------------------------------


def record(home: Path) -> Path:
    return home / "protection" / "folders.sealed"


def test_the_very_first_start_waits_for_the_user(home):
    said = start(home / "runtime")
    assert "REFUSED" in said and "folders accept" in said and not (home / "runtime").exists()
    assert "CODE 0" in command(home / "runtime", "folders", "accept")
    assert "STARTED" in start(home / "runtime")


@pytest.mark.parametrize("what", ["record", "record and folder", "whole protection folder and a replaced folder"])
def test_a_missing_record_is_never_made_again_in_silence(used, home, what):
    assert "STARTED" in start(used)
    if "folder" in what:
        used.rename(home.parent / "taken away")
    if "replaced" in what:
        shutil.copytree(home.parent / "taken away", used)
    record(home).unlink()
    if "protection" in what:
        shutil.rmtree(home / "protection")
    for _ in range(2):
        assert "REFUSED" in start(used)
    assert not record(home).exists() and used.exists() == (what != "record and folder")


@pytest.mark.parametrize("place_", ["folders.sealed", ""])
@pytest.mark.parametrize("rule", ["*S-1-5-11:(M)", "*S-1-5-32-545:(R)"])
def test_a_record_that_others_can_use_stops_the_start(used, home, place_, rule):
    assert "STARTED" in start(used)
    target = home / "protection" / place_
    subprocess.run(["icacls", str(target), "/grant", rule], check=True, capture_output=True)
    said = start(used)
    assert "REFUSED" in said and "Other accounts" in said


@pytest.mark.parametrize("forgery", ["plain numbers", "changed", "empty"])
def test_a_forged_or_damaged_record_is_not_believed(used, home, forgery):
    swapped = used / "data"
    swapped.rename(home.parent / "old data")
    shutil.copytree(home.parent / "old data", swapped)
    numbers = {name: [os.stat(used / name).st_dev, os.stat(used / name).st_ino] for name in ("", "config", "data", "backups")}
    sealed = record(home).read_bytes()
    record(home).write_bytes({"plain numbers": json.dumps(numbers).encode(), "empty": b"",
                              "changed": sealed[:-5] + bytes(5)}[forgery])
    said = start(used)
    assert "REFUSED" in said and "damaged or forged" in said


def test_a_replaced_folder_is_used_only_after_the_user_has_looked_and_accepted(used, home):
    (used / "data").rename(home.parent / "old data")
    shutil.copytree(home.parent / "old data", used / "data")
    before = picture(home)
    said = command(used, "folders", "show")
    assert "CODE 0" in said and "another one" in said and "2 facts" in said and "zebrafinch" not in said
    assert picture(home) == before and "REFUSED" in start(used)
    assert "CODE 0" in command(used, "folders", "accept")
    assert "STARTED" in start(used)
    assert len(list((home / "protection").glob("folders-*.old"))) == 1  # the earlier record is kept
    assert "CODE 0" in command(used, "folders", "show")


def test_accepting_the_folders_does_not_accept_open_ones(used, home):
    subprocess.run(["icacls", str(used / "data"), "/grant", "*S-1-5-11:(M)"], check=True, capture_output=True)
    assert "CODE 2" in command(used, "folders", "accept")
