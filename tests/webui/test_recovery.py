"""KYRON Web V1, M1 step 5: unexpected errors, abnormal ends, damaged files and the recovery report.

Every start runs in its own process with a temporary runtime folder; all data and all damage is invented.
"""

from __future__ import annotations

import ctypes
import json
import sqlite3
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from datetime import datetime, timezone
from pathlib import Path

import pytest

from eren.core.web_data import Condition, check
from eren.execution.history import MissionStore
from eren.execution.models import MissionSnapshot, MissionStatus
from shared.configuration import experimental_paths
from shared.contracts.files import FileRecord
from shared.storage.file_index import FileIndex
from tests.webui.test_shutdown import HELPERS, in_console, log
from tests.webui.test_startup import PRELUDE, REPO_ROOT, passes, run

DAMAGE = {"cut off": b'{"format": "kyron', "empty": b"", "other text": b"\xff\xfe\x00 invented", "wrong shape": b"[1, 2]"}
NAMES = {"memory": "user_memory.json", "missions": "missions.json", "folders": "files/folders.json",
         "briefing": "briefing.json", "index": "files/index.sqlite3"}
USE = r'''
from tests.eren.core.test_web_composition import ask
def use():
    """A normal session that leaves invented data in every store."""
    core = startup.start()
    ask(core.eren, "remember my test word is invented")
    core.eren.start_briefing()
    core.eren.add_index_folder(sys.argv[2])
    core.eren.reindex_files()
    until = time.monotonic() + 10
    while not core.eren.file_status().indexed:
        assert time.monotonic() < until
        time.sleep(0.01)
    return core
'''


@pytest.fixture
def runtime(tmp_path: Path) -> Path:
    return tmp_path / "runtime"


@pytest.fixture
def used(runtime: Path, tmp_path: Path) -> Path:
    """The runtime folder after one normal session."""
    (tmp_path / "invented").mkdir()
    (tmp_path / "invented" / "one.txt").write_text("invented")
    passes(HELPERS + USE + "report = use().stop()\nassert report.failures == (), report\neverything_released()",
           runtime, tmp_path / "invented")
    return runtime


def damaged(runtime: Path) -> list[Path]:
    folder = runtime / "backups" / "damaged"
    return sorted(folder.iterdir()) if folder.exists() else []


def start_and_stop(runtime: Path) -> str:
    """Start and stop normally; return the recovery report."""
    result = passes("core = startup.start()\nprint(*core.recovery, sep='\\n')\nassert core.stop().failures == ()\n"
                    "everything_released()", runtime)
    return result.stdout.replace("PASSED", "").strip()


# -- checking one file, without changing it ------------------------------------------------------------


@pytest.mark.parametrize("kind", ["memory", "missions", "folders", "briefing", "index"])
def test_a_check_changes_nothing(used, kind):
    path = used / "data" / NAMES[kind]
    good = path.read_bytes()
    assert check(kind, path) is Condition.GOOD and path.read_bytes() == good
    for content in DAMAGE.values():
        if kind == "index" and not content:
            continue  # an empty file is an empty database
        path.write_bytes(content)
        assert check(kind, path) is Condition.DAMAGED, content
        assert path.read_bytes() == content and [p.name for p in path.parent.glob("*.corrupt")] == []
    path.unlink()
    assert check(kind, path) is Condition.MISSING and not path.exists()
    path.mkdir()
    assert check(kind, path) is Condition.UNREADABLE


@pytest.mark.parametrize("kind", ["memory", "missions", "briefing"])
def test_a_file_of_a_newer_version_is_not_damage(used, kind):
    path = used / "data" / NAMES[kind]
    path.write_text(json.dumps({**json.loads(path.read_text(encoding="utf-8")), "format_version": 99}), encoding="utf-8")
    assert check(kind, path) is Condition.NEWER


def test_a_locked_or_half_damaged_index_is_recognised(tmp_path):
    path = tmp_path / "index.sqlite3"
    FileIndex(path).replace_all([FileRecord(f"invented {n}", f"C:/{n}", "C:/", "", 0, 0.0, False) for n in range(5000)])
    with sqlite3.connect(path) as other:
        other.execute("BEGIN EXCLUSIVE")
        assert check("index", path) is Condition.UNREADABLE
    other.close()
    content = bytearray(path.read_bytes())
    content[40960:81920] = b"invented" * 5120  # the start of the file is still a good database
    path.write_bytes(content)
    assert check("index", path) is Condition.DAMAGED
    path.unlink()
    other = sqlite3.connect(path)
    other.execute("CREATE TABLE files (something TEXT)")
    other.close()
    assert check("index", path) is Condition.DAMAGED


