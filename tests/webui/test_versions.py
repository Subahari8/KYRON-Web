"""KYRON Web V1, M3: dated versions of the memory file, and facts that disappear outside KYRON Web.

All data is invented; every start and every maintenance command runs in its own process.
"""

from __future__ import annotations

import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from eren.core.web_data import protected_files
from eren.memory.user_memory import Fact, lost_facts, store_content
from shared.configuration.experimental_paths import ExperimentalPaths
from shared.storage.safe_file import VERSIONS, VERSIONS_DAYS, VERSIONS_NEWEST
from tests.webui.test_shutdown import HELPERS, log
from tests.webui.test_startup import passes, run

ASK = HELPERS + "from tests.eren.core.test_web_composition import ask\n"
SESSION = "core = startup.start()\nprint(*core.recovery, sep='\\n')\n{}\nassert core.stop().failures == ()\n"
TOOL = "from webui import maintenance\ncode = maintenance.main(sys.argv[2:])\nprint('CODE', code)\neverything_released()"


@pytest.fixture
def runtime(tmp_path: Path) -> Path:
    return tmp_path / "runtime"


@pytest.fixture
def used(runtime: Path) -> Path:
    """Three sessions, each with one more invented fact."""
    for key, value in (("hidden pet", "zebrafinch"), ("other word", "kept"), ("late word", "newer")):
        session(runtime, f'ask(core.eren, "remember my {key} is {value}")')
    return runtime


def session(runtime: Path, work: str = "") -> str:
    return passes(ASK + SESSION.format(work), runtime).stdout


def refused(runtime: Path) -> str:
    return passes("error = failed()\nassert error.code is ExitCode.FAILED, error\nassert str(runtime) not in str(error)\n"
                  "print(error)\neverything_released()", runtime).stdout


def tool(runtime: Path, *arguments: str) -> str:
    return passes(TOOL, runtime, *arguments).stdout


def versions(runtime: Path) -> list[Path]:
    """Every file there, the oldest first; two of one second differ by a number at the end."""
    def order(file: Path) -> tuple[str, int]:
        _, day, second, *number = file.stem.split("-")
        return day + second, int(number[0]) if number else 1
    return sorted((runtime / "backups" / VERSIONS).glob("*"), key=order)


def facts(path: Path) -> dict[str, str]:
    return {fact["key"]: fact["value"] for fact in json.loads(path.read_text("utf-8"))["facts"]}


def store(**values: str) -> bytes:
    return store_content([Fact(key.replace("_", " "), value) for key, value in values.items()])


def memory(runtime: Path) -> Path:
    return runtime / "data" / "user_memory.json"


def copy(runtime: Path) -> Path:
    return runtime / "backups" / "user_memory.json"


# -- keeping -------------------------------------------------------------------------------------------


def test_every_changed_state_is_kept_once_and_an_empty_one_never(runtime):
    session(runtime)
    assert versions(runtime) == []
    session(runtime, 'ask(core.eren, "remember my other word is kept")')
    session(runtime)
    session(runtime)
    assert [facts(p) for p in versions(runtime)] == [{"other word": "kept"}]


def make_versions(runtime: Path, times: list[datetime]) -> None:
    folder = runtime / "backups" / VERSIONS
    folder.mkdir(parents=True, exist_ok=True)
    for number, moment in enumerate(times):
        (folder / f"user_memory-{moment:%Y%m%d-%H%M%S}.json").write_bytes(store(number=str(number)))


def test_the_number_of_versions_is_limited_by_count_and_age(tmp_path):
    paths = ExperimentalPaths(tmp_path / "runtime")
    now = datetime.now()
    today = [now - timedelta(minutes=5 * n) for n in range(30)]
    daily = [now - timedelta(days=day, minutes=minute) for day in range(1, 60) for minute in (0, 1, 2)]
    make_versions(paths.runtime, today + daily)
    protected_files(paths)["memory"].keep_version(store(newest="x"))
    kept = versions(paths.runtime)
    assert facts(kept[-1]) == {"newest": "x"}
    assert VERSIONS_NEWEST < len(kept) <= VERSIONS_NEWEST + VERSIONS_DAYS
    oldest = min(datetime.strptime(p.stem.removeprefix("user_memory-")[:8], "%Y%m%d") for p in kept)
    assert now - timedelta(days=VERSIONS_DAYS + 1) <= oldest <= now - timedelta(days=VERSIONS_DAYS - 2)
    for _ in range(5):
        protected_files(paths)["memory"].keep_version(store(newest="x"))
    assert versions(paths.runtime) == kept


def test_the_newest_versions_stay_however_old_they_are(tmp_path):
    paths = ExperimentalPaths(tmp_path / "runtime")
    old = datetime.now() - timedelta(days=500)
    make_versions(paths.runtime, [old - timedelta(days=n) for n in range(20)])
    protected_files(paths)["memory"].keep_version(store(newest="x"))
    assert len(versions(paths.runtime)) == VERSIONS_NEWEST


