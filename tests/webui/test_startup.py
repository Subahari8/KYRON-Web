"""KYRON Web V1, M1 step 3: the core start, in one fixed order, and what happens when a stage fails.

Every start runs in its own process, because the real guard can never be turned off again. The runtime
folder and the original's data folder are temporary stand-ins, and all data is invented.
"""

from __future__ import annotations

import ast
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from shared.configuration import experimental_paths
from webui import startup

REPO_ROOT = Path(__file__).resolve().parents[2]
PRELUDE = r'''
import logging, os, sys, threading
from pathlib import Path
from shared.configuration import experimental_paths, original_guard
from webui import original_process, startup
from webui.startup import ExitCode, StartupError
experimental_paths.RUNTIME_ROOT = runtime = Path(sys.argv[1])
startup.APP_FOLDER = Path.cwd()
check_program = startup.check_program  # the real check of the real program folder has its own tests
startup.check_program = lambda: None
check_folders = startup.check_folders  # so has the record of the data folders, which a first start never has
startup.check_folders = lambda _runtime: None
original_process.running_programs = lambda: []  # whatever else runs on this computer
original_process.open_channels = lambda: []
from eren.core import web_composition
create_ai = web_composition.create_ai
web_composition.create_ai = lambda: (None, None)  # no test reaches the Ollama of this computer (M4)
from webui import server
server.PORT = 0  # a free port, whatever runs on this computer
original = Path(os.environ["LOCALAPPDATA"]) / "KYRON"

def failed():
    try:
        core = startup.start()
    except StartupError as error:
        return error
    core.stop()
    raise AssertionError("the start did not fail")

def everything_released():
    from webui.instance_lock import InstanceLock
    assert logging.getLogger().handlers == [], logging.getLogger().handlers
    assert [t.name for t in threading.enumerate()] == ["MainThread"]
    if runtime.exists():
        runtime.rename(runtime.with_name("moved"))  # Windows refuses while a folder, file or lock is held
        runtime.with_name("moved").rename(runtime)
        lock = InstanceLock(runtime / "locks" / experimental_paths.LOCK_NAME)
        assert lock.acquire()
        lock.release()
'''
TRACE = r'''
trace = []
def follow(owner, name, label):
    real = getattr(owner, name)
    def followed(*args, **kwargs):
        trace.append(label)
        return real(*args, **kwargs)
    setattr(owner, name, followed)
from desktop.system.log_manager import LogManager
from eren.core.facade import ErenFacade
from shared.configuration.config_manager import ConfigManager
from shared.configuration.experimental_paths import ExperimentalPaths
from webui.instance_lock import InstanceLock
POINTS = {
    "location": (startup, "check_location"), "guard": (startup, "install_original_guard"),
    "original": (startup, "original_kyron_runs"), "paths": (startup, "start_paths"),
    "lock": (InstanceLock, "acquire"), "verify": (ExperimentalPaths, "verify"), "logs": (LogManager, "configure"),
    "settings": (ConfigManager, "load"), "compose": (startup, "create_web_facade"), "eren": (ErenFacade, "start"),
}
for label, (owner, name) in POINTS.items():
    follow(owner, name, label)
for owner, name, label in ((ErenFacade, "stop", "stop eren"), (LogManager, "shutdown", "close logs"),
                           (InstanceLock, "release", "free lock"), (ExperimentalPaths, "release", "free folders")):
    follow(owner, name, label)
'''
ORDER = ["location", "guard", "original", "paths", "verify", "verify", "lock", "verify", "original", "logs", "settings",
         "compose", "verify", "eren"]


def run(script: str, runtime: Path, *arguments: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-B", "-c", PRELUDE + script, str(runtime), *map(str, arguments)],
                          cwd=REPO_ROOT, capture_output=True, text=True, timeout=60)


def passes(script: str, runtime: Path, *arguments: object) -> subprocess.CompletedProcess[str]:
    result = run(script + "\nprint('PASSED')\n", runtime, *arguments)
    assert result.returncode == 0 and result.stdout.rstrip().endswith("PASSED"), result.stdout + result.stderr
    return result


