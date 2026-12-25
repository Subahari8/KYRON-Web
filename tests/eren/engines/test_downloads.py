"""Web M5-E1: noticing, checking and moving downloads, with invented files in temporary folders."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from eren.engines import downloads as engine
from eren.engines.downloads import CHANGED, ENGINE, GROWING, NOT_CLEAR, READY, SAME, UNKNOWN_KIND, WRONG_CONTENT
from eren.execution.registry import ActionOutcome
from eren.planning.plan import Action
from integrations.windows.downloads import Scan
from tests.eren.fake_downloads import EXE, MP4, PDF, PNG, Arrivals, arrivals


@pytest.fixture
def told() -> list[int]:
    return []


@pytest.fixture
def made(tmp_path: Path, told: list[int]) -> Arrivals:
    return arrivals(tmp_path, told.append)


def states(made: Arrivals) -> dict[str, str]:
    return {file.name: file.state for file in made.downloads.look().files}


def sort(made: Arrivals):
    """Propose, say yes and run it, as the core does."""
    proposal = made.downloads.propose()
    made.downloads.executor.agree(proposal.number)
    return proposal, made.downloads.executor.execute(Action(ENGINE, "ORGANISE", (("plan", proposal.number),)))


# -- finished? ------------------------------------------------------------------------------------------------------------


def test_a_file_is_ready_after_ten_quiet_seconds(made):
    made.add("a.png")
    assert states(made) == {"a.png": GROWING}
    made.now += 9.9
    assert states(made) == {"a.png": GROWING}
    made.now += 0.2
    assert states(made) == {"a.png": READY}


def test_growing_starts_the_time_again_even_if_the_time_of_the_file_stands_still(made):
    """As Neat Download Manager does it: seen in the Owner's trial of 2026-12-25."""
    path = made.add("film.mp4", MP4)
    before = os.stat(path)
    made.downloads.look()
    for _ in range(4):
        made.now += 8
        with open(path, "ab") as file:
            file.write(b"more")
        os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
        assert states(made) == {"film.mp4": GROWING}
    made.now += 10
    assert states(made) == {"film.mp4": READY}


@pytest.mark.parametrize("name, content", [("a.png.part", PNG), ("a.crdownload", PNG), ("~a.png", PNG), (".a.png", PNG), ("a.tmp", PNG),
                                           ("empty.png", b"")])
def test_temporary_names_and_empty_files_are_never_ready(made, name, content):
    made.add(name, content)
    made.wait(1000)
    assert states(made) == {name: GROWING} and made.downloads.propose().moves == ()


def test_a_file_that_is_written_to_is_not_ready(made):
    made.add("a.png")
    made.windows.busy.add("a.png")
    made.wait(1000)
    assert states(made) == {"a.png": GROWING}


def test_folders_and_links_are_left_alone(made, tmp_path):
    (made.folder / "sub").mkdir()
    (made.folder / "sub" / "inner.png").write_bytes(PNG)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "private.png").write_bytes(PNG)
    subprocess.run(["cmd", "/c", "mklink", "/J", str(made.folder / "way"), str(outside)], check=True, capture_output=True, timeout=20)
    made.wait()
    listing = made.downloads.look()
    assert listing.files == () and listing.folders == 2 and made.downloads.propose().moves == ()


def test_only_new_files_are_news_and_each_only_once(made, told):
    made.add("old.png")
    for _ in range(4):
        made.downloads.notice()
        made.now += 11
    assert told == []
    made.add("new.png")
    made.downloads.notice()
    assert told == []
    for _ in range(3):
        made.now += 11
        made.downloads.notice()
    assert told == [2]  # both are waiting there
    made.add("third.png", b"\x89PNG\r\n\x1a\n other")
    for _ in range(3):
        made.now += 11
        made.downloads.notice()
    assert told == [2, 3]


def test_what_undo_puts_back_is_no_news(made, told):
    """Seen in the Owner's test of 2026-12-25."""
    made.downloads.notice()
    made.add("a.png")
    for _ in range(3):
        made.now += 11
        made.downloads.notice()
    assert told == [1]
    sort(made)
    made.now += 11
    made.downloads.notice()
    assert made.downloads.executor.execute(Action(ENGINE, "UNDO")).completed
    for _ in range(4):
        made.now += 11
        made.downloads.notice()
    assert told == [1] and states(made) == {"a.png": READY}


# -- checking and moving -----------------------------------------------------------------------------------------------------


