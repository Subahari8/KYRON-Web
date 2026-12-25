"""KYRON Web V1, M1 step 5: a confirmed deletion is final, wherever the program ends.

The crash tests end the program before every single disk step of an operation, one run for each step, so
no moment is left to chance. All data is invented.
"""

from __future__ import annotations

import json
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from eren.execution.history import MissionStore
from eren.execution.models import MissionStatus
from shared.storage.file_index import FileIndex
from tests.webui.test_recovery import USE
from tests.webui.test_shutdown import HELPERS, log
from tests.webui.test_startup import passes, run

STEPS = r'''
armed, count, stop_at = False, 0, int(sys.argv[2])
def watch(name):
    real = getattr(os, name)
    def step(*args, **kwargs):
        global count
        if not armed or isinstance(args[0], (str, os.PathLike)) and str(runtime) not in str(args[-1]):
            return real(*args, **kwargs)
        count += 1
        if count == stop_at:
            os._exit(9)
        result = real(*args, **kwargs)
        print("STEP", name, Path(args[-1]).name if name != "fsync" else "-", flush=True)
        return result
    setattr(os, name, step)
for name in ("replace", "rename", "unlink", "remove", "fsync"):
    watch(name)
core = startup.start()
until = time.monotonic() + 5
while not core.eren.file_status().folders:
    assert time.monotonic() < until
    time.sleep(0.01)
'''
OPERATIONS = {
    "forget": ('armed = True\nassert "forgotten" in ask(core.eren, "forget my hidden pet").message', "user_memory"),
    "change": ('armed = True\nassert "updated" in ask(core.eren, "remember my hidden pet is goldfish").message',
               "user_memory"),
    "remove a folder": ("folder = core.eren.file_status().folders[0]\narmed = True\n"
                        "core.eren.remove_index_folder(folder)\nwhile core.eren.file_status().folders:\n"
                        "    time.sleep(0.005)", "folders"),
    "cancel a mission": (r'''
from eren.planning.plan import Action
from eren.execution.mission_manager import MissionManager
plan = type("Invented", (), {"goal": "Zebrafinch mission", "actions": lambda self: (Action("invented", "open"),)})()
manager = core.eren._missions
manager._state = "stopping"; manager._wake.acquire(); manager._wake.notify_all(); manager._wake.release()
manager._thread.join(5); manager._state = "running"  # nobody works on the queue
mission = manager.submit(plan)
armed = True
assert core.eren.cancel_mission(mission)
''', "missions"),
}


@pytest.fixture
def runtime(tmp_path: Path) -> Path:
    return tmp_path / "runtime"


@pytest.fixture
def used(runtime: Path, tmp_path: Path) -> Path:
    """One normal session, and old recovery files that hold the same data in several states."""
    secret = tmp_path / "zebrafinch folder"
    secret.mkdir()
    (secret / "one.txt").write_text("invented")
    passes(HELPERS + USE + 'core = use()\nask(core.eren, "remember my hidden pet is zebrafinch")\n'
           'ask(core.eren, "remember my other word is kept")\nassert core.stop().failures == ()', runtime, secret)
    memory = (runtime / "data" / "user_memory.json").read_bytes()
    folders = (runtime / "data" / "files" / "folders.json").read_bytes()
    index = (runtime / "data" / "files" / "index.sqlite3").read_bytes()
    damaged, aside = runtime / "backups" / "damaged", runtime / "backups" / "not-restored"
    damaged.mkdir()
    aside.mkdir()
    (damaged / "user_memory-1.json").write_bytes(memory[:-9])
    (damaged / "user_memory-2.json").write_bytes(b"\xff\xfe" + memory.replace(b'"zebrafinch"', b'zebrafinch"'))
    (aside / "user_memory-3.json").write_bytes(memory)
    (damaged / "folders-1.json").write_bytes(folders[:-3])
    (aside / "folders-2.json").write_bytes(folders)
    (damaged / "index-1.sqlite3").write_bytes(b"damage" + index)
    (damaged / "missions-1.json").write_bytes(b'{"unrelated": "invented mission remains')
    (damaged / "briefing-1.json").write_bytes(b"{unrelated")
    return runtime