# -- a normal end leaves no report ---------------------------------------------------------------------


def test_a_normal_session_keeps_copies_and_reports_nothing(used):
    for kind in ("memory", "missions", "folders", "briefing"):
        path = used / "data" / NAMES[kind]
        assert (used / "backups" / path.name).read_bytes() == path.read_bytes()
    assert (used / "backups" / "settings.json").exists() and damaged(used) == []
    assert list((used / "locks").iterdir()) == []
    assert start_and_stop(used) == ""


# -- damaged files -------------------------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["memory", "missions", "folders", "briefing"])
@pytest.mark.parametrize("damage", list(DAMAGE))
def test_a_damaged_file_is_kept_and_the_last_good_copy_restored(used, kind, damage):
    path = used / "data" / NAMES[kind]
    good = path.read_bytes()
    path.write_bytes(DAMAGE[damage])
    report = start_and_stop(used)
    assert path.read_bytes() == good
    assert [p.read_bytes() for p in damaged(used)] == [DAMAGE[damage]]
    assert "damaged" in report and "restored" in report and damaged(used)[0].name in report and str(used) not in report
    assert start_and_stop(used) == ""


def test_memory_still_answers_after_its_file_was_damaged(used):
    (used / "data" / "user_memory.json").write_text("{damaged")
    passes(HELPERS + USE + 'core = startup.start()\nassert "invented" in ask(core.eren, "what is my test word").message\n'
           "core.stop()", used)


def test_every_damaged_version_is_kept_when_it_happens_again(used):
    path = used / "data" / "missions.json"
    for number in range(3):
        path.write_text(f"{{damaged {number}")
        start_and_stop(used)
    assert sorted(p.read_text() for p in damaged(used)) == ["{damaged 0", "{damaged 1", "{damaged 2"]


@pytest.mark.parametrize("name", ["data/user_memory.json", "data/missions.json", "data/files/folders.json",
                                  "config/settings.json"])
def test_a_missing_file_is_not_restored_because_it_may_have_been_deleted_on_purpose(used, name):
    path = used / name
    if name.endswith("missions.json"):  # something that a new file does not hold
        MissionStore(path).save([], [MissionSnapshot("invented", "Invented mission", MissionStatus.COMPLETED,
                                                     datetime(2026, 1, 1, tzinfo=timezone.utc), ())])
    elif name.endswith("settings.json"):
        path.write_text('{"application_name": "Invented name"}')
    start_and_stop(used)
    good = path.read_bytes()
    path.unlink()
    report = start_and_stop(used)
    kept = list((used / "backups" / "not-restored").iterdir())
    assert not path.exists() or path.read_bytes() != good
    assert [p.read_bytes() for p in kept] == [good] and kept[0].name in report and "not restored" in report
    path.write_text("{damaged") if name.startswith("data") else None  # not even a later damage brings it back
    start_and_stop(used)
    assert not path.exists() or path.read_bytes() != good


@pytest.mark.parametrize("copy", ["missing", "damaged"])
def test_without_a_good_copy_nothing_is_lost_and_the_report_says_so(used, copy):
    for name in ("user_memory.json", "missions.json"):
        (used / "data" / name).write_text("{damaged " + name)
        if copy == "missing":
            (used / "backups" / name).unlink()
        else:
            (used / "backups" / name).write_text("{damaged copy")
    report = start_and_stop(used)
    kept = [p.read_text() for p in damaged(used)]
    # an empty memory would look as if EREN had simply forgotten, so the file stays and memory is refused
    assert (used / "data" / "user_memory.json").read_text() == "{damaged user_memory.json"
    assert "{damaged missions.json" in kept and kept.count("{damaged copy") == (2 if copy == "damaged" else 0)
    assert "no good copy" in report and "memory is switched off" in report
    assert json.loads((used / "data" / "missions.json").read_text())["history"] == []