def test_every_kind_into_its_folder_which_is_made_only_when_needed(made):
    for name, content in (("a.png", PNG), ("b.mp4", MP4), ("c.pdf", PDF), ("d.exe", EXE)):
        made.add(name, content)
    made.wait()
    proposal = made.downloads.propose()
    assert dict(proposal.moves) == {"a.png": "Images", "b.mp4": "Videos", "c.pdf": "Documents", "d.exe": "Installers"}
    assert list(made.space.iterdir()) == [] and len(made.tree()) == 4  # nothing has moved yet
    _, result = sort(made)
    assert (result.outcome, result.message) == (ActionOutcome.COMPLETED, "Sorted: 4 of 4 files.")
    assert made.tree() == ["Space/Documents/c.pdf", "Space/Images/a.png", "Space/Installers/d.exe", "Space/Videos/b.mp4"]
    assert (made.space / "Images" / "a.png").read_bytes() == PNG and made.windows.marked == {"a.png", "b.mp4", "c.pdf", "d.exe"}


@pytest.mark.parametrize("name, content, why", [
    ("film.mp4", b"<html>404</html>", WRONG_CONTENT), ("photo.jpg", EXE, WRONG_CONTENT), ("run.bat", b"echo", UNKNOWN_KIND),
    ("letter.docm", b"PK\x03\x04", UNKNOWN_KIND), ("photo.jpg.exe", PNG, WRONG_CONTENT), ("nothing", PNG, UNKNOWN_KIND)])
def test_what_is_unclear_stays_and_is_not_even_scanned(made, name, content, why):
    made.add(name, content)
    made.wait()
    proposal = made.downloads.propose()
    assert proposal.moves == () and proposal.stays == ((name, why),) and made.windows.scanned == [] and not proposal.threat


@pytest.mark.parametrize("answer", [Scan.NOT_CLEAR])
def test_a_threat_or_a_scan_error_stays(made, answer):
    made.add("a.png")
    made.add("b.png", PNG + b"other")
    made.windows.answers["b.png"] = answer
    made.wait()
    proposal, result = sort(made)
    assert proposal.threat and ("b.png", NOT_CLEAR) in proposal.stays
    assert made.tree() == ["Downloads/b.png", "Space/Images/a.png"] and result.completed


def test_an_identical_file_stays_and_another_one_gets_a_number(made):
    made.add("a.png", PNG, there="Images")
    made.add("same but other name.png", PNG)
    made.add("a.png", PNG + b"x")
    made.wait()
    proposal, _ = sort(made)
    assert proposal.moves == (("a.png", "Images, as a (2).png"),) and proposal.stays == (("same but other name.png", SAME),)
    assert made.tree() == ["Downloads/same but other name.png", "Space/Images/a (2).png", "Space/Images/a.png"]
    assert (made.space / "Images" / "a.png").read_bytes() == PNG


@pytest.mark.parametrize("when", ["while scanning", "after the check"])
@pytest.mark.parametrize("how", ["longer", "swapped", "gone", "busy"])
def test_a_file_that_changes_is_not_moved(made, when, how):
    path = made.add("a.png")
    made.wait()

    def change(_: str = "") -> None:
        if how == "longer":
            path.write_bytes(PNG + b"more")
        elif how == "busy":
            made.windows.busy.add("a.png")
        else:
            path.rename(path.with_name("moved away.txt"))
            if how == "swapped":
                path.write_bytes(PNG)
    if when == "while scanning":
        made.windows.while_scanning = change
        proposal, result = sort(made)
    else:
        proposal = made.downloads.propose()
        change()
        made.downloads.executor.agree(proposal.number)
        result = made.downloads.executor.execute(Action(ENGINE, "ORGANISE", (("plan", proposal.number),)))
    assert not result.completed and not [name for name in made.tree() if name.startswith("Space")]
    assert (proposal.stays or made.downloads.report)[0] == ("a.png", CHANGED)


def test_something_that_appears_at_the_destination_is_never_replaced(made):
    made.add("a.png")
    made.wait()
    proposal = made.downloads.propose()
    made.add("a.png", b"important", there="Images")
    made.downloads.executor.agree(proposal.number)
    result = made.downloads.executor.execute(Action(ENGINE, "ORGANISE", (("plan", proposal.number),)))
    assert result.outcome is ActionOutcome.FAILED and "something with this name" in made.downloads.report[0][1]
    assert (made.space / "Images" / "a.png").read_bytes() == b"important" and "Downloads/a.png" in made.tree()