@pytest.fixture
def runtime(tmp_path: Path) -> Path:
    return tmp_path / "runtime"


@pytest.fixture
def original() -> Path:
    """Marked stand-in files wherever the original KYRON keeps its data."""
    root = Path(os.environ["LOCALAPPDATA"]) / "KYRON"
    for name in (r"memory\user_memory.json", r"missions\missions.json", r"conversation\briefing.json",
                 r"files\folders.json", r"logs\kyron.log", "ai.json"):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text("ORIGINAL-MARKER", encoding="utf-8")
    return root


# -- where it runs ---------------------------------------------------------------------------------


def test_the_production_locations_are_fixed():
    assert experimental_paths.RUNTIME_ROOT == Path(r"C:\KYRON_WEB\runtime")
    assert startup.APP_FOLDER == Path(r"C:\KYRON_WEB\app")


def test_another_copy_does_not_start(runtime):
    passes('startup.APP_FOLDER = Path(r"C:\\KYRON_WEB\\other")\nerror = failed()\n'
           'assert error.code is ExitCode.NOT_ISOLATED and "own folder" in str(error)\n'
           'assert not original_guard.guard_is_active() and not runtime.exists()\neverything_released()', runtime)


# -- every part comes from the one repository -------------------------------------------------------

PACKAGES = ["webui", "eren", "shared", "desktop", "integrations"]


def copy_of(package: str, folder: Path) -> Path:
    """Copy one package of this repository to ``folder``, as an old copy would have it."""
    shutil.copytree(REPO_ROOT / package, folder / package, ignore=shutil.ignore_patterns("__pycache__"))
    return folder


def test_all_parts_from_this_repository_are_accepted(runtime):
    passes('''
startup.check_location()
loaded = {name.split(".")[0] for name in sys.modules}
assert {"webui", "eren", "shared", "desktop", "integrations"} <= loaded
''', runtime)


@pytest.mark.parametrize("package", PACKAGES)
def test_one_package_really_imported_from_another_copy_is_refused(runtime, tmp_path, package):
    other = copy_of(package, tmp_path / "old_copy")
    script = f"import sys\nsys.path.insert(0, {str(other)!r})\n" + PRELUDE + (
        f"import {package}\nassert {package}.__file__.startswith({str(other)!r}), {package}.__file__\n"
        "error = failed()\nassert error.code is ExitCode.NOT_ISOLATED and 'own folder' in str(error), error\n"
        "assert 'old_copy' not in str(error)\n"
        "assert not original_guard.guard_is_active() and not runtime.exists()\nprint('PASSED')")
    result = subprocess.run([sys.executable, "-B", "-c", script, str(runtime)], cwd=REPO_ROOT, capture_output=True,
                            text=True, timeout=60)
    assert result.returncode == 0 and result.stdout.strip() == "PASSED", result.stderr


def test_the_real_webui_with_all_other_parts_from_a_copy_is_refused(runtime, tmp_path):
    """The gap found in the review: run inside a copy without ``webui``, with the real one on the path."""
    mixed = tmp_path / "old_copy"
    for package in PACKAGES[1:]:
        copy_of(package, mixed)
    source = mixed / "shared" / "configuration" / "experimental_paths.py"  # never the real runtime folder in a test
    text = source.read_text(encoding="utf-8").replace(r'Path(r"C:\KYRON_WEB\runtime")', f"Path({str(runtime)!r})")
    assert str(runtime) in text.replace("\\\\", "\\")
    source.write_text(text, encoding="utf-8")
    result = subprocess.run([sys.executable, "-B", "-m", "webui"], cwd=mixed, capture_output=True, text=True, timeout=60,
                            env={**os.environ, "PYTHONPATH": str(REPO_ROOT)})
    assert result.returncode == int(startup.ExitCode.NOT_ISOLATED) and "own folder" in result.stderr, result.stderr
    assert result.stdout == "" and not runtime.exists()


@pytest.mark.parametrize("name", ["webui.instance_lock", "eren.core.facade", "eren.memory.user_memory",
                                  "shared.configuration.original_guard", "desktop.system.log_manager"])
