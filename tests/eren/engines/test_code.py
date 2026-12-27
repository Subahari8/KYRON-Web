"""The user's code projects (Web V1), with invented folders only."""

from __future__ import annotations

import _winapi
import os
import stat
from pathlib import Path

import pytest

from eren.core.web_code import CodeControl
from eren.engines import code
from eren.engines.code import CHANGED, GONE, CodeProblem, CodeProjects
from shared.storage.projects import MOST_PROJECTS, MOST_RECENT, ProjectStore


@pytest.fixture
def world(tmp_path):
    project = tmp_path / "work" / "game"
    (project / "levels").mkdir(parents=True)
    (project / ".git").mkdir()
    (project / "main.py").write_bytes("print('வணக்கம்')\r\nx = 1\r\n".encode())
    (project / "levels" / "one.txt").write_bytes(b"one\n")
    secret = tmp_path / "kyron"
    secret.mkdir()
    (secret / "own.py").write_bytes(b"own")
    shown = []
    made = CodeProjects(ProjectStore(tmp_path / "projects.json"), lambda *what: shown.append(what) or True,
                        new_projects=tmp_path / "work" / "Development", refused=lambda: ((secret, "KYRON"),))
    made.project, made.secret, made.shown, made.root = project, secret, shown, tmp_path
    return made


def names(world, key):
    return {line.name: line.key for line in world.look(key)[0]}


def refused(call, *what) -> str:
    with pytest.raises(CodeProblem) as problem:
        call(*what)
    assert ":\\" not in str(problem.value) or "for example" in str(problem.value)  # no real path in any message
    return str(problem.value)


def test_a_project_shows_its_folders_and_files_but_not_the_machinery(world):
    key = world.add(f' "{world.project}" ')
    lines, more = world.look(key)
    assert [(line.name, line.folder) for line in lines] == [("levels", True), ("main.py", False)] and not more
    assert [line.name for line in world.look(lines[0].key)[0]] == ["one.txt"]
    assert world.look(key)[0] == lines  # the same thing keeps its number


def test_open_change_save_and_open_again(world):
    key = names(world, world.add(str(world.project)))["main.py"]
    opened = world.read(key)
    assert opened.text == "print('வணக்கம்')\r\nx = 1\r\n" and opened.fixed == "" and opened.way == "main.py"
    mark = world.save(key, opened.mark, opened.text + "# நன்றி\r\n")
    assert (world.project / "main.py").read_bytes() == (opened.text + "# நன்றி\r\n").encode()
    assert world.read(key).mark == mark and world.save(key, mark, "") and (world.project / "main.py").read_bytes() == b""
    assert sorted(os.listdir(world.project)) == [".git", "levels", "main.py"]  # nothing temporary stays


def test_a_file_that_another_program_changed_is_not_written_over(world):
    key = names(world, world.add(str(world.project)))["main.py"]
    opened = world.read(key)
    (world.project / "main.py").write_bytes(b"from VS Code")
    assert refused(world.save, key, opened.mark, "mine") == CHANGED
    assert (world.project / "main.py").read_bytes() == b"from VS Code"
    os.unlink(world.project / "main.py")
    assert refused(world.save, key, opened.mark, "mine") == GONE and not (world.project / "main.py").exists()


def test_a_save_that_fails_leaves_the_file_as_it_was(world, monkeypatch):
    key = names(world, world.add(str(world.project)))["main.py"]
    opened = world.read(key)
    monkeypatch.setattr(code.os, "replace", lambda *_: (_ for _ in ()).throw(PermissionError()))
    assert "did not let" in refused(world.save, key, opened.mark, "mine")
    assert world.read(key) == opened and sorted(os.listdir(world.project)) == [".git", "levels", "main.py"]


def test_the_sign_at_the_beginning_of_a_file_stays(world):
    (world.project / "bom.txt").write_bytes(b"\xef\xbb\xbfone\n")
    key = names(world, world.add(str(world.project)))["bom.txt"]
    opened = world.read(key)
    assert opened.text == "one\n"
    world.save(key, opened.mark, "two\n")
    assert (world.project / "bom.txt").read_bytes() == b"\xef\xbb\xbftwo\n"


@pytest.mark.parametrize("content, words", [(b"\xff\xfeA\x00", "not a text file"), (b"a\x00b", "not a text file"),
                                            (b"x" * (code.MOST_BYTES + 1), "too large")],
                         ids=["utf-16", "zero", "large"])
def test_what_is_no_text_is_not_shown(world, content, words):
    (world.project / "odd").write_bytes(content)
    assert words in refused(world.read, names(world, world.add(str(world.project)))["odd"])


