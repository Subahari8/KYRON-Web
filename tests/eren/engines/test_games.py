"""Web M5-F2: a game begins and ends, the user's own list, and what the computer runs out of meanwhile."""

from __future__ import annotations

import dataclasses
import threading

import pytest

from eren.engines import games
from eren.engines.games import Added, Events, GameWatch, Short
from eren.engines.system import SystemValues
from shared.storage.games import GameListStore
from tests.eren.fake_system import FakeGames

GAME, OTHER = r"F:\Games\Zebra\zebrafinch.exe", r"C:\Tools\penguin.exe"
CALM = SystemValues(memory_used=8.0, memory_total=16.0, video_used=2.0, video_total=6.0, graphics_temperature=60)


class World:
    def __init__(self, path) -> None:
        self.now, self.values, self.told, self.measured = 0.0, CALM, [], 0
        self.windows, self.store = FakeGames(), GameListStore(path)
        self.watch = GameWatch(self.store, self._measure, self.windows, clock=lambda: self.now)
        self.watch._watcher = threading.Thread()  # the test looks itself
        self.watch._ended.set()
        self.good = self.watch.begin(Events(lambda: self.told.append("began"), lambda: self.told.append("ended"),
                                            self.told.append))

    def _measure(self) -> SystemValues:
        self.measured += 1
        return self.values

    def wait(self, seconds: float) -> None:
        end = self.now + seconds
        while self.now < end:
            self.now += games.LOOK_SECONDS
            self.watch.look()

    def play(self, path: str = GAME):
        game = self.windows.start(path)
        self.wait(15)
        return game


@pytest.fixture
def world(tmp_path) -> World:
    return World(tmp_path / "games.json")


def test_a_game_begins_after_ten_seconds_in_front(world):
    world.windows.start(GAME)
    world.wait(10)
    assert world.told == [] and world.watch.running() == ""
    world.wait(2.5)
    assert world.told == ["began"] and world.watch.running() == "zebrafinch"
    world.wait(60)
    assert world.told == ["began"]


def test_passing_by_does_not_count(world):
    for _ in range(4):
        world.windows.start(GAME)
        world.wait(7.5)
        world.windows.start(OTHER)
        world.wait(5)
    assert world.told == []


def test_looking_at_something_else_does_not_end_it(world):
    game = world.play()
    world.windows.start(OTHER)
    world.wait(600)
    assert world.told == ["began"]
    world.windows.end(game)
    world.wait(50)
    assert world.told == ["began"] and world.watch.running() == ""
    world.wait(15)
    assert world.told == ["began", "ended"]


def test_a_game_that_starts_itself_again_goes_on(world):
    game = world.play()
    world.windows.end(game)
    world.wait(30)
    game = world.windows.start(GAME)
    world.wait(200)
    assert world.told == ["began"] and world.watch.running() == "zebrafinch"
    world.windows.end(game)
    world.wait(70)
    assert world.told == ["began", "ended"]
    world.play()
    assert world.told == ["began", "ended", "began"]


def test_other_programs_never_count_also_in_full_screen(world):
    world.windows.start(OTHER)
    world.wait(300)
    assert world.told == [] and world.measured == 0


# -- the user's own list -------------------------------------------------------------------------------------------


def test_the_own_list_is_kept_and_counts(world, tmp_path):
    world.windows.start(OTHER)
    world.wait(5)
    world.windows.start(r"C:\Brave\brave.exe")
    world.wait(5)
    program = world.watch.last_other()
    assert str(program) == OTHER and world.watch.add(program) is Added.DONE and world.watch.add(program) is Added.ALREADY
    again = World(tmp_path / "games.json")
    assert again.watch.own() == (OTHER,)
    again.play(OTHER.upper())
    assert again.told == ["began"]
    assert again.watch.remove(OTHER) is Added.DONE and again.watch.remove(OTHER) is Added.ALREADY
    assert World(tmp_path / "games.json").watch.own() == ()


@pytest.mark.parametrize("content", ["{damaged", "[]", '{"format": 2, "programs": []}', '{"format": 1, "programs": ["relative.exe"]}',
                                     '{"format": 1, "programs": [1]}', '{"format": 1, "programs": ["C:\\\\a.txt"]}'])
def test_a_damaged_list_is_kept_aside(tmp_path, content):
    path = tmp_path / "games.json"
    path.write_text(content, encoding="utf-8")
    world = World(path)
    assert not world.good and world.watch.own() == ()
    assert (tmp_path / "games.unusable-1.json").read_text(encoding="utf-8") == content
    world.play()
    assert world.told == ["began"]


def test_a_list_that_cannot_be_read_is_not_overwritten(tmp_path, monkeypatch):
    monkeypatch.setattr(GameListStore, "load", lambda self: (_ for _ in ()).throw(PermissionError()))
    world = World(tmp_path / "games.json")
    world.windows.start(OTHER)
    world.wait(5)
    assert world.watch.add(world.watch.last_other()) is Added.NOT_SAVED and not (tmp_path / "games.json").exists()


def test_a_full_disk_changes_nothing(world, monkeypatch):
    world.windows.start(OTHER)
    world.wait(5)
    monkeypatch.setattr(world.store, "save", lambda _: (_ for _ in ()).throw(OSError("full")))
    assert world.watch.add(world.watch.last_other()) is Added.NOT_SAVED and world.watch.own() == ()


# -- what the computer runs out of -----------------------------------------------------------------------------------


@pytest.mark.parametrize("change, what", [
    ({"memory_used": 14.6}, Short.MEMORY), ({"video_used": 5.7}, Short.VIDEO), ({"graphics_temperature": 88}, Short.HEAT)])
def test_a_shortage_is_told_once_per_game_and_only_if_it_lasts(world, change, what):
    game = world.play()
    world.values = dataclasses.replace(CALM, **change)
    world.wait(25)
    world.values = CALM
    world.wait(10)
    assert world.told == ["began"]
    world.values = dataclasses.replace(CALM, **change)
    world.wait(300)
    assert world.told == ["began", what]
    world.windows.end(game)
    world.wait(70)
    world.play()
    world.wait(60)
    assert world.told == ["began", what, "ended", "began", what]


def test_missing_values_warn_of_nothing_and_only_a_game_is_measured(world):
    world.windows.start(OTHER)
    world.wait(60)
    assert world.measured == 0
    world.values = SystemValues()
    game = world.play()
    world.wait(100)
    assert world.told == ["began"] and 18 <= world.measured <= 26
    world.windows.end(game)
    world.wait(5)
    before = world.measured
    world.wait(100)
    assert world.measured == before


def test_the_watcher_goes_on_after_an_error_and_ends_with_kyron(tmp_path, caplog):
    looks = threading.Semaphore(0)

    class Broken(FakeGames):
        def in_front(self):
            looks.release()
            raise OSError("zebrafinch")
    watch = GameWatch(GameListStore(tmp_path / "games.json"), SystemValues, Broken())
    watch.begin(Events())
    assert looks.acquire(timeout=5) and looks.acquire(timeout=10)
    watch.close()
    assert not watch._watcher.is_alive() and "zebrafinch" not in caplog.text and caplog.text.count("Looking for games failed") == 1