@pytest.mark.parametrize("place", [r"C:\Dev\KYRON_WEB_EXPERIMENTAL\app\x.py", r"C:\KYRON_WEB\app_old\x.py",
                                   "in another package", "does not exist"])
def test_a_single_module_from_elsewhere_is_refused(runtime, name, place):
    passes(f'''
import importlib
module = importlib.import_module({name!r})
place = {place!r}
if place == "in another package":
    place = str(Path.cwd() / "main.py")
elif place == "does not exist":
    place = str(Path(module.__file__).with_name("not_there.py"))
module.__file__ = place
assert failed().code is ExitCode.NOT_ISOLATED and not runtime.exists()
''', runtime)


@pytest.mark.parametrize("change", ["del sys.modules[name]", "sys.modules[name].__file__ = None",
                                    "del sys.modules[name].__file__", "sys.modules[name] = None"])
@pytest.mark.parametrize("name", ["eren", "shared", "desktop"])
def test_a_missing_or_nameless_package_is_refused(runtime, name, change):
    passes(f"name = {name!r}\n{change}\nassert failed().code is ExitCode.NOT_ISOLATED and not runtime.exists()", runtime)


def test_a_package_that_also_looks_elsewhere_is_refused(runtime, tmp_path):
    """Later imports would come from the extra folder."""
    (tmp_path / "extra").mkdir()
    passes("import eren\neren.__path__.append(sys.argv[2])\n"
           "assert failed().code is ExitCode.NOT_ISOLATED and not runtime.exists()", runtime, tmp_path / "extra")


def test_links_and_other_spellings_are_resolved_first(runtime, tmp_path):
    copy_of("shared", tmp_path / "old_copy")
    for link, target in (("same", REPO_ROOT / "shared"), ("other", tmp_path / "old_copy" / "shared")):
        subprocess.run(["cmd", "/c", "mklink", "/J", str(tmp_path / link), str(target)], check=True, capture_output=True)
    passes(r'''
import shared
links = Path(sys.argv[2])
real = shared.__file__
shared.__file__ = real.upper()
startup.check_location()
shared.__file__ = str(links / "same" / "__init__.py")  # a link to the real folder is the real folder
startup.check_location()
shared.__file__ = str(Path(real).parent / ".." / ".." / "app" / "shared" / "__init__.py")
if Path.cwd().name == "app":
    startup.check_location()
shared.__file__ = str(links / "other" / "__init__.py")  # a link to a copy is the copy
assert failed().code is ExitCode.NOT_ISOLATED
''', runtime, tmp_path)


def test_the_app_folder_does_not_depend_on_a_checked_module():
    tree = ast.parse((REPO_ROOT / "webui" / "startup.py").read_text(encoding="utf-8"))
    value = next(n.value for n in tree.body if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "APP_FOLDER")
    assert ast.unparse(value) == r"Path('C:\\KYRON_WEB\\app')"


# -- the order -------------------------------------------------------------------------------------


def test_the_stages_run_in_the_required_order_and_stop_in_reverse(runtime):
    passes(TRACE + f"core = startup.start()\nassert trace == {ORDER!r}, trace\ntrace.clear()\ncore.stop()\n"
           'assert trace == ["stop eren", "close logs", "free folders", "free lock"], trace\n'
           "core.stop()\neverything_released()", runtime)


def test_no_file_is_made_before_the_guard_and_none_is_touched_in_the_original(runtime, original):
    passes(r'''
seen = []
def watch(event, arguments):
    if event in ("open", "os.mkdir", "os.rename", "os.remove", "os.scandir", "os.listdir", "sqlite3.connect"):
        for value in arguments:
            if isinstance(value, (str, os.PathLike)):
                text = os.path.normcase(os.fspath(value))
                if text.startswith(os.path.normcase(str(runtime))):
                    seen.append(original_guard.guard_is_active())
                assert not text.startswith(os.path.normcase(str(original))), event
sys.addaudithook(watch)
core = startup.start()
core.eren.start_briefing()
core.stop()
assert len(seen) > 10 and all(seen)
assert original_guard.blocked_operations() == ()
''', runtime)
    assert all(p.read_text(encoding="utf-8") == "ORIGINAL-MARKER" for p in original.rglob("*") if p.is_file())