@pytest.mark.parametrize("content", [b"a\r\nb\n", b"a\rb\n", b"a\x0cb\n"])
def test_what_a_save_would_silently_change_can_only_be_read(world, content):
    (world.project / "odd.py").write_bytes(content)
    opened = world.read(names(world, world.add(str(world.project)))["odd.py"])
    assert opened.fixed and opened.text.encode() == content


def test_a_write_protected_file_says_so(world):
    os.chmod(world.project / "main.py", stat.S_IREAD)
    try:
        key = names(world, world.add(str(world.project)))["main.py"]
        assert "write-protected" in world.read(key).fixed
        refused(world.save, key, world.read(key).mark, "x")
    finally:
        os.chmod(world.project / "main.py", stat.S_IWRITE)


def test_kyron_itself_can_never_be_a_project(world):
    (world.secret / "inner").mkdir()
    for folder in (world.secret, world.secret / "inner", Path(str(world.secret).upper())):
        assert "belongs to KYRON" in refused(world.add, str(folder))
    assert "holds KYRON" in refused(world.add, str(world.root))
    _winapi.CreateJunction(str(world.secret), str(world.root / "work" / "nice"))
    assert "belongs to KYRON" in refused(world.add, str(world.root / "work" / "nice"))
    assert world.projects() == ()


def test_the_real_list_of_what_can_never_be_a_project(world):
    real = CodeProjects(ProjectStore(world.root / "other.json"), lambda *_: True)
    for folder in (r"C:\KYRON_WEB", r"C:\KYRON_WEB\app\eren", r"C:\Dev\KYRON_UNIFIED", r"C:\Dev", r"C:\Windows\System32",
                   str(Path.home()), str(Path.home() / "AppData" / "Local" / "KYRON"), str(Path(code.__file__).parent), "C:\\"):
        refused(real.add, folder)
    for path, name in ((r"E:\KYRON_WEB_BACKUPS", "KYRON's backups"), (r"E:\Shared Workspace", "your Shared Workspace")):
        assert (Path(path), name) in code.never_a_project()


def test_a_whole_drive_is_never_a_project(world):
    free = CodeProjects(ProjectStore(world.root / "other.json"), lambda *_: True, refused=lambda: ())
    assert "whole drive" in refused(free.add, Path(world.root.anchor).as_posix()) and free.projects() == ()


def test_a_link_out_of_the_project_is_neither_shown_nor_followed(world):
    outside = world.root / "outside"
    outside.mkdir()
    (outside / "private.txt").write_bytes(b"private")
    key = world.add(str(world.project))
    inner = names(world, key)["levels"]
    file = names(world, inner)["one.txt"]
    mark = world.read(file).mark
    (world.project / "levels" / "one.txt").unlink()
    (world.project / "levels").rmdir()
    _winapi.CreateJunction(str(outside), str(world.project / "levels"))  # put there later, under a number that is known
    (outside / "one.txt").write_bytes(b"one\n")
    assert "levels" not in names(world, key)
    for call in ((world.look, inner), (world.read, file), (world.save, file, mark, "x"), (world.new_file, inner, "a.py"),
                 (world.in_vscode, file, 1)):
        assert "leads out" in refused(*call)
    assert (outside / "one.txt").read_bytes() == b"one\n" and world.shown == []


def test_a_file_with_a_second_name_elsewhere_is_not_changed(world):
    os.link(world.project / "main.py", world.root / "twin.py")
    key = names(world, world.add(str(world.project)))["main.py"]
    assert "second name" in refused(world.save, key, world.read(key).mark, "x")


@pytest.mark.parametrize("folder", ["game", r"..\game", r"\\server\share", r"\\?\C:\Users", "C:\\nowhere\\at all", "x\x00y"])
def test_what_is_no_plain_folder_is_refused(world, folder):
    refused(world.add, folder)
    refused(world.add, str(world.project / "main.py"))
    assert world.projects() == ()


def test_new_projects_and_files_never_replace_anything(world):
    key = world.make("My Game")
    assert (world.root / "work" / "Development" / "My Game").is_dir() and world.look(key) == ((), False)
    assert "already" in refused(world.make, "My Game")
    file = world.new_file(key, "main.py")
    assert world.read(file).text == "" and world.save(file, world.read(file).mark, "x = 1\n")
    assert "already" in refused(world.new_file, key, "main.py") and world.read(file).text == "x = 1\n"
    for name in ("", " ", "a/b", "..\\x", "..", "con", "LPT1.txt", "a:b", "x.", ".git", "x" * 101, "a\nb"):
        refused(world.new_file, key, name)
        refused(world.make, name)


def test_a_project_can_leave_the_list_and_its_folder_stays(world):
    key = world.add(str(world.project))
    file = names(world, key)["main.py"]
    assert refused(world.forget, file) == GONE and refused(world.use, file) == GONE
    world.forget(key)
    assert world.projects() == () and (world.project / "main.py").exists() and refused(world.read, file) == GONE