def test_a_damaged_index_is_kept_and_the_folder_list_stays(used):
    index, folders = used / "data" / "files" / "index.sqlite3", (used / "data" / "files" / "folders.json").read_bytes()
    index.write_bytes(b"invented damage" * 500)
    report = start_and_stop(used)
    assert [p.read_bytes()[:15] for p in damaged(used)] == [b"invented damage"] and "index the folders again" in report
    assert (used / "data" / "files" / "folders.json").read_bytes() == folders


def test_the_journal_of_a_damaged_index_is_never_applied_to_a_new_one(used):
    index = used / "data" / "files" / "index.sqlite3"
    index.write_bytes(b"invented damage" * 500)
    index.with_name("index.sqlite3-journal").write_bytes(b"invented journal")
    start_and_stop(used)  # SQLite itself discards the useless journal when the index is checked
    assert [p.read_bytes()[:15] for p in damaged(used)] == [b"invented damage"]
    assert not index.with_name("index.sqlite3-journal").exists()
    FileIndex(index).replace_all([FileRecord("invented", "C:/invented", "C:/", "", 0, 0.0, False)])
    assert check("index", index) is Condition.GOOD and FileIndex(index).count() == 1


def test_a_file_damaged_while_running_never_replaces_the_good_copy(used):
    path, copy = used / "data" / "user_memory.json", used / "backups" / "user_memory.json"
    good = copy.read_bytes()
    passes("core = startup.start()\n(runtime / 'data' / 'user_memory.json').write_text('{damaged')\n"
           "assert core.stop().failures == ()", used)
    assert copy.read_bytes() == good and path.read_text() == "{damaged"
    assert "restored" in start_and_stop(used) and path.read_bytes() == good


@pytest.mark.parametrize("problem", ["newer", "cannot be read"])
def test_a_file_that_is_not_damaged_but_not_usable_stops_the_start(used, problem):
    path = used / "data" / "missions.json"
    if problem == "newer":
        path.write_text('{"format": "kyron-missions", "format_version": 99, "future": "invented"}')
    else:
        path.unlink()
        path.mkdir()
    before = {p: p.read_bytes() for p in (used / "data").rglob("*") if p.is_file()}
    passes("error = failed()\nassert error.code is ExitCode.FAILED and 'mission list' in str(error), error\n"
           "assert str(runtime) not in str(error) and 'changed' in str(error), error\neverything_released()", used)
    assert {p: p.read_bytes() for p in (used / "data").rglob("*") if p.is_file()} == before and damaged(used) == []


def test_a_damaged_file_that_cannot_be_set_aside_stops_the_start(used):
    path = used / "data" / "missions.json"
    path.write_text("{damaged")
    with path.open():  # another program has it open: Windows refuses to rename it
        passes("error = failed()\nassert error.code is ExitCode.FAILED and 'mission list' in str(error), error", used)
    assert path.read_text() == "{damaged"


@pytest.mark.parametrize("damage", list(DAMAGE))
def test_damaged_settings_stop_the_start_and_name_the_good_copy(used, damage):
    path = used / "config" / "settings.json"
    copy = (used / "backups" / "settings.json").read_bytes()
    path.write_bytes(DAMAGE[damage])
    passes("error = failed()\nassert error.code is ExitCode.FAILED and 'settings file' in str(error)\n"
           r"assert 'backups\\settings.json' in str(error) and str(runtime) not in str(error), error", used)
    assert path.read_bytes() == DAMAGE[damage] and (used / "backups" / "settings.json").read_bytes() == copy


def test_a_stop_inside_the_recovery_is_continued_by_the_next_start(used):
    """The damaged file is already kept, the copy not yet restored: the damaged file must still be there too."""
    path = used / "data" / "user_memory.json"
    good = path.read_bytes()
    path.write_text("{damaged")
    result = run("from webui import recovery\nrecovery._restore = lambda *a: os._exit(9)\nstartup.start()", used)
    assert result.returncode == 9 and path.read_text() == "{damaged"
    report = start_and_stop(used)
    assert path.read_bytes() == good and [p.read_text() for p in damaged(used)] == ["{damaged"]
    assert "not closed properly" in report and "restored" in report


# -- what the user deleted never comes back ------------------------------------------------------------

