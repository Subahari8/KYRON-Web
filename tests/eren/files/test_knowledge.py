"""Web K1: the folders behind the stars of the galaxy, over invented spaces."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from eren.files import knowledge
from eren.files.finder import WORKSPACES, Workspace
from eren.files.knowledge import COLLECTIONS, INSIDE, KINDS, SHARED, SPACES, STARS, Shelves, path_of


class Spaces:
    def __init__(self, root: Path) -> None:
        self.c, self.e, self.shared = (root / name for name in ("space c", "space e", "shared"))
        for one in (self.c, self.e, self.shared):
            one.mkdir(parents=True)
        self.shelves = Shelves((Workspace("C", str(self.c)), Workspace("E", str(self.e))), Workspace("Shared", str(self.shared)))

    def add(self, where: str, text: str = "invented") -> Path:
        space, _, below = where.partition("/")
        path = {"c": self.c, "e": self.e, "s": self.shared}[space] / below
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path


@pytest.fixture
def spaces(tmp_path: Path) -> Spaces:
    return Spaces(tmp_path.resolve())


def names(shelf) -> list[str]:
    return [entry.name for entry in shelf.entries]


def test_only_the_owners_three_folders_are_known():
    assert [one.path for one in (*WORKSPACES, SHARED)] == [r"C:\Kyron WorkSpace D-C", r"E:\Kyron WorkSpace D-E", r"E:\Shared Workspace"]
    assert COLLECTIONS == ("Gameplay", "Self content") and len(INSIDE) == 1 + 2 + 8 + 2 + 4


def test_a_missing_folder_shows_what_shall_be_in_it(spaces):
    shelf = spaces.shelves.place("References")
    assert shelf.found is None and names(shelf) == list(COLLECTIONS) and all(entry.found is None for entry in shelf.entries)
    assert names(spaces.shelves.place("References/Self content")) == list(KINDS)
    assert spaces.shelves.place("Videos").entries == () and spaces.shelves.count("References") == 0
    assert set(spaces.shelves.missing()) == set(INSIDE)


def test_a_real_folder_shows_fixed_folders_first_then_folders_then_the_newest_files(spaces):
    old, new = spaces.add("e/References/old.txt"), spaces.add("e/References/new.txt")
    os.utime(old, (1, 1))
    os.utime(new, (2_000_000_000, 2_000_000_000))
    spaces.add("e/References/My own/one.png")
    spaces.add("e/References/GAMEPLAY/Videos/a.mp4")  # another spelling is the same folder for Windows
    shelf = spaces.shelves.place("References")
    assert names(shelf) == [*COLLECTIONS, "My own", "new.txt", "old.txt"] and shelf.total == 5
    assert (shelf.entries[0].files, shelf.entries[2].files, shelf.entries[1].files) == (1, 1, None)
    assert spaces.shelves.count("References") == 4 and spaces.shelves.count("References/Gameplay") == 1


def test_the_spaces_and_a_way_down(spaces):
    spaces.add("c/Notes/deep/a.md")
    spaces.add("s/clip.mp4")
    shelf = spaces.shelves.place(SPACES)
    assert names(shelf) == ["C workspace", "E workspace", "Shared Workspace"] and [e.files for e in shelf.entries] == [1, 0, 1]
    below = spaces.shelves.folder(shelf.entries[0].found)
    assert below.names == ("Folders", "C workspace") and names(below) == ["Notes"]
    assert spaces.shelves.folder(below.entries[0].found).names == ("Folders", "C workspace", "Notes")
    assert spaces.shelves.count(SPACES) == 2


@pytest.mark.parametrize("place", ["", "..", "References/..", "References/../..", "C:\\Windows", "references", "References/Unknown",
                                   "References\\Gameplay", "Notes", "Projects", "Videos/", "/Videos"])
def test_no_other_place_can_be_named(spaces, place):
    assert spaces.shelves.place(place) is None and spaces.shelves.count(place) == 0
    with pytest.raises(ValueError):
        path_of(Workspace("E", str(spaces.e)), place)


def test_hidden_things_and_links_are_not_shown(spaces, tmp_path):
    for name in (".secret", "~$open.docx", "desktop.ini", "Thumbs.db"):
        spaces.add(f"e/Images/{name}")
    hidden = spaces.add("e/Images/hidden.png")
    subprocess.run(["attrib", "+h", str(hidden)], check=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "private.txt").write_text("x")
    subprocess.run(["cmd", "/c", "mklink", "/J", str(spaces.e / "Images" / "way out"), str(outside)], check=True, capture_output=True)
    spaces.add("e/Images/shown.png")
    shelf = spaces.shelves.place("Images")
    assert names(shelf) == ["shown.png"] and not shelf.unreadable


def test_a_fixed_folder_that_is_a_link_is_no_folder(spaces, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "private.txt").write_text("x")
    subprocess.run(["cmd", "/c", "mklink", "/J", str(spaces.e / "Videos"), str(outside)], check=True, capture_output=True)
    assert spaces.shelves.place("Videos").found is None and spaces.shelves.count("Videos") == 0
    assert "Videos" not in spaces.shelves.missing()  # something is in the way, so nothing is made there


def test_many_files_are_limited_and_counted(spaces, monkeypatch):
    monkeypatch.setattr(knowledge, "MOST_SHOWN", 20)
    for number in range(30):
        spaces.add(f"e/Images/{number}.png")
    shelf = spaces.shelves.place("Images")
    assert len(shelf.entries) == 20 and shelf.total == 30 and spaces.shelves.count("Images") == 30


def test_a_missing_drive_is_no_error(tmp_path):
    shelves = Shelves((Workspace("C", str(tmp_path / "no")), Workspace("E", str(tmp_path / "nothing"))), None)
    assert shelves.place(SPACES).entries == () and shelves.missing() == () and shelves.place("Images").found is None
    assert all(shelves.count(star) == 0 for star in STARS)


def test_counting_ends_after_its_time(spaces):
    for number in range(5):
        spaces.add(f"e/Images/{number}.png")
    ticks = iter(range(10_000))
    late = Shelves((Workspace("E", str(spaces.e)),), None, clock=lambda: float(next(ticks)))
    assert late.count("Images") < 5


def test_a_link_in_the_middle_of_the_way_leads_nowhere(spaces, tmp_path):
    outside = tmp_path / "outside"
    (outside / "Self content").mkdir(parents=True)
    (outside / "Self content" / "private.txt").write_text("x")
    subprocess.run(["cmd", "/c", "mklink", "/J", str(spaces.e / "References"), str(outside)], check=True, capture_output=True)
    assert spaces.shelves.place("References/Self content").found is None and spaces.shelves.count("References/Self content") == 0


@pytest.mark.parametrize("name, collection", [
    ("Gameplay Ref 1.mp4", "Gameplay"), ("gameplay_ref.mp4", "Gameplay"), ("Game Play 3.mp4", "Gameplay"), ("Self Content Ref 1.mp4", "Self content"),
    ("self-content 2.mp4", "Self content"), ("SelfContent.mp4", "Self content"), ("Gameplay", "Gameplay"), ("Gameplays.mp4", ""), ("my gameplay.mp4", ""),
    ("AQM9yaBp6.mp4", ""), ("game.mp4", ""), ("selfie.mp4", ""), ("", "")])
def test_the_name_decides_the_collection(name, collection):
    assert knowledge.collection_of(name) == collection