def test_two_versions_in_one_second_do_not_replace_each_other(tmp_path):
    paths = ExperimentalPaths(tmp_path / "runtime")
    paths.backups.mkdir(parents=True)
    file = protected_files(paths)["memory"]
    for number in range(4):
        file.keep_version(store(number=str(number)))
    assert [facts(p)["number"] for p in file.versions()] == ["3", "2", "1", "0"]


def test_what_is_lost_is_counted_exactly():
    before = store(one="1", two="2", three="3")
    assert lost_facts(before, before) == 0 and lost_facts(store(), before) == 0
    assert lost_facts(before, store(one="1", two="changed")) == 2 and lost_facts(before, store()) == 3
    assert lost_facts(b"{damaged", store()) == 0 and lost_facts(before, b"{damaged") == 0


# -- facts that disappear outside KYRON Web ------------------------------------------------------------

LOSSES = {"emptied": store(), "one fact less": store(hidden_pet="zebrafinch", other_word="kept"),
          "a changed value": store(hidden_pet="zebrafinch", other_word="kept", late_word="else"),
          "less but also something new": store(new_word="new")}


@pytest.mark.parametrize("loss", list(LOSSES))
def test_a_loss_stops_the_start_and_no_copy_is_replaced(used, loss):
    memory(used).write_bytes(LOSSES[loss])
    before = {p: p.read_bytes() for p in used.rglob("*") if p.is_file() and "logs" not in p.parts}
    for _ in range(2):  # asking again changes nothing
        said = refused(used)
        assert "missing or changed" in said and "maintenance memory" in said and "zebrafinch" not in said
        assert {p: p.read_bytes() for p in used.rglob("*") if p.is_file() and "logs" not in p.parts} == before


@pytest.mark.parametrize("loss", list(LOSSES))
def test_the_lost_facts_come_back_and_new_ones_stay(used, loss):
    new = facts_of(LOSSES[loss])
    memory(used).write_bytes(LOSSES[loss])
    assert "CODE 0" in tool(used, "memory", "restore")
    wanted = {**new, "hidden pet": "zebrafinch", "other word": "kept", "late word": "newer"}
    assert facts(memory(used)) == facts(copy(used)) == wanted
    assert "missing" not in session(used)


def facts_of(content: bytes) -> dict[str, str]:
    return {fact["key"]: fact["value"] for fact in json.loads(content)["facts"]}


@pytest.mark.parametrize("loss", list(LOSSES))
def test_a_loss_can_be_accepted_and_the_earlier_facts_are_still_kept(used, loss):
    memory(used).write_bytes(LOSSES[loss])
    assert "CODE 0" in tool(used, "memory", "accept")
    assert memory(used).read_bytes() == LOSSES[loss] and copy(used).read_bytes() == LOSSES[loss]
    assert "missing" not in session(used)
    assert any(len(facts(p)) == 3 and facts(p)["late word"] == "newer" for p in versions(used))


def test_a_loss_while_running_changes_nothing_and_is_asked_about_later(used):
    said = session(used, f'''
(runtime / "data" / "user_memory.json").write_bytes({store()!r})
for words in ("remember my new word is new", "what is my hidden pet", "forget my hidden pet", "what do you remember"):
    print(ask(core.eren, words).message)
''')
    assert said.count("missing or changed") == 4
    assert memory(used).read_bytes() == store() and len(facts(copy(used))) == 3
    assert "missing or changed" in refused(used) and "zebrafinch" not in log(used)


def test_a_loss_between_the_last_answer_and_the_stop_does_not_reach_the_copy(used):
    session(used, f'(runtime / "data" / "user_memory.json").write_bytes({store()!r})')
    assert len(facts(copy(used))) == 3
    assert "missing or changed" in refused(used)


def test_facts_added_outside_are_no_loss(used):
    content = store(hidden_pet="zebrafinch", other_word="kept", late_word="newer", added="outside")
    memory(used).write_bytes(content)
    session(used)
    assert copy(used).read_bytes() == content


def test_forgetting_and_changing_in_kyron_web_are_no_loss(used):
    session(used, 'ask(core.eren, "forget my hidden pet")\nask(core.eren, "remember my other word is changed")')
    assert "missing" not in session(used)
    assert facts(memory(used)) == {"other word": "changed", "late word": "newer"}


# -- choosing a version --------------------------------------------------------------------------------


def test_the_versions_are_listed_without_their_content_and_any_one_can_be_restored(used):
    said = tool(used, "memory", "list")
    assert "3 facts" in said and "2 facts" in said and "1 fact" in said and "zebrafinch" not in said
    second = next(p for p in versions(used) if len(facts(p)) == 2)
    assert "CODE 0" in tool(used, "memory", "restore", second.name)
    assert facts(memory(used)) == {"hidden pet": "zebrafinch", "other word": "kept"}
    assert "missing" not in session(used)
    assert any(len(facts(p)) == 3 for p in versions(used))  # what was replaced can be restored as well


@pytest.mark.parametrize("name", ["missing.json", r"..\user_memory.json", r"C:\Windows\win.ini", ""])
def test_only_a_kept_version_can_be_restored(used, name):
    before = memory(used).read_bytes()
    assert "CODE 1" in tool(used, "memory", "restore", name) and memory(used).read_bytes() == before


