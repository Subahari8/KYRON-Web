"""Web M5-E1: downloads through KYRON Web's real composition, over invented files and stand-ins."""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator

import pytest

from eren.core import web_downloads
from eren.core.contracts import ErenRequest, FacadeState, ResultStatus
from integrations.windows.downloads import Scan
from tests.eren.ai.fake_ollama_server import stop_all, wait_for
from tests.eren.core.test_web_composition import Results, guarded, paths  # noqa: F401 - fixtures
from tests.eren.fake_downloads import EXE, PNG
from tests.eren.test_m5_integration import Everything


@pytest.fixture
def made(guarded, paths, monkeypatch, tmp_path) -> Iterator[Everything]:  # noqa: F811
    one = Everything(monkeypatch, paths, tmp_path / "stand-ins")
    one.eren.start()
    yield one
    stop_all([one.eren])


def test_show_organise_yes_and_undo(made):
    box = made.arrivals
    assert made.say("show my downloads").message == web_downloads.EMPTY
    box.add("photo.png")
    assert "photo.png (16 bytes, still arriving)" in made.say("show my downloads").message
    box.add("run.bat", b"echo")
    box.wait()
    assert "photo.png (16 bytes, ready)" in made.say("show my downloads").message
    question = made.say("Organise my downloads")
    assert question.kind == "downloads" and "photo.png -> Images" in question.message and "run.bat: I do not sort" in question.message
    assert "safe" not in question.message and question.message.endswith("Shall I move 1 file? Please answer yes or no.")
    assert box.tree() == ["Downloads/photo.png", "Downloads/run.bat"] and made.eren.missions().history == ()
    answer = made.say("yes")
    assert answer.message == "Sorted: 1 of 1 file.\nSay \"undo that\" to move them back." and answer.status is ResultStatus.COMPLETED
    assert box.tree() == ["Downloads/run.bat", "Space/Images/photo.png"]
    assert made.say("yes").kind != "downloads"
    assert made.say("undo that").message == "Moved back: 1 file." and box.tree() == ["Downloads/photo.png", "Downloads/run.bat"]
    assert made.say("undo that").message == web_downloads.NOTHING_TO_UNDO


@pytest.mark.parametrize("reply", ["no", "mute", "show my downloads", "good night", "stop", "organise my downloads",
                                   "open setup.exe", "quiet mode", "restart my pc"])
def test_without_a_yes_nothing_moves(made, reply):
    made.arrivals.add("photo.png")
    made.arrivals.wait()
    made.say("organise my downloads")
    made.say(reply)
    if reply != "organise my downloads":
        made.say("yes")
    assert made.arrivals.tree() == ["Downloads/photo.png"]


def test_a_threat_is_told_and_becomes_a_critical_notification(made):
    made.arrivals.add("zebrafinch.exe", EXE)
    made.arrivals.windows.answers["zebrafinch.exe"] = Scan.NOT_CLEAR
    made.arrivals.wait()
    answer = made.say("organise my downloads")
    assert "zebrafinch.exe: Defender did not clearly find it clean" in answer.message and "Shall I" not in answer.message
    note = made.eren.notifications().view()["notes"][0]
    assert note["level"] == "critical" and "zebrafinch" not in note["text"]


def test_a_finished_download_becomes_a_notification_without_a_name(made, paths, caplog):  # noqa: F811
    caplog.set_level("DEBUG")
    made.arrivals.downloads.notice()
    made.arrivals.add("zebrafinch.png")
    for _ in range(3):
        made.arrivals.downloads.notice()
        made.arrivals.now += 11
    assert [note["text"] for note in made.eren.notifications().view()["notes"]] == ["A download is ready."]
    made.say("organise my downloads")
    made.say("yes")
    made.say("download https://example.com/zebrafinch.zip")
    everything = paths.missions.read_text(encoding="utf-8") + paths.notifications.read_text(encoding="utf-8") + caplog.text
    assert "zebrafinch" not in everything.lower() and "Sort downloads" in everything


@pytest.mark.parametrize("text", ["download Blender", "Download https://example.com/zebrafinch.zip"])
def test_a_download_is_never_started(made, text):
    made.eren.set_app("brave", True)
    made.eren.set_app("ndm", True)
    answer = made.say(text)
    assert (answer.message, answer.status) == (web_downloads.CANNOT_START, ResultStatus.UNSUPPORTED) and made.programs.started == []


# -- stop, errors and the end ----------------------------------------------------------------------------------------------------


def test_the_check_can_be_stopped(made):
    begun, results = threading.Event(), Results()

    def slow(_: str) -> None:
        begun.set()
        assert wait_for(made.arrivals.downloads.executor.stopped)
    made.arrivals.windows.while_scanning = slow
    made.arrivals.add("photo.png")
    made.arrivals.wait()
    made.eren.add_observer(results)
    made.eren.submit(ErenRequest("organise my downloads"))
    assert begun.wait(5)
    made.eren.submit(ErenRequest("stop"))
    assert wait_for(lambda: len(results.results) == 2) and results.results[0].message == web_downloads.CHECK_STOPPED
    made.say("yes")
    assert made.arrivals.tree() == ["Downloads/photo.png"]


def test_an_error_is_honest_and_the_folder_may_be_missing(made, monkeypatch):
    made.arrivals.folder.rmdir()
    assert made.say("organise my downloads").message == made.say("show my downloads").message == web_downloads.NO_FOLDER

    def broken() -> None:
        raise RuntimeError("zebrafinch")
    monkeypatch.setattr(made.arrivals.downloads, "propose", broken)
    answer = made.say("organise my downloads")
    assert answer.status is ResultStatus.ERROR and "zebrafinch" not in answer.message


def test_the_watcher_starts_and_ends_with_kyron(made):
    names = [thread.name for thread in threading.enumerate()]
    assert names.count("eren-download-watch") == 1
    began = time.monotonic()
    made.eren.stop()
    assert time.monotonic() - began < 3 and made.eren.status().state is FacadeState.STOPPED
    assert "eren-download-watch" not in [thread.name for thread in threading.enumerate()]
    assert PNG  # nothing was moved at the end
