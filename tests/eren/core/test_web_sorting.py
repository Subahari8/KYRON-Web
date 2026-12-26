"""Web M5-E3: sorting downloads automatically, through KYRON Web's real composition, over invented files and stand-ins."""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator

import pytest

from eren.core import web_downloads
from eren.core.contracts import ErenRequest, ResultStatus
from eren.core.web_facade import STOPPED
from eren.engines.downloads import Downloads
from integrations.windows.downloads import Scan
from tests.eren.ai.fake_ollama_server import stop_all, wait_for
from tests.eren.core.test_web_composition import Results, guarded, paths  # noqa: F401 - fixtures
from tests.eren.fake_downloads import EXE
from tests.eren.test_m5_integration import Everything

ONE = "1 download was sorted into your E workspace."


class Sorter(Everything):
    """KYRON Web whose folder is looked at only when the test says so."""

    ended = False  # whether the check that ``during_the_check`` began was told to end

    def look(self) -> None:
        self.arrivals.downloads.notice()

    def arrive(self, *names: str, content: bytes | None = None) -> None:
        """New files come and are finished."""
        self.look()
        for name in names:
            self.arrivals.add(name, content or b"\x89PNG\r\n\x1a\n" + name.encode())
        self.look()
        self.arrivals.now += 11
        self.look()

    def told(self) -> list[str]:
        """The texts of all notifications about downloads, the oldest first."""
        return [note["text"] for note in reversed(self.eren.notifications().view()["notes"]) if note["source"] == "Downloads"]


@pytest.fixture
def quiet(monkeypatch) -> None:
    monkeypatch.setattr(Downloads, "_watch", lambda self: None)


@pytest.fixture
def made(guarded, paths, monkeypatch, tmp_path, quiet) -> Iterator[Sorter]:  # noqa: F811
    one = Sorter(monkeypatch, paths, tmp_path / "stand-ins")
    one.eren.start()
    yield one
    stop_all([one.eren])


@pytest.fixture
def on(made) -> Sorter:
    assert made.say("Sort downloads automatically").message == web_downloads.ON
    return made


def test_it_is_off_until_the_user_says_so(made, paths):  # noqa: F811
    made.arrive("a.png")
    assert made.arrivals.tree() == ["Downloads/a.png"] and made.told() == ["A download is ready."]
    assert made.say("are my downloads sorted automatically?").message == web_downloads.OFF_ALREADY
    assert not paths.downloads_config.exists()


def test_what_arrives_is_sorted_and_what_lay_there_stays(made):
    made.arrivals.add("old.png")
    made.look()
    made.arrivals.now += 11
    made.look()
    assert "say \"organise my downloads\"" in made.say("sort downloads automatically").message
    made.arrive("new.png")
    assert made.arrivals.tree() == ["Downloads/old.png", "Space/Images/new.png"] and made.told() == [ONE]
    assert "new.png" in made.arrivals.windows.marked and made.arrivals.windows.scanned == ["new.png"]
    made.arrive("next.png")
    assert made.told() == [ONE, ONE]  # one for each run, although the text is the same


def test_the_last_ones_are_named_and_can_be_moved_back_for_good(on):
    assert on.say("what did you sort?").message == web_downloads.NOTHING_SORTED
    on.arrive("a.png", "b.png")
    assert on.told() == ["2 downloads were sorted into your E workspace."]
    assert "a.png -> Images\nb.png -> Images" in on.say("what did you sort?").message
    assert on.say("undo that").message == "Moved back: 2 files."
    on.arrivals.now += 60
    on.look()
    on.look()
    assert on.arrivals.tree() == ["Downloads/a.png", "Downloads/b.png"] and len(on.told()) == 1


def test_what_is_not_certain_stays_and_is_tried_once(on):
    on.arrive("run.bat", content=b"echo")
    on.arrive("fake.pdf")
    assert on.told() == ["1 download stays in E:\\Downloads. Say \"organise my downloads\" to see why."] * 2
    on.arrivals.windows.answers["zebrafinch.exe"] = Scan.NOT_CLEAR
    on.arrive("zebrafinch.exe", content=EXE)
    for _ in range(3):
        on.look()
    assert on.arrivals.tree() == ["Downloads/fake.pdf", "Downloads/run.bat", "Downloads/zebrafinch.exe"]
    assert on.arrivals.windows.scanned == ["zebrafinch.exe"] and len(on.told()) == 3
    assert "did not clearly find a download clean" in on.told()[-1]


def test_an_unfinished_file_waits(on):
    on.look()
    on.arrivals.add("film.mp4.part")
    on.arrivals.add("a.png")
    on.arrivals.windows.busy.add("a.png")
    on.look()
    on.arrivals.now += 60
    on.look()
    assert on.arrivals.tree() == ["Downloads/a.png", "Downloads/film.mp4.part"] and on.told() == []


def test_the_setting_stays_after_a_restart_and_off_is_off(guarded, paths, monkeypatch, tmp_path, quiet):  # noqa: F811
    first = Sorter(monkeypatch, paths, tmp_path / "1")
    first.eren.start()
    first.say("sort downloads automatically")
    stop_all([first.eren])
    second = Sorter(monkeypatch, paths, tmp_path / "2")
    second.eren.start()
    second.arrive("a.png")
    assert second.arrivals.tree() == ["Space/Images/a.png"]
    assert second.say("stop sorting automatically").message == web_downloads.OFF
    second.arrive("b.png")
    assert second.arrivals.tree() == ["Downloads/b.png", "Space/Images/a.png"] and second.told()[-1] == "A download is ready."
    assert json.loads(paths.downloads_config.read_text(encoding="utf-8")) == {"format": 1, "automatic": False}
    stop_all([second.eren])


