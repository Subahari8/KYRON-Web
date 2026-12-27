"""Web NO-1 to NO-4: notes are normal files in one folder, and nothing outside of it is ever touched. All notes are invented."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from eren.engines.notes import CHANGED, GONE, MOST_CHARACTERS, NO_TITLE, NOT_THERE, NoteProblem, Notes
from shared.storage.collections import Collection, Collections, CollectionStore


@pytest.fixture
def made(tmp_path) -> Notes:
    (tmp_path / "C").mkdir()
    one = Notes(lambda: tmp_path / "C", CollectionStore(tmp_path / "collections.json"))
    one.place = tmp_path / "C" / "Notes"  # type: ignore[attr-defined]
    return one


def titles(made) -> list[str]:
    return sorted(one.title for one in made.all())


def test_a_note_is_a_normal_file_with_a_name_from_its_words(made):
    assert made.all() == () and not made.place.exists()  # looking makes nothing
    key = made.write("use big yellow captions for reels, and never small ones.\nSecond line \u0b85")
    assert titles(made) == ["Use big yellow captions for reels"] and made.read(key).text.endswith("Second line \u0b85")
    assert (made.place / "Use big yellow captions for reels.md").read_bytes().startswith(b"use big yellow")
    assert made.title(made.write("use big yellow captions for reels, and more")) == "Use big yellow captions for reels 2"
    assert made.title(made.write("- #1: <b>*x*</b>")) not in ("", None) and made.title(made.write("")) == "Note"


@pytest.mark.parametrize("title", ["..", "CON", "a/../../b", "   ", "C:\\Windows\\x", "\x00"])
def test_no_name_leads_out_of_the_folder(made, title):
    try:
        key = made.write("text", title) if title.strip(" .\x00") else None
    except NoteProblem as problem:
        assert str(problem) == NO_TITLE
        return
    if key is not None:
        assert made.path(key).parent == made.place and made.path(key).is_file()


def test_every_version_is_kept_and_a_changed_note_is_not_written_over(made):
    key = made.write("one", "Tips")
    first = made.read(key)
    second = made.save(key, first.mark, "two")
    with pytest.raises(NoteProblem, match="changed meanwhile"):
        made.save(key, first.mark, "three")
    assert made.read(key).text == "two" and CHANGED
    (made.place / "Tips.md").write_text("by another program", encoding="utf-8")
    made.save(key, made.read(key).mark, "four")
    assert [made.undo(key) and made.read(key).text for _ in range(3)] == ["by another program", "two", "one"] and not made.undo(key)
    assert second.versions == 2


def test_removing_and_bringing_back_with_all_versions(made):
    key = made.write("one", "Tips")
    made.save(key, made.read(key).mark, "two")
    assert made.remove(key) == "Tips" and titles(made) == [] and made.removed() == ("Tips",) and (made.place / "Removed" / "Tips.md").read_text() == "two"
    with pytest.raises(NoteProblem, match="not there any more"):
        made.read(key)
    other = made.write("another", "Tips")  # the old versions do not become those of the new note
    assert not made.undo(other) and made.read(other).text == "another"
    back = made.bring_back("tips")
    assert made.title(back) == "Tips 2" and made.undo(back) and made.read(back).text == "one"
    with pytest.raises(NoteProblem):
        made.bring_back("Tips")


def test_another_name_takes_versions_and_collections_along(made):
    key = made.write("one", "Tips")
    made.save(key, made.read(key).mark, "two")
    made.put(made.collect("Editing").number, note="Tips")
    made.write("x", "Other")
    with pytest.raises(NoteProblem, match="with this name already"):
        made.rename(key, "other")
    assert made.rename(key, "Caption: rules?") == "Caption rules" and made.collections()[0].notes == ("Caption rules",)
    assert made.undo(key) and made.read(key).text == "one" and made.rename(key, "caption rules") == "caption rules" and "caption rules" in titles(made)


def test_links_and_other_files_are_left_out(made, tmp_path):
    made.write("x", "Real")
    secret = tmp_path / "secret"
    secret.mkdir()
    (secret / "private.md").write_text("private", encoding="utf-8")
    (made.place / "other.txt").write_text("x", encoding="utf-8")
    (made.place / "folder.md").mkdir()
    assert titles(made) == ["Real"]
    subprocess.run(["cmd", "/c", "mklink", "/J", str(tmp_path / "C2"), str(secret)], check=True, capture_output=True)
    (tmp_path / "D").mkdir()
    subprocess.run(["cmd", "/c", "mklink", "/J", str(tmp_path / "D" / "Notes"), str(secret)], check=True, capture_output=True)
    away = Notes(lambda: tmp_path / "D", CollectionStore(tmp_path / "c.json"))
    for do in (away.all, lambda: away.write("x")):
        with pytest.raises(NoteProblem, match="leads to another place"):
            do()
    assert os.listdir(secret) == ["private.md"]


def test_what_cannot_be_used(made, tmp_path):
    with pytest.raises(NoteProblem, match="at most"):
        made.write("x" * (MOST_CHARACTERS + 1))
    key = made.write("x", "Odd")
    (made.place / "Odd.md").write_bytes(b"\xff\xfe\x00")
    with pytest.raises(NoteProblem, match="not a normal text file"):
        made.read(key)
    assert titles(made) == ["Odd"]  # it does not hide the others
    for number in (0, 5, -1):
        with pytest.raises(NoteProblem, match=GONE):
            made.read(number)
    gone = Notes(lambda: None, CollectionStore(tmp_path / "c.json"))
    with pytest.raises(NoteProblem, match=NOT_THERE[:20]):
        gone.write("x")


def test_finding_and_related_notes(made):
    made.write("Big yellow captions work best for reels.", "Caption rules")
    made.write("Export with H264 and 60 frames.", "Export settings")
    made.write("The captions need a black border when exporting.", "Border")
    made.write("Milk and bread", "Shopping")
    assert [one.title for one in made.find("what did I write about captioning?")] == ["Caption rules", "Border"] and made.find("the of and") == () and made.find("zebra") == ()
    assert made.find("export")[0].title == "Export settings"
    key = made.named("border")[0].key
    assert "Shopping" not in [one.title for one in made.related(key)]
    group = made.collect("Editing").number
    for title in ("Border", "Shopping"):
        made.put(group, note=title)
    assert "Shopping" in [one.title for one in made.related(key)]


def test_the_collections(made, tmp_path):
    one = made.collect("  Editing ")
    assert made.collect("editing") == one and made.put(one.number, note="Tips") and not made.put(one.number, note="Tips")
    made.rename_collection(one.number, "Cuts")
    made.collect("Other")
    with pytest.raises(NoteProblem):
        made.rename_collection(one.number, "other")
    again = Notes(lambda: tmp_path / "C", CollectionStore(tmp_path / "collections.json"))
    assert [(each.name, each.notes) for each in again.collections()] == [("Cuts", ("Tips",)), ("Other", ())]
    made.take_out(one.number, note="Tips")
    made.forget_collection(one.number)
    assert [each.name for each in made.collections()] == ["Other"]


def test_the_store_refuses_what_is_no_collection(tmp_path):
    path = tmp_path / "c.json"
    store = CollectionStore(path)
    kept = Collections((Collection(2, "Caf\u00e9", ("a",), (("E", "Images\\a.png"),)),), 3)
    store.save(kept)
    assert store.load() == kept
    for bad in ("[]", "{}", '{"format": 1, "all": [{"number": 9, "name": "a", "notes": [], "files": []}], "last": 1}', '{"format": 1, "all": [{"number": 1, "name": "", "notes": [], "files": []}], "last": 1}'):
        path.write_text(bad, encoding="utf-8")
        assert store.load() == Collections()
    assert len(list(Path(tmp_path).glob("c.unusable-*.json"))) == 4
