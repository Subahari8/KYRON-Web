"""Web V3: the folders of EREN's programs, their versions, and copies of files. Invented folders only."""

from __future__ import annotations

import json
import subprocess

import pytest

from eren.engines import programs as p
from eren.engines.code import EARLIER, TRY, CodeProblem, CodeProjects
from eren.engines.programs import Programs
from shared.storage.projects import ProjectStore


@pytest.fixture
def world(tmp_path):
    (tmp_path / "C").mkdir()
    projects = CodeProjects(ProjectStore(tmp_path / "projects.json"), lambda *_: True, new_projects=tmp_path / "C" / "Development", refused=lambda: ())
    made = Programs(projects)
    made.projects, made.place = projects, tmp_path / "C" / "Development" / "EREN programs"
    return made


def test_every_program_has_its_own_folder_and_only_that_is_open_to_it(world):
    assert world.names() == () and world.present() == "" and not world.place.exists()
    world.keep(world.free_name("joke box"), "print(1)\n", "The first version", wish="a joke", does=("It shows a joke.",))
    assert world.names() == ("joke box",) == (world.present(),) and world.read("joke box") == "print(1)\n" and world.free_name("joke box") == "joke box 2"
    key = world.key("joke box")
    assert world.projects.lock_folder(key) == world.place / "joke box" and world.projects.may_run(key)  # it needs no yes, because it is locked in
    lines, _ = world.projects.look(world.projects.present()[0])
    assert [line.name for line in lines] == ["joke box"] and {path.name for path in world.place.iterdir()} == {"joke box", EARLIER}


def test_a_program_is_found_although_its_project_was_taken_off_the_list(world):
    world.keep("snake", "print(1)\n", "The first version")
    world.projects.forget(world.projects.present()[0])
    assert world.names() == ("snake",) and world.projects.way(world.key("snake")) == "snake\\main.py"


def test_a_project_of_the_user_is_never_taken_for_one_of_eren(world, tmp_path):
    folder = tmp_path / "game"
    (folder / "sub").mkdir(parents=True)
    (folder / "sub" / "main.py").write_text("x")
    key = world.projects.find(world.projects.add(str(folder)), "main.py")[0]
    assert world.projects.lock_folder(key) is None and not world.projects.may_run(key) and not world.projects.is_ours(key) and world.present() == ""


@pytest.mark.parametrize("wanted, name", [("../../x", "x"), ("", "program"), ("con", "program con"), ("a" * 90, "a" * 40), ("snake: the game!", "snake the game"), (".git", "git")])
def test_a_name_from_the_ai_is_always_a_plain_one(world, wanted, name):
    assert world.free_name(wanted) == name


def test_every_change_keeps_the_version_before(world):
    for number in (1, 2, 3):
        world.keep("snake", f"print({number})\n", f"change {number}", wish="a snake")
    record = world.record("snake")
    assert (record.wish, record.why, record.now) == ("a snake", ("change 1", "change 2", "change 3"), 3)
    assert world.back("snake") == "change 3" and world.read("snake") == "print(2)\n"
    assert world.back("snake") == "change 2" and world.read("snake") == "print(1)\n"
    assert world.back("snake") == "" and world.read("snake") == "print(1)\n"
    world.keep("snake", "print(4)\n", "change 4")
    assert world.back("snake") == "change 4" and world.read("snake") == "print(1)\n"
    assert len(list((world.place / EARLIER / "snake").glob("0*.py"))) == 5  # nothing is ever lost


def test_what_was_changed_by_hand_is_a_version_too(world):
    world.keep("snake", "print(1)\n", "The first version")
    (world.place / "snake" / "main.py").write_text("print('mine')\n")
    world.keep("snake", "print(2)\n", "bigger")
    assert world.back("snake") == "bigger" and world.read("snake") == "print('mine')\n"