DELETIONS = {
    "forget": ('assert "forgotten" in ask(core.eren, "forget my test word").message', "data/user_memory.json"),
    "change": ('assert "updated" in ask(core.eren, "remember my test word is new").message', "data/user_memory.json"),
    "remove a folder": ("core.eren.remove_index_folder(sys.argv[2])\nuntil = time.monotonic() + 5\n"
                        "while core.eren.file_status().folders:\n    assert time.monotonic() < until\n"
                        "    time.sleep(0.001)", "data/files/folders.json"),
}


@pytest.mark.parametrize("action", list(DELETIONS))
@pytest.mark.parametrize("then", ["damaged", "intact"])
def test_deleted_data_stays_deleted_after_a_crash_right_afterwards(used, tmp_path, action, then):
    script, name = DELETIONS[action]
    others = {p: p.read_bytes() for p in (used / "backups").iterdir() if p.is_file() and p.name != Path(name).name}
    versions = used / "backups" / "versions"
    crash = run(HELPERS + USE + "core = startup.start()\nuntil = time.monotonic() + 5\n"
                "while not core.eren.file_status().folders:\n    assert time.monotonic() < until\n"
                + ('ask(core.eren, "remember my other word is kept")\n' if "ask(" in script else "") + script + "\nos._exit(9)", used, tmp_path / "invented")
    assert crash.returncode == 9, crash.stderr
    old = b"invented" if name.endswith("folders.json") else b'"invented"'
    assert old not in (used / "backups" / Path(name).name).read_bytes()
    assert name.endswith("folders.json") or not [p for p in versions.iterdir() if old in p.read_bytes()]  # M3
    assert {p: p.read_bytes() for p in others} == others  # byte for byte: unrelated copies are as they were
    if then == "damaged":
        (used / name).write_text("{damaged")
    report = start_and_stop(used)
    assert old not in (used / name).read_bytes()
    assert ("restored" in report) == (then == "damaged")
    if name.endswith("user_memory.json"):
        assert b'"kept"' in (used / name).read_bytes()  # accidental damage is still repaired


def test_a_cancelled_mission_does_not_come_back_as_unfinished(used):
    crash = run(HELPERS + r'''
from eren.planning.plan import Action, Plan, Step
from eren.execution.mission_manager import MissionManager
MissionManager._run = lambda self: None  # the mission stays in the queue
core = startup.start()
manager = core.eren._missions
plan = type("Invented", (), {"goal": "Invented mission", "actions": lambda self: (Action("invented", "open"),)})()
mission = manager.submit(plan)
assert core.eren.cancel_mission(mission)
os._exit(9)
''', used)
    assert crash.returncode == 9, crash.stderr
    (used / "data" / "missions.json").write_text("{damaged")
    report = start_and_stop(used)
    stored = MissionStore(used / "data" / "missions.json").load()
    assert "restored" in report and "unfinished" not in report
    assert [(m.title, m.status) for m in stored.history] == [("Invented mission", MissionStatus.CANCELLED)]


def test_a_crash_inside_a_folder_removal_does_not_leave_its_names_searchable(used, tmp_path):
    crash = run(HELPERS + r'''
core = startup.start()
time.sleep(0.3)
real = os.replace
def replace(source, target):
    if Path(target).name == "folders.json":
        os._exit(9)
    real(source, target)
os.replace = replace
core.eren.remove_index_folder(sys.argv[2])
time.sleep(5)
''', used, tmp_path / "invented")
    assert crash.returncode == 9, crash.stderr
    start_and_stop(used)
    assert FileIndex(used / "data" / "files" / "index.sqlite3").count() == 0


# -- without a good copy -------------------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["missions", "folders", "briefing", "index"])
def test_the_damaged_original_is_moved_untouched_and_the_new_file_is_a_separate_one(used, kind):
    path = used / "data" / NAMES[kind]
    path.write_bytes(DAMAGE["other text"])
    (used / "backups" / path.name).unlink(missing_ok=True)
    before = path.stat()
    start_and_stop(used)
    kept = damaged(used)[0].stat()
    assert (kept.st_ino, kept.st_mtime_ns, kept.st_size) == (before.st_ino, before.st_mtime_ns, before.st_size)
    assert damaged(used)[0].read_bytes() == DAMAGE["other text"]
    if path.exists():
        assert path.stat().st_ino != before.st_ino and check(kind, path) is Condition.GOOD


