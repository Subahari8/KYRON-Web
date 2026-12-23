"""KYRON Web Experimental, Phase 1: existing parts work from the isolated folder and leave the original's data alone."""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from desktop.system.single_instance import SingleInstance
from integrations.obs.client import ObsClient
from shared.configuration.experimental_paths import LOCK_NAME, ExperimentalPaths, PathIsolationError

REPO_ROOT = Path(__file__).resolve().parents[3]

# Runs in its own process, because an audit hook cannot be removed again.
# It records every file, folder or database the parts touch in the original's locations.
USE_EVERY_PART = r'''
import os, sys
from datetime import date
from pathlib import Path
forbidden = [os.path.normcase(p) for p in (os.path.join(os.environ["LOCALAPPDATA"], "KYRON"), r"C:\Dev\KYRON_UNIFIED")]
touched = []
def watch(event, args):
    if event == "open" or event.startswith(("os.", "sqlite3.", "shutil.", "winreg.", "socket.connect", "subprocess.")):
        for value in args:
            if isinstance(value, (str, bytes, os.PathLike)):
                text = os.path.normcase(os.fsdecode(value))
                if event.startswith(("winreg.", "socket.", "subprocess.")) or any(text.startswith(f) for f in forbidden):
                    touched.append(event)
sys.addaudithook(watch)

from desktop.system.log_manager import LogManager
from desktop.system.single_instance import SingleInstance
from eren.ai.config import load_ai_config
from eren.conversation.continuity import BriefingDateStore
from eren.engines.web import WebCommands
from eren.execution.history import MissionStore
from eren.files.folders import FolderStore
from eren.memory.commands import CommandKind, MemoryCommand
from eren.memory.user_memory import UserMemory
from integrations.obs.client import load_settings
from shared.configuration.config_manager import ConfigManager
from shared.configuration.experimental_paths import LOCK_NAME, ExperimentalPaths
from shared.storage.file_index import FileIndex

paths = ExperimentalPaths(sys.argv[1])
paths.prepare()
instance = SingleInstance(paths.locks, LOCK_NAME)
assert instance.acquire()
logs = LogManager(paths.logs)
logs.configure()
config = ConfigManager(paths.settings)
config.load()
config.save()
load_ai_config(paths.ai_config)
load_settings(paths.obs_config)
memory = UserMemory(paths.memory)
memory.execute(MemoryCommand(CommandKind.REMEMBER, "test colour", "invented blue"))
assert "invented blue" in memory.execute(MemoryCommand(CommandKind.RECALL, "test colour")).message
missions = MissionStore(paths.missions)
missions.save((), ())
missions.load()
briefing = BriefingDateStore(paths.briefing)
briefing.record(date(2026, 1, 2))
assert not briefing.due(date(2026, 1, 2))
folders = FolderStore(paths.files_root / "folders.json")
folders.save((r"C:\Invented",))
assert folders.load() == (r"C:\Invented",)
index = FileIndex(paths.files_root / "index.sqlite3")
index.replace_all(())
assert index.count() == 0
WebCommands(paths.web_config, opener=lambda address: True).answer("open www.example.com")
logs.shutdown()
instance.release()
print("TOUCHED", sorted(set(touched)))
'''


@pytest.fixture
def paths(tmp_path: Path) -> ExperimentalPaths:
    made = ExperimentalPaths(tmp_path / "runtime")
    made.prepare()
    return made


def test_existing_parts_use_only_the_isolated_folder(tmp_path):
    result = subprocess.run([sys.executable, "-c", USE_EVERY_PART, str(tmp_path / "runtime")], cwd=REPO_ROOT,
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().endswith("TOUCHED []")
    assert not (Path(os.environ["LOCALAPPDATA"]) / "KYRON").exists()
    written = {p.relative_to(tmp_path / "runtime").as_posix() for p in (tmp_path / "runtime").rglob("*") if p.is_file()}
    assert {"config/settings.json", "config/web.json", "data/user_memory.json", "data/missions.json",
            "data/briefing.json", "data/files/folders.json", "data/files/index.sqlite3", "logs/kyron.log"} <= written


def test_the_watcher_notices_the_original_location(tmp_path):
    """Proof that the test above can fail: one part left on its default location is reported."""
    leaking = USE_EVERY_PART.replace("UserMemory(paths.memory)", "UserMemory()")
    assert leaking != USE_EVERY_PART
    result = subprocess.run([sys.executable, "-c", leaking, str(tmp_path / "runtime")], cwd=REPO_ROOT,
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    assert "'open'" in result.stdout


def test_the_experimental_lock_does_not_meet_the_original_lock(paths):
    original, experimental = SingleInstance(), SingleInstance(paths.locks, LOCK_NAME)
    try:
        assert original.acquire() and experimental.acquire()
        assert (paths.locks / LOCK_NAME).is_file()
        assert original.channel_name != experimental.channel_name
    finally:
        experimental.release()
        original.release()


def test_a_second_experimental_start_is_refused(paths):
    first, second = SingleInstance(paths.locks, LOCK_NAME), SingleInstance(paths.locks, LOCK_NAME)
    try:
        assert first.acquire() and not second.acquire()
    finally:
        first.release()
        second.release()


def test_the_lock_has_an_experimental_name():
    assert LOCK_NAME == "kyron-web-experimental.lock"


def test_obs_sessions_outside_the_runtime_folder_are_rejected(paths):
    without_a_file = ObsClient(paths.obs_config).settings().recording_root
    with pytest.raises(PathIsolationError):
        paths.require_inside(without_a_file)


def test_obs_sessions_inside_the_runtime_folder_are_accepted(paths):
    paths.obs_config.write_text(json.dumps({"recording_root": str(paths.obs_sessions)}), encoding="utf-8")
    assert paths.require_inside(ObsClient(paths.obs_config).settings().recording_root) == paths.obs_sessions


def test_main_py_does_not_start_kyron_directly():
    """Checked in the source first, so that this test can never start KYRON itself."""
    tree = ast.parse((REPO_ROOT / "main.py").read_text(encoding="utf-8"))
    block = next(node for node in tree.body if isinstance(node, ast.If))
    called = {node.func.id for node in ast.walk(block) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
    assert "main" not in called


def test_running_main_py_stops_with_a_message(tmp_path):
    test_main_py_does_not_start_kyron_directly()
    result = subprocess.run([sys.executable, "main.py"], cwd=REPO_ROOT, capture_output=True, text=True, timeout=30)
    assert result.returncode == 1 and "experimental copy" in result.stderr
    assert not (Path(os.environ["LOCALAPPDATA"]) / "KYRON").exists()