def holding(runtime: Path, text: bytes) -> list[str]:
    """Every file below the runtime folder that holds ``text``, whatever its name."""
    return sorted(p.relative_to(runtime).as_posix() for p in runtime.rglob("*") if p.is_file()
                  and (text.lower() in p.read_bytes().lower() or text.decode().encode("utf-16-le") in p.read_bytes()))


def kept_in(runtime: Path) -> list[str]:
    """The files that hold the other fact, without the dated versions, whose number depends on the starts."""
    return [name for name in holding(runtime, b'"kept"') if "backups/versions/" not in name]


def unrelated(runtime: Path) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in (runtime / "backups" / "damaged").glob("[bm]*-1.json")}


RESTART = "core = startup.start()\nprint(*core.recovery, sep='\\n')\nassert core.stop().failures == ()\neverything_released()"


# -- the end of the program before every single step ---------------------------------------------------


@pytest.mark.parametrize("operation", list(OPERATIONS))
def test_whatever_step_the_program_dies_at_the_deletion_is_whole_or_was_never_made(used, tmp_path, operation):
    script, stem = OPERATIONS[operation]
    before = unrelated(used)

    def die_at(number: int) -> tuple[int, list[str]]:
        place = tmp_path / f"at {number}" / "runtime"
        shutil.copytree(used, place)
        crash = run(HELPERS + USE + STEPS + script + "\nprint('CONFIRMED', flush=True)\narmed = False\ncore.stop()", place,
                    number)
        assert crash.returncode in (0, 9), crash.stderr
        steps = [line for line in crash.stdout.splitlines() if line.startswith("STEP")]
        recorded = f"STEP replace {stem}.unfinished" in steps
        assert recorded or "CONFIRMED" not in crash.stdout
        for left in (place / "backups").glob(f"{stem}.unfinished*"):  # the record itself, before any restart
            secret = {"folders": b"zebrafinch folder", "user_memory": b"zebrafinch"}.get(stem)
            assert secret is None or secret not in left.read_bytes(), number
        main = place / "data" / ("files/folders.json" if stem == "folders" else f"{stem}.json")
        passes(RESTART, place)
        for damage in (False, True):
            if damage:
                main.write_bytes(b"{damaged")
                passes(RESTART, place)  # the copy is restored: it must not hold more than the file did
            check(operation, place, recorded, number)
        assert unrelated(place) == before
        assert not list(place.rglob("*.unfinished*")) or not recorded
        return crash.returncode, steps

    with ThreadPoolExecutor(6) as pool:
        results, first = [], 1
        while not results or results[-1][0] == 9:
            results += pool.map(die_at, range(first, first + 6))
            first += 6
    longest = max(len(steps) for _, steps in results)
    assert longest >= (10 if stem != "missions" else 6), results[-1]


def check(operation: str, place: Path, recorded: bool, number: int) -> None:
    """``recorded`` is the one deciding step: before it nothing has changed, after it the deletion is made."""
    facts = {f["key"]: f["value"] for f in json.loads((place / "data" / "user_memory.json").read_text())["facts"]}
    assert facts["other word"] == "kept" and facts["test word"] == "invented", number
    if operation in ("forget", "change"):
        assert facts.get("hidden pet") == ("zebrafinch" if not recorded else
                                           "goldfish" if operation == "change" else None), number
        if recorded:
            found = [name for name in holding(place, b"zebrafinch") if "user_memory" in name or name.startswith("logs")]
            assert found == [], (number, found)
            assert len([n for n in holding(place, b'"kept"') if "damaged" in n or "not-restored" in n]) == 3, number
    elif operation == "remove a folder":
        listed = json.loads((place / "data" / "files" / "folders.json").read_text())["folders"]
        assert (listed == []) == recorded, number
        if recorded:
            assert FileIndex(place / "data" / "files" / "index.sqlite3").count() == 0
            found = [n for n in holding(place, b"zebrafinch folder") if "user_memory" not in n]
            assert found == [], (number, found)
    else:
        stored = MissionStore(place / "data" / "missions.json").read()
        assert stored.unfinished == (), number
        if recorded:
            assert [(m.title, m.status) for m in stored.history] == [("Zebrafinch mission", MissionStatus.CANCELLED)], number