@pytest.mark.parametrize("damage", ["", "{}", "[]", '{"format": 1, "wish": "x", "does": [], "why": ["a", "b"], "now": 7}', '{"format": 1, "wish": 1, "does": [], "why": [], "now": 0}'])
def test_a_damaged_note_harms_no_program(world, damage):
    world.keep("snake", "print(1)\n", "The first version")
    (world.place / EARLIER / "snake" / "about.json").write_text(damage)
    assert world.record("snake") == p.Record() and world.read("snake") == "print(1)\n"
    world.keep("snake", "print(2)\n", "bigger")
    assert world.back("snake") == "bigger" and world.read("snake") == "print(1)\n"


def test_a_trial_works_on_a_copy_and_leaves_nothing(world):
    world.keep("notes", "print(1)\n", "The first version")
    (world.place / "notes" / "kept.txt").write_text("mine")
    key = world.prepare_trial("notes", "print(2)\n")
    folder = world.place / TRY
    assert world.projects.behind(key)[1] == folder / "main.py" and world.projects.lock_folder(key) == folder and (folder / "kept.txt").read_text() == "mine"
    (folder / "kept.txt").write_text("damaged")
    assert world.read("notes") == "print(1)\n"
    world.end_trial()
    assert not folder.exists() and (world.place / "notes" / "kept.txt").read_text() == "mine" and world.names() == ("notes",)


def test_a_link_that_a_program_has_made_leads_nowhere(world, tmp_path):
    private = tmp_path / "private"
    private.mkdir()
    (private / "zebrafinch.txt").write_text("secret")
    world.keep("notes", "print(1)\n", "The first version")
    (world.place / "notes" / "files").rmdir()
    subprocess.run(["cmd", "/c", "mklink", "/J", str(world.place / "notes" / "files"), str(private)], check=True, capture_output=True)
    with pytest.raises(CodeProblem, match="another place"):
        world.give("notes", "a.txt", b"x")
    world.prepare_trial("notes", "print(2)\n")
    assert not list((world.place / TRY).rglob("zebrafinch.txt"))
    world.end_trial()
    assert (private / "zebrafinch.txt").read_text() == "secret" and len(list(private.iterdir())) == 1


def test_files_are_copied_in_and_never_written_over(world):
    world.keep("notes", "print(1)\n", "The first version")
    assert world.give("notes", "a.jpg", b"one") == "a.jpg" == world.give("notes", "a.jpg", b"one") and world.give("notes", "a.jpg", b"two") == "a (2).jpg"
    assert world.given("notes") == 2 and (world.place / "notes" / "files" / "a.jpg").read_bytes() == b"one"
    for name in ("..\\main.py", "../main.py", "a:b", "con", ""):
        with pytest.raises(CodeProblem):
            world.give("notes", name, b"x")


def test_there_is_a_limit(world, monkeypatch):
    world.keep("notes", "print(1)\n", "The first version")
    monkeypatch.setattr(p, "MOST_GIVEN_BYTES", 5)
    world.give("notes", "a", b"12345")
    with pytest.raises(CodeProblem, match="as many files"):
        world.give("notes", "b", b"1")
    monkeypatch.setattr("eren.engines.history.MOST_VERSIONS", 1)
    with pytest.raises(CodeProblem, match="versions"):
        world.keep("notes", "print(2)\n", "x")
    assert world.read("notes") == "print(1)\n"


def test_code_from_the_conversation_gets_a_folder_too(world):
    key = world.projects.wrote("write code for a calculator", "python", "print(1)")
    assert world.projects.way(key) == "calculator\\main.py" and world.projects.may_run(key) and world.present() == "calculator"
    assert world.projects.way(world.projects.wrote("write code for a calculator", "python", "print(2)")) == "calculator_2\\main.py"
    assert world.projects.way(world.projects.wrote("a page", "html", "<b>")).endswith(".html")
    world.keep("calculator", "print(3)\n", "bigger")
    assert world.back("calculator") == "bigger" and json.loads((world.place / EARLIER / "calculator" / "about.json").read_text())["now"] == 1