def test_a_damaged_version_is_never_restored(used):
    last = versions(used)[-1]
    last.write_bytes(last.read_bytes()[:-20])
    before = memory(used).read_bytes()
    assert "CODE 1" in tool(used, "memory", "restore", last.name) and memory(used).read_bytes() == before


def test_damaged_memory_without_a_copy_can_be_restored_from_a_version(used):
    memory(used).write_bytes(b"{damaged")
    copy(used).unlink()
    assert "maintenance memory" in session(used) and memory(used).read_bytes() == b"{damaged"
    assert "CODE 0" in tool(used, "memory", "restore", versions(used)[-1].name)
    assert len(facts(memory(used))) == 3
    assert [p.read_bytes() for p in (used / "backups" / "damaged").iterdir()] == [b"{damaged"]


def test_the_maintenance_refuses_while_kyron_web_runs(used):
    script = ("core = startup.start()\nimport subprocess\nresult = subprocess.run([sys.executable, '-B', '-c', "
              "sys.argv[2], str(runtime), 'memory', 'accept'], capture_output=True, text=True)\ncore.stop()\n"
              "assert 'CODE 3' in result.stdout and 'running' in result.stderr, result")
    from tests.webui.test_startup import PRELUDE
    passes(script, used, PRELUDE + "from webui import maintenance\nprint('CODE', maintenance.main(sys.argv[2:]))")


# -- forgetting reaches the versions -------------------------------------------------------------------


def holding(runtime: Path, text: bytes) -> list[str]:
    return [p.name for p in runtime.rglob("*") if p.is_file() and text in p.read_bytes()]


def test_forgetting_cleans_every_version_and_keeps_the_rest(used):
    assert len(versions(used)) == 3
    said = session(used, 'print(ask(core.eren, "forget my hidden pet").message)')
    assert "I've forgotten your hidden pet." in said and "still" not in said
    assert holding(used, b"zebrafinch") == [] and holding(used, b"hidden pet") == []
    assert facts(memory(used)) == {"other word": "kept", "late word": "newer"}
    assert any(facts(p) == {"other word": "kept"} for p in versions(used))


def test_a_damaged_version_is_cleaned_as_well(used):
    last = versions(used)[-1]
    last.write_bytes(last.read_bytes()[:-9])
    session(used, 'ask(core.eren, "forget my hidden pet")')
    assert holding(used, b"zebrafinch") == [] and b"kept" in last.read_bytes()


def test_a_forgotten_fact_cannot_be_restored(used):
    session(used, 'ask(core.eren, "forget my hidden pet")')
    memory(used).write_bytes(store())
    tool(used, "memory", "restore")
    assert facts(memory(used)) == {"other word": "kept", "late word": "newer"}


# -- the end of the program before every single step ---------------------------------------------------

DIE = r'''
count, stop_at = 0, int(sys.argv.pop(2))
def watch(name):
    real = getattr(os, name)
    def step(*args, **kwargs):
        global count
        if isinstance(args[0], int) or str(runtime) in str(args[-1]):
            count += 1
            if count == stop_at:
                os._exit(9)
        return real(*args, **kwargs)
    setattr(os, name, step)
for name in ("replace", "rename", "unlink", "remove", "fsync"):
    watch(name)
from webui import maintenance
sys.exit(maintenance.main(sys.argv[2:]))
'''


@pytest.mark.parametrize("command", ["restore", "accept"])
def test_the_maintenance_may_end_at_any_step_without_losing_a_fact(used, tmp_path, command):
    import shutil
    memory(used).write_bytes(store(new_word="new"))

    def die_at(number: int) -> int:
        place = tmp_path / f"at {number}" / "runtime"
        shutil.copytree(used, place)
        result = run(DIE, place, number, "memory", command)
        assert result.returncode in (0, 9), result.stderr
        kept = {key for p in place.rglob("user_memory*.json") for key in (facts(p) if p.stat().st_size else ())}
        assert kept == {"hidden pet", "other word", "late word", "new word"}, number
        assert "CODE 0" in tool(place, "memory", command), number
        assert len(facts(memory(place))) in ((4,) if command == "restore" else (1,)), number
        return result.returncode

    with ThreadPoolExecutor(4) as pool:
        codes = list(pool.map(die_at, range(1, 33)))
    assert codes[0] == 9 and codes[-1] == 0


def test_an_interrupted_version_is_not_taken_for_one(used):
    (used / "backups" / VERSIONS / "user_memory-20260101-000000.json.tmp").write_bytes(b'{"hidden pet')
    assert "20260101" not in tool(used, "memory", "list")
    session(used, 'ask(core.eren, "forget my hidden pet")')
    assert holding(used, b"hidden pet") == []


def test_the_command_line_is_the_real_one(tmp_path):
    result = subprocess.run([__import__("sys").executable, "-B", "-m", "webui.maintenance"], capture_output=True,
                            text=True, cwd=tmp_path, env={**__import__("os").environ, "PYTHONPATH": str(
                                Path(__file__).resolve().parents[2])})
    assert result.returncode == 2 and "memory" in result.stderr and "backup" in result.stderr