# -- a successful start ----------------------------------------------------------------------------


def test_the_started_core_works_only_in_the_runtime_folder(runtime, original):
    passes(r'''
events = []
sys.addaudithook(lambda event, arguments: events.append(event) if event.startswith(
    ("socket.", "subprocess.", "winreg.", "webbrowser", "os.startfile")) else None)
from eren.core.contracts import FacadeState, ResultStatus
from tests.eren.core.test_web_composition import ask
core = startup.start()
assert core.eren.status().state is FacadeState.IDLE and core.paths.runtime == runtime
assert core.settings.get("application_name") == "KYRON Web"
assert ask(core.eren, "remember my test word is invented-secret").status is ResultStatus.COMPLETED
core.stop()
assert core.eren.status().state is FacadeState.STOPPED
assert events == [], events
assert not [m for m in sys.modules if m.split(".")[0] in ("PyQt6", "obsws_python", "socketserver", "http")
            and m not in ("http", "http.client")]
everything_released()
''', runtime)
    files = {p.relative_to(runtime).as_posix() for p in runtime.rglob("*") if p.is_file()}
    versions = {name for name in files if name.startswith("backups/versions/user_memory-")}  # M3
    assert len(versions) == 1
    assert files - versions == {"config/settings.json", "config/apps.json", "logs/kyron.log", "data/user_memory.json", "data/missions.json",
                     "backups/settings.json", "backups/user_memory.json", "backups/missions.json"}
    log = (runtime / "logs" / "kyron.log").read_text(encoding="utf-8")
    assert "KYRON Web core started." in log and "KYRON Web core stopped." in log and "invented-secret" not in log
    assert json.loads((runtime / "config" / "settings.json").read_text(encoding="utf-8"))["application_name"] == "KYRON Web"
    apps = json.loads((runtime / "config" / "apps.json").read_text(encoding="utf-8"))["apps"]
    assert len(apps) == 15 and not any(apps.values())  # Web M5-A: everything is OFF at the first start
    assert all(p.read_text(encoding="utf-8") == "ORIGINAL-MARKER" for p in original.rglob("*") if p.is_file())


def test_existing_settings_are_used_and_not_rewritten(runtime):
    (runtime / "config").mkdir(parents=True)
    text = '{"application_name": "Invented name", "logging": {"level": "ERROR"}}'
    (runtime / "config" / "settings.json").write_text(text, encoding="utf-8")
    passes('core = startup.start()\nassert core.settings.get("application_name") == "Invented name"\n'
           "assert logging.getLogger().level == logging.ERROR\ncore.stop()", runtime)
    assert (runtime / "config" / "settings.json").read_text(encoding="utf-8") == text


def test_the_command_reports_the_start_and_ends_cleanly(runtime):
    result = run('real = startup.start\ndef start(*arguments):\n    core = real(*arguments)\n    core.request_stop()\n'
                 '    return core\nstartup.start = start\nimport runpy\nrunpy.run_module("webui", run_name="__main__")', runtime)
    assert result.returncode == 0 and "KYRON core ready" in result.stdout, result.stderr
    assert not (runtime / "locks" / experimental_paths.LOCK_NAME).exists()


@pytest.mark.parametrize("prepare, code, words", [
    ('startup.APP_FOLDER = Path(r"C:\\KYRON_WEB\\other")', 2, "own folder"),
    ('original_process.open_channels = lambda: ["KYRON-" + "0a" * 16]', 4, "original KYRON is running"),
    ("from webui.instance_lock import InstanceLock\n(runtime / 'locks').mkdir(parents=True)\n"
     "held = InstanceLock(runtime / 'locks' / experimental_paths.LOCK_NAME)\nassert held.acquire()", 3, "already running"),
    ("(runtime / 'config').mkdir(parents=True)\n(runtime / 'config' / 'settings.json').write_text('{damaged')", 1,
     "settings file"),
])
def test_the_command_explains_a_refused_start_and_returns_its_code(runtime, prepare, code, words):
    result = run(prepare + '\nimport runpy\nrunpy.run_module("webui", run_name="__main__")', runtime)
    assert result.returncode == code and words in result.stderr, result.stderr
    assert "Traceback" not in result.stderr and "core ready" not in result.stdout