def test_a_newer_record_beats_an_older_valid_file_and_an_older_copy_does_not(used):
    """The exact point the Owner named, and its opposite: an older copy beside a newer file."""
    crash = run(HELPERS + USE + r'''
core, real = startup.start(), os.replace
def replace(source, target):
    if Path(target) == runtime / "data" / "user_memory.json":
        os._exit(9)
    real(source, target)
os.replace = replace
ask(core.eren, "forget my hidden pet")
''', used)
    path, copy = used / "data" / "user_memory.json", used / "backups" / "user_memory.json"
    assert crash.returncode == 9 and b"zebrafinch" in path.read_bytes()  # the old file is still valid
    assert "was completed" in passes(RESTART, used).stdout
    assert holding(used, b"hidden pet") == [] and copy.read_bytes() == path.read_bytes()
    older = copy.read_bytes()
    passes(USE + 'import time\ncore = startup.start()\nask(core.eren, "remember my late word is newer")\ncore.stop()', used)
    copy.write_bytes(older)  # valid, but older than the file, and there is no record
    passes(RESTART, used)
    assert b'"newer"' in path.read_bytes() and copy.read_bytes() == path.read_bytes()


# -- old recovery files --------------------------------------------------------------------------------


def test_forgetting_reaches_every_file_at_once_and_leaves_the_rest(used):
    before = unrelated(used)
    result = passes(HELPERS + USE + 'core = startup.start()\nprint(ask(core.eren, "forget my hidden pet").message)\n'
                    "print('NOW', *[p.name for p in runtime.rglob('*') if p.is_file() and p.suffix != '.lock' "
                    "and b'hidden pet' in p.read_bytes()])\n"
                    "core.stop()", used)
    assert "I've forgotten your hidden pet." in result.stdout and "NOW\n" in result.stdout.replace("\r", "")
    assert holding(used, b"hidden pet") == [] and "zebrafinch" not in log(used)
    assert len(kept_in(used)) == 5 and unrelated(used) == before
    assert len([n for n in holding(used, b'"kept"') if "versions" in n]) == 1  # the dated version, cleaned as well (M3)


def test_a_fact_that_only_old_files_still_hold_can_be_forgotten(used):
    for path in (used / "data" / "user_memory.json", used / "backups" / "user_memory.json"):
        data = json.loads(path.read_text())
        data["facts"] = [f for f in data["facts"] if f["key"] != "hidden pet"]
        path.write_text(json.dumps(data))
    # to KYRON Web this is a loss that the user must accept first; the dated versions still hold the fact as well (M3)
    passes("from webui import maintenance\nassert maintenance.main(['memory', 'accept']) == 0", used)
    result = passes(HELPERS + USE + 'core = startup.start()\nprint(ask(core.eren, "forget my hidden pet").message)\n'
                    'print(ask(core.eren, "forget my hidden pet").message)\ncore.stop()', used)
    assert "old recovery files" in result.stdout and result.stdout.count("I don't remember your hidden pet.") == 2
    assert holding(used, b"hidden pet") == [] and len(kept_in(used)) == 5


def test_a_file_in_use_is_purged_later_and_the_user_is_told(used):
    old = used / "backups" / "not-restored" / "user_memory-3.json"
    with old.open("rb"):  # another program has it open: Windows refuses to replace it
        result = passes(HELPERS + USE + 'core = startup.start()\nprint(ask(core.eren, "forget my hidden pet").message)\n'
                        'ask(core.eren, "remember my late word is newer")\nassert core.stop().eren_finished', used)
    assert "I've forgotten" not in result.stdout and "still holds it" in result.stdout  # not done yet, so not said (M3)
    assert "I've removed your hidden pet from my memory, but not everywhere yet." in result.stdout
    assert holding(used, b"hidden pet") == ["backups/not-restored/user_memory-3.json"]
    assert "cleaned" in passes(RESTART, used).stdout
    assert holding(used, b"hidden pet") == [] and b'"newer"' in (used / "data" / "user_memory.json").read_bytes()


