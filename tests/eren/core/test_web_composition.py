"""KYRON Web V1, M1 step 2: EREN composed for the browser application, only with its own data paths.

All data is invented. ``tests/conftest.py`` points ``LOCALAPPDATA`` at a temporary folder, so the
"original KYRON" here is always a stand-in. Tests that need the real guard run in their own process,
because it can never be turned off again.
"""

from __future__ import annotations

import ast
import os
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

import eren.core.facade as facade_module
from eren.core import web_composition
from eren.ai.runtime import AIRuntime, RuntimeState
from eren.core.contracts import ErenRequest, ErenResult, FacadeState, FacadeStatus, ResultStatus
from eren.core.facade import ErenFacade, create_default_facade
from eren.core.web_composition import create_web_facade
from eren.execution.history import MissionStore
from eren.execution.models import MissionSnapshot, MissionStatus
from shared.configuration.experimental_paths import ExperimentalPaths
from shared.configuration.original_guard import PathIsolationError
from tests.eren.execution.support import wait_for
from tests.eren.fake_windows import applications

REPO_ROOT = Path(__file__).resolve().parents[3]
STORE_PATHS = ("notifications", "knowledge", "experience", "projects", "plans", "user_projects", "collections", "flashcards", "memory", "missions", "briefing", "files_root", "backups", "forgotten", "backup_config",
               "apps_config", "web_config", "games_config", "downloads_config", "voice_config", "alerts_config", "quick_config")


class Results:
    def __init__(self) -> None:
        self.results: list[ErenResult] = []

    def on_status(self, status: FacadeStatus) -> None: ...

    def on_result(self, result: ErenResult) -> None:
        self.results.append(result)


