"""Web M5-B3: the search in the two workspaces, with invented files."""

from __future__ import annotations

import ast
import os
import subprocess
from pathlib import Path

import pytest

import eren.files.finder as finder_module
from eren.files.finder import WORKSPACES, Finder, Query, Workspace

REPO_ROOT = Path(__file__).resolve().parents[3]


def never() -> bool:
    return False


@pytest.fixture
def spaces(tmp_path: Path) -> tuple[Path, Path, Finder]:
    root = tmp_path.resolve()
    c, e = root / "c", root / "e"
    for number, name in enumerate(("c/Budget 2026.pdf", "c/Taxes/budget old.PDF", "c/holiday.mp4", "c/photos/beach.png",
                                   "e/budget.docx", "e/Notes/read me.txt", "e/.git/budget.txt", "e/~$budget.docx",
                                   "e/desktop.ini")):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("invented", encoding="utf-8")
        os.utime(path, (1_790_000_000 - number * 100,) * 2)
    return c, e, Finder((Workspace("C", str(c)), Workspace("E", str(e))))


def names(finder: Finder, **query: object) -> list[str]:
    return [one.record.name for one in finder.search(Query(**query), never).found]  # type: ignore[arg-type]


def test_the_two_workspaces_and_nothing_else():
    assert [(one.letter, one.path) for one in WORKSPACES] == [
        ("C", r"C:\Kyron WorkSpace D-C"), ("E", r"E:\Kyron WorkSpace D-E")]


def test_by_name_type_place_and_date(spaces):
    _, _, finder = spaces
    assert names(finder, words="BUDGET") == ["Budget 2026.pdf", "budget old.PDF", "budget.docx"]  # newest first
    assert names(finder, words="2026 budget") == ["Budget 2026.pdf"]
    assert names(finder, extensions=frozenset({".pdf"}), folders=False) == ["Budget 2026.pdf", "budget old.PDF"]
    assert names(finder, words="budget", workspace="E") == ["budget.docx"]
    assert names(finder, words="photos") == ["photos"] and names(finder, words="photos", folders=False) == []
    assert names(finder, words="e", files=False, workspace="E") == ["Notes"]
    assert names(finder, folders=False)[0] == "Budget 2026.pdf" and names(finder, words="nothing such") == []


def test_what_programs_keep_for_themselves_is_not_shown(spaces):
    _, _, finder = spaces
    everything = names(finder)
    assert not {".git", "budget.txt", "~$budget.docx", "desktop.ini"} & set(everything) and "read me.txt" in everything


def test_exactly_this_name_wins_only_when_asked(spaces):
    _, _, finder = spaces
    assert names(finder, words="budget", whole_name=True) == ["budget.docx"]
    assert names(finder, words="budget.docx", whole_name=True) == ["budget.docx"]
    assert names(finder, words="budget 2", whole_name=True) == ["Budget 2026.pdf"]


def test_twenty_are_shown_and_all_are_counted(spaces):
    c, _, finder = spaces
    for number in range(25):
        (c / f"many {number}.txt").write_text("x", encoding="utf-8")
    findings = finder.search(Query("many"), never)
    assert (len(findings.found), findings.total, findings.limited) == (20, 25, False)


def test_the_limits_are_told(spaces):
    c, e, _ = spaces
    both = (Workspace("C", str(c)), Workspace("E", str(e)))
    assert Finder(both, most_entries=3).search(Query(), never).limited
    ticks = iter(range(0, 10_000, 4))  # every look takes four seconds
    findings = Finder(both, clock=lambda: float(next(ticks))).search(Query(), never)
    assert findings.limited and not findings.stopped


def test_the_user_stops_it(spaces):
    _, _, finder = spaces
    findings = finder.search(Query(), lambda: True)
    assert findings.stopped and not findings.limited and findings.found == ()


def test_a_missing_workspace_is_told_and_the_other_one_searched(spaces, tmp_path):
    c, _, _ = spaces
    finder = Finder((Workspace("C", str(c)), Workspace("E", str(tmp_path / "unplugged"))))
    findings = finder.search(Query("budget"), never)
    assert findings.missing == ("E",) and findings.total == 2 and finder.workspace("E") is None