@pytest.mark.parametrize("content", ["{damaged", "[]", '{"format": 1, "automatic": "yes"}', '{"format": 2, "automatic": true}'])
def test_an_unusable_setting_means_off(guarded, paths, monkeypatch, tmp_path, quiet, content):  # noqa: F811
    paths.downloads_config.write_text(content, encoding="utf-8")
    one = Sorter(monkeypatch, paths, tmp_path / "1")
    one.eren.start()
    assert "could not be used" in one.told()[0]
    one.arrive("a.png")
    assert one.arrivals.tree() == ["Downloads/a.png"]
    assert paths.downloads_config.with_name("downloads.unusable-1.json").read_text(encoding="utf-8") == content
    stop_all([one.eren])


def test_a_setting_that_cannot_be_saved_changes_nothing(made, monkeypatch):
    def full(*_: object) -> None:
        raise OSError(28, "disk full")
    monkeypatch.setattr("shared.storage.downloads.write_safely", full)
    answer = made.say("sort downloads automatically")
    assert (answer.message, answer.status) == (web_downloads.NOT_SAVED, ResultStatus.ERROR)
    made.arrive("a.png")
    assert made.arrivals.tree() == ["Downloads/a.png"]


# -- beside the user ----------------------------------------------------------------------------------------------------------


def test_in_gaming_mode_it_waits(on):
    on.say("gaming mode")
    on.arrive("a.png")
    on.look()
    assert on.arrivals.tree() == ["Downloads/a.png"] and on.arrivals.windows.scanned == [] and on.told() == []
    on.say("normal mode")
    on.look()
    assert on.arrivals.tree() == ["Space/Images/a.png"] and on.told() == [ONE]


def test_an_open_question_is_never_disturbed(on):
    on.say("stop sorting automatically")
    on.arrive("a.png")
    on.say("sort downloads automatically")
    assert "a.png -> Images" in on.say("organise my downloads").message
    on.arrive("b.png")
    assert on.arrivals.tree() == ["Downloads/a.png", "Downloads/b.png"]
    assert on.say("yes").message.startswith("Sorted: 1 of 1 file.")
    on.look()
    assert on.arrivals.tree() == ["Space/Images/a.png", "Space/Images/b.png"]


def during_the_check(made: Sorter) -> threading.Thread:
    """Begin to sort automatically on another thread, as the watcher does, and stay in Defender's check."""
    begun, once = threading.Event(), []

    def slow(_: str) -> None:
        if not once:
            once.append(1)
            begun.set()
            made.ended = wait_for(made.arrivals.downloads.executor.stopped)
    made.ended = False
    made.look()
    made.arrivals.add("a.png")
    made.look()
    made.arrivals.now += 11
    made.arrivals.windows.while_scanning = slow
    thread = threading.Thread(target=made.look)
    thread.start()
    assert begun.wait(5)
    return thread


@pytest.mark.parametrize("off", [False, True])
def test_stop_ends_it_and_the_file_stays(on, off):
    thread = during_the_check(on)
    answer = on.say("stop sorting automatically" if off else "stop").message
    thread.join(5)
    assert answer.startswith(web_downloads.OFF if off else STOPPED)
    on.look()
    assert on.arrivals.tree() == ["Downloads/a.png"] and on.told() == []


def test_a_request_of_the_user_goes_first_and_the_rest_is_done_afterwards(on):
    thread = during_the_check(on)
    answer = on.say("organise my downloads").message
    thread.join(5)
    assert on.ended and "a.png -> Images" in answer and on.arrivals.tree() == ["Downloads/a.png"]
    on.say("no")
    on.look()
    assert on.arrivals.tree() == ["Space/Images/a.png"] and on.told() == [ONE]


def test_another_command_works_meanwhile_and_its_stop_button_does_not_reach_it(on):
    thread = during_the_check(on)
    assert on.say("mute").kind == "sound" and not on.eren._downloads.cancel()
    assert not on.arrivals.downloads.executor.stopped()
    on.say("stop")
    thread.join(5)


def test_the_end_of_kyron_ends_it_without_a_move(on):
    thread = during_the_check(on)
    on.eren.stop()
    thread.join(5)
    assert not thread.is_alive() and on.arrivals.tree() == ["Downloads/a.png"]


def test_no_name_is_kept_or_logged(on, paths, caplog):  # noqa: F811
    caplog.set_level("DEBUG")
    on.arrive("zebrafinch.png")
    on.say("what did you sort?")
    kept = "".join(path.read_text(encoding="utf-8") for path in (paths.missions, paths.notifications, paths.downloads_config))
    assert "zebrafinch" not in (kept + caplog.text).lower() and "Sort downloads automatically" in kept


def test_fifty_at_once_and_the_others_with_the_next_look(on):
    on.look()
    for number in range(53):
        on.arrivals.add(f"{number}.png", b"\x89PNG\r\n\x1a\n" + str(number).encode())
    on.look()
    on.arrivals.now += 11
    on.look()
    assert on.told() == ["50 downloads were sorted into your E workspace."]
    on.look()
    assert on.told()[-1] == "3 downloads were sorted into your E workspace." and not list(on.arrivals.folder.iterdir())


def test_a_missing_workspace_is_told_once(on):
    on.arrivals.space.rmdir()
    on.arrive("a.png")
    on.look()
    assert on.told() == ["1 download stays in E:\\Downloads. Say \"organise my downloads\" to see why."]


def test_as_a_step(on):
    results = Results()
    on.eren.add_observer(results)
    on.eren.submit(ErenRequest("stop sorting automatically and mute"))
    assert wait_for(lambda: len(results.results) == 1) and web_downloads.OFF in results.results[0].message