# -- refused starts --------------------------------------------------------------------------------


@pytest.mark.parametrize("found", ["running_programs", "open_channels"])
def test_a_running_original_is_refused_before_anything_is_made(runtime, found):
    value = r'[r"C:\Dev\KYRON_UNIFIED\.venv\Scripts\pythonw.exe"]' if found == "running_programs" else '["KYRON-" + "0a" * 16]'
    passes(f'original_process.{found} = lambda: {value}\nerror = failed()\n'
           'assert error.code is ExitCode.ORIGINAL_RUNNING and "original KYRON is running" in str(error)\n'
           "assert not runtime.exists()\neverything_released()", runtime)


def test_an_original_started_meanwhile_is_noticed_by_the_second_check(runtime):
    passes('answers = [[], ["KYRON-" + "0a" * 16]]\noriginal_process.open_channels = lambda: answers.pop(0)\n'
           "error = failed()\nassert error.code is ExitCode.ORIGINAL_RUNNING and answers == []\n"
           "assert not list(runtime.rglob('*.json')) and not list(runtime.rglob('*.log'))\neverything_released()", runtime)


def test_no_guess_when_the_original_cannot_be_looked_for(runtime):
    passes('def no_answer():\n    raise OSError("private words")\noriginal_process.running_programs = no_answer\n'
           'error = failed()\nassert error.code is ExitCode.FAILED and "private" not in str(error)\n'
           "assert not runtime.exists()", runtime)