def test_an_unreadable_folder_is_told(spaces, monkeypatch):
    _, _, finder = spaces
    real = os.scandir

    def scandir(path):
        if str(path).endswith("Taxes"):
            raise PermissionError(5, "invented")
        return real(path)
    monkeypatch.setattr(os, "scandir", scandir)
    findings = finder.search(Query("budget"), never)
    assert findings.unreadable == 1 and findings.total == 2


def junction(link: Path, target: Path) -> None:
    subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True, timeout=20)


def test_links_are_never_followed(spaces, tmp_path):
    c, _, finder = spaces
    outside = tmp_path.resolve() / "outside"
    outside.mkdir()
    (outside / "private.txt").write_text("x", encoding="utf-8")
    junction(c / "way out", outside)
    assert names(finder, words="private") == [] and names(finder, words="way out") == []
    junction(tmp_path.resolve() / "linked space", outside)  # a workspace that is itself a link does not count
    assert Finder((Workspace("C", str(tmp_path.resolve() / "linked space")),)).search(Query(), never).missing == ("C",)


# -- directly before opening ------------------------------------------------------------------------------------------


def one(finder: Finder, words: str):
    return finder.search(Query(words), never).found[0]


def test_an_unchanged_file_and_folder(spaces):
    c, _, finder = spaces
    file, folder = one(finder, "holiday"), one(finder, "photos")
    assert finder.unchanged(file) and finder.unchanged(folder)
    (c / "photos" / "new.txt").write_text("x", encoding="utf-8")
    assert finder.unchanged(folder)  # what is in a folder may change


@pytest.mark.parametrize("change", ["longer", "later", "gone", "another file", "a folder"])
def test_a_changed_file_is_noticed(spaces, change):
    c, _, finder = spaces
    file, path = one(finder, "holiday"), c / "holiday.mp4"
    before = os.stat(path)
    if change == "longer":
        path.write_text("invented and more", encoding="utf-8")
        os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    elif change == "later":
        os.utime(path, (1_800_000_000,) * 2)
    else:
        path.rename(c / "moved.mp4")  # it still exists, so its number is not used again
        if change == "another file":  # with the same size and date
            path.write_text("invented", encoding="utf-8")
            os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
        elif change == "a folder":
            path.mkdir()
    assert not finder.unchanged(file)


def test_a_folder_that_became_a_link_is_noticed(spaces, tmp_path):
    c, _, finder = spaces
    file, folder = one(finder, "beach"), one(finder, "photos")
    outside = tmp_path.resolve() / "outside"
    (c / "photos").rename(outside)
    junction(c / "photos", outside)
    assert os.path.exists(file.record.path)  # it is the very same file, but at another place
    assert not finder.unchanged(file) and not finder.unchanged(folder)


def test_the_folder_of_a_file_and_never_above_the_workspace(spaces):
    c, _, finder = spaces
    assert finder.folder_of(one(finder, "beach")).record.path == str(c / "photos")
    top = finder.folder_of(one(finder, "holiday"))
    assert top.record.path == str(c) and finder.folder_of(top) == top and finder.unchanged(top)
    assert finder.workspace("C").record.path == str(c)


def test_a_place_outside_is_never_right(spaces, tmp_path):
    from dataclasses import replace
    c, _, finder = spaces
    file = one(finder, "holiday")
    for path in (tmp_path.resolve() / "e" / "budget.docx", c / ".." / "e" / "budget.docx", Path(str(c) + "x")):
        assert not finder.unchanged(replace(file, record=replace(file.record, path=str(path))))


def test_the_source_reads_no_contents_and_changes_nothing():
    tree = ast.parse(Path(finder_module.__file__).read_text(encoding="utf-8"))
    used = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)} | {
        node.func.id for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
    assert not used & {"open", "read", "read_text", "read_bytes", "remove", "unlink", "rename", "rmdir", "mkdir", "utime",
                       "chmod", "startfile", "system", "write_text", "write_bytes"}