def test_the_user_is_told_before_eren_gets_an_empty_file(used):
    (used / "data" / "missions.json").write_text("{damaged")
    (used / "backups" / "missions.json").unlink()
    result = in_console(r'''
real = startup.create_web_facade
def create(paths):
    print("EREN IS MADE", paths.missions.exists(), flush=True)
    return real(paths)
startup.create_web_facade = create
when_started(lambda core: core.request_stop())
command()
''', used)
    assert result.returncode == 0, result.stderr
    assert result.stdout.index("starts with an empty one") < result.stdout.index("EREN IS MADE False")
    assert result.stdout.count("Recovery report") == 1


def test_a_report_nobody_saw_is_given_by_the_next_start(used):
    """The program ends after the damaged file was set aside and before the report was shown."""
    (used / "data" / "missions.json").write_text("{damaged")
    (used / "backups" / "missions.json").unlink()
    assert run("startup.start(None, lambda lines: os._exit(9))", used).returncode == 9
    report = start_and_stop(used)
    assert "mission list was damaged" in report and "empty one" in report and damaged(used)[0].name in report
    assert start_and_stop(used) == ""


@pytest.mark.parametrize("place", ["file", "copy"])
@pytest.mark.parametrize("kind, problem", [("memory", "newer"), ("missions", "newer"), ("briefing", "newer"),
                                           ("memory", "locked"), ("missions", "locked"), ("folders", "locked"),
                                           ("briefing", "locked"), ("index", "locked")])
def test_newer_or_unreadable_files_stop_the_start_even_beside_damaged_ones(used, kind, problem, place):
    if kind == "index" and place == "copy":
        return  # there is none
    path = used / "data" / NAMES[kind] if place == "file" else used / "backups" / Path(NAMES[kind]).name
    other = used / "data" / ("missions.json" if kind != "missions" else "briefing.json")
    other.write_text("{damaged")
    if problem == "newer":
        path.write_text(json.dumps({**json.loads(path.read_text(encoding="utf-8")), "format_version": 99}))
    before = {p: p.read_bytes() for folder in ("data", "backups", "config", "locks") for p in (used / folder).rglob("*")
              if p.is_file()}
    with exclusive(path) if problem == "locked" else nullcontext():
        passes("error = failed()\nassert error.code is ExitCode.FAILED and 'Nothing was changed' in str(error), error\n"
               "everything_released()" if problem == "newer" else
               "error = failed()\nassert error.code is ExitCode.FAILED and 'Nothing was changed' in str(error), error", used)
    after = {p: p.read_bytes() for folder in ("data", "backups", "config", "locks") for p in (used / folder).rglob("*")
             if p.is_file()}
    assert after == before


