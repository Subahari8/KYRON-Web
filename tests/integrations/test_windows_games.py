"""Web M5-F2: which program is a game. No program of the user is looked at."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from integrations.windows.games import GameWindows, Running, is_never, lies_with_games


@pytest.fixture
def epic(tmp_path) -> Path:
    folder = tmp_path / "Zebrafinch Game"
    (folder / ".egstore").mkdir(parents=True)
    (folder / "bin" / "x64").mkdir(parents=True)
    return folder


def test_epics_marker_counts_in_every_folder_below(epic, tmp_path):
    assert lies_with_games(epic / "Zebra.exe") and lies_with_games(epic / "bin" / "x64" / "Zebra.exe")
    assert not lies_with_games(tmp_path / "Zebra.exe")
    (tmp_path / "other").mkdir()
    (tmp_path / "other" / ".egstore").write_text("a file, not a folder")
    assert not lies_with_games(tmp_path / "other" / "Zebra.exe")


@pytest.mark.parametrize("path, game", [
    (r"E:\SteamLibrary\steamapps\common\Zebra\Zebra.exe", True), (r"e:\steamlibrary\STEAMAPPS\Common\Zebra\bin\z.exe", True),
    (r"E:\SteamLibrary\steamapps\downloading\z.exe", False), (r"C:\Program Files (x86)\Steam\steam.exe", False),
    (r"F:\Games\Zebra\zebra.exe", True), (r"F:\GamesOfOthers\zebra.exe", False), (r"E:\Game\zebra.exe", True),
    (r"\\server\steamapps\common\zebra.exe", False), (r"C:\Windows\explorer.exe", False)])
def test_places(path, game):
    assert lies_with_games(Path(path)) == game


@pytest.mark.parametrize("name", ["UnityCrashHandler64.exe", "setup.exe", "unins000.exe", "GameLauncher.exe", "QtWebEngineProcess.exe",
                                  "EasyAntiCheat_EOS.exe", "vcredist_x64.exe", "dy_login_tool.exe", "CrashReportClient.exe", "brave.exe"])
def test_helpers_beside_a_game_are_none(epic, name):
    assert not lies_with_games(epic / name)


def test_browsers_and_windows_itself_are_never_games():
    assert is_never(Path(r"C:\x\Brave.EXE")) and is_never(Path("EpicGamesLauncher.exe")) and not is_never(Path("Sandrock.exe"))


def test_nothing_of_the_user_is_seen_in_a_test():
    assert GameWindows().in_front() is None


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_a_run_is_known_by_its_number_its_beginning_and_its_file():
    from integrations.windows.desk import _began
    from integrations.windows.programs import WindowsApi
    process = subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE)
    try:
        run = Running(process.pid, _began(process.pid), WindowsApi._path_of(process.pid))
        windows = GameWindows()
        assert windows.runs(run) and not windows.runs(Running(run.process, run.began + 1, run.path))
        assert not windows.runs(Running(run.process, run.began, Path("other.exe")))
    finally:
        process.communicate(b"\n", 20)
    assert not windows.runs(run)