def test_a_second_kyron_web_is_refused_and_changes_nothing(runtime):
    first = subprocess.Popen([sys.executable, "-B", "-c", PRELUDE + "core = startup.start()\nprint('READY', flush=True)\n"
                              "sys.stdin.read()\ncore.stop()", str(runtime)], cwd=REPO_ROOT, stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    try:
        assert first.stdout is not None and first.stdout.readline().strip() == "READY"
        before = {p: p.stat().st_mtime_ns for p in runtime.rglob("*") if p.is_file()}
        passes('error = failed()\nassert error.code is ExitCode.ALREADY_RUNNING and "already running" in str(error)',
               runtime)
        assert {p: p.stat().st_mtime_ns for p in runtime.rglob("*") if p.is_file()} == before
        first.communicate("", timeout=30)
        assert first.returncode == 0
    finally:
        first.kill()
    passes("startup.start().stop()", runtime)  # free again


def test_a_crashed_kyron_web_does_not_block_the_next_start(runtime):
    crash = run("startup.start()\nos._exit(9)", runtime)
    assert crash.returncode == 9 and (runtime / "locks" / experimental_paths.LOCK_NAME).exists()
    passes("startup.start().stop()\neverything_released()", runtime)


def test_a_link_in_the_runtime_folder_is_refused(runtime, tmp_path):
    (tmp_path / "outside").mkdir()
    runtime.mkdir()
    subprocess.run(["cmd", "/c", "mklink", "/J", str(runtime / "data"), str(tmp_path / "outside")], check=True,
                   capture_output=True)
    passes("error = failed()\nassert error.code is ExitCode.NOT_ISOLATED", runtime)
    assert list((tmp_path / "outside").iterdir()) == [] and [p.name for p in runtime.iterdir()] == ["data"]


def test_damaged_settings_stop_the_start_and_are_kept(runtime):
    (runtime / "config").mkdir(parents=True)
    (runtime / "config" / "settings.json").write_text("{damaged", encoding="utf-8")
    passes("error = failed()\nassert error.code is ExitCode.FAILED and 'settings file' in str(error), error\n"
           "assert str(runtime) not in str(error)\neverything_released()", runtime)
    assert (runtime / "config" / "settings.json").read_text(encoding="utf-8") == "{damaged"
    assert not (runtime / "data" / "missions.json").exists()


# -- a failure at every stage ----------------------------------------------------------------------

STAGES = ["location", "guard", "original", "paths", "lock", "logs", "settings", "compose", "eren"]


@pytest.mark.parametrize("stage", STAGES)
def test_a_failing_stage_stops_the_start_and_releases_everything(runtime, stage):
    passes(TRACE + f"stage = {stage!r}\n" + r'''
owner, name = POINTS[stage]
def broken(*args, **kwargs):
    trace.append("FAILED")
    raise RuntimeError("private words")
setattr(owner, name, broken)
error = failed()
after = trace[trace.index("FAILED") + 1:]
assert not set(after) & set(POINTS), after  # no later stage ran
assert error.code is ExitCode.FAILED and "private" not in str(error) and error.stage in str(error)
assert isinstance(error.__cause__, RuntimeError)
releases = [step for step in after if step in ("stop eren", "close logs", "free folders", "free lock")]
assert releases == [s for s in ("stop eren", "close logs", "free folders", "free lock") if s in releases], after
expected = {"location": 0, "guard": 0, "original": 0, "paths": 0, "lock": 1, "logs": 3, "settings": 3, "compose": 3, "eren": 4}
assert len(releases) == expected[stage], after
if stage != "lock":
    everything_released()
if stage in ("settings", "compose", "eren"):
    log = (runtime / "logs" / "kyron.log").read_text(encoding="utf-8")
    assert "KYRON Web start failed while " + error.stage in log
''', runtime)


def test_a_failing_second_check_releases_the_lock(runtime):
    passes(r'''
from shared.configuration.experimental_paths import ExperimentalPaths
real, calls = ExperimentalPaths.verify, []
def verify(self):
    calls.append(1)
    if len(calls) == 3:
        raise original_guard.PathIsolationError("The runtime folder contains a link.")
    real(self)
ExperimentalPaths.verify = verify
error = failed()
assert error.code is ExitCode.NOT_ISOLATED and len(calls) == 3
assert not list(runtime.rglob("*.log")) and not list(runtime.rglob("*.json"))
everything_released()
''', runtime)


@pytest.mark.parametrize("problem", ["state", "blocked"])
def test_a_half_working_eren_is_not_reported_as_started(runtime, problem):
    passes(r'''
from eren.core.contracts import FacadeState, FacadeStatus
from eren.core.facade import ErenFacade
if %r == "state":
    ErenFacade.status = lambda self: FacadeStatus(FacadeState.NOT_STARTED)
else:
    startup.blocked_operations = lambda: ("open",)
error = failed()
assert error.code is (ExitCode.FAILED if %r == "state" else ExitCode.NOT_ISOLATED)
everything_released()
''' % (problem, problem), runtime)


def test_a_failing_cleanup_does_not_hide_the_reason_or_stop_the_rest(runtime):
    passes(r'''
from eren.core.facade import ErenFacade
real = ErenFacade.stop
def broken(self):
    real(self)
    raise RuntimeError("private words")
ErenFacade.stop = broken
startup.blocked_operations = lambda: ("open",)
error = failed()
assert error.code is ExitCode.NOT_ISOLATED
assert logging.getLogger().handlers == []
from webui.instance_lock import InstanceLock
assert InstanceLock(runtime / "locks" / experimental_paths.LOCK_NAME).acquire()
print("PASSED", flush=True)
os._exit(0)
''', runtime)


# -- boundaries ------------------------------------------------------------------------------------


def test_webui_uses_no_qt_no_network_outside_the_server_and_eren_only_through_its_core():
    allowed = {"desktop.system.log_manager"}
    network = {"socket"}  # for the server alone; the core does not even load it
    for path in sorted((REPO_ROOT / "webui").rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else (
                [node.module or ""] if isinstance(node, ast.ImportFrom) else [])
            for name in names:
                root = name.split(".")[0]
                assert root not in network or path.name == "server.py", (path.name, name)
                assert name != "webui.server" or path.name == "__main__.py", (path.name, name)
                assert root not in {"PyQt6", "integrations", "http", "socketserver", "asyncio", "webbrowser",
                                    "subprocess", "urllib"}, (path.name, name)
                assert root != "desktop" or name in allowed, (path.name, name)
                assert root != "eren" or name.startswith("eren.core."), (path.name, name)
            assert getattr(node, "id", None) != "create_default_facade"
