"""Web V4: EREN knows which file is in front, sees all files of a program or project, changes several, and deletes only after a yes."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from eren.core import web_programs as w
from eren.core.web_offers import offers
from eren.core.contracts import ResultStatus
from integrations.code.lock import PYTHON
from tests.eren.ai.fake_ollama_server import stop_all
from tests.eren.core.test_web_composition import guarded, paths  # noqa: F401 - fixtures
from tests.eren.core.test_web_programs import Model, Writing

pytestmark = pytest.mark.skipif(not (PYTHON / "python.exe").is_file(), reason="KYRON's own Python is not on this computer")
MAIN = "import words\n\n\ndef show():\n    print(words.HELLO)\n\n\nif __name__ == \"__main__\":\n    show()\n"
WORDS = "HELLO = \"hello\"\n"


class Several(Model):
    """Writes whole answers, so that a test can hand over several files."""

    def __init__(self) -> None:
        super().__init__()
        self.answers: list[str] = []

    def write(self, messages, may_ask):
        self.told.append(messages)
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        return self.how, answer


def block(way: str, text: str) -> str:
    return f"FILE: {way}\n```python\n{text}```\n"


class Working(Writing):
    def __init__(self, monkeypatch, held, folder) -> None:  # noqa: F811
        super().__init__(monkeypatch, held, folder)
        self.ai = self.eren._writer._ai = Several()
        self.projects = self.eren._code._projects

    def put(self, folder, files: dict[str, str]) -> None:
        for way, text in files.items():
            (folder / way).parent.mkdir(parents=True, exist_ok=True)
            (folder / way).write_text(text, encoding="utf-8", newline="\n")

    def program(self, name: str, **files: str) -> None:
        """A program of EREN with several files."""
        self.projects.programs_place(make=True)
        self.put(self.place / name, {way.replace("__", "\\") + ".py": text for way, text in files.items()})

    def project(self, folder, **files: str) -> None:
        self.put(folder, {way.replace("__", "\\") + ".py": text for way, text in files.items()})
        self.projects.add(str(folder))

    def key(self, folder, way: str) -> int:
        """The number of a file, as the page gets it."""
        for one in self.projects.projects():
            if one.folder == str(folder) or folder.is_relative_to(one.folder):
                below = folder.relative_to(one.folder)
                return self.projects.number(one.folder, str(below / way) if str(below) != "." else way)
        raise AssertionError(folder)

    def front(self, folder, way: str) -> None:
        """The user chooses a tab."""
        self.eren.code(f"now {self.key(folder, way)}")

    def results(self) -> dict:
        return self.eren.code("results")


@pytest.fixture
def made(guarded, paths, monkeypatch, tmp_path) -> Iterator[Working]:  # noqa: F811
    one = Working(monkeypatch, paths, tmp_path / "stand-ins")
    yield one
    stop_all([one.eren, one.ollama])


@pytest.fixture
def game(made):
    made.program("greeter", main=MAIN, words=WORDS)
    made.program("other", main="print('other')\n")
    made.front(made.place / "greeter", "main.py")
    return made.place / "greeter"


def test_the_tab_in_front_decides_which_program_is_meant(made, game):
    made.ai.answers = ["```python\nprint('changed')\n```"]
    made.front(made.place / "other", "main.py")
    assert made.say("change it: say changed").reason == "ready" and (made.place / "other" / "main.py").read_text() == "print('changed')\n" and (game / "main.py").read_text() == MAIN
    made.front(game, "words.py")
    assert made.say("which files are open?").message == 'Open in Develop:\n• words.py of greeter, in front\n"greeter" has 2 files: main.py, words.py.'
    assert made.view()["name"] == "greeter" and made.view()["front"] == "words.py"


def test_tabs_of_two_projects(made, game, tmp_path):
    made.project(tmp_path / "Shop", main="print('shop')\n")
    made.front(tmp_path / "Shop", "main.py")
    assert made.view()["name"] == "Shop" and not made.view()["ours"] and made.eren.code("show")["projects"][0]["name"] == "Shop"
    made.front(game, "main.py")  # back to the first tab: its project is in front again
    assert made.view()["name"] == "greeter" and made.eren.code("show")["projects"][0]["name"] == "EREN programs"
    keys = [made.key(game, "main.py"), made.key(tmp_path / "Shop", "main.py")]
    made.eren.code(f"tabs {keys[0]} {keys[1]}*")
    assert made.say("what is open in develop").message == ('Open in Develop:\n• greeter, in front\n• main.py of your project Shop, not saved\n"greeter" has 2 files: main.py, words.py.')


def test_the_ai_sees_all_files_that_belong_together_and_may_change_several(made, game):
    made.ai.answers = [block("words.py", 'HELLO = "hello"\nBYE = "bye"\n') + block("main.py", MAIN.replace("HELLO)", "HELLO, words.BYE)").replace("import words", "import extra\nimport words")) + block("extra.py", "x = 1\n")]
    changed = made.say("change it: also say bye")
    asked = made.ai.told[0][1].content
    assert "FILE: main.py" in asked and "FILE: words.py" in asked and "main.py open in front" in asked and "print('other')" not in asked
    assert "hello bye" in changed.message and "BYE" in (game / "words.py").read_text() and (game / "extra.py").exists()
    assert {made.key(game, way) for way in ("main.py", "words.py", "extra.py")} <= set(made.results()["touched"]["keys"])
    back = made.say("go back")
    assert back.reason == "back" and (game / "main.py").read_text() == MAIN and (game / "words.py").read_text() == WORDS and not (game / "extra.py").exists()  # all of it


def test_a_file_can_be_named(made, game):
    made.ai.answers = [block("words.py", 'HELLO = "good day"\n')]
    assert "good day" in made.say("in words.py say good day instead of hello").message and (game / "main.py").read_text() == MAIN


def test_a_mistake_between_the_files_is_found_and_repaired(made, game):
    made.ai.answers = [block("words.py", 'HI = "hi"\n'), block("words.py", 'HELLO = HI = "hi"\n')]
    done = made.say("change it: say hi")
    assert "after 2 tries" in done.message and "AttributeError" in made.ai.told[1][-1].content and (game / "words.py").read_text() == 'HELLO = HI = "hi"\n'


@pytest.mark.parametrize("way", ["..\\other\\main.py", "C:\\x.py", "files\\a.py", ".earlier\\x.py", "run.exe", "sub\\..\\..\\x.py"])
def test_the_ai_can_write_nowhere_else(made, game, way):
    made.ai.answers = [block(way, "print('out')\n")]
    before = {path: path.read_bytes() for path in made.place.rglob("*") if path.is_file()}
    assert made.say("change it: write elsewhere").status is ResultStatus.ERROR
    assert {path: path.read_bytes() for path in made.place.rglob("*") if path.is_file()} == before


def test_run_starts_the_program_and_not_a_part_that_only_helps(made, game):
    made.front(game, "words.py")
    assert made.say("run it").status is ResultStatus.COMPLETED and made.results()["run"]["output"] == "hello\n" and made.results()["run"]["name"] == "main.py"


def test_check_looks_only_at_what_belongs_together(made, game):
    (made.place / "other" / "main.py").write_text("print(")
    assert "no mistake" in made.say("check my code").message


def test_what_is_not_saved_is_never_lost(made, game):
    made.eren.code(f"tabs {made.key(game, 'main.py')} {made.key(game, 'words.py')}*")
    for text in ("change it: say bye", "go back"):
        assert made.say(text).message == w.NOT_SAVED.format(name="words.py")
    assert made.ai.told == [] and (game / "words.py").read_text() == WORDS
    made.eren.code(f"tabs {made.key(made.place / 'other', 'main.py')}*")  # another program does not matter
    made.ai.answers = [block("words.py", 'HELLO = "bye"\n')]
    assert made.say("change it: say bye").reason == "ready"


# -- deleting ------------------------------------------------------------------------------------------------------------


def test_a_file_is_deleted_only_after_a_yes_and_comes_back(made, game):
    made.front(game, "words.py")
    asked = made.say("delete this file").message
    assert asked == w.NEEDED.format(users="main.py") + w.DELETE_FILES.format(files="words.py", name="greeter", them="it")
    assert made.say("no").message == w.KEPT and (game / "words.py").exists()
    made.say("delete words.py")
    assert made.say("yes").message == w.DELETED_FILES.format(files="words.py", them="it") and not (game / "words.py").exists()
    assert made.key(game, "words.py") in made.results()["touched"]["keys"]
    made.say("go back")
    assert (game / "words.py").read_text() == WORDS


@pytest.mark.parametrize("between", ["what a nice day", "mute", "which files are open"])
def test_anything_else_ends_the_question(made, game, between):
    made.say("delete words.py")
    made.say(between)
    made.say("yes")
    assert (game / "words.py").exists()


def test_several_files_and_a_picture(made, game):
    (game / "logo.png").write_bytes(b"\x89PNG\x00")
    assert "words.py and logo.png" in made.say("delete words.py and logo.png").message
    made.say("yes")
    assert not (game / "words.py").exists() and not (game / "logo.png").exists()
    made.say("go back")
    assert (game / "logo.png").read_bytes() == b"\x89PNG\x00"


def test_a_whole_program_is_put_apart_and_can_be_brought_back(made, game):
    made.eren.give_file(made.view()["key"], "photo.jpg", b"x")
    asked = made.say("delete the program greeter")
    assert "everything in it, also the 1 files" in asked.message and game.exists()
    assert made.say("yes").message == w.DELETED_PROGRAM.format(name="greeter") and not game.exists() and "greeter" not in made.say("show my programs").message
    assert made.view()["name"] == "" and all("greeter" not in one["way"] for one in made.eren.code("show")["recent"])
    assert made.say("bring back greeter").message == w.BROUGHT_BACK.format(name="greeter") and (game / "files" / "photo.jpg").read_bytes() == b"x" and made.view()["name"] == "greeter"


def test_a_running_program_can_be_deleted(made, game):
    (game / "main.py").write_text("import time\nprint('on', flush=True)\ntime.sleep(60)\n")
    made.say("run it")
    made.say("delete greeter")
    assert made.say("yes").reason == "deleted" and not game.exists() and not made.eren._code._runs.running


def test_main_py_alone_is_not_deleted(made, game):
    assert made.say("delete main.py").message == w.NOT_MAIN.format(name="greeter")
    made.front(made.place / "other", "main.py")
    assert "the program \"other\"" in made.say("delete this file").message  # it is all there is


@pytest.mark.parametrize("text", ["delete budget.pdf", "delete ..\\other\\main.py", "delete everything", "remove the pause button", "delete C:\\Windows\\win.ini"])
def test_nothing_outside_is_deleted(made, game, text):
    made.ai.answers = ["```python\nprint('x')\n```"]
    before = sorted(path for path in made.place.rglob("*") if path.is_file() and ".earlier" not in path.parts)
    assert "Shall I delete" not in made.say(text).message
    made.say("yes") if text != "remove the pause button" else None
    assert sorted(path for path in made.place.rglob("*") if path.is_file() and ".earlier" not in path.parts) == before


# -- a project of the user -----------------------------------------------------------------------------------------------


def test_a_project_of_the_user_is_asked_first_and_never_started(made, tmp_path):
    shop = tmp_path / "Shop"
    made.project(shop, main=MAIN, words=WORDS)
    made.front(shop, "main.py")
    made.projects.agree(made.key(shop, "main.py"))
    made.ai.answers = [block("words.py", 'HELLO = "bye"\n')]
    asked = made.say("change it: say bye")
    assert asked.message.startswith('Shall I change your project "Shop"') and made.ai.told == [] and (shop / "words.py").read_text() == WORDS
    done = made.say("yes")
    assert w.OWN_TRIED in done.message and (shop / "words.py").read_text() == 'HELLO = "bye"\n' and made.results()["run"]["what"] == "" and sorted(path.name for path in shop.iterdir()) == ["main.py", "words.py"]
    assert not made.projects.may_run(made.key(shop, "main.py")) and "Shall I run it?" in made.say("run it").message  # what was agreed to was the code before
    made.say("no")
    made.say("go back")
    assert (shop / "words.py").read_text() == WORDS


def test_what_the_lock_does_not_have_is_only_read(made, tmp_path):
    shop = tmp_path / "Shop"
    made.project(shop, main="import requests\nprint(1)\n")
    made.front(shop, "main.py")
    made.ai.answers = ["```python\nimport requests\nprint(2)\n```"]
    made.say("change it: two")
    assert w.OWN_ONLY_READ in made.say("yes").message and (shop / "main.py").read_text() == "import requests\nprint(2)\n"


def test_a_whole_project_of_the_user_is_never_deleted_but_a_file_is(made, tmp_path):
    shop = tmp_path / "Shop"
    made.project(shop, main=MAIN, words=WORDS)
    made.front(shop, "words.py")
    assert made.say("delete this project").message == w.NOT_A_PROJECT
    made.say("delete this file")
    made.say("yes")
    assert not (shop / "words.py").exists() and made.say("go back").reason == "back" and (shop / "words.py").read_text() == WORDS


def test_nothing_of_the_files_is_logged(made, game, caplog):
    caplog.set_level("DEBUG")
    made.put(game, {"zebrafinch.py": "x = 'zebrafinch'\n"})
    made.say("delete zebrafinch.py")
    made.say("yes")
    made.say("go back")
    assert "zebrafinch" not in caplog.text


def test_the_owners_words_delete_and_do_not_change(made):
    """2026-12-27: "delete snake game 2" had become two new versions of "snake game"."""
    made.program("snake game", main="print(1)\n")
    made.program("snake game 2", main="print(2)\n")
    made.front(made.place / "snake game", "main.py")
    assert made.say("delete snake game 2").message.startswith('Shall I delete the program "snake game 2"')
    made.say("yes")
    assert made.eren._writer._store.names() == ("snake game",) and (made.place / "snake game" / "main.py").read_text() == "print(1)\n" and made.ai.told == []


def test_a_named_program_is_no_search_for_files(made, game):
    made.ai.answers = [block("words.py", 'HELLO = "points"\n')]
    assert made.say("show the points at the top of greeter").reason == "ready"


def test_line_ends_of_windows_stay(made, game):
    (game / "words.py").write_bytes(b'HELLO = "hello"\r\nX = 1\r\n')
    made.ai.answers = [block("words.py", 'HELLO = "hi"\nX = 1\n')]
    made.say("change it: say hi")
    assert (game / "words.py").read_bytes() == b'HELLO = "hi"\r\nX = 1\r\n'


def test_a_new_file_that_nothing_uses_is_no_change(made, game):
    made.ai.answers = [block("greeter.py", MAIN.replace("HELLO", "HELLO.upper()")), block("main.py", MAIN.replace("HELLO", "HELLO.upper()"))]
    done = made.say("change it: say it louder")
    assert "HELLO" in done.message and "after 2 tries" in done.message and not (game / "greeter.py").exists() and "Nothing uses the new file greeter.py" in made.ai.told[1][-1].content


def test_go_back_also_restores_a_file_that_was_touched_only_later(made, game):
    made.ai.answers = [block("main.py", MAIN + "# one\n")]
    made.say("change it: one")
    made.ai.answers = [block("words.py", 'HELLO = "two"\n')]
    made.say("change it: two")
    made.say("go back")
    assert (game / "words.py").read_text() == WORDS and (game / "main.py").read_text() == MAIN + "# one\n"
    made.say("go back")
    assert (game / "main.py").read_text() == MAIN


def test_the_store_itself_leaves_no_project(made, game):
    from eren.engines.code import CodeProblem
    store = made.eren._writer._store
    for way in ("..\\other\\main.py", "C:\\x.py", "sub\\..\\..\\other\\main.py"):
        with pytest.raises(CodeProblem):
            store.change(store.work("greeter"), {way: b"x"}, "x")
    assert (made.place / "other" / "main.py").read_text() == "print('other')\n"


# -- the Owner's test of 2026-12-27: names, clutter and "open" --------------------------------------------------------------


def test_files_that_were_given_are_only_counted(made, game):
    for name in ("one.jpg", "two.jpg"):
        made.eren.give_file(made.view()["key"], name, name.encode())
    made.put(game, {"AppData\\Local\\cache.txt": "x"})
    told = made.say("which files are open").message
    assert told.endswith('"greeter" has 2 files: main.py, words.py. You gave it 2 files.') and "jpg" not in told and "cache" not in told


def test_open_shows_a_program_in_develop_and_not_in_the_file_explorer(made, game):
    made.program("photo list", main="print(1)\n")
    made.program("photo list 2", main="print(2)\n")
    for text in ("open photo list 2", "open the program photo list 2", "open photo list 2 in develop"):
        made.front(game, "main.py")
        opened = made.say(text)
        assert opened.message == w.OPENED.format(name="photo list 2") and made.view()["name"] == "photo list 2" and made.space.opening.started == []
    assert made.results()["show"]["key"] == made.key(made.place / "photo list 2", "main.py") and not made.eren._code._runs.running
    made.front(game, "main.py")
    assert made.say("open words.py in develop").message == w.OPENED.format(name="words.py")


def test_a_name_that_is_not_complete_counts_only_in_develop(made, game):
    made.program("photo list", main="print(1)\n")
    made.program("photo list 2", main="print(2)\n")
    assert made.say("open photo file").kind != "code"  # elsewhere it can be any file of the workspaces
    made.eren.code("place develop")
    asked = made.say("open photo file")
    assert asked.message in (w.WHICH_ONE.format(names='"open photo list" or "open photo list 2"'), w.WHICH_ONE.format(names='"open photo list 2" or "open photo list"'))
    assert set(offers(asked.message)) == {"Open photo list", "Open photo list 2"}
    assert made.say("open greeter").message == w.OPENED.format(name="greeter") == made.say("open the greeter file").message
    made.eren.code("place other")
    assert made.say("open photo file").kind != "code"


def test_a_program_of_windows_with_the_same_name_comes_first_outside_of_develop(made):
    made.program("notepad", main="print(1)\n")
    assert made.say("open notepad").kind == "app"
    made.say("no")
    assert made.say("open notepad in develop").kind == "code"


def test_what_was_deleted_is_told_with_the_way_back(made, game):
    made.say("delete the program greeter")
    made.say("yes")
    before = made.results()["touched"]["number"]
    told = made.say("open greeter").message
    assert told == w.IS_DELETED.format(name="greeter") and offers(told) == ("Bring back greeter",)
    made.say("bring back greeter")
    after = made.results()["touched"]
    assert after["number"] > before and made.key(game, "main.py") in after["keys"] and made.view()["name"] == "greeter"  # so the page reads its list again


def test_a_page_that_misses_one_of_two_changes_still_hears_of_both(made, game):
    code = made.eren._code
    code.touched([1, 2])
    code.touched([3])
    assert made.results()["touched"]["keys"] == [1, 2, 3]