@contextmanager
def exclusive(path: Path) -> Iterator[None]:
    """Hold ``path`` open so that no other program can read it, as some programs do."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.restype = ctypes.c_void_p
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel.CreateFileW(str(path), 0x80000000, 0, None, 3, 0, None)
    assert handle != ctypes.c_void_p(-1).value
    try:
        yield
    finally:
        kernel.CloseHandle(handle)


# -- abnormal ends -------------------------------------------------------------------------------------


@pytest.mark.parametrize("moment, words", [("running", "while it was running"), ("starting", "while it was starting"),
                                           ("stopping", "while it was stopping")])
def test_a_forced_end_is_reported_once_by_the_next_start(used, moment, words):
    script = {"running": "busy_core()\nos._exit(9)",
              "starting": "startup.create_web_facade = lambda paths: os._exit(9)\nstartup.start()",
              "stopping": "core, slow = busy_core()\nthreading.Thread(target=core.stop).start()\ntime.sleep(0.5)\nos._exit(9)",
              }[moment]
    assert run(HELPERS + script, used).returncode == 9
    report = start_and_stop(used)
    assert "not closed properly" in report and words in report, report
    assert start_and_stop(used) == ""


KILLED = PRELUDE + HELPERS + USE + r'''
core = startup.start()
print(os.getpid(), flush=True)
for number in range(100000):
    ask(core.eren, f"remember my counter is {number}")
    print(number, flush=True)
'''


def test_a_killed_program_loses_nothing_that_was_saved(used):
    """Killed from outside by Windows, while EREN saves again and again."""
    child = subprocess.Popen([sys.executable, "-B", "-c", KILLED, str(used)], cwd=REPO_ROOT, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, text=True)
    assert child.stdout is not None
    pid = int(child.stdout.readline())
    for _ in range(20):
        saved = child.stdout.readline().strip()
    subprocess.run(["taskkill", "/F", "/PID", str(pid)], check=True, capture_output=True)
    rest = child.communicate()[0].split()
    result = passes(HELPERS + USE + 'core = startup.start()\nprint(ask(core.eren, "what is my counter").message)\n'
                    "print(*core.recovery)\ncore.stop()", used)
    number = int(result.stdout.split("counter is ")[1].split(".")[0])
    assert number >= int((rest or [saved])[-1]) and "not closed properly" in result.stdout


def test_repeated_crashes_are_counted_and_a_normal_stop_ends_the_count(used):
    for _ in range(3):
        assert run("startup.start()\nos._exit(9)", used).returncode == 9
    assert "3 times in a row" in start_and_stop(used)
    assert start_and_stop(used) == ""


def test_a_crash_during_a_mission_is_reported_and_nothing_is_repeated(used):
    mission = MissionSnapshot(id="invented", title="Invented mission", status=MissionStatus.RUNNING,
                              created_at=datetime(2026, 1, 1, tzinfo=timezone.utc), actions=())
    MissionStore(used / "data" / "missions.json").save([mission], [])
    report = start_and_stop(used)
    stored = MissionStore(used / "data" / "missions.json").load()
    assert "1 unfinished mission" in report and stored.unfinished == () and stored.history[0].interrupted


def test_a_damaged_marker_still_counts_as_an_abnormal_end(used):
    assert run("startup.start()\nos._exit(9)", used).returncode == 9
    (used / "locks" / "session.json").write_text("{damaged")
    assert "not closed properly" in start_and_stop(used)


def test_an_interrupted_index_write_keeps_the_previous_index(used, tmp_path):
    crash = run(HELPERS + r'''
from shared.storage import file_index
real = file_index.sqlite3.connect
def connect(*args, **kwargs):
    connection, steps = real(*args, **kwargs), []
    connection.execute("PRAGMA cache_size = 5")
    def step():
        steps.append(1)
        if len(steps) > 15000 and connection.in_transaction:
            os._exit(9)
    connection.set_progress_handler(step, 1)
    return connection
for n in range(1500):
    (Path(sys.argv[2]) / f"invented {n}.txt").touch()
core = startup.start()
file_index.sqlite3.connect = connect
core.eren.reindex_files()
time.sleep(8)
''', used, tmp_path / "invented")
    assert crash.returncode == 9 and (used / "data" / "files" / "index.sqlite3-journal").exists(), crash.stderr
    report = start_and_stop(used)
    assert "not closed properly" in report and "index" not in report and damaged(used) == []
    assert FileIndex(used / "data" / "files" / "index.sqlite3").count() == 1


# -- unexpected errors ---------------------------------------------------------------------------------


def test_an_error_during_the_start_is_logged_with_its_place_but_not_its_words(used):
    passes('def broken(paths):\n    raise LookupError("private words")\nstartup.create_web_facade = broken\n'
           'error = failed()\nassert "private" not in str(error) and "LookupError" in str(error)\neverything_released()', used)
    assert "LookupError at <string>:" in log(used) and "in broken" in log(used) and "private words" not in log(used)
    assert start_and_stop(used) == ""  # it was a controlled end


def test_a_failed_start_does_not_forget_an_earlier_crash(used):
    assert run("startup.start()\nos._exit(9)", used).returncode == 9
    result = in_console("def broken(paths):\n    raise LookupError\nstartup.create_web_facade = broken\ncommand()", used)
    assert result.returncode == 1 and "not closed properly" in result.stdout + result.stderr
    assert "not closed properly" in start_and_stop(used)


def test_eren_losing_a_part_stops_the_command_in_a_controlled_way(used):
    result = in_console(r'''
def action(core):
    class Broken:
        def handle(self, text):
            raise SystemExit("private words")  # not an Exception: it ends EREN's thread
    core.eren._handler = Broken()
    core.eren.submit(ErenRequest("invented", next(iter(RequestSource))))
when_started(action)
command()
''', used)
    assert result.returncode == 7 and "stopped because of an error" in result.stderr, result.stderr
    assert "private words" not in result.stderr + log(used) and "Traceback" not in result.stderr
    assert "SystemExit at" in log(used) and "KYRON Web core stopped." in log(used)
    assert not (used / "locks" / experimental_paths.LOCK_NAME).exists()
    assert "stopped itself because of an error" in start_and_stop(used)


def test_an_error_in_the_command_itself_also_stops_everything(used):
    result = in_console("def broken(self):\n    raise LookupError('private words')\nstartup.WebCore.wait = broken\ncommand()",
                        used)
    assert result.returncode == 7 and "private words" not in result.stderr + log(used), result.stderr
    assert "LookupError at" in log(used) and "Traceback" not in result.stderr


def test_an_error_in_another_thread_is_logged_and_kyron_web_goes_on(used):
    passes(HELPERS + r'''
hook = threading.excepthook
core = startup.start()
def broken():
    raise LookupError("private words")
thread = threading.Thread(target=broken)
thread.start(); thread.join()
threading.Timer(0.5, core.request_stop).start()
core.wait()
assert core.failure is None and core.stop().failures == () and threading.excepthook is hook
''', used)
    assert "LookupError at" in log(used) and "private words" not in log(used)


def test_a_stop_from_another_thread_is_not_taken_for_an_error(used):
    passes("core = startup.start()\nthreading.Timer(0.3, core.stop).start()\n"
           "threading.Timer(1.5, core.request_stop).start()\ncore.wait()\n"
           "assert core.failure is None and core.stop().failures == ()\neverything_released()", used)


# -- the logs themselves -------------------------------------------------------------------------------


def test_a_log_that_cannot_be_opened_stops_the_start(used):
    (used / "logs" / "kyron.log").unlink()
    (used / "logs" / "kyron.log").mkdir()
    before = {p: p.read_bytes() for p in (used / "data").rglob("*") if p.is_file()}
    passes("error = failed()\nassert error.code is ExitCode.FAILED and 'logs' in str(error), error\neverything_released()",
           used)
    assert {p: p.read_bytes() for p in (used / "data").rglob("*") if p.is_file()} == before


def test_a_log_that_fails_later_is_reported_and_does_not_disturb_eren(used):
    result = passes(HELPERS + USE + r'''
core = startup.start()
class Full:
    def write(self, text): raise OSError("private words")
    def flush(self): raise OSError("private words")
    def tell(self): return 0
    def seek(self, *a): return 0
    def close(self): pass
handler = next(h for h in logging.getLogger().handlers if isinstance(h, logging.FileHandler))
handler.stream.close()
handler.stream = Full()
assert "invented" in ask(core.eren, "what is my test word").message
report = core.stop()
assert report.eren_finished and any("writing the log" in f for f in report.failures), report
''', used)
    assert "private words" not in result.stderr and "Traceback" not in result.stderr


def test_data_that_cannot_be_copied_is_reported_and_the_stop_goes_on(used):
    passes("from webui import recovery\ncore = startup.start()\n"
           "def broken(*a):\n    raise OSError('private words')\nrecovery.write_safely = broken\n"
           "(runtime / 'backups' / 'briefing.json').unlink()\nreport = core.stop()\n"
           "assert report.eren_finished and 'keeping copies of the data (OSError)' in report.failures, report\n"
           "everything_released()", used)


# -- what the user sees --------------------------------------------------------------------------------


def test_the_command_shows_the_recovery_report(used):
    (used / "data" / "missions.json").write_text("{damaged")
    assert run("startup.start()\nos._exit(9)", used).returncode == 9
    (used / "data" / "missions.json").write_text("{damaged")
    result = in_console("when_started(lambda core: core.request_stop())\ncommand()", used)
    assert result.returncode == 0, result.stderr
    assert "Recovery report" in result.stdout and "not closed properly" in result.stdout
    assert "mission list was damaged" in result.stdout and str(used) not in result.stdout
    assert "mission list was damaged" in log(used)