def test_a_destination_that_is_a_link_is_refused(made, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    subprocess.run(["cmd", "/c", "mklink", "/J", str(made.space / "Images"), str(outside)], check=True, capture_output=True, timeout=20)
    made.add("a.png")
    made.wait()
    sort(made)
    assert made.downloads.report == (("a.png", "the destination is a link"),) and list(outside.iterdir()) == []


@pytest.mark.parametrize("error", [PermissionError(13, "invented"), OSError(28, "disk full")])
def test_windows_refuses_the_move(made, monkeypatch, error):
    made.add("a.png")
    made.wait()

    def refuse(*_: object) -> None:
        raise error
    monkeypatch.setattr(engine.os, "rename", refuse)
    _, result = sort(made)
    assert result.message == "Sorted: 0 of 1 file." and result.is_allowed() and made.tree() == ["Downloads/a.png"]


def test_a_mark_that_cannot_be_added_is_told(made):
    made.add("d.exe", EXE)
    made.windows.mark_fails = True
    made.wait()
    sort(made)
    assert made.downloads.report == (("d.exe", "it was moved, but Windows' mark could not be added"),)


def test_at_most_fifty_at_once(made):
    for number in range(53):
        made.add(f"{number:02}.png", PNG + bytes([number]))
    made.wait()
    proposal, _ = sort(made)
    assert (len(proposal.moves), proposal.more) == (50, 3)


# -- the yes, stop and undo ------------------------------------------------------------------------------------------------------


def test_the_executor_refuses_without_exactly_this_yes(made):
    made.add("a.png")
    made.wait()
    number = made.downloads.propose().number
    execute, action = made.downloads.executor.execute, Action(ENGINE, "ORGANISE", (("plan", number),))
    made.downloads.executor.agree(number + 1)
    for one in (action, Action(ENGINE, "ORGANISE"), Action(ENGINE, "ORGANISE", (("plan", "1"),)), Action(ENGINE, "DELETE", (("plan", number),)),
                Action(ENGINE, "ORGANISE", (("plan", number), ("to", "C:\\")))):
        assert execute(one).outcome is ActionOutcome.REFUSED
    made.downloads.executor.agree(number)
    made.downloads.propose()  # a newer check: the old yes is worth nothing
    assert execute(action).outcome is ActionOutcome.REFUSED and made.tree() == ["Downloads/a.png"]


def test_stopping_between_two_files(made):
    for name in ("a.png", "b.png", "c.png"):
        made.add(name, PNG + name.encode())
    made.wait()
    proposal = made.downloads.propose()
    made.downloads.executor.agree(proposal.number)
    stop, real = made.downloads.executor.next_stop(), made.windows.add_mark
    made.windows.add_mark = lambda path: (stop.set(), real(path))[1]
    result = made.downloads.executor.execute(Action(ENGINE, "ORGANISE", (("plan", proposal.number),)))
    assert result.message == "Sorted: 1 of 3 files. You stopped me; 2 stay where they were." and result.is_allowed()
    assert len([name for name in made.tree() if name.startswith("Space")]) == 1


def test_undo_moves_exactly_the_last_run_back(made):
    made.add("first.png", PNG + b"1")
    made.wait()
    sort(made)
    for name in ("a.png", "b.png", "c.png"):
        made.add(name, PNG + name.encode())
    made.wait()
    sort(made)
    (made.space / "Images" / "b.png").write_bytes(b"the user has changed it since")
    made.add("c.png", b"a new one with the old name")
    result = made.downloads.executor.execute(Action(ENGINE, "UNDO"))
    assert result.message == "Moved back: 1 file." and result.outcome is ActionOutcome.FAILED
    assert dict(made.downloads.report) == {"b.png": CHANGED, "c.png": "something with this name is there now"}
    assert made.tree() == ["Downloads/a.png", "Downloads/c.png", "Space/Images/b.png", "Space/Images/c.png", "Space/Images/first.png"]
    assert made.downloads.can_undo() == 0


def test_without_the_folders(made):
    made.add("a.png")
    made.wait()
    made.space.rmdir()
    assert made.downloads.propose() is None
    (made.folder / "a.png").unlink()
    made.folder.rmdir()
    assert not made.downloads.look().there and made.downloads.propose() is None
    made.downloads.notice()


def test_the_source_never_deletes_or_overwrites():
    source = Path(engine.__file__).read_text(encoding="utf-8").split('"""', 2)[2]
    for word in ("remove(", "unlink", "rmdir", "rmtree", "os.replace", "shutil", "startfile", "write_bytes", "\"wb\"", "truncate"):
        assert word not in source
    assert source.count("os.rename(") == 1
