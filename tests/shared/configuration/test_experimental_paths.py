"""KYRON Web Experimental, Phase 1: every data path stays inside the experimental runtime folder."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from shared.configuration import experimental_paths as ep

FOLDERS = {"config", "data", "logs", "cache", "backups", "locks", "obs-sessions"}


@pytest.fixture
def paths(tmp_path: Path) -> ep.ExperimentalPaths:
    return ep.ExperimentalPaths(tmp_path / "runtime")


def junction(link: Path, target: Path) -> None:
    """A folder link that needs no administrator rights."""
    subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)


def test_the_runtime_folder_is_the_authorised_one():
    assert ep.RUNTIME_ROOT == Path(r"C:\KYRON_WEB\runtime")


def test_each_kind_of_data_has_its_authorised_folder(paths):
    root = paths.runtime
    assert paths.settings.parent == paths.ai_config.parent == paths.obs_config.parent == root / "config"
    assert paths.web_config.parent == root / "config"
    assert paths.memory.parent == paths.missions.parent == paths.briefing.parent == root / "data"
    assert paths.files_root.parent == root / "data"
    assert (paths.logs, paths.cache, paths.backups) == (root / "logs", root / "cache", root / "backups")
    assert (paths.locks, paths.obs_sessions) == (root / "locks", root / "obs-sessions")


def test_no_two_stores_share_a_path(paths):
    assert len(set(paths.all())) == len(paths.all())


def test_making_the_object_writes_nothing(paths):
    assert not paths.runtime.exists()


def test_prepare_creates_exactly_the_authorised_folders(paths):
    paths.prepare()
    assert {entry.name for entry in paths.runtime.iterdir()} == FOLDERS


def test_a_path_inside_is_accepted(paths):
    wanted = paths.runtime / "data" / "new" / "file.json"
    assert paths.require_inside(wanted) == wanted


@pytest.mark.parametrize("outside", [
    r"C:\Dev\KYRON_UNIFIED\config\settings\settings.json",
    r"c:\dev\kyron_unified",
    r"C:\KYRON_WEB\app\main.py",
    r"C:\Dev\KYRON_WEB_EXPERIMENTAL\runtime\data\user_memory.json",
    r"E:\Recorded_Projects",
    r"C:\Windows",
    r"\\server\share\file.json",
    r"\\?\C:\Dev\KYRON_UNIFIED\main.py",
    "",
    "data/file.json",
    r"C:file.json",
])
def test_paths_outside_are_rejected(paths, outside):
    with pytest.raises(ep.PathIsolationError):
        paths.require_inside(outside)


def test_the_original_data_folder_is_rejected(paths):
    with pytest.raises(ep.PathIsolationError):
        paths.require_inside(Path(os.environ["LOCALAPPDATA"]) / "KYRON" / "memory" / "user_memory.json")


def test_climbing_out_with_dots_is_rejected(paths):
    with pytest.raises(ep.PathIsolationError):
        paths.require_inside(str(paths.runtime) + r"\data\..\..\elsewhere.json")


def test_a_neighbour_with_the_same_beginning_is_rejected(paths):
    with pytest.raises(ep.PathIsolationError):
        paths.require_inside(Path(str(paths.runtime) + "-old") / "file.json")


def test_a_hidden_stream_name_is_rejected(paths):
    with pytest.raises(ep.PathIsolationError):
        paths.require_inside(str(paths.runtime / "data" / "file.json") + ":hidden")


def test_a_folder_link_leading_outside_stops_the_start(paths, tmp_path):
    (tmp_path / "outside").mkdir()
    paths.runtime.mkdir()
    junction(paths.runtime / "data", tmp_path / "outside")
    with pytest.raises(ep.PathIsolationError):
        paths.prepare()
    assert list((tmp_path / "outside").iterdir()) == []


def test_a_runtime_folder_that_is_itself_a_link_is_rejected(tmp_path):
    (tmp_path / "outside").mkdir()
    junction(tmp_path / "runtime", tmp_path / "outside")
    with pytest.raises(ep.PathIsolationError):
        ep.ExperimentalPaths(tmp_path / "runtime")


@pytest.mark.parametrize("root", [r"C:\Dev\KYRON_UNIFIED", r"C:\Dev\KYRON_UNIFIED\runtime", r"C:\Dev", "C:\\", "runtime"])
def test_a_runtime_folder_touching_the_original_is_rejected(root):
    with pytest.raises(ep.PathIsolationError):
        ep.ExperimentalPaths(root)


def test_a_runtime_folder_in_the_original_data_is_rejected():
    with pytest.raises(ep.PathIsolationError):
        ep.ExperimentalPaths(Path(os.environ["LOCALAPPDATA"]) / "KYRON")


def test_the_start_uses_only_the_authorised_folder(tmp_path, monkeypatch):
    turned_on = []
    monkeypatch.setattr(ep, "install_original_guard", lambda: turned_on.append((tmp_path / "runtime").exists()))
    monkeypatch.setattr(ep, "RUNTIME_ROOT", tmp_path / "runtime")
    paths = ep.start_paths()
    try:
        assert paths.runtime == tmp_path / "runtime" and paths.locks.is_dir()
        assert turned_on == [False]  # the guard comes before the first folder is made
    finally:
        paths.release()


def test_messages_do_not_contain_the_rejected_path(paths):
    with pytest.raises(ep.PathIsolationError) as caught:
        paths.require_inside(r"C:\Private Name\file.json")
    assert "Private Name" not in str(caught.value)


# -- M1 step 1: files and folders already there, and folders replaced later ------------------------


def test_a_link_anywhere_in_the_runtime_folder_stops_the_start(paths, tmp_path):
    (tmp_path / "outside").mkdir()
    (paths.runtime / "logs" / "old").mkdir(parents=True)
    junction(paths.runtime / "logs" / "old" / "link", tmp_path / "outside")
    with pytest.raises(ep.PathIsolationError):
        paths.prepare()


def test_a_hard_linked_file_stops_the_start(paths, tmp_path):
    outside = tmp_path / "outside.json"
    outside.write_text("invented original", encoding="utf-8")
    paths.memory.parent.mkdir(parents=True)
    os.link(outside, paths.memory)
    with pytest.raises(ep.PathIsolationError):
        paths.prepare()
    assert outside.read_text(encoding="utf-8") == "invented original"


def test_a_file_that_cannot_be_checked_stops_the_start(paths, monkeypatch):
    paths.memory.parent.mkdir(parents=True)
    paths.memory.write_text("x", encoding="utf-8")

    def no_answer(*args: object, **kwargs: object) -> None:
        raise PermissionError("no answer")

    monkeypatch.setattr(ep.os, "stat", no_answer)
    with pytest.raises(ep.PathIsolationError):
        paths.verify()


def test_a_refused_start_creates_no_folder(paths, tmp_path):
    (tmp_path / "outside").mkdir()
    paths.runtime.mkdir()
    junction(paths.runtime / "locks", tmp_path / "outside")
    with pytest.raises(ep.PathIsolationError):
        paths.prepare()
    assert [entry.name for entry in paths.runtime.iterdir()] == ["locks"]


def test_the_folders_cannot_be_replaced_while_in_use(paths, tmp_path):
    paths.prepare()
    try:
        for folder in (paths.runtime, paths.memory.parent, paths.files_root, paths.logs, paths.locks):
            with pytest.raises(OSError):
                folder.rename(tmp_path / "moved")
        with pytest.raises(OSError):
            tmp_path.rename(tmp_path.with_name("moved"))
        paths.memory.with_suffix(".tmp").write_text("saved", encoding="utf-8")
        os.replace(paths.memory.with_suffix(".tmp"), paths.memory)
        assert paths.memory.read_text(encoding="utf-8") == "saved"
    finally:
        paths.release()
    paths.release()  # harmless
    paths.logs.rename(tmp_path / "moved")


def test_held_says_whether_the_folders_are_protected(paths):
    assert not paths.held
    paths.prepare()
    assert paths.held
    paths.release()
    assert not paths.held


def test_a_folder_that_cannot_be_held_stops_the_start(paths, monkeypatch):
    monkeypatch.setattr(ep, "_hold_folder", lambda folder: None)
    with pytest.raises(ep.PathIsolationError):
        paths.prepare()


def test_a_folder_swapped_between_the_checks_is_noticed(paths, tmp_path, monkeypatch):
    (tmp_path / "outside").mkdir()
    real_hold = ep._hold_folder

    def swap_then_hold(folder: Path) -> int | None:
        if folder == paths.logs:
            folder.rmdir()
            junction(folder, tmp_path / "outside")
        return real_hold(folder)

    monkeypatch.setattr(ep, "_hold_folder", swap_then_hold)
    with pytest.raises(ep.PathIsolationError):
        paths.prepare()
    paths.memory.parent.rename(tmp_path / "moved")  # a refused start holds nothing


def test_a_real_start_turns_on_the_guard(tmp_path):
    script = (
        "import sys\n"
        "from pathlib import Path\n"
        "from shared.configuration import experimental_paths as ep, original_guard\n"
        "ep.RUNTIME_ROOT = Path(sys.argv[1])\n"
        "ep.start_paths()\n"
        "print(original_guard.guard_is_active())\n"
    )
    result = subprocess.run([sys.executable, "-B", "-c", script, str(tmp_path / "runtime")],
                            cwd=Path(__file__).resolve().parents[3], capture_output=True, text=True, timeout=60)
    assert result.stdout.strip() == "True", result.stderr