def test_a_copy_in_use_is_never_restored_with_the_forgotten_fact(used):
    """The copy cannot be updated, the program is killed, and then the file itself is damaged."""
    copy = used / "backups" / "user_memory.json"
    with copy.open("rb"):
        crash = run(HELPERS + USE + 'core = startup.start()\nprint(ask(core.eren, "forget my hidden pet").message, '
                    "flush=True)\nos._exit(9)", used)
    assert "from my memory, but not everywhere yet" in crash.stdout and b"zebrafinch" in copy.read_bytes()
    (used / "data" / "user_memory.json").write_bytes(b"{damaged")
    with copy.open("rb"):  # still in use: nothing may be restored from it, so the start is refused
        passes("error = failed()\nassert error.code is ExitCode.FAILED and 'in use' in str(error), error", used)
    assert (used / "data" / "user_memory.json").read_bytes() == b"{damaged"
    passes(RESTART, used)
    assert holding(used, b"hidden pet") == [] and b'"kept"' in (used / "data" / "user_memory.json").read_bytes()


def test_a_forget_that_cannot_be_saved_changes_nothing(used):
    before = {p: p.read_bytes() for p in used.rglob("*") if p.is_file() and "logs" not in p.parts}
    with (used / "data" / "user_memory.json").open("rb"):
        result = passes(HELPERS + USE + 'core = startup.start()\nprint(ask(core.eren, "forget my hidden pet").message)\n'
                        "core.stop()", used)
    assert "nothing was changed" in result.stdout
    assert {p: p.read_bytes() for p in used.rglob("*") if p.is_file() and "logs" not in p.parts} == before


def test_forgetting_works_while_memory_is_switched_off(used):
    """Damaged, and no good copy: the damaged file itself still holds the fact."""
    path = used / "data" / "user_memory.json"
    path.write_bytes(path.read_bytes()[:-9])
    (used / "backups" / "user_memory.json").unlink()
    result = passes(HELPERS + USE + 'core = startup.start()\nprint(ask(core.eren, "forget my hidden pet").message)\n'
                    "core.stop()", used)
    assert "damaged" in result.stdout and "Every readable trace" in result.stdout
    assert holding(used, b"hidden pet") == [] and b'"kept"' in path.read_bytes()


def test_a_damaged_record_is_kept_apart_and_can_still_be_purged(used):
    (used / "backups" / "user_memory.unfinished").write_bytes(b'{"content": "hidden pet zebrafinch')
    assert "record" in passes(RESTART, used).stdout
    assert [p.suffix for p in (used / "backups" / "damaged").glob("user_memory-20*")] == [".unfinished"]
    passes(HELPERS + USE + 'core = startup.start()\nask(core.eren, "forget my hidden pet")\ncore.stop()', used)
    assert holding(used, b"zebrafinch") == [n for n in holding(used, b"zebrafinch folder")]


def test_a_file_deleted_by_hand_after_a_crash_is_not_brought_back_by_the_record(used):
    crash = run(HELPERS + USE + r'''
core, real = startup.start(), os.replace
def replace(source, target):
    if Path(target) == runtime / "data" / "user_memory.json":
        os._exit(9)
    real(source, target)
os.replace = replace
ask(core.eren, "remember my late word is newer")
''', used)
    assert crash.returncode == 9 and (used / "backups" / "user_memory.unfinished").exists()
    (used / "data" / "user_memory.json").unlink()
    assert "not restored" in passes(RESTART, used).stdout
    assert not (used / "data" / "user_memory.json").exists()


def test_removed_names_do_not_stay_in_the_free_space_of_the_index(used):
    passes(HELPERS + STEPS + OPERATIONS["remove a folder"][0] + "\ncore.stop()", used, 0)
    assert b"one.txt" not in (used / "data" / "files" / "index.sqlite3").read_bytes()
