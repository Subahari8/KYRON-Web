"""Web M5-F2: a game changes the mode by itself, in the real composition, over stand-ins."""

from __future__ import annotations

import dataclasses
from collections.abc import Iterator

import pytest

from eren.ai.web import CHAT_MODEL
from eren.core import web_composition, web_modes
from eren.core.web_notifications import WARNING
from eren.engines.games import GameWatch
from shared.storage.games import GameListStore
from tests.eren.ai.fake_ollama_server import stop_all, wait_for
from tests.eren.core.test_web_composition import guarded, paths  # noqa: F401 - fixtures
from tests.eren.core.test_web_modes import Kyron
from tests.eren.fake_system import GB, INVENTED, FakeGames

GAME, OTHER = r"F:\Games\Zebra\zebrafinch.exe", r"C:\Tools\penguin.exe"


class Player(Kyron):
    def __init__(self, monkeypatch, held, folder) -> None:  # noqa: F811
        self.windows, self.now = FakeGames(), 0.0

        def games(own, system) -> GameWatch:
            self.watch = GameWatch(GameListStore(own), system.values, self.windows, clock=lambda: self.now)
            self.watch._ended.set()  # the test looks itself
            return self.watch
        monkeypatch.setattr(web_composition, "create_games", games)
        super().__init__(monkeypatch, held, folder, running=True)

    def wait(self, seconds: float) -> None:
        for _ in range(int(seconds / 2.5)):
            self.now += 2.5
            self.watch.look()

    def play(self, path: str = GAME):
        game = self.windows.start(path)
        self.wait(15)
        return game

    def stop_playing(self, game) -> None:
        self.windows.end(game)
        self.wait(70)

    def notes(self) -> list[str]:
        return [note["text"] for note in self.eren.notifications().view()["notes"]]


@pytest.fixture
def player(guarded, paths, monkeypatch, tmp_path) -> Iterator[Player]:  # noqa: F811
    made = Player(monkeypatch, paths, tmp_path / "programs")
    yield made
    stop_all([made.eren, made.ollama])


@pytest.mark.parametrize("before", ["normal", "creation"])
def test_a_game_turns_gaming_mode_on_and_the_earlier_mode_returns(player, before):
    if before == "creation":
        player.say("creation mode")
    player.ollama.loaded[CHAT_MODEL] = "5m"
    seen = []
    player.eren.add_observer(type("Page", (), {"on_status": lambda _, status: seen.append(player.eren.mode()),
                                               "on_result": lambda *_: None})())
    game = player.play()
    assert player.eren.mode() == "gaming" and seen[-1] == "gaming" and wait_for(lambda: player.ollama.loaded == {}, 5)
    assert player.say("is a game running").message == "Yes, a game is running: zebrafinch."
    player.stop_playing(game)
    assert player.eren.mode() == before and seen[-1] == before and player.runtime.sparing is (before == "creation")
    assert len(player.notes()) == 2


@pytest.mark.parametrize("words, stays", [("normal mode", "normal"), ("stop gaming mode", "normal"), ("gaming mode", "gaming"),
                                          ("creation mode", "creation")])
def test_what_the_user_says_during_a_game_wins(player, words, stays):
    game = player.play()
    player.say(words)
    player.wait(100)
    assert player.eren.mode() == stays
    player.stop_playing(game)
    assert player.eren.mode() == stays


def test_gaming_mode_chosen_before_the_game_stays_after_it(player):
    player.say("gaming mode")
    player.stop_playing(player.play())
    assert player.eren.mode() == "gaming" and player.notes() == []


def test_the_next_game_counts_again_after_normal_mode(player):
    game = player.play()
    player.say("normal mode")
    player.stop_playing(game)
    player.play()
    assert player.eren.mode() == "gaming"


def test_this_is_a_game(player, paths):  # noqa: F811
    assert player.say("this is a game").message == web_modes.NO_PROGRAM
    player.play(OTHER)
    player.windows.start(r"C:\Brave\brave.exe")
    player.wait(5)
    assert player.eren.mode() == "normal"
    assert "penguin.exe" in player.say("this is a game").message
    player.say("no")
    player.say("yes")
    assert player.watch.own() == ()
    player.say("this is a game")
    assert "is on your list" in player.say("yes").message and paths.games_config.is_file()
    assert "1. penguin.exe" in player.say("show my games").message and "Tools" not in player.say("show my games").message
    player.stop_playing(player.play(OTHER))
    assert player.say("remove 2 from my games").message == web_modes.NO_SUCH_GAME
    assert "not touched" in player.say("remove 1 from my games").message
    assert player.say("show my games").message == web_modes.NO_OWN_GAMES


def test_the_question_means_the_program_that_was_named(player):
    player.play(OTHER)
    player.say("this is a game")
    player.play(r"C:\Tools\walrus.exe")
    player.say("yes")
    assert player.watch.own() == (OTHER,)


def test_a_shortage_becomes_a_warning_without_a_name(player):
    player.play()
    player.system.now = dataclasses.replace(INVENTED, memory_used=int(15.2 * GB))
    player.wait(60)
    warnings = [note for note in player.eren.notifications().view()["notes"] if note["level"] == WARNING]
    assert len(warnings) == 1 and "memory was almost full" in warnings[0]["text"]


def test_a_damaged_list_is_told(guarded, paths, monkeypatch, tmp_path):  # noqa: F811
    paths.games_config.write_text("{damaged", encoding="utf-8")
    player = Player(monkeypatch, paths, tmp_path / "programs")
    assert any("list of games could not be used" in text for text in player.notes())
    stop_all([player.eren, player.ollama])


def test_no_name_of_a_game_is_logged_or_kept(player, paths, caplog):  # noqa: F811
    caplog.set_level("DEBUG")
    game = player.play()
    for text in ("is a game running", "this is a game", "yes", "show my games"):
        player.say(text)
    player.stop_playing(game)
    kept = "".join(path.read_text(encoding="utf-8") for path in (paths.missions, paths.notifications) if path.exists())
    assert "zebra" not in caplog.text.lower() and "zebra" not in kept.lower() and "A game began." in caplog.text