@pytest.fixture
def guarded(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """As if the guard were on; the real one is used in the tests with their own process. Without the local AI, and with
    a computer on which no application is installed."""
    monkeypatch.setattr(web_composition, "guard_is_active", lambda: True)
    monkeypatch.setattr(web_composition, "create_ai", lambda: (None, None))
    monkeypatch.setattr(web_composition, "create_applications",
                        lambda settings: applications(settings, tmp_path / "windows", on=False)[0])


@pytest.fixture
def paths(tmp_path: Path) -> Iterator[ExperimentalPaths]:
    made = ExperimentalPaths(tmp_path / "runtime")
    made.prepare()
    yield made
    made.release()


@pytest.fixture
def original() -> dict[Path, str]:
    """A stand-in for the original's data, with marked files wherever a default would look."""
    root = Path(os.environ["LOCALAPPDATA"]) / "KYRON"
    files = {root / name: "ORIGINAL-MARKER" for name in (
        r"memory\user_memory.json", r"missions\missions.json", r"conversation\briefing.json",
        r"files\folders.json", r"files\index.sqlite3", "ai.json", "web.json", "obs.json", r"logs\kyron.log")}
    for path, text in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return files


def unchanged(original: dict[Path, str]) -> bool:
    root = Path(os.environ["LOCALAPPDATA"]) / "KYRON"
    return {p: p.read_text(encoding="utf-8") for p in root.rglob("*") if p.is_file()} == original


def paths_held(value: object, seen: set[int] | None = None) -> set[Path]:
    """Every ``Path`` reachable from ``value`` through KYRON's own objects."""
    seen = set() if seen is None else seen
    if isinstance(value, Path):
        return {value}
    if id(value) in seen:
        return set()
    seen.add(id(value))
    if isinstance(value, dict):
        children = list(value.values())
    elif isinstance(value, (list, tuple, set, frozenset)):
        children = list(value)
    elif type(value).__module__.split(".")[0] in ("eren", "shared", "integrations"):
        children = list(vars(value).values()) if hasattr(value, "__dict__") else []
    else:
        return set()
    return set().union(*(paths_held(child, seen) for child in children)) if children else set()


def ask(eren: ErenFacade, text: str) -> ErenResult:
    results = Results()
    eren.add_observer(results)
    try:
        number = eren.submit(ErenRequest(text))
        assert wait_for(lambda: any(r.request_id == number for r in results.results))
        return next(r for r in results.results if r.request_id == number)
    finally:
        eren.remove_observer(results)


# -- 1, 2: composed, and only with the experiment's own paths --------------------------------------


def test_eren_is_composed_without_touching_a_file_or_starting_a_thread(guarded, paths):
    before, threads = sorted(paths.runtime.rglob("*")), threading.active_count()
    eren = create_web_facade(paths)
    assert isinstance(eren, ErenFacade) and eren.status().state is FacadeState.NOT_STARTED
    assert sorted(paths.runtime.rglob("*")) == before and threading.active_count() == threads


def test_every_store_has_its_own_explicit_runtime_path(guarded, paths):
    assert paths_held(create_web_facade(paths)) == {
        paths.memory, paths.missions, paths.briefing, paths.forgotten, paths.backup_config, paths.notifications, paths.knowledge, paths.experience, paths.projects, paths.plans, paths.user_projects, paths.collections, paths.flashcards, paths.recordings, paths.choices, paths.logs, Path(),
        Path(r"C:\Kyron WorkSpace D-C\Development"),  # where the user's own new code projects go (Web V1); nothing of KYRON is kept there
        paths.experience.with_suffix(".json"),  # the first file of Web E1, taken over once
        paths.apps_config, paths.web_config, paths.games_config, paths.downloads_config, paths.voice_config, paths.alerts_config, paths.quick_config,  # Web M5-A, M5-F2, M5-E3, VO2, VO3, QM-1
        paths.backups / "forgotten.json", paths.backups / "forgotten.unfinished",
        paths.runtime.parent / "protection" / "backup-key.sealed",  # beside the runtime folder (M3)
        Path(r"C:\KYRON_WEB\python"),  # for the programs that EREN writes; only read (Web V3)
        paths.runtime.parent / "speaker",  # a program that is only read and started (Web VO2)
        paths.files_root / "index.sqlite3", paths.files_root / "folders.json",
        paths.backups / "user_memory.json", paths.backups / "missions.json", paths.backups / "folders.json",
        paths.backups / "user_memory.unfinished", paths.backups / "missions.unfinished", paths.backups / "folders.unfinished",
    }


def test_the_path_search_would_notice_a_default_path():
    """Proof that the test above can fail: the desktop composition holds paths outside the runtime folder."""
    held = paths_held(create_default_facade())
    assert Path(os.environ["LOCALAPPDATA"]) / "KYRON" / "memory" / "user_memory.json" in held and len(held) >= 6


# -- 3: a missing or wrong path fails, before anything is composed ---------------------------------


@pytest.mark.parametrize("name", STORE_PATHS)
def test_a_missing_path_is_an_explicit_failure(guarded, paths, name, monkeypatch):
    """The stores themselves would quietly use the original's folder for ``None``."""
    monkeypatch.setattr(paths, name, None)
    with pytest.raises(PathIsolationError):
        create_web_facade(paths)


@pytest.mark.parametrize("name", STORE_PATHS)
def test_an_absent_path_is_an_explicit_failure(guarded, paths, name):
    delattr(paths, name)
    with pytest.raises(PathIsolationError):
        create_web_facade(paths)


@pytest.mark.parametrize("name", STORE_PATHS)
@pytest.mark.parametrize("wrong", ["original", "elsewhere", "relative", "empty", "number"])
def test_a_path_outside_the_runtime_folder_is_refused(guarded, paths, tmp_path, name, wrong, monkeypatch):
    values = {"original": Path(os.environ["LOCALAPPDATA"]) / "KYRON" / "x.json", "elsewhere": tmp_path / "x.json",
              "relative": Path("x.json"), "empty": "", "number": 3}
    monkeypatch.setattr(paths, name, values[wrong])
    with pytest.raises(PathIsolationError):
        create_web_facade(paths)


@pytest.mark.parametrize("name", STORE_PATHS)
@pytest.mark.parametrize("wrong", ["runtime", "settings", "logs", "another store", "new name"])
def test_a_wrong_path_inside_the_runtime_folder_is_refused(guarded, paths, name, wrong, monkeypatch):
    """A mix-up could not reach the original, but it could damage KYRON Web's own data."""
    other = paths.missions if name != "missions" else paths.memory
    values = {"runtime": paths.runtime, "settings": paths.settings, "logs": paths.logs, "another store": other,
              "new name": getattr(paths, name).with_name("renamed")}
    monkeypatch.setattr(paths, name, values[wrong])
    with pytest.raises(PathIsolationError):
        create_web_facade(paths)


@pytest.mark.parametrize("value", [None, "text", "elsewhere"])
def test_a_changed_runtime_folder_is_refused(guarded, paths, tmp_path, value, monkeypatch):
    monkeypatch.setattr(paths, "runtime", tmp_path / "other" if value == "elsewhere" else value)
    with pytest.raises(PathIsolationError):
        create_web_facade(paths)


def test_folders_that_are_not_held_are_refused(guarded, tmp_path):
    never_prepared = ExperimentalPaths(tmp_path / "new")
    with pytest.raises(PathIsolationError):
        create_web_facade(never_prepared)
    released = ExperimentalPaths(tmp_path / "old")
    released.prepare()
    released.release()
    with pytest.raises(PathIsolationError):
        create_web_facade(released)
    assert not never_prepared.runtime.exists()


@pytest.mark.parametrize("value", [None, "runtime", Path("runtime"), {}, object()])
def test_only_checked_paths_are_accepted(guarded, value):
    with pytest.raises(PathIsolationError):
        create_web_facade(value)  # type: ignore[arg-type]


def test_there_is_no_eren_without_the_guard(paths):
    with pytest.raises(PathIsolationError):
        create_web_facade(paths)


def test_a_link_placed_in_the_runtime_folder_later_is_refused(guarded, paths, tmp_path):
    (tmp_path / "outside").mkdir()
    subprocess.run(["cmd", "/c", "mklink", "/J", str(paths.logs / "link"), str(tmp_path / "outside")], check=True,
                   capture_output=True)
    with pytest.raises(PathIsolationError):
        create_web_facade(paths)


# -- 4: the original's defaults are never used -----------------------------------------------------


def test_no_default_is_ever_asked_for(guarded, paths, original, monkeypatch):
    """Every function that knows an original location fails the test if it is called."""
    def forbidden(*args: object, **kwargs: object) -> Path:
        raise AssertionError("a default path of the original KYRON was used")

    for target in ("eren.core.facade.create_default_facade", "eren.core.facade.default_files_root",
                   "eren.memory.user_memory.default_store_path", "eren.execution.history.default_store_path",
                   "eren.conversation.continuity.default_briefing_path", "eren.files.folders.default_files_root",
                   "eren.ai.config.default_config_path", "eren.engines.web.default_config_path",
                   "integrations.obs.client.default_settings_path", "integrations.godot.launcher.default_config_path",
                   "integrations.blender.queue_client.default_queue_root",
                   "integrations.video_editing.premiere_launcher.default_config_path",
                   "integrations.ollama.server.default_executable"):
        monkeypatch.setattr(target, forbidden)
    eren = create_web_facade(paths)
    eren.start()
    try:
        assert ask(eren, "remember my test colour is invented blue").status is ResultStatus.COMPLETED
        assert eren.start_briefing() is not None
        for text in ("start recording", "open youtube", "tell me something nice", "create a cube in blender"):
            assert ask(eren, text).status is not ResultStatus.ERROR
    finally:
        eren.stop()
    assert unchanged(original)


def test_a_yes_for_running_code_reaches_only_that_question(guarded, paths, tmp_path, monkeypatch):
    """Web V2, through the whole of EREN. In automated tests no program starts, and EREN says so."""
    game = tmp_path / "game"
    game.mkdir()
    (game / "main.py").write_text("print(1)", encoding="utf-8")
    real = web_composition.CodeProjects
    monkeypatch.setattr(web_composition, "CodeProjects", lambda store, vscode: real(store, vscode, refused=lambda: ()))
    eren = create_web_facade(paths)
    eren.start()
    try:
        assert "No code project" in ask(eren, "run it").message
        eren.code(f"add {game}")
        before = eren.code_news()
        assert "Shall I run it?" in ask(eren, "run it").message
        ask(eren, "show my notifications")
        assert "start" not in ask(eren, "yes").message.lower()  # another message has ended the question
        assert "Shall I run it?" in ask(eren, "run it").message
        assert "did not let me start Python" in ask(eren, "yes").message
        dropped = []
        monkeypatch.setattr(eren._windows, "drop_question", lambda **_: dropped.append("windows"))
        monkeypatch.setattr(eren._power, "drop_question", lambda **_: dropped.append("power"))
        ask(eren, "check my code")
        assert dropped == ["power", "windows"]  # an older question of another part is over
        assert "main.py, line 1" in ask(eren, "open main.py at line 1").message and eren.code_news() > before
        several = ask(eren, "open main.py at line 1 and then check my code").message
        assert "no mistake in the writing" in several, several
    finally:
        eren.stop()


def test_the_source_never_names_the_default_composition():
    tree = ast.parse((REPO_ROOT / "eren" / "core" / "web_composition.py").read_text(encoding="utf-8"))
    names = {getattr(n, "id", None) or getattr(n, "attr", None) or getattr(n, "name", None) for n in ast.walk(tree)}
    assert not {name for name in names if name and "default" in name}


# -- 5, 6: memory, missions and briefing stay in their own storage ---------------------------------


def test_memory_is_kept_in_the_runtime_folder_and_survives_a_restart(guarded, paths, original):
    first = create_web_facade(paths)
    first.start()
    ask(first, "remember my test colour is invented blue")
    first.stop()
    assert "invented blue" in paths.memory.read_text(encoding="utf-8")

    second = create_web_facade(paths)
    second.start()
    try:
        assert "invented blue" in ask(second, "what is my test colour").message
    finally:
        second.stop()
    assert unchanged(original)


def test_missions_are_recovered_from_and_kept_in_the_runtime_folder(guarded, paths, original):
    left_over = MissionSnapshot(id="invented-1", title="INVENTED MISSION", status=MissionStatus.RUNNING,
                                created_at=datetime(2026, 1, 2, tzinfo=timezone.utc), actions=())
    MissionStore(paths.missions).save((left_over,), ())
    eren = create_web_facade(paths)
    eren.start()
    eren.stop()
    stored = MissionStore(paths.missions).load()
    assert stored.unfinished == () and [(m.id, m.interrupted) for m in stored.history] == [("invented-1", True)]
    assert unchanged(original)


def test_the_briefing_date_is_kept_in_the_runtime_folder(guarded, paths, original):
    eren = create_web_facade(paths)
    eren.start()
    try:
        assert eren.start_briefing() is not None and eren.start_briefing() is None  # once a day
    finally:
        eren.stop()
    assert date.today().isoformat() in paths.briefing.read_text(encoding="utf-8") and unchanged(original)


# -- application boundaries: no AI, browser or host application ------------------------------------


@pytest.mark.parametrize("command", ["start recording", "create a cube in blender", "open my godot project",
                                     "stop recording"])
def test_application_commands_are_refused_and_start_nothing(guarded, paths, command):
    eren = create_web_facade(paths)
    eren.start()
    try:
        ask(eren, command)
        assert wait_for(lambda: eren.missions().active is None and not eren.missions().queued)
        assert all(m.status is MissionStatus.FAILED for m in eren.missions().history)
    finally:
        eren.stop()


def test_without_the_local_ai_chat_gets_a_plain_answer(guarded, paths):
    eren = create_web_facade(paths)
    eren.start()
    try:
        assert eren.ai_status() is None
        assert ask(eren, "tell me something nice").kind == "control"  # options, as for everything that is no command (IX-4)
        eren.talk(True)
        assert ask(eren, "tell me something nice").kind == "not_understood"
    finally:
        eren.stop()


def test_the_real_composition_has_the_one_manager_and_only_the_approved_models(monkeypatch, paths):
    monkeypatch.setattr(web_composition, "guard_is_active", lambda: True)
    threads = threading.active_count()
    eren = create_web_facade(paths)
    assert isinstance(eren._runtime, AIRuntime) and eren.ai_status().state is RuntimeState.NOT_STARTED
    assert set(eren._answers._config.models.values()) == {"qwen3.5:4b-q4_K_M", "qwen2.5-coder:7b"}
    assert eren._answers._manager is eren._runtime and threading.active_count() == threads


# -- 8: the desktop composition is as before -------------------------------------------------------


def test_the_desktop_composition_is_unchanged():
    desktop = create_default_facade()
    root = Path(os.environ["LOCALAPPDATA"]) / "KYRON"
    assert {root / "memory" / "user_memory.json", root / "missions" / "missions.json",
            root / "conversation" / "briefing.json", root / "files" / "index.sqlite3",
            root / "files" / "folders.json", root / "blender"} <= paths_held(desktop)
    assert desktop.ai_status() is not None and not root.exists()
    assert "web_composition" not in Path(facade_module.__file__).read_text(encoding="utf-8")


# -- 9: start and stop -----------------------------------------------------------------------------


@contextmanager
def every_thread_ends(eren: ErenFacade, release: threading.Event | None = None, seconds: float = 5) -> Iterator[set]:
    """Whatever happens in this block, EREN is stopped and its threads have ended afterwards; the first error stays."""
    before = set(threading.enumerate())

    def end() -> None:
        if release is not None:
            release.set()
        eren.stop()
        for thread in set(threading.enumerate()) - before:
            thread.join(seconds)
        left = sorted(thread.name for thread in set(threading.enumerate()) - before)
        assert left == [], f"still running: {left}"
    try:
        yield before
    except BaseException as reason:
        try:
            end()
        except BaseException as error:  # noqa: BLE001 - told beside the first one
            reason.add_note(f"the cleanup failed too: {error}")
        raise
    end()


def hanging(eren: ErenFacade, monkeypatch: pytest.MonkeyPatch) -> tuple[threading.Event, threading.Event]:
    """Let every request hang; return the events for "it hangs" and "go on"."""
    entered, release, real = threading.Event(), threading.Event(), eren._handler.handle
    monkeypatch.setattr(eren, "_stop_timeout", 0.2)
    monkeypatch.setattr(eren._handler, "handle", lambda text: (entered.set(), release.wait(30), real(text))[-1])
    return entered, release


def test_eren_starts_and_stops_cleanly(guarded, paths):
    eren = create_web_facade(paths)
    with every_thread_ends(eren) as before:
        eren.start()
        assert eren.status().state is FacadeState.IDLE
        eren.stop()
        eren.stop()  # harmless
        assert eren.status().state is FacadeState.STOPPED
        assert set(threading.enumerate()) <= before  # EREN has left no thread; an older one may end meanwhile
    paths.memory.parent.joinpath("free.txt").write_text("nothing is left open", encoding="utf-8")


def test_eren_stops_within_its_bound_although_a_request_hangs(guarded, paths, monkeypatch, caplog):
    eren = create_web_facade(paths)
    entered, release = hanging(eren, monkeypatch)
    with every_thread_ends(eren, release) as before:
        eren.start()
        eren.submit(ErenRequest("hello"))
        assert entered.wait(5)
        began = time.monotonic()
        eren.stop()
        assert time.monotonic() - began < 3
        assert eren.status().state is FacadeState.STOPPED and "did not stop within 0.2 s" in caplog.text
        left = [thread.name for thread in set(threading.enumerate()) - before]
        assert left == [facade_module.WORKER_NAME]  # the hanging one alone, and it is told


@pytest.mark.parametrize("cleanup_fails", [False, True])
def test_a_failed_check_leaves_no_thread_and_stays_the_first_error(guarded, paths, monkeypatch, cleanup_fails):
    eren, go = create_web_facade(paths), threading.Event()
    before, other = set(threading.enumerate()), threading.Thread(target=go.wait)
    entered, release = hanging(eren, monkeypatch)
    try:
        with pytest.raises(AssertionError, match="the first error") as caught:
            with every_thread_ends(eren, release, 0.5):
                eren.start()
                eren.submit(ErenRequest("hello"))
                assert entered.wait(5)
                if cleanup_fails:
                    other.start()
                raise AssertionError("the first error")
        assert ("still running" in str(getattr(caught.value, "__notes__", ""))) is cleanup_fails
    finally:
        go.set()
        if cleanup_fails:
            other.join(5)
    assert set(threading.enumerate()) <= before


# -- 7, 9, 10: with the real guard, in an own process ----------------------------------------------

REAL_START = r'''
import os, sys
from pathlib import Path
events = []
def watch(event, arguments):
    if event.startswith(("socket.", "subprocess.", "winreg.", "webbrowser", "os.startfile", "_winapi.CreateProcess")):
        events.append(event)
sys.addaudithook(watch)
from eren.core.contracts import ResultStatus
from eren.core.web_composition import create_web_facade
from shared.configuration import experimental_paths, original_guard
from tests.eren.core.test_web_composition import ask
from tests.eren.execution.support import wait_for
experimental_paths.RUNTIME_ROOT = Path(sys.argv[1])
from eren.core import web_composition
from tests.eren.fake_windows import applications
web_composition.create_ai = lambda: (None, None)  # no test reaches the Ollama of this computer (M4)
made = []
def stand_in(settings):  # and none starts a program of this computer (Web M5-A)
    made.append(applications(settings, Path(sys.argv[2]).parent / "windows", "brave", "openshot", on=False))
    return made[0][0]
web_composition.create_applications = stand_in
original, mine = Path(os.environ["LOCALAPPDATA"]) / "KYRON", Path(sys.argv[2])
paths = experimental_paths.start_paths()
events.clear()
eren = create_web_facade(paths)
eren.start()
assert ask(eren, "remember my test word is invented").status is ResultStatus.COMPLETED
assert "invented" in ask(eren, "what is my test word").message
eren.start_briefing()
assert not any(app.on for app in eren.apps().apps)
for text in ("start recording", "open openshot", "yes", "open youtube", "yes", "search google for kyron", "tell me something nice"):
    ask(eren, text)
windows = made[0][1]
assert {app.id for app in eren.apps().apps if app.on} == {"openshot", "brave"}
assert original_guard.blocked_operations() == (), original_guard.blocked_operations()
assert [arguments for _, arguments in windows.started] == [
    [], ["https://www.youtube.com"], ["https://www.google.com/search?q=kyron"]], windows.started

for folder in (original, original / "memory", original.parent, Path(r"C:\Dev\KYRON_UNIFIED"), Path(r"C:\Dev")):
    eren.add_index_folder(str(folder))
    assert wait_for(lambda: "original KYRON" in (eren.file_status().message or "")), folder
    assert eren.file_status().folders == ()
    eren.add_index_folder("")
    assert wait_for(lambda: "original KYRON" not in (eren.file_status().message or ""))
eren.add_index_folder(str(mine))
assert wait_for(lambda: eren.file_status().folders == (str(mine),))
eren.reindex_files()
assert wait_for(lambda: eren.file_status().indexed == 1)

for action in (lambda: open(original / "memory" / "user_memory.json"), lambda: os.listdir(original),
               lambda: os.rename(original.parent, original.parent.with_name("moved"))):
    try:
        action()
    except original_guard.PathIsolationError:
        continue
    raise AssertionError("the guard did not block")
eren.stop()
paths.release()
assert events == [], events
assert not [m for m in sys.modules if m.split(".")[0] in ("PyQt6", "desktop")]
print("OK")
'''


def test_a_real_guarded_run_uses_nothing_but_the_runtime_folder(tmp_path, original):
    mine = tmp_path / "mine"
    mine.mkdir()
    (mine / "invented.txt").write_text("x", encoding="utf-8")
    result = subprocess.run([sys.executable, "-B", "-c", REAL_START, str(tmp_path / "runtime"), str(mine)],
                            cwd=REPO_ROOT, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0 and result.stdout.strip() == "OK", result.stderr
    assert unchanged(original)
    files = {p.relative_to(tmp_path / "runtime").as_posix() for p in (tmp_path / "runtime").rglob("*") if p.is_file()}
    assert files == {"config/web.json", "config/apps.json", "data/user_memory.json", "data/missions.json", "data/briefing.json", "data/files/folders.json",
                     "data/files/index.sqlite3", "data/experience.sqlite3", "backups/user_memory.json", "backups/missions.json",
                     "backups/folders.json"}


def test_a_running_eren_logs_and_reads_settings_in_the_runtime_folder(tmp_path, original):
    """EREN never sets up log files itself (ADR-011 D16): the application attaches them, as step 3 will."""
    script = r'''
import sys
from pathlib import Path
from desktop.system.log_manager import LogManager
from eren.core.web_composition import create_web_facade
from shared.configuration import experimental_paths, original_guard
from shared.configuration.config_manager import ConfigManager
from tests.eren.core.test_web_composition import ask
experimental_paths.RUNTIME_ROOT = Path(sys.argv[1])
from eren.core import web_composition
web_composition.create_ai = lambda: (None, None)  # no test reaches the Ollama of this computer (M4)
paths = experimental_paths.start_paths()
settings = ConfigManager(paths.settings)
settings.load()
settings.save()
logs = LogManager(paths.logs)
logs.configure()
logs.apply_settings(settings.get("logging"))
eren = create_web_facade(paths)
eren.start()
ask(eren, "remember my test word is invented-secret")
eren.stop()
logs.shutdown()
paths.release()
assert original_guard.blocked_operations() == ()
assert not [m for m in sys.modules if m.startswith("PyQt6")]
print("OK")
'''
    result = subprocess.run([sys.executable, "-B", "-c", script, str(tmp_path / "runtime")], cwd=REPO_ROOT,
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0 and result.stdout.strip() == "OK", result.stderr
    log = (tmp_path / "runtime" / "logs" / "kyron.log").read_text(encoding="utf-8")
    assert "EREN facade started." in log and "EREN facade stopped." in log and "invented-secret" not in log
    assert (tmp_path / "runtime" / "config" / "settings.json").is_file() and unchanged(original)