def test_the_list_survives_a_restart_and_old_numbers_do_not(world):
    first = world.add(str(world.project))
    second = world.make("other")
    world.use(first)
    for number in range(MOST_RECENT + 2):
        world.read(world.new_file(first, f"{number}.txt"))
    again = CodeProjects(ProjectStore(world.root / "projects.json"), lambda *_: True, refused=lambda: ())
    assert [Path(one.folder).name for one in again.projects()] == ["game", "other"]
    assert list(again.projects()[0].recent) == [f"{number}.txt" for number in range(MOST_RECENT + 1, 1, -1)]
    assert refused(again.look, second) == GONE


def test_an_unusable_list_is_kept_beside_the_new_one(world):
    (world.root / "projects.json").write_bytes(b'{"format": 1, "projects": [{"folder": 3}]}')
    assert world.projects() == ()
    world.add(str(world.project))
    assert (world.root / "projects.unusable-1.json").exists()


def test_there_is_a_limit(world):
    for number in range(MOST_PROJECTS):
        world.make(f"p{number}")
    assert "projects already" in refused(world.add, str(world.project)) and "projects already" in refused(world.make, "more")
    assert not (world.root / "work" / "Development" / "more").exists()


def test_the_page_speaks_in_fixed_words(world):
    page = CodeControl(world)
    assert page.do("show") == {"projects": [], "recent": []}
    state = page.do(f"add {world.project}")
    key = state["projects"][0]["key"]
    assert state["projects"] == [{"key": key, "name": "game", "folder": str(world.project)}]
    file = {line["name"]: line["key"] for line in page.do(f"folder {key}")["lines"]}["main.py"]
    opened = page.do(f"open {file}")
    assert set(page.do(f"save {file} {opened['mark']}\nnew text\nof two lines")) == {"mark"}
    assert (world.project / "main.py").read_bytes() == b"new text\nof two lines"
    assert page.do(f"save {file} {opened['mark']}\nx") == {"problem": CHANGED}
    assert page.do("show")["recent"] == [{"key": file, "name": "main.py", "way": "main.py"}]
    assert page.do(f"vscode {file} 12") == {} and page.do(f"vscode {key} 0") == {}
    assert world.shown == [(world.project, world.project / "main.py", 12), (world.project, None, 0)]
    assert set(page.do(f"file {key} b.py")) == {"key"} and page.do(f"project {key}")["projects"]
    assert page.do(f"forget {key}") == {"projects": [], "recent": []}
    for wrong in ("", "show all", "open", "open x", "open 0", "delete 5", "run 5", f"save {file} x\ny", "folder 1 2", "vscode 5"):
        with pytest.raises(ValueError):
            page.do(wrong)


# -- code that EREN has written (dock, 2026-12-27) --------------------------------------------------


def test_code_from_the_conversation_becomes_a_new_file_in_the_c_workspace(world):
    page = CodeControl(world)
    page.do(f"add {world.project}")  # the present project lies elsewhere
    first = page.do("wrote Please write code for a calculator\npython\nprint(1)")
    assert first["name"] == "calculator\\main.py" and first["projects"][0]["name"] == "EREN programs"
    folder = world.root / "work" / "Development" / "EREN programs"
    assert (folder / "calculator" / "main.py").read_bytes() == b"print(1)\n"  # a program of EREN has a folder of its own (Web V3)
    second = page.do("wrote write code for a calculator\n\nprint(2)\n\n")
    assert second["name"] == "calculator_2\\main.py" and (folder / "calculator" / "main.py").read_bytes() == b"print(1)\n"  # nothing is written over
    assert page.do("wrote ..\\..\\evil: con\nhtml\n<p>")["name"] == "evil_con.html" and page.do("wrote வணக்கம்\n?\nx".replace("?", "odd"))["name"] == "program.txt"
    assert page.do("wrote 3 dice\npy\nx")["name"] == "program_3_dice\\main.py"
    assert sorted(os.listdir(world.project)) == [".git", "levels", "main.py"]
    chosen = world.make("My game")
    world.use(chosen)
    assert page.do("wrote a ship\npy\nx = 1")["projects"][0]["name"] == "My game"  # it lies in the C workspace, so it is used


def test_new_code_has_to_be_agreed_to_again(world):
    key = world.make("game")
    world.agree(key)
    assert world.may_run(key)
    world.wrote("a ship", "py", "x = 1")
    assert not world.may_run(key)


@pytest.mark.parametrize("text", ["", "  \n", "a\x00b", "x" * (code.MOST_BYTES + 1)], ids=["empty", "blank", "zero", "large"])
def test_what_is_no_code_makes_no_file(world, text):
    refused(world.wrote, "a thing", "py", text)
    assert world.projects() == ()
