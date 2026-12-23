"""KYRON Web Experimental, Phase 1: every data path stays inside the experimental runtime folder."""

from __future__ import annotations

import os
import subprocess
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
    assert ep.RUNTIME_ROOT == Path(r"C:\Dev\KYRON_WEB_EXPERIMENTAL\runtime")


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
    r"C:\Dev\KYRON_WEB_EXPERIMENTAL\app\main.py",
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
    monkeypatch.setattr(ep, "RUNTIME_ROOT", tmp_path / "runtime")
    paths = ep.start_paths()
    assert paths.runtime == tmp_path / "runtime" and paths.locks.is_dir()


def test_messages_do_not_contain_the_rejected_path(paths):
    with pytest.raises(ep.PathIsolationError) as caught:
        paths.require_inside(r"C:\Private Name\file.json")
    assert "Private Name" not in str(caught.value)
